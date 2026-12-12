"""KOPYA SİSTEMİ (v7, 11 Ekim 2026): trader'a güven, garantiyi kural al.

Kullanıcı kararı (11 Ekim akşam): "2 dakikada sat, 10 dakikada sat" gibi geçmişe uydurulmuş süre kuralları yok.
Meme token piyasası rastgele; geçmişte ne yapılsaydı kazanılırdı sorusu geleceği söylemez (v1→v6: her uydurulmuş kural
sonrasında tutmadı). Sistem sade:

1. TRADER SEÇİMİ (kendi parasıyla): son copy.window_days günde trader'ın KENDİ işlemleri (zincirden: alım $ / satım $;
   kapanmamış olanlar bugünkü fiyatla değerlenir, böylece elinde batık tutan "kârlı" görünmez). Onay şartı:
   en az min_trades işlem, işlem başı ortalama getiri > 0 (eşit ağırlık: biz her işleme aynı tutarla gireriz),
   en iyi işlemi çıkarınca da > 0 (tek şanslı işlemle kârlı görünen seçilmez), toplam $ kârı > 0, ve ilk satışını
   medyan min_hold_sec'ten sonra yapan (saniyeler içinde al-sat yapanı kopyalayamayız: biz girdiğimizde o çıkmış olur).
2. GİRİŞ: onaylı trader'ın yeni token alımı → beklemeden, trader'a en yakın fiyatla. Filtre yok; yalnız fiziksel
   engeller (dondurulabilir / vergili token, al-sat maliyeti, fiyat etkisi) ve fiyat trader'ınkinden max_chase_pct'ten
   fazla kaçmışsa girilmez ("en yakın fiyat" sağlanamadı).
3. ÇIKIŞ (SÜRE SINIRI YOK):
   - 2x'te yarısı satılır (ana para kurtarılır), sonra 4x ve 8x'te kalanın yarısı, 16x'te hepsi (copy.tp).
   - Trader kısmen satarsa biz de kalanımızın aynı oranını satarız; tamamını satarsa (ya da cüzdanında token
     kalmazsa) hepsini satarız. Çok küçük kısmi satışlar ücrete değmeyecekse birikir, birlikte satılır.
   - Felaket koruması: değer girişin %stop_pct altına inerse hepsi satılır (rug / trader token'ı başka cüzdana taşıdı).
4. GÜVEN AMA DOĞRULA: onaylı trader'ı kopyalamaktan BİZİM sonucumuz kötüyse (onaydan beri ≥kill_n işlem ve toplam
   zarar ≥ kill_loss_units pozisyon) suspend_hours askıya alınır. Onay düşen trader'ın açık pozisyonları kurallarla
   yönetilmeye devam eder.
"""
from __future__ import annotations

import json
import logging
import statistics
import time

log = logging.getLogger("kopya")

POLICY = "copy"               # positions.policy
OPEN_MIN_AGE = 7200.0         # kapanmamış işlem en az bu kadar sn eskiyse puana girer (yeni girilmiş = henüz sonuç yok)
MIN_EP_USD = 20.0             # trader'ın bu kadar $'dan küçük alımları sayılmaz (toz)
ROI_CAP = 10.0                # tek işlemin getirisi en çok +%1000 sayılır (bozuk fiyat verisi ortalamayı uçurmasın)
LOAD_PAD_D = 2.0              # pencere başından önceki alımlar da okunur (pencere içindeki ekleme alımları bölüme bağlansın)
PRICE_COVER = 0.6             # açık işlemlerin en az bu kadarının fiyatı gelmezse yenileme ertelenir (fiyat API'si çökmüş
                              # olabilir). 12 Ekim akşam: 0,9 idi -> ölü token'ların fiyatı hiç gelmediği için kapsama
                              # %85'te takılıyor, kadro saatlerce yenilenmiyordu (bugün 44 kez ertelendi). Ölü = değersiz.
PX_KEEP = 12 * 3600.0         # 13 Ekim gece: bir yenilemede fiyatı gelmeyen token son bilinen fiyatıyla değerlenir (bu kadar
                              # sn'ye kadar). bystevenr'ın $106k'lık SI pozisyonu (likidite $1,3M) tek turda fiyatsız kalınca
                              # "değersiz" sayıldı: $+48.848 -> $-29.966, kadrodan çıktı, 11 dk sonra geri girdi.
GRACE = 3                  # onay şartı bu kadar ardışık yenilemede (~30 dk) tutmazsa onay düşer (sınırda gidip gelmesin)

