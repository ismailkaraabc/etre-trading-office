"""LAB 1 - SOLANA KOPYA LABORATUVARI: cüzdan karnesi, "gerçek parada yapsaydık" replay'i, seçim doğrulama.

Soru: bu cüzdanı GERÇEK PARADA, bizim canlı kuralımızla kopyalasaydık ne olurdu - ve geçmişi (kendi işlemleri)
kararı iyileştirir mi? Üç kaynak birleştirilir:
  1. İKİZ: canlı kuralın laboratuvar eşi (fomokiller lab_arms, kol = lab1.twin_arm; gerçek teklifle ölçülmüş,
     ileriye dönük). Pencere 7 / 14 / 30 gün. (= "o cüzdanı kopyalasaydık" sorusunun en dürüst cevabı)
  2. KENDİ GEÇMİŞİ: trader'ın kendi alım/satımlarından bölümler (sinyaller + havuza eklenmeden önceki zincir geçmişi
     hist_swaps): işlem başı getiri, en iyi hariç, $ kârı, kârlı oran, ilk satış süresi, günde alım, boy dağılımı.
  3. REPLAY: trader'ın alımına bizim canlı kuralı (1,5x merdiven, %30 stop, aynalama, süreli kâr/stop, 24 sa) mumlarla
     uygulamak: giriş = trader fiyatı x (1 + entry_gap), çıkış = mum kapanışı x (1 - haircut). Mumlar canlı DB'de
     (son 30 gün) ya da Etre'nin kendi mum arşivinde (GeckoTerminal, bütçeli).
Karar puanı (0-100): ağırlıklı birleşim (lab1.weights) + açıklama; her gün kaydedilir. SEÇİM DOĞRULAMA: bugünkü puan
sonraki 7 günün ikiz sonucunu öngörüyor mu (sıra korelasyonu) - ileriye dönük ölçülür, sonuç karnede yazar.
20 VERİ SİSTEMİ: VERI_SISTEMLERI listesi; collectors() her tick canlı DB'den okuyup arşive ölçüm yazar.
"""
from __future__ import annotations

import logging
import statistics
import time

from . import mum as mummod

log = logging.getLogger("lab1")

MIN_EP_USD = 20.0
ROI_CAP = 10.0
OPEN_MIN_AGE = 7200.0
TWIN_LADDER = ((1.5, 0.6667), (3.0, 0.5), (6.0, 0.5), (12.0, 1.0))
TWIN_STOP = 0.70
AGE_TP = ((6, 0.10), (12, 0.05), (18, 0.03), (24, 0.01))
AGE_SL = ((1, 0.20), (2, 0.10), (4, 0.05))
MAX_H = 24.0

SCHEMA = """
CREATE TABLE IF NOT EXISTS lab1_karne (ts REAL, trader_id INTEGER, handle TEXT, puan REAL, karar TEXT, twin_n INTEGER,
    twin_mean REAL, twin_ex REAL, own_n INTEGER, own_roi REAL, own_ex REAL, own_usd REAL, replay_n INTEGER, replay_mean REAL,
    cons REAL, legs_day REAL, veri TEXT);
CREATE INDEX IF NOT EXISTS idx_lab1_karne ON lab1_karne(trader_id, ts);
CREATE TABLE IF NOT EXISTS lab1_mum (mint TEXT, ts INTEGER, o REAL, h REAL, l REAL, c REAL, v REAL, PRIMARY KEY (mint, ts));
CREATE TABLE IF NOT EXISTS lab1_dogrulama (ts REAL, pencere INTEGER, n INTEGER, rho REAL, top_mean REAL, bottom_mean REAL, veri TEXT);
"""

