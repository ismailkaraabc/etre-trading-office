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
             Çıkış: kurallar.spot_kural_cep (ana para 2x'te yarım, merdiven 4/8/16x, süreli kâr yok — kuyruğu kesmez).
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
ETIKET = f'"cep": "{KOSUCU}"'          # pozisyon.durum_json içindeki iz (durum_json.oz.cep)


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


class SpotCep:
    def __init__(self, m):
        self.m = m
        d = m.db.meta(META) or {}
        self.durum: dict = d if isinstance(d, dict) else {}
        self.say: dict[str, int] = {}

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

    def kat_cekirdek(self) -> float:
        """Çekirdek cebin boy çarpanı: anahtar açık 1,0; kapalı cekirdek_kat_kapali."""
        if not self.aktif():
            return 1.0
        return 1.0 if self.anahtar("cekirdek") else float(self.C.get("cekirdek_kat_kapali") or 1.0)

    # ---- koşucu cebi
    def on_eleme(self, s: dict, t: dict) -> bool:
        """Ucuz ön denetim (her küçük alımda çalışır): bu sinyal koşucu cebine aday olabilir mi."""
        C = self.C
        if not self.aktif() or not C.get("kosucu_aktif") or t.get("puan") is None:
            return False
        return (float(t["puan"]) >= float(C["kosucu_min_puan"]) and round(float(s.get("usd") or 0), 2) >= float(C["kosucu_min_usd"])
                and s.get("kaynak") != "zincir-pump")

    def _satirlar(self) -> list[dict]:
        bas = float(self.C.get("kosucu_bas_ts") or 0)
        if not bas:
            bas = float(self.m.db.meta("spot_cep_kosucu_bas") or 0)
            if not bas:
                bas = time.time()
                self.m.db.meta_yaz("spot_cep_kosucu_bas", bas)
        gm = 1 if self.m.ayar.get("genel.mod_spot") == "gercek" else 0
        return self.m.db.q("SELECT durum, pnl, acilis_ts FROM pozisyon WHERE taraf='spot' AND defter='ana' AND gercek=? AND acilis_ts>=?"
                           " AND durum IN ('acik','aciliyor','belirsiz','kapali') AND durum_json LIKE ?", (gm, bas - 1, f"%{ETIKET}%"))

    def butce(self) -> dict:
        """Koşucu cebinin sayaçları (bütçe döneminden beri): kapanan, net, açık, son 24 sa giriş."""
        P = self._satirlar()
        now = time.time()
        return {"kapanan": sum(1 for p in P if p["durum"] == "kapali"),
                "net": sum(float(p["pnl"] or 0) for p in P if p["durum"] == "kapali"),
                "acik": sum(1 for p in P if p["durum"] != "kapali"),
                "gun": sum(1 for p in P if now - float(p["acilis_ts"] or 0) < 86400)}

    def kosucu(self, s: dict, t: dict, oz: dict, lik: float, ucustaki: int = 0) -> tuple[float | None, str | None]:
        """Çekirdeğin elediği sinyal koşucu cebine girer mi. Döner (kasa oranı, None) = gir; (None, None) = cep adayı değil
        (asıl eleme nedeni yazılır); (None, neden) = aday ama cep sınırı engelledi."""
        C = self.C
        if not self.aktif() or not C.get("kosucu_aktif"):
            return None, None
        if not kosucu_gibi(C, s.get("usd") or 0, lik, oz.get("mcap"), t.get("puan"), s.get("kaynak")):
            return None, None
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

    # ---- dönem göstergesi
    async def guncelle(self):
        if not self.aktif():
            return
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
        return out
