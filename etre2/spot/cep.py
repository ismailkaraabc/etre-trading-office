"""SPOT CEPLERİ (28 Kas 2026) — spot masa tek kural yerine birkaç "cep" (strateji) taşır. Her cebin kendi giriş süzgeci, boyu,
çıkış kuralı, zarar bütçesi ve DÖNEM ANAHTARI vardır.

Neden (DURUM.md 28 Kas 10:15 ve sonrası; kullanıcı: "spotu baştan dizayn et, yalnız geçmişe göre değil, mantıkla"):
  * 29 Eki–28 Kas arasında hiç iyi hafta yok (gerçek teklifli gölge ort −%6..−%8). "İyi piyasada ne olur" veriden okunamıyor.
  * Yürürlükteki kural (alım ≥ 3000 $, derin / olgun havuz) yapısı gereği koşucu almıyor: zirvesi ≥ 3x olan pay ≈ %0. Meme hareketi
    geldiğinde kazancın oturduğu yer küçük piyasa değerli tokenler ve yüksek puanlı trader'lar (≥ 3x payı %13).
  * Hiçbir kovanın kanıtlı artısı yok -> boy küçük tutulur, boyu KANIT büyütür. Kanıt gölgede gerçek işlemden ~10 kat hızlı birikir.

CEPLER
  cekirdek : bugünkü kural (masa._giris süzgeçleri). Dönem anahtarı kapalıyken boy × cekirdek_kat_kapali, açıkken tam boy.
  kosucu   : çekirdeğin 'küçük alım / sığ havuz / genç havuz / trend' ile elediği sinyallerden; piyasa değeri kosucu_mcap_alt–ust,
             trader puanı ≥ kosucu_min_puan, alım ≥ kosucu_min_usd, likidite ≥ kosucu_min_lik, pump akışı kaynağı değil. Fiyat bandı,
             fiyat etkisi, satılabilirlik, güvenlik denetimleri aynen. Çok küçük sabit boy (tohum), anahtar açılınca kosucu_boy_pct.
             Çıkış: 29 Kas'tan beri çekirdek kural (cep.kosucu_cikis_2x açılırsa: ana para 2x'te yarım, merdiven 4/8/16x, kâr kilidi).
             Sınırlar: aynı anda en çok N pozisyon, 24 saatte en çok M giriş, bütçe (net ≤ −kosucu_butce -> cep durur, olay önem 3).

DÖNEM ANAHTARI (gosterge_hesapla): cebin KENDİ süzgecinden geçen gölgelerin gerçek teklifli 'kopya' kolu, son `gun` gün; açık kollar
anlık değerle (sağ sansür yok). Açılma şartı GENİŞLİK ister: yeterli gölge / token, ortalama > 0 VE en çok kazandıran 3 token çıkınca
da > 0 (tek tokenin şansı anahtarı açmasın). Açıkken ortalama ≤ 0 olunca kapanır. Anahtar yalnız BOYU değiştirir, cebi açıp kapatmaz.

Hepsi `cep.*` ayarlarında; `cep.aktif` False ise masa 28 Kas öncesi gibi davranır.
"""
from __future__ import annotations

import asyncio
import json
import logging
import sqlite3
import statistics as st
import time
from pathlib import Path

log = logging.getLogger("spot.cep")
META = "spot_cep_gosterge"
KOSUCU = "kosucu"
SECIM = "secim"
META_SECIM = "spot_cep_secim"
ONAY = "onay"
LIKIDITE = "likidite"
KACAN = "kacan"
ETIKET = f'"cep": "{KOSUCU}"'          # pozisyon.durum_json içindeki iz (durum_json.oz.cep)


def etiket(ad: str) -> str:
    return f'"cep": "{ad}"'


def _kirp(y: float) -> float:
    return max(-1.0, min(3.0, y))


def kosucu_gibi(C: dict, usd: float, lik: float, mcap, puan, kaynak) -> bool:
    """Koşucu cebinin sinyal anı süzgeci (masa ve gösterge AYNI işlevi kullanır)."""
    if mcap is None or puan is None:
        return False
    return (float(C["kosucu_mcap_alt"]) <= float(mcap) < float(C["kosucu_mcap_ust"]) and float(puan) >= float(C["kosucu_min_puan"])
            and round(float(usd or 0), 2) >= float(C["kosucu_min_usd"]) and float(lik or 0) >= float(C["kosucu_min_lik"])
            and kaynak != "zincir-pump")


def cekirdek_gibi(sp: dict, usd: float, lik: float) -> bool:
    """Çekirdek kuralın büyüklük kümesi (gösterge için; masanın diğer süzgeçleri dönem ölçüsüne katılmaz: n çok küçülür)."""
    maks = float(sp.get("kopya_maks_lik") or 0)
    return (round(float(usd or 0), 2) >= float(sp.get("kopya_min_usd") or 3000) and float(lik or 0) >= float(sp.get("kopya_min_lik") or 30000)
            and (maks <= 0 or float(lik or 0) <= maks))


