"""NET YÖN DENGELEME — LAB KOLU (kâğıt üstünde; 24 Kas, kullanıcı: "Net yön dengelemeyi de lab kolu olarak ekle").

Neden: gerçek kaldıraç masasının sonucundaki oynaklığın ~%40'ı piyasa yönünden geliyor (araclar/olcum_piyasa_pay.py; long'lar
−10,85 $, short'lar +10,46 $). Bu kol, ana masanın AÇIK pozisyonlarının net dolar yönüne (long − short) karşı kâğıt üstünde bir
BTC pozisyonu tutar: hedef = −β × net. Gerçek emir GÖNDERMEZ, kasaya / boya / karara dokunmaz; yalnız "dengeleseydik ne olurdu"yu
ölçer (ücret, makas ve funding dahil).

Kurallar (ayar: kaldirac.korunma_lab, korunma_lab_beta, korunma_lab_esik_usd):
  - dakikada bir net yön hesaplanır (kalan miktar × güncel fiyat, yön işaretli; bütün açık ana masa pozisyonları, o anki mod);
  - hedef ile eldeki karşı pozisyon farkı eşiği (borsanın en küçük emri ≈ 11 $) aşınca fark kadar işlem yapılır; masa tümüyle
    boşalınca kalan kırıntı kapatılır (borsa tam kapanışa izin verir);
  - maliyet: taker ücreti + makasın yarısı (işlem başı), saat başlarında BTC funding'i.
Durum meta 'kal_korunma_lab'; zaman serisi `korunma_lab` tablosu (5 dk'da bir + her işlemde). Değerlendirme: olcum_piyasa_pay.py.
"""
from __future__ import annotations

import logging
import time

log = logging.getLogger("kaldirac.korunma_lab")
META = "kal_korunma_lab"
SERI_SN = 300.0


def bos_durum(mod: str, now: float) -> dict:
    return {"mod": mod, "q": 0.0, "px": 0.0, "ger": 0.0, "ucret": 0.0, "fnd": 0.0, "islem": 0, "f_h": int(now // 3600),
            "bas_ts": now, "ts": now}


def kz(d: dict, btc: float) -> float:
    """Karşı pozisyonun net kâr/zararı ($): gerçekleşen + açık − ücret − funding."""
    return d["ger"] + d["q"] * (btc - d["px"]) - d["ucret"] - d["fnd"]


def adim(d: dict, net_usd: float, btc: float, now: float, beta: float = 1.0, esik_usd: float = 11.0,
         taker: float = 0.00045, makas_bps: float = 1.0, fonlama_saat: float = 0.0, bos: bool = False) -> bool:
    """Saf işlev: durumu yerinde günceller, işlem yapıldıysa True. net_usd = ana masanın net yönü (long artı). bos = masada açık
    pozisyon yok (kırıntı kapatılır)."""
    if btc <= 0:
        return False
    h = int(now // 3600)
    if h > int(d.get("f_h", h)):
        # long pozisyon artı funding'de öder, short alır
        d["fnd"] += d["q"] * btc * fonlama_saat * (h - int(d["f_h"]))
    d["f_h"] = h
    d["ts"] = now
    hedef = 0.0 if bos else -beta * net_usd
    fark = hedef - d["q"] * btc
    if abs(fark) < 1e-9 or (abs(fark) < esik_usd and not (bos and abs(d["q"]) > 0)):
        return False
    dq = fark / btc
    q = d["q"]
    if q != 0 and dq * q < 0:                       # azaltma / ters çevirme: kapanan kısım gerçekleşir
        k = min(abs(dq), abs(q))
        d["ger"] += k * (btc - d["px"]) * (1 if q > 0 else -1)
        yeni = q + dq
        if abs(yeni) < 1e-12:
            d["q"], d["px"] = 0.0, 0.0
        elif yeni * q < 0:                          # yön değişti: kalan kısım bu fiyattan yeni pozisyon
            d["q"], d["px"] = yeni, btc
        else:
            d["q"] = yeni
    else:                                           # açma / büyütme: ağırlıklı ortalama giriş
        yeni = q + dq
        d["px"] = (abs(q) * d["px"] + abs(dq) * btc) / abs(yeni)
        d["q"] = yeni
    d["ucret"] += abs(fark) * (taker + makas_bps / 2e4)
    d["islem"] = int(d.get("islem", 0)) + 1
    return True


def net_yon(pozlar: list[dict], mids: dict) -> float:
    """Açık pozisyonların net dolar yönü: Σ yön × kalan × fiyat (güncel fiyat yoksa son / giriş fiyatı)."""
    net = 0.0
    for p in pozlar:
        px = mids.get(p["varlik"]) or p.get("son_fiyat") or p.get("giris_fiyat") or 0.0
        net += (1 if p["yon"] == "long" else -1) * float(p.get("kalan") or 0.0) * float(px)
    return net


class KorunmaLab:
    def __init__(self, m):
        self.m = m
        self.d: dict | None = None
        self._seri_ts = 0.0

    def _maliyet(self) -> tuple[float, float]:
        try:
            kal = self.m.dolum.kal.d
            bps = kal.get("hl_makas_bps") or {}
            return float(kal["hl_taker_pct"]) / 100, float(bps.get("BTC", bps.get("varsayilan", 2.0)))
        except Exception:  # noqa: BLE001
            return 0.00045, 2.0

    async def tur(self):
        A = self.m.ayar
        if not A.get("kaldirac.korunma_lab"):
            return
        btc = await self.m.hl.mid("BTC")
        if not btc:
            return                                   # fiyat bayat: bu tur ölçülmez
        now = time.time()
        mod = self.m.kasa.mod("kaldirac")
        if self.d is None:
            k = self.m.db.meta(META)
            self.d = k if isinstance(k, dict) and "q" in k else bos_durum(mod, now)
        if self.d.get("mod") != mod:                 # sim <-> gerçek geçişi: ölçüm baştan
            self.d = bos_durum(mod, now)
        pozlar = self.m.db.q("SELECT varlik, yon, kalan, son_fiyat, giris_fiyat FROM pozisyon WHERE taraf='kaldirac'"
                             " AND defter='ana' AND durum='acik' AND gercek=?", (1 if mod == "gercek" else 0,))
        net = net_yon(pozlar, self.m.hl.mids or {})
        taker, bps = self._maliyet()
        fnd = float((self.m.hl_meta.get("BTC") or {}).get("funding") or 0)
        islem = adim(self.d, net, btc, now, float(A.get("kaldirac.korunma_lab_beta") or 1.0),
                     float(A.get("kaldirac.korunma_lab_esik_usd") or 11.0), taker, bps, fnd, bos=not pozlar)
        if islem or now - self._seri_ts >= SERI_SN:
            self._seri_ts = now
            self.m.db.meta_yaz(META, self.d)
            self.m.db.x("INSERT INTO korunma_lab(ts, mod, net_usd, poz_usd, btc, kz_usd, ucret_usd, fnd_usd, islem)"
                        " VALUES (?,?,?,?,?,?,?,?,?)",
                        (now, mod, net, self.d["q"] * btc, btc, kz(self.d, btc), self.d["ucret"], self.d["fnd"], self.d["islem"]))

    def ozet(self) -> dict | None:
        d = self.d
        if not d:
            return None
        btc = (self.m.hl.mids or {}).get("BTC") or d.get("px") or 0.0
        return {"mod": d["mod"], "poz_usd": d["q"] * btc, "kz_usd": kz(d, btc), "ucret_usd": d["ucret"], "fnd_usd": d["fnd"],
                "islem": d["islem"], "gun": (time.time() - d["bas_ts"]) / 86400}