VERI_SISTEMLERI = [
    ("L1-01", "Cüzdan geçmişi (bölümler)", "signals + hist_swaps -> bölüm başı getiri, $ kârı, tutma, ilk satış", "10 dk"),
    ("L1-02", "İkiz sonuçları", "lab_arms twin kolu: trader x pencere ortalama, en iyi hariç, kârlı oran", "10 dk"),
    ("L1-03", "Replay (gerçek kuralla)", "mum oynatma: trader'ın her ilk alımında canlı kural sonucu", "1 sa"),
    ("L1-04", "Karar puanı", "lab1_karne: günlük puan + bileşenler + karar (aday / izle / çıkar)", "1 sa"),
    ("L1-05", "Seçim doğrulama", "lab1_dogrulama: puan -> sonraki 7 gün ikiz sonucu (sıra korelasyonu, üst/alt dilim)", "gece"),
    ("L1-06", "Gerçek - ikiz farkı", "olcum l1.real_vs_twin: aynı sinyalde gerçek işlem vs lab ikizi (uygulama kalitesi)", "10 dk"),
    ("L1-07", "Giriş kayması", "olcum l1.chase: dolum / trader fiyatı (medyan, p90)", "10 dk"),
    ("L1-08", "Sinyal gecikmesi", "olcum l1.lag: zincir -> bot (medyan, p90)", "10 dk"),
    ("L1-09", "Mum kapsama / mum arşivi", "olcum l1.candle_cover (ikiz) + l1.mum_cover (replay); lab1_mum: GeckoTerminal 1 dk mum, "
              "bütçeli, kalıcı", "10 dk"),
    ("L1-10", "Fiyat API sağlığı", "olcum l1.price_fail / jup_limited: Jupiter fiyat ve teklif sınırı", "10 dk"),
    ("L1-11", "Ücret & kira", "olcum l1.fee_per_trade: gerçek işlem başına ücret, kira iadesi", "10 dk"),
    ("L1-12", "Token özellikleri", "kayit lab1/token: giriş anında likidite, mcap, yaş, sahip, organik, launchpad", "10 dk"),
    ("L1-13", "Token sonrası yol", "sig_marks r5..r1440, mfe/mae -> olcum l1.r60 (ilk alımlar)", "1 sa"),
    ("L1-14", "Kadro değişimleri", "kopya_log / roster_log -> kayit lab1/kadro + oda olayları", "1 dk"),
    ("L1-15", "Kalabalık", "signals.consensus: aynı token'ı alan diğer trader sayısı (ilk alım)", "10 dk"),
    ("L1-16", "Trader takipçileri", "trader_followers: FOMO takipçi sayısı (kalabalık riski)", "6 sa"),
    ("L1-17", "Trader bakiyesi", "trader_bal: lab girişinde SOL/USDC (alım / bakiye)", "1 sa"),
    ("L1-18", "Havuz akışı", "lab_flow: likidite, 5 dk alım/satım (açık tokenlar)", "10 dk"),
    ("L1-19", "Atlanan giriş hunisi", "signals.brain_reason sayımı: neden girilmedi (ilk alımlar)", "10 dk"),
    ("L1-20", "Kasa / NAV", "nav_history + canlı panel: nakit / açık / kapalı ayrımı, düşüş", "1 dk"),
]


# ---------------------------------------------------------------- bölümler (trader'ın kendi işlemleri)
def episodes(rows: list[dict]) -> list[dict]:
    """rows (zaman sırasıyla): trader_id, mint, side, usd, px, fraction, ts  -> bölümler (kopya.episodes ile aynı kural:
    satıştan yalnız gördüğümüz alımların payı sayılır)."""
    cur: dict = {}
    out: list[dict] = []
    for r in rows:
        k = (r["trader_id"], r["mint"])
        e = cur.get(k)
        if r["side"] == "buy":
            if r.get("usd") is None:
                continue
            if e is None:
                e = cur[k] = {"t": r["trader_id"], "m": r["mint"], "start": r["ts"], "buy": 0.0, "sell": 0.0, "tok": 0.0,
                              "tok_ok": True, "rem": 1.0, "fs": None, "end": None, "unknown": False, "px0": r.get("px"),
                              "n_buys": 0, "sells": []}
                out.append(e)
            e["buy"] += float(r["usd"])
            e["n_buys"] += 1
            if r.get("px"):
                e["tok"] += float(r["usd"]) / float(r["px"])
            else:
                e["tok_ok"] = False
            continue
        if e is None:
            continue
        if e["fs"] is None:
            e["fs"] = r["ts"]
        f = r.get("fraction")
        if r.get("usd") is None:
            if f is None or f >= 0.9:
                e["unknown"], e["end"] = True, r["ts"]
                cur.pop(k)
            continue
        usd = float(r["usd"])
        if e["tok_ok"] and e["tok"] > 0 and r.get("px"):
            ours = e["rem"] * e["tok"] * (1.0 if f is None or f >= 0.9 else max(0.0, float(f)))
            usd = min(usd, ours * float(r["px"]))
        e["sell"] += usd
        e["sells"].append((r["ts"], 1.0 if f is None or f >= 0.9 else float(f), r.get("px")))
        if f is None or f >= 0.9:
            e["rem"], e["end"] = 0.0, r["ts"]
            cur.pop(k)
        else:
            e["rem"] *= 1 - max(0.0, float(f))
    return out