def _ozet(rows: list[tuple[float, str]], C: dict, ad: str, onceki_acik: bool) -> dict:
    """rows: (kırpık sonuç, token). Döner: n, tok, ort, haric3, acik."""
    n = len(rows)
    tk: dict[str, list[float]] = {}
    for y, tok in rows:
        tk.setdefault(tok, []).append(y)
    ort = st.fmean(y for y, _ in rows) if rows else None
    en = sorted(tk, key=lambda t: -sum(tk[t]))[:3]
    kalan = [y for y, tok in rows if tok not in en]
    haric3 = st.fmean(kalan) if kalan else None
    min_n, min_tok = int(C[f"{ad}_min_n"]), int(C[f"{ad}_min_tok"])
    yeter = n >= min_n and len(tk) >= min_tok
    if onceki_acik:
        acik = bool(n >= min_n // 2 and ort is not None and ort > 0)
    else:
        acik = bool(yeter and ort is not None and ort > 0 and haric3 is not None and haric3 > 0)
    return {"n": n, "tok": len(tk), "ort": ort, "haric3": haric3, "yeter": yeter, "acik": acik}


def gosterge_hesapla(yol: Path, C: dict, sp: dict, onceki: dict | None = None, simdi: float | None = None) -> dict:
    """Dönem göstergesi (salt okunur bağlantı; iş parçacığında çalışır). Döner: {ts, gun, cekirdek: {...}, kosucu: {...}}."""
    from ..sim import Dolum
    from .lab import _fiyatsiz, _kx
    now = simdi or time.time()
    bas = now - float(C["gun"]) * 86400
    dolum = Dolum()
    R: dict[str, list[tuple[float, str]]] = {"cekirdek": [], KOSUCU: []}

    def ekle(dj: dict, sonuc: float, tok: str, usd, kaynak):
        oz = dj.get("oz") or {}
        usd = dj.get("ausd") or usd or 0
        lik = dj.get("lik") or 0
        if cekirdek_gibi(sp, usd, lik):
            R["cekirdek"].append((_kirp(sonuc), tok))
        if kosucu_gibi(C, usd, lik, oz.get("mcap"), oz.get("puan"), kaynak):
            R[KOSUCU].append((_kirp(sonuc), tok))

    c = sqlite3.connect(f"file:{yol}?mode=ro", uri=True, timeout=30)
    try:
        c.row_factory = sqlite3.Row
        gor = set()
        for r in c.execute(
                """SELECT l.pozisyon_id pid, l.sonuc, p.varlik, p.durum_json, s.usd, s.kaynak FROM lab_sonuc l
                   JOIN pozisyon p ON p.id=l.pozisyon_id LEFT JOIN sinyal s ON s.id=p.sinyal_id
                   WHERE l.taraf='spot' AND l.kol='kopya' AND l.kaynak<>'gecmis' AND l.sonuc IS NOT NULL AND l.acilis_ts>=?""", (bas,)):
            gor.add(r["pid"])
            try:
                ekle(json.loads(r["durum_json"] or "{}"), float(r["sonuc"]), r["varlik"], r["usd"], r["kaynak"])
            except (ValueError, TypeError):
                continue
        # hâlâ açık 'kopya' kolları anlık değerle (yoksa pencere yalnız erken kapananlardan oluşur: aşağı yanlı ve geç)
        for r in c.execute(
                """SELECT p.id pid, p.varlik, p.durum_json, p.son_x, s.usd, s.kaynak FROM pozisyon p LEFT JOIN sinyal s ON s.id=p.sinyal_id
                   WHERE p.taraf='spot' AND p.defter='lab' AND p.durum='acik' AND p.acilis_ts>=?""", (bas,)):
            if r["pid"] in gor or r["son_x"] is None:
                continue
            try:
                dj = json.loads(r["durum_json"] or "{}")
                d = (dj.get("kollar") or {}).get("kopya")
                if not d or d.get("b") or _fiyatsiz(dj) or any(dj.get(k) for k in (
                        "kontrol", "gec_akis", "ek", "bayat", "gt_bozuk", "kayip", "fiyat_bozuk")):
                    continue
                deger = float(d.get("g") or 0) + float(d.get("k", 1.0)) * _kx(dj, "kopya", float(r["son_x"])) - 1.0 \
                    - dolum.lab_maliyet_kopya(dj.get("lik"))
                ekle(dj, deger, r["varlik"], r["usd"], r["kaynak"])
            except (ValueError, TypeError):
                continue
    finally:
        c.close()
    onceki = onceki or {}
    return {"ts": now, "gun": float(C["gun"]),
            **{ad: _ozet(R[ad], C, ad, bool((onceki.get(ad) or {}).get("acik"))) for ad in ("cekirdek", KOSUCU)}}


def secim_hesapla(yol: Path, C: dict, simdi: float | None = None) -> dict:
    """29 Kas: SEÇİM CEBİ trader listesi (salt okunur bağlantı; iş parçacığında). Trader başına, token başına İLK sinyalin
    'kopya' kolu sonucu (kapananlar + hâlâ açık kollar anlık değerle: yalnız satıp çıkılanlara bakmak batanı gizler).
    Döner {ts, gun, aday, secilen: {trader_id(str): {n, ort, haric1, kazanma}}}."""
    from ..sim import Dolum
    from .lab import _fiyatsiz, _kx
    now = simdi or time.time()
    bas = now - float(C.get("secim_gun") or 21) * 86400
    dolum = Dolum()
    T: dict[int, dict[str, tuple[float, float]]] = {}       # trader -> token -> (ilk sinyal ts, sonuç)

    def ekle(tid, tok, ts, sonuc):
        if tid is None or tok is None:
            return
        d = T.setdefault(int(tid), {})
        if tok not in d or ts < d[tok][0]:
            d[tok] = (float(ts or 0), _kirp(float(sonuc)))

    c = sqlite3.connect(f"file:{yol}?mode=ro", uri=True, timeout=30)
    try:
        c.row_factory = sqlite3.Row
        gor = set()
        for r in c.execute(
                """SELECT l.pozisyon_id pid, l.sonuc, l.acilis_ts, p.varlik, s.trader_id, s.usd, s.kaynak FROM lab_sonuc l
                   JOIN pozisyon p ON p.id=l.pozisyon_id JOIN sinyal s ON s.id=p.sinyal_id
                   WHERE l.taraf='spot' AND l.kol='kopya' AND l.kaynak<>'gecmis' AND l.sonuc IS NOT NULL AND l.acilis_ts>=?""", (bas,)):
            gor.add(r["pid"])
            if float(r["usd"] or 0) >= float(C.get("secim_min_usd") or 0) and r["kaynak"] != "zincir-pump":
                ekle(r["trader_id"], r["varlik"], r["acilis_ts"], r["sonuc"])
        for r in c.execute(
                """SELECT p.id pid, p.varlik, p.durum_json, p.son_x, p.acilis_ts, s.trader_id, s.usd, s.kaynak FROM pozisyon p
                   JOIN sinyal s ON s.id=p.sinyal_id WHERE p.taraf='spot' AND p.defter='lab' AND p.durum='acik' AND p.acilis_ts>=?""", (bas,)):
            if r["pid"] in gor or r["son_x"] is None or float(r["usd"] or 0) < float(C.get("secim_min_usd") or 0) or r["kaynak"] == "zincir-pump":
                continue
            try:
                dj = json.loads(r["durum_json"] or "{}")
                d = (dj.get("kollar") or {}).get("kopya")
                if not d or d.get("b") or _fiyatsiz(dj) or any(dj.get(k) for k in (
                        "kontrol", "gec_akis", "ek", "bayat", "gt_bozuk", "kayip", "fiyat_bozuk")):
                    continue
                deger = float(d.get("g") or 0) + float(d.get("k", 1.0)) * _kx(dj, "kopya", float(r["son_x"])) - 1.0 \
                    - dolum.lab_maliyet_kopya(dj.get("lik"))
                ekle(r["trader_id"], r["varlik"], r["acilis_ts"], deger)
            except (ValueError, TypeError):
                continue
        # Yalnız alımı masaya GELEN trader'lar (izlemeden çıkarılmış / elenmiş olanın sinyali gelmez; listede yer tutup sayıyı şişirmesin)
        canli = {int(r[0]) for r in c.execute("SELECT id FROM trader WHERE taraf='spot' AND durum IN ('izleniyor','aday','oda','deneme')")}
        T = {k: v for k, v in T.items() if k in canli}
    finally:
        c.close()
    min_tok, min_ort = int(C.get("secim_min_tok") or 8), float(C.get("secim_min_ort") or 0)
    aday, sec = 0, {}
    for tid, d in T.items():
        v = [x[1] for x in d.values()]
        if len(v) < min_tok:
            continue
        aday += 1
        ort = st.fmean(v)
        haric1 = st.fmean(sorted(v)[:-1])                    # en iyi token çıkarılınca (tek tokenin şansı seçtirmesin)
        if ort > min_ort and haric1 > 0:
            sec[str(tid)] = {"n": len(v), "ort": round(ort, 4), "haric1": round(haric1, 4), "kazanma": round(sum(x > 0 for x in v) / len(v), 2)}
    maks = int(C.get("secim_maks_n") or 40)
    if len(sec) > maks:
        sec = dict(sorted(sec.items(), key=lambda kv: -kv[1]["ort"])[:maks])
    return {"ts": now, "gun": float(C.get("secim_gun") or 21), "aday": aday, "secilen": sec}


def acik_kz(p: dict) -> float:
    """1 Ara: açık spot pozisyonunun hesap birimi cinsinden anlık K/Z'si (alınan satışlar + kalan × son fiyat oranı − maliyet).
    Fiyatı / maliyeti bilinmeyen satır 0 sayılır."""
    try:
        mal, mik = float(p["maliyet"] or 0), float(p["miktar"] or 0)
        gf, sf = float(p["giris_fiyat"] or 0), float(p["son_fiyat"] or 0)
        if mal <= 0 or mik <= 0 or gf <= 0 or sf <= 0:
            return 0.0
        kalan = float(p["kalan"] if p["kalan"] is not None else mik)
        return float(p["gelen"] or 0) + mal * (kalan / mik) * (sf / gf) - mal
    except (KeyError, TypeError, ValueError):
        return 0.0


class SpotCep:
    def __init__(self, m):
        self.m = m
        d = m.db.meta(META) or {}
        self.durum: dict = d if isinstance(d, dict) else {}
        self.say: dict[str, int] = {}
        s = m.db.meta(META_SECIM) or {}
        self.secim_durum: dict = s if isinstance(s, dict) else {}

    # ---- ayar / durum
    @property
    def C(self) -> dict:
        return self.m.ayar["cep"]

    def aktif(self) -> bool:
        return bool(self.C.get("aktif"))

    def anahtar(self, ad: str) -> bool:
        """Cebin dönem anahtarı açık mı. Gösterge bayatsa (2 × yenileme süresinden eski) KAPALI sayılır: ihtiyatlı boy."""
        d = self.durum.get(ad) or {}
        taze = time.time() - float(self.durum.get("ts") or 0) < max(7200.0, 4 * float(self.C.get("yenile_sn") or 1800))
        return bool(d.get("acik")) and taze

    # 2 Ara (kullanıcı: "kârlı cepleri geri açalım, piyasa iyileşebilir; iyi piyasada iş yapacak mantıkla o cepler de açık olsun"):
    # elle kapalı cep (cekirdek_aktif / kosucu_aktif False) dönem göstergesi AÇIKKEN (son 7 g gölge ort > 0 VE en iyi 3 hariç > 0)
    # kendiliğinden işlem yapar; gösterge kapanınca girişler durur. Ayar: cep.cekirdek_iyi_piyasa / cep.kosucu_iyi_piyasa.
    def cekirdek_acik(self) -> bool:
        C = self.C
        return bool(C.get("cekirdek_aktif", True)) or (bool(C.get("cekirdek_iyi_piyasa")) and self.anahtar("cekirdek"))

    def kosucu_acik(self) -> bool:
        C = self.C
        return bool(C.get("kosucu_aktif")) or (bool(C.get("kosucu_iyi_piyasa")) and self.anahtar(KOSUCU))

    def kat_cekirdek(self) -> float:
        """Çekirdek cebin boy çarpanı: anahtar açık 1,0; kapalı cekirdek_kat_kapali."""
        if not self.aktif():
            return 1.0
        return 1.0 if self.anahtar("cekirdek") else float(self.C.get("cekirdek_kat_kapali") or 1.0)

    # ---- koşucu cebi
    def on_eleme(self, s: dict, t: dict) -> bool:
        """Ucuz ön denetim (her küçük alımda çalışır): bu sinyal koşucu cebine aday olabilir mi."""
        C = self.C
        if not self.aktif() or not self.kosucu_acik() or t.get("puan") is None:
            return False
        return (float(t["puan"]) >= float(C["kosucu_min_puan"]) and round(float(s.get("usd") or 0), 2) >= float(C["kosucu_min_usd"])
                and s.get("kaynak") != "zincir-pump")

    def on_eleme_secim(self, s: dict, t: dict) -> bool:
        """Ucuz ön denetim: seçili trader'ın yeterli tutarda, pump kaynağı olmayan alımı."""
        return (self.secili(t) is not None and round(float(s.get("usd") or 0), 2) >= float(self.C["secim_min_usd"])
                and s.get("kaynak") != "zincir-pump")

    def _satirlar(self, ad: str = KOSUCU) -> list[dict]:
        bas = float(self.C.get(f"{ad}_bas_ts") or 0)
        if not bas:
            bas = float(self.m.db.meta(f"spot_cep_{ad}_bas") or 0)
            if not bas:
                bas = time.time()
                self.m.db.meta_yaz(f"spot_cep_{ad}_bas", bas)
        gm = 1 if self.m.ayar.get("genel.mod_spot") == "gercek" else 0
        return self.m.db.q("SELECT durum, pnl, acilis_ts, maliyet, gelen, miktar, kalan, giris_fiyat, son_fiyat FROM pozisyon WHERE taraf='spot' AND defter='ana' AND gercek=? AND acilis_ts>=?"
                           " AND durum IN ('acik','aciliyor','belirsiz','kapali') AND durum_json LIKE ?", (gm, bas - 1, f"%{etiket(ad)}%"))

    def butce(self, ad: str = KOSUCU) -> dict:
        # 1 Ara (kullanıcı: "Evet, saysın"; dış göz / Neon): 'acik_zarar' = açık pozisyonların anlık ZARARLARI toplamı (kazançlar
        # mahsup edilmez). Onay cebi bütçesi kapanan net + açık zarar ile denetlenir: aynı anda açılan taze tokenler birlikte
        # düşerse hiçbiri kapanmadan bütçe aşılmasın.
        """Cebin sayaçları (bütçe döneminden beri): kapanan, net, açık, son 24 sa giriş."""
        P = self._satirlar(ad)
        now = time.time()
        return {"kapanan": sum(1 for p in P if p["durum"] == "kapali"),
                "net": sum(float(p["pnl"] or 0) for p in P if p["durum"] == "kapali"),
                "acik": sum(1 for p in P if p["durum"] != "kapali"),
                "acik_zarar": sum(min(0.0, acik_kz(p)) for p in P if p["durum"] == "acik"),
                "gun": sum(1 for p in P if now - float(p["acilis_ts"] or 0) < 86400)}

    def kosucu(self, s: dict, t: dict, oz: dict, lik: float, ucustaki: int = 0) -> tuple[float | None, str | None]:
        """Çekirdeğin elediği sinyal koşucu cebine girer mi. Döner (kasa oranı, None) = gir; (None, None) = cep adayı değil
        (asıl eleme nedeni yazılır); (None, neden) = aday ama cep sınırı engelledi."""
        C = self.C
        if not self.aktif() or not self.kosucu_acik():
            return None, None
        if not kosucu_gibi(C, s.get("usd") or 0, lik, oz.get("mcap"), t.get("puan"), s.get("kaynak")):
            # 28 Kas 22:40: adayın NEDEN cebe girmediği sayılır (/api/saglik cep.say; tam_kontrol gösterir). Önce yalnız sınır
            # retleri sayılıyordu; süzgece uyan bir adayın (Snowball, 18:27) neden açılmadığı sonradan anlaşılamadı.
            mc = oz.get("mcap")
            if mc is None:
                nd = "k_mcap_yok"
            elif not float(C["kosucu_mcap_alt"]) <= float(mc) < float(C["kosucu_mcap_ust"]):
                nd = "k_mcap_dis"
            elif float(lik or 0) < float(C["kosucu_min_lik"]):
                nd = "k_lik_dusuk"
            else:
                nd = "k_diger"
            self.say[nd] = self.say.get(nd, 0) + 1
            return None, None
        self.say["k_uygun"] = self.say.get("k_uygun", 0) + 1
        b = self.butce()
        acik = self.anahtar(KOSUCU)
        if b["net"] <= -float(C["kosucu_butce"]):
            if not self.m.db.meta("spot_cep_kosucu_durdu"):
                self.m.db.meta_yaz("spot_cep_kosucu_durdu", time.time())
                self.m.db.olay("uyari", f"Koşucu cebi durdu: {b['kapanan']} işlem, net {b['net']:+.4f} (bütçe −{float(C['kosucu_butce']):g}). "
                                        "Yeni cep girişi yapılmıyor; yeniden başlatmak için cep.kosucu_bas_ts bugüne çekilir.",
                               taraf="spot", onem=3)
            return None, "cep_butce"
        if b["acik"] + ucustaki >= int(C["kosucu_maks_acik" if acik else "kosucu_maks_acik_tohum"]):
            return None, "cep_dolu"
        if b["gun"] + ucustaki >= int(C["kosucu_gunluk" if acik else "kosucu_gunluk_tohum"]):
            return None, "cep_gunluk"
        return float(C["kosucu_boy_pct" if acik else "kosucu_boy_pct_tohum"]) / 100.0, None

    # ---- ONAY cebi (1 Ara, kullanıcı: "tam boyla kuralım, batmaya karşı mekanizma, işlem sınırı koymayalım")
    # Ölçüm (DURUM 1 Ara 00:50 / 01:30, gölge 'kopya' kolu = bizim Jupiter teklifi + çekirdek çıkış): trader puanı ≥ 70 VE gölge
    # açılışında fiyat trader'ın fiyatının %0,1–3 ÜSTÜNDE (alıcılar takip ediyor ama fiyat kaçmamış): n256, +%14,0 (iki yarı
    # +13,9 / +14,1), batan %7. Fiyat yerinde / aşağıdaysa aynı trader'larda −%6,8 (takip yok); %3+ üstündeyse eksi (geç kalınmış).
    # Batma koruması: havuz 1 sa'ten gençse ya da son 5 dk alım/satım sayısı oranı ≥ 3 ise (alım çılgınlığı, GROKTIMUS profili)
    # girilmez -> n177, +%14,2 (+9,8 / +18,6), token ort +%13,5, ilk 3 token hariç +%9,2, batan %3. Yaş / oran bilinmiyorsa geçer.
    # Fiyat farkı masada (_fiyatla_ac) gölgeyle AYNI yoldan ölçülür: ≤3 sn taze DEX fiyatı, yoksa kendi teklifimiz; trader'ın altı 0.
    # Kanıt çarpanı uygulanmaz; boy kasanın onay_boy_pct'si; açık / günlük sınır yok (kullanıcı); yalnız zarar bütçesi (onay_butce).
    def on_eleme_onay(self, s: dict, t: dict) -> bool:
        """Ucuz ön denetim: onay cebine aday olabilir mi (puan, trader fiyatı bilinir, pump akışı değil)."""
        C = self.C
        # 7 Ara: kaçan cebi onay adayından beslenir -> onay kapalıyken de (kacan_aktif) aday seçilir; bantta kalan aday
        # masada 'onay_kapali' ile atlanır, yalnız bant üstüne kaçan girer (onay kapatılınca kaçan da sessizce durmuştu).
        if not self.aktif() or not (C.get("onay_aktif") or C.get("kacan_aktif")) or not t or t.get("puan") is None:
            return False
        return (float(t["puan"]) >= float(C["onay_min_puan"]) and bool(s.get("fiyat_usd"))
                and s.get("kaynak") != "zincir-pump")

    def onay(self, s: dict, t: dict, oz: dict, lik: float, ucustaki: int = 0) -> tuple[float | None, str | None]:
        """Onay cebi girişi (fiyat farkı şartı sonra, teklif anında). Dönüş kosucu() ile aynı biçimde."""
        C = self.C
        if not self.on_eleme_onay(s, t):
            return None, None
        # 7 Ara: onay kapalı, yalnız kaçan için aday -> ret nedeni verilmez (öteki cepleri kesmesin)
        yk = not C.get("onay_aktif")
        yas = oz.get("yas")
        if yas is None and oz.get("dex_ok") is False:
            # 6 Ara (Neon, doğrulandı): DexScreener sorgusu BAŞARISIZ -> yaş "bilinmiyor" değil "okunamadı"; taze token sayılmaz
            self.say["o_veri_yok"] = self.say.get("o_veri_yok", 0) + 1
            return None, None if yk else "onay_veri_yok"
        # 1 Ara 22:00 (kullanıcı "Evet, daralt"; Neon S8): kenar yalnız yaşı bilinmeyen taze tokende (n103 / 81 token, +%20,8, en iyi 3
        # hariç +%13,0, yarılar +14,7 / +26,8); yaşı bilinende n57, en iyi 3 hariç −%4,6, yarılar +7,4 / −2,9 -> girilmez.
        if yas is not None and C.get("onay_yalniz_yassiz", True):
            self.say["o_yasli"] = self.say.get("o_yasli", 0) + 1
            return None, None if yk else "onay_yasi_bilinen"
        if yas is not None and float(yas) < float(C["onay_min_yas_sa"]):
            self.say["o_genc"] = self.say.get("o_genc", 0) + 1
            return None, None if yk else "onay_genc_havuz"
        al, sat = oz.get("al5"), oz.get("sat5")
        ma = float(C.get("onay_maks_alsat") or 0)
        if ma > 0 and al is not None and sat is not None and float(al) / max(1.0, float(sat)) >= ma:
            self.say["o_cilgin"] = self.say.get("o_cilgin", 0) + 1
            return None, None if yk else "onay_alim_cilginligi"
        self.say["o_uygun"] = self.say.get("o_uygun", 0) + 1
        bt = float(C.get("onay_butce") or 0) if C.get("onay_aktif") else 0.0
        if bt > 0:
            b = self.butce(ONAY)
            if b["net"] + b["acik_zarar"] <= -bt:
                if not self.m.db.meta("spot_cep_onay_durdu"):
                    self.m.db.meta_yaz("spot_cep_onay_durdu", time.time())
                    ek = (f", açık işlemlerin anlık zararı {b['acik_zarar']:+.4f} (toparlanırsa giriş kendiliğinden sürer)"
                          if b["acik_zarar"] < 0 else "")
                    self.m.db.olay("uyari", f"Onay cebi durdu: {b['kapanan']} işlem, net {b['net']:+.4f}{ek} (bütçe −{bt:g}). Yeni "
                                            "giriş yapılmıyor; yeniden başlatmak için cep.onay_bas_ts bugüne çekilir.", taraf="spot", onem=3)
                return None, "cep_butce"
            if self.m.db.meta("spot_cep_onay_durdu"):
                self.m.db.meta_yaz("spot_cep_onay_durdu", 0)     # 1 Ara (Neon): bütçe yeniden açılınca sonraki duruş da bildirilir
        return float(C["onay_boy_pct"]) / 100.0, None

    # ---- DÜŞÜK LİKİDİTE cebi (2 Ara, kullanıcı: "Küçük boyla aç")
    # Ölçüm (gölge, gerçek Jupiter teklifi 'kopyab'/'kopya', 2 Kas–2 Ara, karar = dusuk_likidite, trader puanı ≥ 60): n151 / 96 token,
    # ort +%7,1, en iyi 3 hariç +%3,5, iki yarı +2,4 / +11,7, token ortalaması +%1,4 (tüm puanlar n479: −%2,3; puan ≥70 yarılar
    # tutarsız −4,4 / +21,4). Zayıf işaret -> küçük boy (kasanın %1'i), kanıt çarpanı yok, açık zarar dahil zarar bütçesi.
    def likidite(self, s: dict, t: dict, oz: dict, lik: float, ucustaki: int = 0) -> tuple[float | None, str | None]:
        """Çekirdeğin dusuk_likidite ile elediği sinyal. Dönüş kosucu() ile aynı biçimde."""
        C = self.C
        if not self.aktif() or not C.get("likidite_aktif") or not t or t.get("puan") is None:
            return None, None
        if float(t["puan"]) < float(C.get("likidite_min_puan") or 60):
            return None, None
        self.say["l_uygun"] = self.say.get("l_uygun", 0) + 1
        bt = float(C.get("likidite_butce") or 0)
        if bt > 0:
            b = self.butce(LIKIDITE)
            if b["net"] + b["acik_zarar"] <= -bt:
                if not self.m.db.meta("spot_cep_likidite_durdu"):
                    self.m.db.meta_yaz("spot_cep_likidite_durdu", time.time())
                    self.m.db.olay("uyari", f"Düşük likidite cebi durdu: {b['kapanan']} işlem, net {b['net']:+.4f}, açık zarar "
                                            f"{b['acik_zarar']:+.4f} (bütçe −{bt:g}). Açık zarar toparlanırsa kendiliğinden döner; kapanan zarar bütçeyi "
                                            f"aştıysa yeniden başlatmak için cep.likidite_bas_ts bugüne çekilir.",
                                   taraf="spot", onem=3)
                return None, "cep_butce"
            if self.m.db.meta("spot_cep_likidite_durdu"):
                self.m.db.meta_yaz("spot_cep_likidite_durdu", 0)
        return float(C.get("likidite_boy_pct") or 1.0) / 100.0, None

    # ---- KAÇAN cebi (2 Ara 23:00, kullanıcı: "Evet, %1 ile aç")
    # Onay cebinin ön süzgecini geçen (puan ≥ onay_min_puan, pump kaynağı değil, alım çılgınlığı yok) ve havuz yaşı BİLİNMEYEN
    # taze tokende bizim teklifimiz bandın üstünde kalıyor (1–2 Ara: 18 adayın 14'ü bant_ust +%6..+%230, giriş 0). Ölçüm (gölge
    # 'kopyab' = bant üstündeyken gerçek tekliften giren ikiz, 25 Kas–2 Ara, puan ≥70 + yaşsız): n116 / 92 token, ort +%12,3,
    # medyan −%9,0, kazanma %47, en iyi 3 token hariç +%4,5, yarılar +3,7 / +20,8. Zayıf kanıt (dilim sonradan seçildi; fark ≤%30
    # alt kümesinde en iyi 3 hariç −%5,4; piyango profili) -> en küçük boy (kasanın %kacan_boy_pct'i), kanıt çarpanı yok, açık
    # zarar dahil zarar bütçesi (kacan_butce). Fiyat etkisi / satılabilirlik / güvenlik denetimleri sürer.
    def kacan_sinir(self, fark: float, gec_sn: float) -> bool:
        """Tazelik (gölge 'kopyab' ile aynı sınır: lab kopya_maks_sn) ve fark tavanı. 3 Ara (dış inceleme, doğrulandı): masa
        küçük boyla YENİLEDİĞİ teklifte de bunu sınar; önceden yalnız ilk teklif sınanıyordu (ikinci teklif tavanı aşsa da girilirdi)."""
        C = self.C
        if gec_sn > float(C.get("kacan_maks_sn") or 20):
            return False
        mf = float(C.get("kacan_maks_fark_pct") or 0)
        return not (mf > 0 and fark > mf / 100)

    def kacan(self, oz: dict, fark: float, gec_sn: float) -> tuple[float | None, str | None]:
        """Onay cebi adayı bant üstünde kaldı: kaçan cebine girer mi. Dönüş kosucu() ile aynı biçimde."""
        C = self.C
        if not self.aktif() or not C.get("kacan_aktif") or (oz or {}).get("yas") is not None or (oz or {}).get("dex_ok") is False:
            return None, None
        if not self.kacan_sinir(fark, gec_sn):
            return None, None
        self.say["k_uygun"] = self.say.get("k_uygun", 0) + 1
        bt = float(C.get("kacan_butce") or 0)
        if bt > 0:
            b = self.butce(KACAN)
            if b["net"] + b["acik_zarar"] <= -bt:
                if not self.m.db.meta("spot_cep_kacan_durdu"):
                    self.m.db.meta_yaz("spot_cep_kacan_durdu", time.time())
                    self.m.db.olay("uyari", f"Kaçan cebi durdu: {b['kapanan']} işlem, net {b['net']:+.4f}, açık zarar "
                                            f"{b['acik_zarar']:+.4f} (bütçe −{bt:g}). Açık zarar toparlanırsa kendiliğinden döner; kapanan zarar bütçeyi "
                                            f"aştıysa yeniden başlatmak için cep.kacan_bas_ts bugüne çekilir.",
                                   taraf="spot", onem=3)
                return None, "cep_butce"
            if self.m.db.meta("spot_cep_kacan_durdu"):
                self.m.db.meta_yaz("spot_cep_kacan_durdu", 0)
        return float(C.get("kacan_boy_pct") or 1.0) / 100.0, None

    def onay_fark_uygun(self, fark: float | None) -> bool:
        C = self.C
        return fark is not None and float(C["onay_fark_alt_pct"]) / 100 < fark <= float(C["onay_fark_ust_pct"]) / 100

    # ---- seçim cebi (29 Kas): trader kendi kopya getirisine göre seçilir
    def secili(self, t: dict) -> dict | None:
        """Trader seçim cebinin listesinde mi (liste bayatsa: 6 saatten eski -> değil)."""
        if not self.aktif() or not self.C.get("secim_aktif") or not t or t.get("id") is None:
            return None
        if time.time() - float(self.secim_durum.get("ts") or 0) > 6 * 3600:
            return None
        return (self.secim_durum.get("secilen") or {}).get(str(t["id"]))

    def secim(self, s: dict, t: dict, oz: dict, lik: float, ucustaki: int = 0) -> tuple[float | None, str | None]:
        """Çekirdeğin elediği sinyal seçim cebine girer mi. Dönüş kosucu() ile aynı biçimde."""
        C = self.C
        if self.secili(t) is None:
            return None, None
        if round(float(s.get("usd") or 0), 2) < float(C["secim_min_usd"]) or s.get("kaynak") == "zincir-pump":
            return None, None
        if float(lik or 0) < float(C["secim_min_lik"]):
            self.say["s_lik_dusuk"] = self.say.get("s_lik_dusuk", 0) + 1
            return None, None
        self.say["s_uygun"] = self.say.get("s_uygun", 0) + 1
        b = self.butce(SECIM)
        if b["net"] <= -float(C["secim_butce"]):
            if not self.m.db.meta("spot_cep_secim_durdu"):
                self.m.db.meta_yaz("spot_cep_secim_durdu", time.time())
                self.m.db.olay("uyari", f"Seçim cebi durdu: {b['kapanan']} işlem, net {b['net']:+.4f} (bütçe −{float(C['secim_butce']):g}). "
                                        "Yeni cep girişi yapılmıyor; yeniden başlatmak için cep.secim_bas_ts bugüne çekilir.",
                               taraf="spot", onem=3)
            return None, "cep_butce"
        if b["acik"] + ucustaki >= int(C["secim_maks_acik"]):
            return None, "cep_dolu"
        # Tek trader cebi doldurmasın (seçililerden biri günde 30+ alım yapıyor): trader başına en çok secim_trader_maks açık işlem
        tm = int(C.get("secim_trader_maks") or 0)
        if tm > 0:
            # 6 Ara (Neon): mod süzgeci eksikti (açık sim pozisyonu gerçek girişi engelleyebilirdi); uçuştaki emirler de sayılır
            r = self.m.db.one("SELECT COUNT(*) n FROM pozisyon WHERE taraf='spot' AND defter='ana' AND durum IN ('acik','aciliyor','belirsiz')"
                              " AND trader_id=? AND gercek=? AND durum_json LIKE '%\"cep\": \"secim\"%'",
                              (t["id"], 1 if self.m.ayar.get("genel.mod_spot") == "gercek" else 0))
            if int((r or {"n": 0})["n"]) >= tm:
                return None, "cep_dolu"
        if b["gun"] + ucustaki >= int(C["secim_gunluk"]):
            return None, "cep_gunluk"
        # 30 Kas: GENÇ HAVUZ koruması. Seçililerin gölgesinde tam batmaların (≤ −%80) HEPSİ 15 dakikadan genç havuzlarda (n56'da %18;
        # daha yaşlı 51 gölgede 0) ve ilk gerçek batış da orada (GROKTIMUS: 6 dk'lık havuz, 3 dk'da −%99; stop işlemez). Bu dilimin
        # ortalaması yine de en yüksek olduğu için kapatılmaz: boy küçülür ve aynı anda açık genç havuz işlemi sınırlanır.
        if self.genc(oz):
            gm = int(C.get("secim_genc_maks_acik") or 0)
            if gm > 0 and self._genc_acik() >= gm:
                return None, "cep_dolu"
            return float(C.get("secim_genc_boy_pct") or C["secim_boy_pct"]) / 100.0, None
        return float(C["secim_boy_pct"]) / 100.0, None

    def genc(self, oz: dict) -> bool:
        """Havuz, seçim cebinin 'genç' eşiğinden (cep.secim_genc_sa saat) genç mi. Yaş bilinmiyorsa genç sayılmaz."""
        es = float(self.C.get("secim_genc_sa") or 0)
        try:
            return es > 0 and (oz or {}).get("yas") is not None and float(oz["yas"]) < es
        except (TypeError, ValueError):
            return False

    def _genc_acik(self) -> int:
        n = 0
        for p in self.m.db.q("SELECT durum_json FROM pozisyon WHERE taraf='spot' AND defter='ana' AND durum IN ('acik','aciliyor','belirsiz')"
                             " AND gercek=? AND durum_json LIKE ?",
                             (1 if self.m.ayar.get("genel.mod_spot") == "gercek" else 0, f"%{etiket(SECIM)}%")):
            try:
                if self.genc((json.loads(p["durum_json"] or "{}").get("oz") or {})):
                    n += 1
            except ValueError:
                continue
        return n

    # ---- dönem göstergesi
    async def guncelle(self):
        if not self.aktif():
            return
        if self.C.get("secim_aktif"):
            try:
                yeni_s = await asyncio.to_thread(secim_hesapla, self.m.db.yol, dict(self.C))
                eski = set((self.secim_durum.get("secilen") or {}))
                self.secim_durum = yeni_s
                self.m.db.meta_yaz(META_SECIM, yeni_s)
                simdi_ = set(yeni_s["secilen"])
                if simdi_ != eski:
                    log.info("spot seçim cebi: %d trader seçili (aday %d; giren %d, çıkan %d)", len(simdi_), yeni_s["aday"],
                             len(simdi_ - eski), len(eski - simdi_))
            except Exception:  # noqa: BLE001 — seçim hesaplanamazsa eski liste (6 saate kadar) kullanılır
                log.exception("spot seçim cebi hesaplanamadı")
        onceki = self.durum
        yeni = await asyncio.to_thread(gosterge_hesapla, self.m.db.yol, dict(self.C), dict(self.m.ayar["spot"]), onceki)
        for ad, etiket in (("cekirdek", "Çekirdek cep"), (KOSUCU, "Koşucu cebi")):
            a, b = bool((onceki.get(ad) or {}).get("acik")), bool(yeni[ad]["acik"])
            if a != b:
                d = yeni[ad]
                self.m.db.olay("karar", f"{etiket}: dönem anahtarı {'AÇILDI (tam boy)' if b else 'KAPANDI (küçük boy)'} · son "
                                        f"{yeni['gun']:g} gün gölge n{d['n']} / {d['tok']} token, ort {(d['ort'] or 0) * 100:+.1f}%, "
                                        f"en iyi 3 token hariç {(d['haric3'] or 0) * 100:+.1f}%", taraf="spot", onem=2)
                log.info("spot cep %s: anahtar %s (n%d ort %s)", ad, "açıldı" if b else "kapandı", d["n"], d["ort"])
        self.durum = yeni
        self.m.db.meta_yaz(META, yeni)

    def ozet(self) -> dict:
        """/api/saglik için."""
        out = {"aktif": self.aktif(), "ts": self.durum.get("ts"), "say": dict(self.say)}
        for ad in ("cekirdek", KOSUCU):
            d = self.durum.get(ad) or {}
            out[ad] = {"anahtar": self.anahtar(ad), **{k: d.get(k) for k in ("n", "tok", "ort", "haric3")}}
        if self.aktif():
            out["cekirdek"]["kat"] = self.kat_cekirdek()
            try:
                out[KOSUCU]["butce"] = self.butce()
            except Exception:  # noqa: BLE001
                pass
            if self.C.get("secim_aktif"):
                sd = self.secim_durum
                out[SECIM] = {"secili": len(sd.get("secilen") or {}), "aday": sd.get("aday"), "ts": sd.get("ts"), "gun": sd.get("gun")}
                try:
                    out[SECIM]["butce"] = self.butce(SECIM)
                except Exception:  # noqa: BLE001
                    pass
            # 1 Ara: çekirdek açık mı + onay cebi sayaçları (akşam / tam kontrol ve panel için)
            out["cekirdek"]["aktif"] = bool(self.C.get("cekirdek_aktif", True))
            if self.C.get("onay_aktif"):
                out[ONAY] = {"aktif": True, "min_puan": self.C.get("onay_min_puan"), "boy_pct": self.C.get("onay_boy_pct")}
                try:
                    out[ONAY]["butce"] = self.butce(ONAY)
                except Exception:  # noqa: BLE001
                    pass
            if self.C.get("likidite_aktif"):
                out[LIKIDITE] = {"aktif": True, "min_puan": self.C.get("likidite_min_puan"), "boy_pct": self.C.get("likidite_boy_pct")}
                try:
                    out[LIKIDITE]["butce"] = self.butce(LIKIDITE)
                except Exception:  # noqa: BLE001
                    pass
            if self.C.get("kacan_aktif"):
                out[KACAN] = {"aktif": True, "min_puan": self.C.get("onay_min_puan"), "boy_pct": self.C.get("kacan_boy_pct")}
                try:
                    out[KACAN]["butce"] = self.butce(KACAN)
                except Exception:  # noqa: BLE001
                    pass
        return out