ONAYLI, ASKIDA, IZLENIYOR = "onayli", "askida", "izleniyor"
STATE_TR = {ONAYLI: "✅ onaylı (gerçek para)", ASKIDA: "⛔ askıda", IZLENIYOR: "👀 izleniyor"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS kopya_score (trader_id INTEGER PRIMARY KEY, ts REAL, n INTEGER, n_open INTEGER, roi REAL,
    ex_best REAL, usd REAL, win REAL, fs_med REAL, buys_day REAL, ok INTEGER, why TEXT);
CREATE TABLE IF NOT EXISTS kopya_life (trader_id INTEGER PRIMARY KEY, state TEXT, since REAL, reason TEXT, until REAL,
    anchor REAL);
CREATE TABLE IF NOT EXISTS kopya_log (ts REAL, trader_id INTEGER, old TEXT, new TEXT, reason TEXT);
CREATE TABLE IF NOT EXISTS kopya_px (mint TEXT PRIMARY KEY, px REAL, ts REAL);
"""


# ---------------------------------------------------------------- trader'ın kendi işlemleri
def episodes(rows) -> list[dict]:
    """rows (zaman sırasıyla): trader_id, mint, side, usd, px (trader fiyatı $), fraction, ts.
    Bölüm = bir token'a ilk alımdan tamamen satana (oran ≥ %90 ya da bilinmiyor) kadar. Döner: bölümler (açık + kapalı).
    Tutarı bilinmeyen tam satış (bakiye kontrolü: trader token'ı taşıdı) bölümü 'bilinmiyor' diye kapatır."""
    cur: dict = {}
    out: list[dict] = []
    for r in rows:
        k = (r["trader_id"], r["mint"])
        e = cur.get(k)
        if r["side"] == "buy":
            if r["usd"] is None:
                continue
            if e is None:
                e = cur[k] = {"t": r["trader_id"], "m": r["mint"], "start": r["ts"], "buy": 0.0, "sell": 0.0,
                              "tok": 0.0, "tok_ok": True, "rem": 1.0, "fs": None, "end": None, "unknown": False}
                out.append(e)
            e["buy"] += float(r["usd"])
            if r["px"]:
                e["tok"] += float(r["usd"]) / float(r["px"])
            else:
                e["tok_ok"] = False
            continue
        if e is None:
            continue
        if e["fs"] is None:
            e["fs"] = r["ts"]
        f = r["fraction"]
        if r["usd"] is None:
            if f is None or f >= 0.9:
                e["unknown"], e["end"] = True, r["ts"]
                cur.pop(k)
            continue
        # 13 Ekim gece: satıştan yalnız GÖRDÜĞÜMÜZ alımların payı sayılır (aynalama kuralıyla aynı: kalan payımız x
        # trader'ın sattığı oran). Önceden elinde olan / transferle gelen token'ların satışı bu bölümün kârı değildir;
        # yoksa 614$'lık alım 11.619$'lık satışla "kârlı" görünüyordu (7 günde ~243 bin $ hayali kâr, 11 onay).
        usd = float(r["usd"])
        if e["tok_ok"] and e["tok"] > 0 and r["px"]:
            ours = e["rem"] * e["tok"] * (1.0 if f is None or f >= 0.9 else max(0.0, float(f)))
            usd = min(usd, ours * float(r["px"]))
        e["sell"] += usd
        if f is None or f >= 0.9:
            e["rem"], e["end"] = 0.0, r["ts"]
            cur.pop(k)
        else:
            e["rem"] *= 1 - max(0.0, float(f))
    return out


def open_mints(eps: list[dict], since: float, now: float) -> list[str]:
    """Bugünkü fiyatı gereken token'lar: penceredeki kapanmamış, yeterince eski bölümler."""
    return sorted({e["m"] for e in eps if e["end"] is None and e["start"] >= since and now - e["start"] >= OPEN_MIN_AGE
                   and e["buy"] >= MIN_EP_USD and e["tok_ok"]})


def score(eps: list[dict], prices: dict, since: float, now: float, days: float) -> dict:
    """Bir trader'ın bölümlerinden puan: n, n_open, roi (eşit ağırlık), ex_best, usd, win, fs_med (sn), buys_day."""
    rois, usd, fss, n_open, buys = [], 0.0, [], 0, 0
    for e in eps:
        if e["start"] < since or e["buy"] < MIN_EP_USD or e["unknown"]:
            continue
        buys += 1
        if e["end"] is not None:
            val = e["sell"]
            if e["fs"] is not None:
                fss.append(e["fs"] - e["start"])
        else:
            if now - e["start"] < OPEN_MIN_AGE or not e["tok_ok"]:
                continue
            val = e["sell"] + e["rem"] * e["tok"] * float(prices.get(e["m"]) or 0)   # fiyatı yok = değersiz
            n_open += 1
        rois.append(min(ROI_CAP, val / e["buy"] - 1))
        usd += val - e["buy"]
    n = len(rois)
    s = sorted(rois)
    return {"n": n, "n_open": n_open, "roi": sum(s) / n if n else None,
            "ex_best": (sum(s[:-1]) / (n - 1)) if n > 1 else None, "usd": usd,
            "win": sum(1 for x in s if x > 0) / n if n else None,
            "fs_med": statistics.median(fss) if fss else None, "buys_day": buys / max(days, 0.5)}


def qualify(sc: dict, k) -> tuple[bool, str]:
    """k = config.copy. Döner: (onaylı mı, neden metni)."""
    days = float(k.window_days)
    n = sc.get("n") or 0
    min_roi, min_ex, tier = float(k.min_roi_pct) / 100, 0.0, None
    if n < int(k.min_trades):
        # kademeli onay: az işlem + çok yüksek kâr (en yüksek eşikli uygun kademe aranır)
        for t in sorted(tiers(k), key=lambda x: -x[0]):
            if n >= t[0] and sc.get("roi") is not None and sc.get("ex_best") is not None                     and sc["roi"] >= t[1] / 100 and sc["ex_best"] >= t[2] / 100:
                tier, min_roi, min_ex = t, t[1] / 100, t[2] / 100
                break
        if tier is None:
            ts = tiers(k)
            extra = ("; az işlemle onay için " + " ya da ".join(f"{t[0]}+ işlemde işlem başı ≥%{t[1]:g} ve en iyi hariç ≥%{t[2]:g}"
                                                              for t in sorted(ts))) if ts else ""
            return False, f"son {days:g} günde {n} işlem (en az {int(k.min_trades)}{extra})"
    if sc.get("roi") is None:
        return False, "işlem verisi yok"
    if sc["roi"] <= min_roi if tier is None else sc["roi"] < min_roi:
        return False, f"kendi işlemlerinde işlem başı {sc['roi'] * 100:+.0f}% (kârlı değil)"
    if bool(k.require_ex_best) and (sc["ex_best"] is None or sc["ex_best"] <= 0 or sc["ex_best"] < min_ex):
        return False, f"en iyi işlemi hariç {(sc['ex_best'] or 0) * 100:+.0f}% (tek şanslı işlemle kârlı)"
    if bool(k.require_usd_profit) and (sc.get("usd") or 0) <= 0:
        return False, f"toplamda ${sc.get('usd') or 0:,.0f} (parasıyla kazanmamış)"
    mh = float(k.min_hold_sec or 0)
    if mh > 0 and (sc.get("fs_med") is None or sc["fs_med"] < mh):
        fs = sc.get("fs_med")
        return False, (f"ilk satışı medyan {fs / 60:.1f} dk'da (çok hızlı, kopyalanamaz)" if fs is not None
                       else "satış verisi yok")
    return True, ok_text(sc, days) + (f" · kademeli onay ({tier[0]}+ işlem, çok yüksek kâr)" if tier else "")


def lab_score(rets: list[float]) -> dict:
    """Laboratuvar kopya sonuçlarımız (getiri listesi) -> n, roi (ortalama), ex_best, win."""
    n = len(rets)
    s = sorted(rets)
    return {"n": n, "roi": sum(s) / n if n else None, "ex_best": (sum(s[:-1]) / (n - 1)) if n > 1 else None,
            "win": sum(1 for x in s if x > 0) / n if n else None}


def qualify_lab(sc: dict, k) -> tuple[bool, str]:
    """copy.select == 'lab': onay = bizim lab kopyamız kârlı (trader'ın kendi geçmişine bakılmaz)."""
    days, n, need = float(k.window_days), sc.get("n") or 0, int(getattr(k, "lab_min_n", 5))
    if n < need:
        return False, f"lab kopyamız: son {days:g} günde {n} sonuç (en az {need})"
    if sc["roi"] <= float(k.min_roi_pct) / 100:
        return False, f"lab kopyamız: {n} sonuç, işlem başı {sc['roi'] * 100:+.0f}% (kârlı değil)"
    if bool(k.require_ex_best) and (sc["ex_best"] is None or sc["ex_best"] <= 0):
        return False, f"lab kopyamız: en iyi sonuç hariç {(sc['ex_best'] or 0) * 100:+.0f}% (tek şanslı işlemle kârlı)"
    return True, (f"lab kopyamız (son {days:g} gün, canlı kural): {n} sonuç, işlem başı {sc['roi'] * 100:+.0f}%, "
                  f"en iyi hariç {sc['ex_best'] * 100:+.0f}%, %{sc['win'] * 100:.0f} kârlı")


def tiers(k) -> list[tuple[int, float, float]]:
    """copy.tiers -> [(en az işlem, işlem başı en az %, en iyi hariç en az %)]; bozuk satırlar atlanır."""
    out = []
    for x in (getattr(k, "tiers", None) or []):
        try:
            out.append((int(x[0]), float(x[1]), float(x[2])))
        except (TypeError, ValueError, IndexError):
            continue
    return [t for t in out if t[0] >= 1]


def ok_text(sc: dict, days: float) -> str:
    return (f"son {days:g} gün: {sc['n']} işlem, işlem başı {sc['roi'] * 100:+.0f}%, en iyi hariç "
            f"{sc['ex_best'] * 100:+.0f}%, ${sc['usd']:+,.0f}, ilk satış medyan {sc['fs_med'] / 60:.0f} dk")


# ---------------------------------------------------------------- çıkış kuralları (canlı defter)
def tp_levels(k) -> list[tuple[float, float]]:
    """[(fiyat katı, kalanın satılacak oranı)] artan sırada; oran ≥1 = hepsi."""
    out = []
    for x in (k.tp or []):
        try:
            m, f = float(x[0]), float(x[1])
        except (TypeError, ValueError, IndexError):
            continue
        if m > 1 and f > 0:
            out.append((m, min(1.0, f)))
    return sorted(out)


def copy_step(pm: float, done: int, k):
    """Fiyat olayı. pm = şimdiki satış fiyatı / giriş fiyatı; done = uygulanmış kâr kademesi sayısı.
    Döner: None | ("all", neden) | ("frac", kalanın oranı, kademe no (1'den), fiyat katı)."""
    stop = float(k.stop_pct or 0)
    if 0 < stop < 100 and pm <= 1 - stop / 100:
        return "all", "stop_loss"
    lv = tp_levels(k)
    hit = None
    i = done
    while i < len(lv) and pm >= lv[i][0]:   # fiyat birden çok kademeyi aynı anda geçtiyse en üstteki uygulanır
        hit = i
        i += 1
    if hit is None:
        return None
    if lv[hit][1] >= 1.0:
        return "all", "take_profit"
    if hit > done:   # atlanan kademelerin satışları da birleşir: kalan x Π(1 - oran)
        keep = 1.0
        for j in range(done, hit + 1):
            keep *= 1 - lv[j][1]
        return "frac", round(1 - keep, 6), hit + 1, lv[hit][0]
    return "frac", lv[hit][1], hit + 1, lv[hit][0]


def age_target(age_h: float, k, key: str = "age_tp") -> float | None:
    """Süreli eşik: açık kalma süresine (saat) göre geçerli yüzde. age_tp -> en az toplam değer oranı (1.05 = +%5),
    age_sl -> en çok toplam değer oranı (0.9 = -%10); geçerli kademe yoksa None."""
    best = None
    for row in (getattr(k, key, None) or []):
        try:
            h, pct = float(row[0]), float(row[1])
        except (TypeError, ValueError, IndexError):
            continue
        if age_h >= h and (best is None or h > best[0]):
            best = (h, pct)
    if best is None:
        return None
    return 1 + best[1] / 100 if key == "age_tp" else 1 - best[1] / 100


def conviction(rel: float | None, k, key: str = "conviction") -> float:
    """İnanca göre tutar çarpanı: rel = bu alım / trader'ın son alımlarının medyanı (None = veri az -> 1).
    key "conviction_usd" ile rel = alımın $ tutarı (14 Ekim)."""
    steps = []
    for x in (getattr(k, key, None) or []):
        try:
            steps.append((float(x[0]), float(x[1])))
        except (TypeError, ValueError, IndexError):
            continue
    if rel is None or not steps:
        return 1.0
    mult = 1.0
    for th, m in sorted(steps):
        if rel >= th:
            mult = m
    return max(0.1, min(5.0, mult))


def mirror(pend: float, frac: float | None, value_sol: float, min_sol: float):
    """Trader sattı (frac = bakiyesinin sattığı oran; None/≥0.9 = tamamı). pend = henüz satmadığımız birikmiş oran.
    Döner: ("all",) | ("frac", birikmiş oran) | ("wait", yeni birikim) - küçük dilim ücrete değmiyorsa bekler."""
    if frac is None or frac >= 0.9:
        return ("all",)
    cum = 1 - (1 - max(0.0, pend)) * (1 - max(0.0, float(frac)))
    if cum >= 0.9:
        return ("all",)
    if cum * max(0.0, value_sol) < min_sol:
        return "wait", round(cum, 6)
    return "frac", round(cum, 6)


def _tr(v: float, d: int) -> str:
    """Türkçe sayı: binlik nokta, ondalık virgül."""
    return f"{float(v):,.{d}f}".replace(",", " ").replace(".", ",").replace(" ", ".")


def _pc(v: float, d: int = 0) -> str:
    return f"{'+' if v >= 0 else '−'}{_tr(abs(v), d)}%"


def rules_text(k) -> str:
    lv = tp_levels(k)
    parts = []
    for i, (m, f) in enumerate(lv):
        amt = "hepsi" if f >= 1 else "yarısı" if f == 0.5 else f"%{f * 100:.0f} kadarı"
        parts.append(f"{m:g}x'te {amt}" if i == 0 or f >= 1 else f"{m:g}x'te kalanın {amt}")
    stop = float(k.stop_pct or 0)
    return ("; ".join(parts) + "; trader kısmen satarsa aynı oranda, tamamını satarsa hepsi"
            + (f"; değer %{stop:.0f} düşerse hepsi" if 0 < stop < 100 else "") + "; süre sınırı yok")


# ---------------------------------------------------------------- kadro (onay / askı)
class Kopya:
    def __init__(self, db, cfg, path=None):
        self.db, self.cfg, self.path = db, cfg, path
        self.db.db.executescript(SCHEMA)
        self.db.db.commit()
        if not db.get_meta("copy_since"):
            db.set_meta("copy_since", time.time())
        self.refreshed = 0.0
        # 13 Ekim gece: ardışık "şart tutmadı" sayacı yeniden başlatmada sıfırlanmasın (bu gece 9 yeniden başlatma oldu,
        # kötüleşen trader GRACE'e hiç ulaşamadan onaylı kalıyordu)
        try:
            self._miss: dict[int, int] = {int(a): int(b) for a, b in json.loads(db.get_meta("kopya_miss") or "{}").items()}
        except (ValueError, TypeError, AttributeError):
            self._miss = {}

    # -- durum
    def since(self) -> float:
        return float(self.db.get_meta("copy_since") or time.time())

    def life(self) -> dict:
        return {r["trader_id"]: dict(r) for r in self.db.q("SELECT * FROM kopya_life")}

    def scores(self) -> dict:
        return {r["trader_id"]: dict(r) for r in self.db.q("SELECT * FROM kopya_score")}

    def approved(self, tid: int) -> bool:
        r = self.db.one("SELECT l.state FROM kopya_life l JOIN traders t ON t.id=l.trader_id WHERE l.trader_id=? AND "
                        "t.active=1", (tid,))
        return bool(r and r["state"] == ONAYLI)

    def state(self, tid: int) -> str:
        r = self.db.one("SELECT state FROM kopya_life WHERE trader_id=?", (tid,))
        return r["state"] if r else IZLENIYOR

    def approved_ids(self) -> set:
        return {r["trader_id"] for r in self.db.q(
            "SELECT l.trader_id FROM kopya_life l JOIN traders t ON t.id=l.trader_id WHERE l.state=? AND t.active=1",
            (ONAYLI,))}

    def size_mult(self, real: bool) -> float:
        """Isınma: kopya sisteminin ilk warmup_trades girişi warmup_mult tutarla (mekanik hata riskine karşı)."""
        k = self.cfg.copy
        n = self.db.one("SELECT COUNT(*) c FROM positions WHERE book='live' AND policy=? AND real=? AND opened_ts>=?",
                        (POLICY, 1 if real else 0, self.since()))["c"]
        return float(k.warmup_mult) if n < int(k.warmup_trades) else 1.0

    def results(self, tid: int, since: float, real: bool) -> list[tuple[float, float]]:
        """Bizim kopya sonucumuz: [(getiri, pnl SOL)] kapanmış copy pozisyonları."""
        return [((r["pnl_sol"] or 0) / r["cost_sol"], r["pnl_sol"] or 0) for r in self.db.q(
            "SELECT pnl_sol, cost_sol FROM positions WHERE book='live' AND policy=? AND status='closed' AND real=? AND "
            "trader_id=? AND opened_ts>=? AND cost_sol>0", (POLICY, 1 if real else 0, tid, since))]

    def book(self, real: bool) -> dict:
        """Kopya defteri özeti (kopya sistemi başladığından beri)."""
        rs = self.db.q("SELECT pnl_sol, cost_sol FROM positions WHERE book='live' AND policy=? AND status='closed' AND "
                       "real=? AND opened_ts>=? AND cost_sol>0", (POLICY, 1 if real else 0, self.since()))
        rets = [(r["pnl_sol"] or 0) / r["cost_sol"] for r in rs]
        op = self.db.one("SELECT COUNT(*) c FROM positions WHERE book='live' AND policy=? AND status='open' AND real=?",
                         (POLICY, 1 if real else 0))["c"]
        return {"n": len(rets), "mean": sum(rets) / len(rets) if rets else None,
                "win": sum(1 for x in rets if x > 0) / len(rets) if rets else None,
                "pnl": sum((r["pnl_sol"] or 0) for r in rs), "open": op, "real": real}

    # -- yenileme
    def _read(self, q: str, args: tuple) -> list[dict]:
        if self.path:
            import sqlite3
            c = sqlite3.connect(f"file:{self.path}?mode=ro", uri=True, timeout=30)
            c.row_factory = sqlite3.Row
            try:
                return [dict(r) for r in c.execute(q, args).fetchall()]
            finally:
                c.close()
        return [dict(r) for r in self.db.q(q, args)]

    def load_episodes(self, now: float | None = None) -> tuple[dict, float]:
        """İş parçacığında çağrılabilir. Döner: ({trader: [bölüm]}, pencere başı)."""
        now = now or time.time()
        days = float(self.cfg.copy.window_days)
        since = now - days * 86400
        rows = self._read("SELECT trader_id, mint, side, usd, trader_price_usd px, fraction, ts FROM signals WHERE ts>=? "
                          "ORDER BY ts, id", (since - LOAD_PAD_D * 86400,))
        # 12 Ekim akşam: havuza eklenmeden ÖNCEKİ zincir geçmişi (ön elemede okundu, profile.hist_swaps) da sayılır
        try:
            hist = self._read("SELECT t.id trader_id, h.mint, h.side, h.usd, h.px, h.fraction, h.ts FROM hist_swaps h "
                              "JOIN traders t ON t.wallet=h.wallet WHERE t.active=1 AND h.ts>=? "
                              "AND h.ts < MIN(COALESCE(t.added_ts, 0), COALESCE((SELECT MIN(s.ts) FROM signals s "
                              "WHERE s.trader_id=t.id), 9e18))", (since - LOAD_PAD_D * 86400,))
        except Exception:  # noqa: BLE001  (tablo yok: eski kurulum)
            hist = []
        if hist:
            rows = sorted(list(rows) + list(hist), key=lambda r: r["ts"])
        by: dict = {}
        for e in episodes(rows):
            by.setdefault(e["t"], []).append(e)
        return by, since

    def compute(self, by: dict, since: float, prices: dict, now: float | None = None) -> dict:
        now = now or time.time()
        days = float(self.cfg.copy.window_days)
        out = {}
        k = self.cfg.copy
        mode = str(getattr(k, "select", "own"))
        etre = self.etre_kadro(now) if mode == "etre" else None      # Etre Lab 1 kurulu (dış seçim); yoksa lab kuralı
        self.etre_live = etre is not None
        lab = self.lab_results(since, now) if mode in ("lab", "etre") else None
        for t in self.db.traders():
            sc = score(by.get(t["id"], []), prices, since, now, days)
            if lab is not None:   # kendi puanı bilgi olarak kalır ($, ilk satış); karar lab kopyamızdan
                sc.update(lab_score(lab.get(t["id"], [])))
                sc["ok"], sc["why"] = qualify_lab(sc, k)
            else:
                sc["ok"], sc["why"] = qualify(sc, k)
            if etre is not None:  # 16 Ekim: Etre Lab 1 kurulu seçer (20 veri sistemi); lab sayıları bilgi
                why = etre["ok"].get(str(t["id"]))
                sc["ok"], sc["why"] = (True, f"Etre Lab 1: {why}") if why else (False, "Etre Lab 1: aday değil")
            out[t["id"]] = sc
        return out

    @staticmethod
    def etre_kadro_mtime() -> float:
        """etre_kadro.json değişiklik zamanı (yoksa 0): kopya döngüsü değişince hemen yeniler."""
        try:
            import os
            from pathlib import Path
            p = Path(os.environ.get("FOMOKILLER_DATA") or (Path(__file__).resolve().parent.parent / "data")) / "etre_kadro.json"
            return p.stat().st_mtime
        except OSError:
            return 0.0

    def etre_kadro(self, now: float) -> dict | None:
        """Etre'nin yazdığı onay listesi: {ts, esik, ok: {trader_id: neden}}. Eski / bozuk / yoksa None (lab kuralına düşülür)."""
        try:
            import os
            from pathlib import Path
            p = Path(os.environ.get("FOMOKILLER_DATA") or (Path(__file__).resolve().parent.parent / "data")) / "etre_kadro.json"
            d = json.loads(p.read_text(encoding="utf-8"))
            max_age = float(getattr(self.cfg.copy, "etre_max_age_min", 180)) * 60
            if now - float(d.get("ts") or 0) > max_age or not isinstance(d.get("ok"), dict):
                if now - getattr(self, "_etre_warn", 0) > 1800:
                    self._etre_warn = now
                    log.warning("Etre kadro dosyası eski ya da bozuk; lab kuralıyla devam")
                return None
            return d
        except FileNotFoundError:
            return None
        except Exception as e:  # noqa: BLE001
            log.warning("Etre kadro dosyası okunamadı: %s", e)
            return None

    def lab_results(self, since: float, now: float) -> dict:
        """{trader: [getiri]} laboratuvarın copy.lab_arm kolundan, penceredeki girişler. Kapanmamış ama 2 sa'ten eski
        olanlar anlık değeriyle (gerçekleşen + kalan x son değer) sayılır: elde batık tutan kârlı görünmesin."""
        arm = str(getattr(self.cfg.copy, "lab_arm", "copy15s30"))
        out: dict = {}
        try:
            rows = self.db.q("SELECT p.trader_id, p.opened_ts, p.cost_sol, p.last_mark_sol, a.held, a.realized, a.done, "
                           "a.ret FROM lab_arms a JOIN positions p ON p.id=a.pid WHERE p.book='lab' AND a.arm=? AND "
                           "p.opened_ts>=?", (arm, since))
        except Exception:  # noqa: BLE001  (laboratuvar tablosu yok)
            rows = []
        for r in rows:
            if r["done"]:
                if r["ret"] is None:
                    continue
                ret = float(r["ret"])
            else:
                if now - float(r["opened_ts"]) < OPEN_MIN_AGE or not r["cost_sol"]:
                    continue
                ret = ((r["realized"] or 0) + (r["held"] or 0) * (r["last_mark_sol"] or 0)) / float(r["cost_sol"]) - 1
            out.setdefault(r["trader_id"], []).append(ret)
        return out

    def apply(self, scores: dict, real: bool, now: float | None = None) -> list[dict]:
        """Puanları yaz, onay / askı geçişlerini uygula. Döner: olaylar [{tid, old, new, reason}]."""
        now = now or time.time()
        k = self.cfg.copy
        self.db.db.execute("DELETE FROM kopya_score")
        for tid, s in scores.items():
            self.db.db.execute("INSERT INTO kopya_score(trader_id, ts, n, n_open, roi, ex_best, usd, win, fs_med, "
                               "buys_day, ok, why) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                               (tid, now, s["n"], s["n_open"], s["roi"], s["ex_best"], s["usd"], s["win"], s["fs_med"],
                                s["buys_day"], int(bool(s["ok"])), s["why"]))
        life = self.life()
        active = {t["id"] for t in self.db.traders()}
        ev = []

        def put(tid, old, new, reason, until=None, anchor=None):
            self.db.db.execute("INSERT OR REPLACE INTO kopya_life(trader_id, state, since, reason, until, anchor) "
                               "VALUES (?,?,?,?,?,?)", (tid, new, now, reason, until, anchor))
            self.db.db.execute("INSERT INTO kopya_log(ts, trader_id, old, new, reason) VALUES (?,?,?,?,?)",
                               (now, tid, old, new, reason))
            ev.append({"tid": tid, "old": old, "new": new, "reason": reason, "score": scores.get(tid)})

        for tid in set(life) | set(scores):
            L = life.get(tid) or {}
            st = L.get("state") or IZLENIYOR
            s = scores.get(tid) or {"ok": False, "why": "havuzda değil"}
            if tid not in active:
                if st == ONAYLI:
                    put(tid, st, IZLENIYOR, "havuzdan çıkarıldı")
                continue
            if st == ASKIDA:
                if now < float(L.get("until") or 0):
                    continue
                st = IZLENIYOR   # askı bitti: yeniden değerlendirilir, sayaç yeni onaydan başlar
                self.db.db.execute("UPDATE kopya_life SET state=? WHERE trader_id=?", (IZLENIYOR, tid))
            if st == ONAYLI:
                anchor = float(L.get("anchor") or L.get("since") or now)
                res = self.results(tid, anchor, real)
                loss = -sum(r for r, _ in res)
                if len(res) >= int(k.kill_n) and loss >= float(k.kill_loss_units):
                    hrs = float(k.suspend_hours)
                    put(tid, ONAYLI, ASKIDA, f"onaydan beri bizim kopya sonucumuz {len(res)} işlem, toplam "
                        f"{-loss:+.1f} pozisyon ({sum(p for _, p in res):+.4f} SOL) → {hrs:g} sa askı",
                        until=now + hrs * 3600, anchor=anchor)
                    self._miss.pop(tid, None)
                    continue
                if s["ok"]:
                    self._miss.pop(tid, None)
                    continue
                self._miss[tid] = self._miss.get(tid, 0) + 1
                # 16 Ekim (kullanıcı): Etre seçiyorsa oda Etre listesiyle ANINDA aynı olsun - sınır salınımına karşı tolerans
                # (histerezis) zaten Etre kurulunda var; burada ikinci kez GRACE beklenmez.
                if self._miss[tid] >= (1 if getattr(self, "etre_live", False) else GRACE):
                    put(tid, ONAYLI, IZLENIYOR, s["why"], anchor=anchor)
                    self._miss.pop(tid, None)
                continue
            if s["ok"]:
                put(tid, st, ONAYLI, s["why"], anchor=now)
            elif not L:
                self.db.db.execute("INSERT OR REPLACE INTO kopya_life(trader_id, state, since, reason) VALUES (?,?,?,?)",
                                   (tid, IZLENIYOR, now, s["why"]))
            else:
                self.db.db.execute("UPDATE kopya_life SET reason=? WHERE trader_id=?", (s["why"], tid))
        self.db.set_meta("kopya_miss", json.dumps({str(t): n for t, n in self._miss.items()}))
        self.db.db.commit()
        self.refreshed = now
        return ev

    async def refresh(self, prices_fn, real: bool, to_thread=None) -> list[dict]:
        """Bölümler (iş parçacığında) → açık bölümlerin bugünkü fiyatı → puan → onay/askı. Döner: olaylar."""
        import asyncio
        now = time.time()
        by, since = await (to_thread or asyncio.to_thread)(self.load_episodes, now)
        mints = sorted({m for eps in by.values() for m in open_mints(eps, since, now)})
        prices = await prices_fn(mints) if mints else {}
        etre_mode = str(getattr(self.cfg.copy, "select", "own")) == "etre"   # Etre modunda fiyat yalnız bilgi: erteleme yok
        if not etre_mode and mints and len([m for m in mints if prices.get(m)]) < PRICE_COVER * len(mints):
            log.warning("kopya kadrosu: açık işlemlerin fiyatı eksik (%d/%d), yenileme ertelendi",
                        len([m for m in mints if prices.get(m)]), len(mints))
            return []
        return self.apply(self.compute(by, since, self.fill_prices(mints, prices, now), now), real, now)

    def fill_prices(self, mints: list[str], prices: dict, now: float) -> dict:
        """Gelen fiyatları sakla; gelmeyenlere PX_KEEP içindeki son bilinen fiyatı ver (anlık API boşluğu ≠ ölü token)."""
        got = {m: float(prices[m]) for m in mints if prices.get(m)}
        self.db.db.executemany("INSERT OR REPLACE INTO kopya_px(mint, px, ts) VALUES (?,?,?)",
                               [(m, p, now) for m, p in got.items()])
        self.db.db.execute("DELETE FROM kopya_px WHERE ts<?", (now - PX_KEEP,))
        self.db.db.commit()
        miss = [m for m in mints if m not in got]
        out = dict(prices)
        for i in range(0, len(miss), 500):
            ch = miss[i:i + 500]
            for r in self.db.q(f"SELECT mint, px FROM kopya_px WHERE mint IN ({','.join('?' * len(ch))})", tuple(ch)):
                out[r["mint"]] = r["px"]
        return out

    # -- metinler
    def roster(self) -> list[dict]:
        names = {t["id"]: (t["handle"], t["active"]) for t in self.db.q("SELECT id, handle, active FROM traders")}
        sc, life = self.scores(), self.life()
        out = []
        for tid in set(sc) | {t for t, L in life.items() if L["state"] != IZLENIYOR}:
            h, act = names.get(tid, (f"#{tid}", 0))
            if not act:
                continue
            L = life.get(tid) or {}
            s = sc.get(tid) or {}
            out.append({"id": tid, "handle": h, "state": L.get("state") or IZLENIYOR,
                        "state_tr": STATE_TR.get(L.get("state") or IZLENIYOR), "since": L.get("since"),
                        "until": L.get("until"), "reason": L.get("reason") or s.get("why"),
                        **{x: s.get(x) for x in ("n", "n_open", "roi", "ex_best", "usd", "win", "fs_med", "buys_day", "ok", "why")}})
        order = {ONAYLI: 0, ASKIDA: 1, IZLENIYOR: 2}
        out.sort(key=lambda r: (order.get(r["state"], 3), -(r["ex_best"] if r["ex_best"] is not None else -9)))
        return out

    def roster_text(self, limit: int = 20) -> str:
        rows = self.roster()
        ok = [r for r in rows if r["state"] == ONAYLI]
        sus = [r for r in rows if r["state"] == ASKIDA]
        k = self.cfg.copy
        lab = str(getattr(k, "select", "own")) == "lab"
        L = [f"{len(ok)} onaylı trader · gerçek para yalnız bunların yeni alımlarına"
             + (f" · {len(sus)} askıda" if sus else ""), ""]
        for r in ok[:limit]:   # 14 Ekim: lab seçiminde sayılar bizim lab kopyamızın sonuçları; trader'ın kendi $'ı gösterilmez
            L.append(f"{r['handle']} · {r['n']} {'sonuç' if lab else 'işlem'} · işlem başı {_pc(r['roi'] * 100)} · en iyi hariç "
                     f"{_pc(r['ex_best'] * 100)}"
                     + ("" if lab else f" · {'+' if r['usd'] >= 0 else '−'}${_tr(abs(r['usd']), 0)}"))
        if len(ok) > limit:
            L.append(f"… +{len(ok) - limit}")
        for r in sus:
            L.append(f"askıda: {r['handle']} — {r['reason']}")
        if not ok and str(getattr(k, "select", "own")) == "lab":
            L.append(f"Şu an şartı geçen trader yok (son {float(k.window_days):g} günde laboratuvarda canlı kuralla kopyamız "
                     f"≥{int(k.lab_min_n)} sonuçta kârlı, en iyi hariç de kârlı).")
        elif not ok:
            L.append(f"Şu an şartı geçen trader yok (son {float(k.window_days):g} gün kendi işlemlerinde kârlı, ≥"
                     f"{int(k.min_trades)} işlem, en iyi hariç de kârlı, ilk satışı ≥{float(k.min_hold_sec) / 60:g} dk).")
        return "\n".join(L)

    def book_text(self, real: bool) -> str:
        b = self.book(real)
        tag = "Kopya (gerçek)" if real else "Kopya (SİM)"
        if not b["n"]:
            return f"{tag}: henüz kapanan işlem yok · {b['open']} açık"
        return (f"{tag}: {b['n']} işlem · işlem başı {_pc(b['mean'] * 100, 1)} · %{b['win'] * 100:.0f} kârlı · "
                f"{'+' if b['pnl'] >= 0 else '−'}{_tr(abs(b['pnl']), 4)} SOL · {b['open']} açık")

    @staticmethod
    def events_text(ev: list[dict], names: dict) -> str:
        L = []
        for x in ev:
            h = names.get(x["tid"], f"#{x['tid']}")
            if x["new"] == ONAYLI:
                L.append(f"+ {h} kadroya girdi · {x['reason']}")
            elif x["new"] == ASKIDA:
                L.append(f"× {h} askıya alındı · {x['reason']}")
            else:
                L.append(f"− {h} kadrodan çıktı · {x['reason']}")
        return "<b>Kadro değişti</b>\n" + "\n".join(L)

    def describe(self) -> list[str]:
        k = self.cfg.copy
        return [
            "STRATEJİ v7 — KOPYA: trader'a güven, garantiyi kural al. Geçmişe uydurulmuş süre kuralları (2 dk / 10 dk'da "
            "sat) yok; karar trader'ın kendisinde, biz yalnız 'garanti' kurallarını ekleriz.",
            (f"TRADER SEÇİMİ (geleceğe güven): gerçek para yalnız, izlemeye başladığımızdan beri laboratuvarda canlı "
             f"kuralla ({k.lab_arm} kolu) kopyaladığımızda son {float(k.window_days):g} günde en az {int(k.lab_min_n)} sonuçta "
             f"işlem başı kârlı" + (", en iyi sonuç hariç de kârlı" if k.require_ex_best else "") + " trader'lara. "
             "Trader'ın kendi geçmiş kârına bakılmaz; kapanmamış lab pozisyonları anlık değeriyle sayılır. Yeni trader önce "
             f"yalnız laboratuvarda izlenir. Puan her {int(k.refresh_min)} dk yenilenir; şart {GRACE} yenileme üst üste "
             "tutmazsa onay düşer.") if str(getattr(k, "select", "own")) == "lab" else
            f"TRADER SEÇİMİ: son {float(k.window_days):g} günde KENDİ işlemlerinde (zincirden; kapanmamışlar bugünkü fiyatla) "
            f"en az {int(k.min_trades)} işlem, işlem başı ortalama > %{float(k.min_roi_pct):g}"
            + (", en iyi işlemi hariç de kârlı" if k.require_ex_best else "")
            + (", toplam $ kârı pozitif" if k.require_usd_profit else "")
            + f", ilk satışı medyan ≥ {float(k.min_hold_sec) / 60:g} dk (saniyelik al-sat kopyalanamaz). Puan "
            f"her {int(k.refresh_min)} dk yenilenir; şart {GRACE} yenileme üst üste tutmazsa onay düşer.",
            "GİRİŞ: onaylı trader'ın yeni token alımında beklemeden, en yakın fiyatla (tutar: kasa × %"
            f"{float(self.cfg.risk.size_pct):g}; ilk {int(k.warmup_trades)} işlem {float(k.warmup_mult):g}x). Filtre yok; "
            f"yalnız fiziksel engeller (dondurulabilir/vergili token, al-sat maliyeti, fiyat etkisi) ve fiyat farkı "
            f"trader'ınkine göre > %{float(k.max_chase_pct):g} ise girilmez. Trader'ın ekleme alımları yeni pozisyon açmaz.",
            "ÇIKIŞ: " + rules_text(k) + ". Trader'ın küçük kısmi satışları ücrete değmeyecekse birikir "
            f"(dilim ≥ {float(k.mirror_min_sol):g} SOL olunca satılır). Trader token'ı cüzdanında tutmuyorsa (başka cüzdana "
            "taşıdı ya da satışı kaçtı) dakikada bir kontrol edilir, hepsi satılır.",
            f"GÜVEN AMA DOĞRULA: onaylı trader'ı kopyalamaktan bizim sonucumuz onaydan beri ≥{int(k.kill_n)} işlemde toplam "
            f"−{float(k.kill_loss_units):g} pozisyon ya da daha kötüyse {float(k.suspend_hours):g} sa askıya alınır. Risk "
            "korumaları (günlük/haftalık zarar, zirveden düşüş, toplam açık tavanı) aynen geçerli.",
            "LABORATUVAR: eski 9 çıkış yöntemi kâğıt üzerinde ölçülmeye devam eder (bilgi için); gerçek para kararına "
            "karışmaz. Eski beyin pozisyonları (prv:/exp:) kendi kurallarıyla kapanır.",
        ]