def own_score(eps: list[dict], prices: dict, since: float, now: float, days: float) -> dict:
    rois, usd, fss, n_open, buys, sizes = [], 0.0, [], 0, 0, []
    for e in eps:
        if e["start"] < since or e["buy"] < MIN_EP_USD or e["unknown"]:
            continue
        buys += 1
        sizes.append(e["buy"])
        if e["end"] is not None:
            val = e["sell"]
            if e["fs"] is not None:
                fss.append(e["fs"] - e["start"])
        else:
            if now - e["start"] < OPEN_MIN_AGE or not e["tok_ok"]:
                continue
            val = e["sell"] + e["rem"] * e["tok"] * float(prices.get(e["m"]) or 0)
            n_open += 1
        rois.append(min(ROI_CAP, val / e["buy"] - 1))
        usd += val - e["buy"]
    n = len(rois)
    s = sorted(rois)
    return {"n": n, "n_open": n_open, "roi": sum(s) / n if n else None,
            "ex_best": (sum(s[:-1]) / (n - 1)) if n > 1 else None, "usd": usd, "med": s[n // 2] if n else None,
            "win": sum(1 for x in s if x > 0) / n if n else None,
            "fs_med": statistics.median(fss) if fss else None, "buys_day": buys / max(days, 0.5),
            "med_usd": statistics.median(sizes) if sizes else None}


# ---------------------------------------------------------------- replay (canlı kural, mumlarla)
def _tier(t, age_h):
    b = None
    for h, x in t:
        if age_h >= h and (b is None or h > b[0]):
            b = (h, x)
    return b


def replay_episode(entry_ts: float, entry_px: float, candles: list[dict], sells: list[tuple], entry_gap: float,
                   haircut: float, fee_frac: float = 0.01) -> dict | None:
    """Bir ilk alım için canlı kural: pm = mum fiyatı / bizim giriş; merdiven (kalanın oranı), stop 0,7, süreli kâr/stop
    (toplam değer), trader satışları (kısmi -> aynı oran, tam -> hepsi), 24 sa. Döner {ret, reason, exit_ts, peak}."""
    if not entry_px or not candles:
        return None
    e = entry_px * (1 + entry_gap)
    held, realized, ladder = 1.0, 0.0, 0
    peak = 1.0
    si = 0
    sells = sorted(sells)
    end = entry_ts + MAX_H * 3600
    px_last = None
    for c in candles:
        t = float(c["ts"])
        if t + 60 < entry_ts:
            continue
        if t > end:
            break
        # trader satışları bu muma kadar
        while si < len(sells) and sells[si][0] <= t + 59:
            _, frac, spx = sells[si]
            si += 1
            fill = (float(spx) if spx else float(c["c"])) * (1 - haircut)
            if frac >= 0.9:
                realized += held * fill / e
                return {"ret": realized - 1 - fee_frac, "reason": "trader_sold", "exit_ts": sells[si - 1][0], "peak": peak}
            sold = held * frac
            realized += sold * fill / e
            held -= sold
        o, h, l, cl = float(c["o"]), float(c["h"]), float(c["l"]), float(c["c"])
        pm_hi, pm_lo, pm_c = h / e, l / e, cl / e
        peak = max(peak, pm_hi)
        px_last = cl
        if pm_lo <= TWIN_STOP and ladder == 0:
            fill = min(TWIN_STOP * e, o) * (1 - haircut)
            realized += held * fill / e
            return {"ret": realized - 1 - fee_frac, "reason": "stop_loss", "exit_ts": t, "peak": peak}
        i = ladder
        keep = 1.0
        while i < len(TWIN_LADDER) and pm_hi >= TWIN_LADDER[i][0]:
            keep *= 1 - TWIN_LADDER[i][1]
            i += 1
        if i != ladder:
            fill = max(TWIN_LADDER[i - 1][0] * e, o) * (1 - haircut)
            sold = held * (1 - keep)
            realized += sold * fill / e
            held -= sold
            ladder = i
            if held <= 1e-9:
                return {"ret": realized - 1 - fee_frac, "reason": "take_profit", "exit_ts": t, "peak": peak}
        v = realized + held * pm_c * (1 - haircut)
        ah = (t - entry_ts) / 3600
        a = _tier(AGE_TP, ah)
        if a and v >= 1 + a[1]:
            return {"ret": v - 1 - fee_frac, "reason": "age_tp", "exit_ts": t, "peak": peak}
        b = _tier(AGE_SL, ah)
        if b and v <= 1 - b[1]:
            return {"ret": v - 1 - fee_frac, "reason": "age_sl", "exit_ts": t, "peak": peak}
    if px_last is None:
        return None
    v = realized + held * (px_last / e) * (1 - haircut)
    return {"ret": v - 1 - fee_frac, "reason": "max_hold_time", "exit_ts": end, "peak": peak}


# ---------------------------------------------------------------- karne
CAP_RET = 0.5      # 16 Ekim: kurul için tek işlem getirisi en çok +%50 sayılır (walk-forward: tavanlı ortalama ham ortalamadan iyi)


def twin_stats(rows: list[dict], now: float) -> dict:
    rets, days = [], {}
    for r in rows:
        if r["done"]:
            if r["ret"] is None:
                continue
            ret = float(r["ret"])
        else:
            if now - float(r["opened_ts"]) < OPEN_MIN_AGE or not r["cost_sol"]:
                continue
            ret = ((r["realized"] or 0) + (r["held"] or 0) * (r["last_mark_sol"] or 0)) / float(r["cost_sol"]) - 1
        rets.append(min(2.0, ret))
        d = time.strftime("%m-%d", time.localtime(r["opened_ts"]))
        days[d] = days.get(d, 0.0) + ret
    n = len(rets)
    s = sorted(rets)
    return {"n": n, "mean": sum(s) / n if n else None, "ex_best": (sum(s[:-1]) / (n - 1)) if n > 1 else None,
            "med": s[n // 2] if n else None, "win": sum(1 for x in s if x > 0) / n if n else None,
            "cap": (sum(min(x, CAP_RET) for x in s) / n) if n else None,
            "days_pos": sum(1 for v in days.values() if v > 0), "days": len(days)}


def karar_puani(twin: dict, own: dict, rep: dict | None, legs_day: float, w: dict, min_n: int = 5,
                real: dict | None = None) -> tuple[float, str, list]:
    """0-100 puan + karar + açıklama satırları. Bileşenler: ikiz (lab, canlı kural), gerçek (bizim gerçek kopya sonucumuz),
    kendi geçmişi, replay, tutarlılık, aktiflik. Her bileşen -1..+1 arasına sıkıştırılır (getiri % / 20)."""
    def clamp(x, lo=-1.0, hi=1.0):
        return max(lo, min(hi, x))

    parts, why = {}, []
    if real and real.get("n", 0) >= 3 and real.get("mean") is not None:
        parts["real"] = 0.7 * clamp(real["mean"] * 5) + 0.3 * clamp((real.get("ex_best") or 0) * 5)
        why.append(f"gerçek {real['n']} işlem ort {real['mean'] * 100:+.0f}%")
    if twin.get("n", 0) >= min_n and twin.get("mean") is not None:
        t = 0.6 * clamp(twin["mean"] * 5) + 0.4 * clamp((twin.get("ex_best") or 0) * 5)
        parts["twin"] = t
        why.append(f"ikiz {twin['n']} sonuç ort {twin['mean'] * 100:+.0f}% (en iyi hariç {(twin.get('ex_best') or 0) * 100:+.0f}%)")
    else:
        why.append(f"ikiz veri az ({twin.get('n', 0)}/{min_n})")
    if own.get("n", 0) >= min_n and own.get("roi") is not None:
        o = 0.5 * clamp(own["roi"] * 3) + 0.3 * clamp((own.get("ex_best") or 0) * 3) + 0.2 * (1 if (own.get("usd") or 0) > 0 else -1)
        if own.get("fs_med") is not None and own["fs_med"] < 120:
            o -= 0.5
            why.append("ilk satışı 2 dk'dan hızlı (kopyalanamaz)")
        parts["own"] = o
        why.append(f"kendi {own['n']} işlem ort {own['roi'] * 100:+.0f}% ${own.get('usd') or 0:+,.0f}")
    if rep and rep.get("n", 0) >= min_n and rep.get("mean") is not None:
        parts["replay"] = clamp(rep["mean"] * 5)
        why.append(f"replay {rep['n']} giriş ort {rep['mean'] * 100:+.0f}%")
    if twin.get("days", 0) >= 3:
        parts["consistency"] = (twin["days_pos"] / twin["days"]) * 2 - 1
        why.append(f"{twin['days_pos']}/{twin['days']} gün kârlı")
    parts["activity"] = clamp(legs_day / 3.0, 0, 1) * 2 - 1
    tot_w = sum(float(v) for v in w.values()) or 1.0        # eksik bileşen = 0 (nötr): veri azsa puan 50'ye çekilir
    score = sum(float(w.get(k, 0)) * v for k, v in parts.items()) / tot_w
    puan = round((score + 1) / 2 * 100, 1)
    if "twin" not in parts and "own" not in parts and "real" not in parts:
        karar, puan = "veri yok", 50.0
    elif puan >= 62:
        karar = "aday" if ("twin" in parts or "real" in parts) else "izle"      # aday için ikiz ya da gerçek sonuç şart
        if "twin" not in parts:
            why.append("aday için ikiz sonucu bekleniyor")
    elif puan >= 45:
        karar = "izle"
    else:
        karar = "çıkar" if "twin" in parts else "izle"      # yalnız kendi geçmişiyle çıkar denmez
    return puan, karar, why


def spearman(xs: list[float], ys: list[float]) -> float | None:
    n = len(xs)
    if n < 5:
        return None

    def rank(v):
        order = sorted(range(n), key=lambda i: v[i])
        r = [0.0] * n
        i = 0
        while i < n:
            j = i
            while j + 1 < n and v[order[j + 1]] == v[order[i]]:
                j += 1
            for k in range(i, j + 1):
                r[order[k]] = (i + j) / 2 + 1
            i = j + 1
        return r
    rx, ry = rank(xs), rank(ys)
    mx, my = sum(rx) / n, sum(ry) / n
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return num / den if den else None


class Lab1:
    def __init__(self, cfg, arsiv, canli):
        self.cfg, self.ar, self.db = cfg, arsiv, canli
        self.ar.executescript(SCHEMA)
        self.status = "başlıyor"
        self.busy = False
        self.last_karne = 0.0
        self.last_collect = 0.0
        self.last_validate = float(self.ar.get_meta("lab1_last_validate") or 0)
        self.cache: dict = {}
        self.notes = {"karne": 0, "replay": 0, "collect": 0}
        self.mum = mummod.MumArsivi(arsiv, lambda: self.cfg.lab1.candle_budget_h)

    # ---------------------------------------------------------------- veri
    def _trader_rows(self, tid: int, since: float) -> list[dict]:
        """Bir trader'ın sinyalleri + havuza eklenmeden önceki zincir geçmişi (hist_swaps), zaman sırasıyla."""
        rows = self.db.signals(since, tid)
        t = self.db.one("SELECT id, wallet, added_ts FROM traders WHERE id=?", (tid,))
        if t:
            first = self.db.one("SELECT MIN(ts) t FROM signals WHERE trader_id=?", (tid,))
            cut = min(float(t["added_ts"] or 0) or 9e18, float((first or {}).get("t") or 9e18))
            for h in self.db.hist_swaps(t["wallet"], since):
                if h["ts"] < cut:
                    rows.append({"trader_id": tid, "mint": h["mint"], "side": h["side"], "usd": h["usd"], "px": h["px"],
                                 "fraction": h["fraction"], "ts": h["ts"]})
        return sorted(rows, key=lambda r: r["ts"])

    def replay_targets(self, days: float = 14.0, max_traders: int = 60) -> list[tuple]:
        """Mum arşivi hedefleri: odadaki (onaylı) ve karnesi 'aday' trader'ların ilk alımları -> (mint, başlangıç, bitiş)."""
        now = time.time()
        since = now - days * 86400
        k = self.karne_cached()
        ids = [r["trader_id"] for r in k if r["state"] == "onayli"] + [r["trader_id"] for r in k if r["karar"] == "aday" and r["state"] != "onayli"]
        out = []
        for tid in ids[:max_traders]:
            for e in episodes(self._trader_rows(tid, since)):
                if e["buy"] >= MIN_EP_USD and e.get("px0") and e["start"] >= since:
                    out.append((e["m"], e["start"] - mummod.PRE_SEC, min(now, e["start"] + MAX_H * 3600 + 60)))
        return out

    def mum_cover(self) -> dict:
        t = self.replay_targets()
        c = self.mum.coverage(t, self.db)
        self.cache["mum_cover"] = c
        return c
    def _episodes_by_trader(self, since: float, now: float) -> dict:
        rows = self.db.signals(since - 2 * 86400)
        traders = self.db.traders()
        hist = []
        for t in traders:
            first = self.db.one("SELECT MIN(ts) t FROM signals WHERE trader_id=?", (t["id"],))
            cut = min(float(t["added_ts"] or 0) or 9e18, float((first or {}).get("t") or 9e18))
            for h in self.db.hist_swaps(t["wallet"], since - 2 * 86400):
                if h["ts"] < cut:
                    hist.append({"trader_id": t["id"], "mint": h["mint"], "side": h["side"], "usd": h["usd"], "px": h["px"],
                                 "fraction": h["fraction"], "ts": h["ts"]})
        allrows = sorted(rows + hist, key=lambda r: r["ts"])
        by: dict = {}
        for e in episodes(allrows):
            by.setdefault(e["t"], []).append(e)
        return by

    def _prices(self, mints: list[str]) -> dict:
        """Son bilinen fiyat: canlı sistemin kopya_px önbelleği (salt-okunur)."""
        out = {}
        for i in range(0, len(mints), 400):
            part = mints[i:i + 400]
            for r in self.db.q(f"SELECT mint, px FROM kopya_px WHERE mint IN ({','.join('?' * len(part))})", tuple(part)):
                out[r["mint"]] = r["px"]
        return out

    def karne(self, days: float | None = None, replay: bool = False) -> list[dict]:
        """Tüm aktif trader'lar için karne (ikiz + kendi geçmişi + opsiyonel replay) -> lab1_karne'ye yazar."""
        c = self.cfg.lab1
        days = float(days or c.window_days)
        now = time.time()
        since = now - days * 86400
        self.status = "karne hesaplanıyor"
        by = self._episodes_by_trader(since, now)
        mints = sorted({e["m"] for eps in by.values() for e in eps if e["end"] is None and now - e["start"] >= OPEN_MIN_AGE})
        prices = self._prices(mints)
        twin_rows = self.db.lab_results(str(c.twin_arm), since)
        by_t: dict = {}
        for r in twin_rows:
            by_t.setdefault(r["trader_id"], []).append(r)
        legs = {r["trader_id"]: r["n"] for r in self.db.q(
            "SELECT trader_id, COUNT(*) n FROM positions WHERE book='lab' AND opened_ts>=? GROUP BY trader_id", (since,))}
        life = {r["trader_id"]: r for r in self.db.kopya_life()}
        real_by: dict = {}
        copy_since = float(self.db.meta("copy_since") or 0)
        from .kaynak import defter_kosul
        kq, ka = defter_kosul()
        for p in self.db.q("SELECT trader_id, pnl_sol, cost_sol FROM positions WHERE book='live' AND " + kq + " AND status='closed' "
                           "AND cost_sol>0 AND opened_ts>=? AND closed_ts>=?", tuple(ka) + (copy_since, since)):
            real_by.setdefault(p["trader_id"], []).append(min(2.0, (p["pnl_sol"] or 0) / p["cost_sol"]))
        out = []
        for t in self.db.traders():
            tid = t["id"]
            tw = twin_stats(by_t.get(tid, []), now)
            own = own_score(by.get(tid, []), prices, since, now, days)
            rep = self.cache.get(("replay", tid)) if replay else None
            rr = sorted(real_by.get(tid, []))
            real = {"n": len(rr), "mean": (sum(rr) / len(rr)) if rr else None,
                    "ex_best": (sum(rr[:-1]) / (len(rr) - 1)) if len(rr) > 1 else None, "pnl": None}
            legs_day = (legs.get(tid, 0)) / max(0.5, min(days, (now - float(t["added_ts"] or since)) / 86400))
            puan, karar, why = karar_puani(tw, own, rep, legs_day, c.weights.dict() if hasattr(c.weights, "dict") else dict(c.weights),
                                           int(c.min_results), real)
            row = {"ts": now, "trader_id": tid, "handle": t["handle"], "wallet": t["wallet"], "puan": puan, "karar": karar,
                   "why": why, "twin": tw, "own": own, "replay": rep, "real": real, "legs_day": round(legs_day, 2),
                   "state": (life.get(tid) or {}).get("state") or "izleniyor", "source": t["source"]}
            out.append(row)
        out.sort(key=lambda r: (r["karar"] == "veri yok", -r["puan"]))
        self.ar.xmany("INSERT INTO lab1_karne(ts, trader_id, handle, puan, karar, twin_n, twin_mean, twin_ex, own_n, own_roi, "
                      "own_ex, own_usd, replay_n, replay_mean, cons, legs_day, veri) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                      [(now, r["trader_id"], r["handle"], r["puan"], r["karar"], r["twin"]["n"], r["twin"]["mean"],
                        r["twin"]["ex_best"], r["own"]["n"], r["own"]["roi"], r["own"]["ex_best"], r["own"]["usd"],
                        (r["replay"] or {}).get("n"), (r["replay"] or {}).get("mean"),
                        (r["twin"]["days_pos"] / r["twin"]["days"]) if r["twin"]["days"] else None, r["legs_day"],
                        "; ".join(r["why"])) for r in out])
        self.cache["karne"] = (now, out)
        self.last_karne = now
        self.notes["karne"] += 1
        self.status = f"karne {len(out)} trader"
        return out

    def karne_cached(self) -> list[dict]:
        c = self.cache.get("karne")
        return c[1] if c else []

    def adaylar(self, limit: int = 10) -> list[dict]:
        """Aday panosu: odada (onaylı) olmayan, karnesi 'aday' trader'lar, puana göre (kurul kararı varsa o)."""
        ad = self.cache.get("aday")
        if ad is not None:
            return list(ad)[:limit]
        return [{"trader_id": r["trader_id"], "handle": r["handle"], "puan": r["puan"], "why": r["why"], "twin": r["twin"]["n"],
                 "source": r.get("source")} for r in self.karne_cached() if r["karar"] == "aday" and r["state"] != "onayli"][:limit]

    def replay_trader(self, tid: int, days: float = 14.0, max_eps: int = 60) -> dict:
        """Trader'ın son `days` gündeki ilk alımlarına canlı kuralı mumlarla uygula (mum canlı DB'den ya da lab1_mum)."""
        c = self.cfg.lab1
        now = time.time()
        since = now - days * 86400
        rows = self._trader_rows(tid, since)
        eps = [e for e in episodes(rows) if e["buy"] >= MIN_EP_USD and e.get("px0") and e["start"] >= since]
        res, cover = [], 0
        for e in eps[-max_eps:]:
            cs = self.db.candles(e["m"], e["start"] - 120, e["start"] + MAX_H * 3600 + 60)
            if not cs:
                cs = self.ar.q("SELECT ts, o, h, l, c, v FROM lab1_mum WHERE mint=? AND ts BETWEEN ? AND ? ORDER BY ts",
                               (e["m"], int(e["start"] - 120), int(e["start"] + MAX_H * 3600 + 60)))
            if not cs:
                continue
            cover += 1
            r = replay_episode(e["start"], float(e["px0"]), cs, e["sells"], float(c.entry_gap), float(c.haircut))
            if r:
                r["mint"], r["start"] = e["m"], e["start"]
                res.append(r)
        rets = [r["ret"] for r in res]
        out = {"n": len(rets), "cover": cover, "eps": len(eps), "mean": sum(rets) / len(rets) if rets else None,
               "ex_best": (sum(sorted(rets)[:-1]) / (len(rets) - 1)) if len(rets) > 1 else None,
               "win": (sum(1 for x in rets if x > 0) / len(rets)) if rets else None,
               "reasons": _count(r["reason"] for r in res), "rows": res[-20:]}
        self.cache[("replay", tid)] = out
        self.notes["replay"] += 1
        return out

    # ---------------------------------------------------------------- seçim doğrulama
    def validate(self, window_days: int = 7) -> dict | None:
        """Geçmiş karneler: T anındaki puan ile [T, T+7g] ikiz sonucu arasındaki sıra korelasyonu (yalnız ileriye dönük)."""
        now = time.time()
        c = self.cfg.lab1
        t0 = now - window_days * 86400
        snap = self.ar.q("SELECT trader_id, puan, karar FROM lab1_karne WHERE ts BETWEEN ? AND ? ORDER BY ts",
                         (t0 - 3600, t0 + 3600))
        if len(snap) < 5:
            return None
        puan = {}
        for r in snap:
            puan.setdefault(r["trader_id"], r["puan"])
        rows = self.db.lab_results(str(c.twin_arm), t0)
        by: dict = {}
        for r in rows:
            if r["done"] and r["ret"] is not None and float(r["opened_ts"]) <= now:
                by.setdefault(r["trader_id"], []).append(min(2.0, float(r["ret"])))
        xs, ys = [], []
        for tid, p in puan.items():
            if tid in by and len(by[tid]) >= 3:
                xs.append(p)
                ys.append(sum(by[tid]) / len(by[tid]))
        rho = spearman(xs, ys)
        if rho is None:
            return None
        pairs = sorted(zip(xs, ys), key=lambda t: -t[0])
        k = max(1, len(pairs) // 4)
        top = sum(y for _, y in pairs[:k]) / k
        bot = sum(y for _, y in pairs[-k:]) / k
        out = {"ts": now, "pencere": window_days, "n": len(xs), "rho": rho, "top_mean": top, "bottom_mean": bot}
        self.ar.x("INSERT INTO lab1_dogrulama(ts, pencere, n, rho, top_mean, bottom_mean, veri) VALUES (?,?,?,?,?,?,?)",
                  (now, window_days, len(xs), rho, top, bot, "{}"))
        self.ar.olc("l1.selection_rho", rho, f"{window_days}d")
        self.last_validate = now
        self.ar.set_meta("lab1_last_validate", now)
        return out

    def validations(self, limit: int = 20) -> list[dict]:
        return self.ar.q("SELECT ts, pencere, n, rho, top_mean, bottom_mean FROM lab1_dogrulama ORDER BY ts DESC LIMIT ?", (limit,))

    # ---------------------------------------------------------------- 20 veri sistemi toplayıcıları
    def collect(self, panel: dict | None = None):
        """Canlı DB'den özet ölçümler -> arşiv (her 10 dk). Hafif sorgular; uzun tarama yok."""
        now = time.time()
        since = now - 24 * 3600
        rows = []
        sig = self.db.q("SELECT lag, chase_pct, brain_reason, consensus FROM signals WHERE side='buy' AND received_ts>=? "
                        "AND brain_reason IS NOT NULL", (now - 3600,))
        lags = sorted(float(s["lag"] or 0) for s in sig if s["lag"] is not None)
        if lags:
            rows += [("l1.lag_med", lags[len(lags) // 2], None), ("l1.lag_p90", lags[int(len(lags) * 0.9)], None)]
        reasons = _count(s["brain_reason"] for s in sig)
        rows += [("l1.skip", n, k) for k, n in reasons.items()]
        real = self.db.q("SELECT chase_pct, fee_paid_sol, cost_sol, rent_sol, pnl_sol FROM positions WHERE book='live' AND real=1 "
                         "AND opened_ts>=?", (since,))
        ch = sorted(float(p["chase_pct"]) for p in real if p["chase_pct"] is not None)
        if ch:
            rows += [("l1.chase_med", ch[len(ch) // 2], None), ("l1.chase_p90", ch[int(len(ch) * 0.9)], None)]
        fees = [float(p["fee_paid_sol"] or 0) for p in real]
        if fees:
            rows.append(("l1.fee_per_trade", sum(fees) / len(fees), None))
        # gerçek - ikiz farkı (aynı sinyal)
        tw = self.db.q("SELECT p.pnl_sol / p.cost_sol lr, a.ret ar FROM positions p JOIN positions l ON l.signal_id=p.signal_id "
                       "AND l.book='lab' JOIN lab_arms a ON a.pid=l.id AND a.arm=? WHERE p.book='live' AND p.real=1 AND "
                       "p.status='closed' AND a.done=1 AND a.ret IS NOT NULL AND p.closed_ts>=? AND p.cost_sol>0",
                       (str(self.cfg.lab1.twin_arm), since))
        if tw:
            rows.append(("l1.real_vs_twin", sum(float(r["lr"]) - float(r["ar"]) for r in tw) / len(tw) * 100, None))
            rows.append(("l1.real_vs_twin_n", len(tw), None))
        # mum kapsama
        cov = self.db.one("SELECT COUNT(*) n, SUM(status='ok') ok FROM sig_marks WHERE ts>=? AND leg='first'", (since,))
        if cov and cov["n"]:
            rows.append(("l1.candle_cover", (cov["ok"] or 0) / cov["n"] * 100, None))
        lc = self.db.lab_counts(since)
        rows += [("l1.lab_new_24h", lc.get("n") or 0, None), ("l1.lab_open", lc.get("open") or 0, None)]
        for a in self.db.lab_arm_summary(since):
            if a["mean"] is not None:
                rows.append(("l1.arm_mean_24h", float(a["mean"]) * 100, a["arm"]))
        cons = self.db.one("SELECT AVG(consensus) c FROM signals WHERE side='buy' AND received_ts>=? AND consensus IS NOT NULL", (now - 3600,))
        if cons and cons["c"] is not None:
            rows.append(("l1.consensus", float(cons["c"]), None))
        if panel:
            j = panel.get("jup") or {}
            rows += [("l1.jup_limited", float(j.get("limited") or 0), None), ("l1.price_fail", float(j.get("price_fail") or 0), None)]
            h = (panel.get("summary") or {}).get("health") or {}
            rows += [("sys.rpc_h", float(h.get("rpc_per_hour") or 0), "helius"), ("sys.rpc_h", float(h.get("rpc2_per_hour") or 0), "chainstack"),
                     ("sys.subs", float(h.get("subs") or 0), None), ("sys.catch", float(h.get("catch_rate") or 0), None)]
        self.ar.olc_coklu(rows, now)
        # token özellikleri (ilk alımlar, son 10 dk) -> kayıt
        tok = self.db.q("SELECT id, mint, symbol, usd, liq, mcap, age_min, holders, organic, launchpad, bs5m, trader_id FROM signals "
                        "WHERE side='buy' AND received_ts>=? AND liq IS NOT NULL", (now - 600,))
        if tok:
            self.ar.kaydet_coklu("lab1", "token", [(str(t["id"]), t) for t in tok], now)
        self.last_collect = now
        self.notes["collect"] += 1
        return len(rows)

    # ---------------------------------------------------------------- özet
    def summary(self) -> dict:
        k = self.karne_cached()
        c = self.cfg.lab1
        return {"status": self.status, "busy": self.busy, "n": len(k), "aday": sum(1 for r in k if r["karar"] == "aday"),
                "izle": sum(1 for r in k if r["karar"] == "izle"), "cikar": sum(1 for r in k if r["karar"] == "çıkar"),
                "twin_arm": str(c.twin_arm), "window_days": float(c.window_days), "last_karne": self.last_karne,
                "validations": self.validations(5), "notes": dict(self.notes), "mum": self.mum.summary(),
                "mum_cover": self.cache.get("mum_cover"), "esik": getattr(self, "esik", None), "saglik": getattr(self, "saglik", {}),
                "analistler": getattr(self, "analistler", []), "degerlendirme": getattr(getattr(self, "kurul", None), "degerlendirme", [])}


def _count(it) -> dict:
    out: dict = {}
    for x in it:
        if x is None:
            continue
        out[x] = out.get(x, 0) + 1
    return dict(sorted(out.items(), key=lambda kv: -kv[1]))
