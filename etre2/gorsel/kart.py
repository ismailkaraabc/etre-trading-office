"""Telegram durum kartı (5 dk) ve gün sonu kartı — piksel sanat, panelle aynı dil.

24 Eki yeniden tasarım (panel sol ekranıyla aynı düzen): 1× = 600 px (gönderim 2× = 1200 px), üst şerit · canlı ofis bandı ·
SPOT ve KALDIRAÇ ALT ALTA tam genişlik bloklar: kasa şeridi (kasa, başlangıçtan %/$, grafik) · 8 ölçü ızgarası · açık işlemler
tablosu (ana para/teminat · değer/büyüklük · K/Z $ · %) + toplam satırı · son kapananlar tablosu. Gün sonunda tablolar yerine
günün özeti. Telefonda dikey okunur (eski iki dar sütunda tablo sığmıyordu)."""
from __future__ import annotations

import time
from datetime import datetime

from PIL import Image

from ..yardim import sayi, sure, usd, yuzde
from .pui import C, Tuval, baslik_seridi, renk_isaret

W, PAD = 600, 10
BW = W - 2 * PAD                                 # blok genişliği
IC = BW - 16                                     # blok içi genişlik
AY = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
ACIK_MAKS, KAPALI_MAKS = 10, 6
# tablo sütunlarının SAĞ kenarları (blok içi x'e göre): ana para · değer · K/Z $ · %
SUT_ACIK = (IC - 196, IC - 132, IC - 58, IC)
SUT_KAPALI = (IC - 132, IC - 58, IC)


def tarih(ts=None) -> str:
    d = datetime.fromtimestamp(ts or time.time())
    return f"{d.day} {AY[d.month-1]} {d.year} · {d:%H:%M}"


def _ayrac(t: Tuval, x, y, w, kalin=False):
    if kalin:
        t.d.rectangle([x, y, x + w - 1, y], fill=C["metin"])
        return
    for xx in range(x, x + w, 4):
        t.d.rectangle([xx, y, xx + 1, y], fill=C["kesik"])


def _yon(a: dict) -> str:
    return f"{'L' if a.get('yon') == 'long' else 'S'}{(a.get('kaldirac') or 1):.0f}x"


def _tablo_bas(t: Tuval, x, y, baslik, sutunlar, adlar, renk) -> int:
    t.piksel(x, y + 2, baslik, renk)
    for sx, ad in zip(sutunlar, adlar):
        t.yazi(x + sx, y + 1, ad, 10, C["soluk"], sag=True)
    return y + 14


def _blok(t: Tuval, x: int, y: int, d: dict, baslik: str, alt_baslik: str, renk, gun: dict | None) -> int:
    k, spot, su = d["kasa"], d["taraf"] == "spot", d.get("sol_usd") or 0
    y0 = y
    icer = t.baslik_bandi(x, y, BW, baslik, renk, sag="GERÇEK" if d["mod"] == "gercek" else "SİM",
                          sag_renk=C["sari"] if d["mod"] == "gercek" else C["beyaz"])
    bg = Tuval(10, 10).piksel(0, 0, baslik)                 # başlık genişliği (alt başlık yanına)
    t.yazi(x + 9 + bg + 10, y + 4, alt_baslik + (" · YENİ GİRİŞ DURDURULDU" if d.get("durdur") else ""), 10.5,
           C["eksi"] if d.get("durdur") else C["soluk"])
    x0, y = x + 8, icer + 2
    # ---- kasa şeridi: sol rakamlar, sağ grafik
    t.yazi(x0, y, f"KASA · {sayi(k['toplam'], 4)} SOL" if spot else f"KASA · ≈ {sayi(k['toplam'], 3)} SOL", 10.5, C["soluk"])
    t.sayi(x0, y + 13, usd(k["toplam_usd"]), 25, C["metin"])
    kz_usd = (k.get("kar_zarar") or 0) * (su if spot else 1)
    gx = t.yazi(x0, y + 44, yuzde(k["kar_zarar_pct"], 2), 12, renk_isaret(k["kar_zarar_pct"]), kalin=True)
    gx += t.yazi(x0 + gx, y + 44, " · ", 12, C["soluk"])
    gx += t.yazi(x0 + gx, y + 44, usd(kz_usd, True), 12, renk_isaret(kz_usd), kalin=True)
    t.yazi(x0 + gx + 6, y + 45, "başlangıçtan", 10.5, C["soluk"])
    seri = d.get("seri_tum") or d.get("seri") or []
    taban = (k.get("yatirilan") or 0) - (k.get("cekilen") or 0)
    gw = 300
    t.grafik(x0 + IC - gw, y, gw, 62, seri, renk, d.get("seri_birim", "USD"), taban=taban if taban > 0 else None)
    y += 70
    # ---- 8 ölçü (4 × 2)
    ao, b, s24 = d.get("acik_ozet") or {}, d.get("bugun") or {}, d.get("son24") or {}
    bugun_usd = (b.get("pnl") or 0) * (su if spot else 1)
    hucre = [
        ("Nakit", usd((k.get("nakit") or 0) * (su if spot else 1)), f"serbest {sayi(k.get('serbest') or 0, 2)} SOL" if spot else "serbest teminat", None),
        ("Açık değer" if spot else "Açık teminat", usd((k.get("acik_deger") or 0) * su if spot else ao.get("ana_usd") or 0),
         f"{ao.get('n', len(d['acik']))} işlem", None),
        ("Açık K/Z", usd(ao.get("pnl_usd") or 0, True), "gerçekleşmemiş", renk_isaret(ao.get("pnl_usd"))),
        ("Bugün", usd(bugun_usd, True), f"{b.get('acilan', 0)} açıldı · {b.get('n', 0) or 0} kapandı", renk_isaret(bugun_usd)),
        ("Yatırılan", usd((k.get("yatirilan") or 0) * (su if spot else 1)), f"{sayi(k.get('yatirilan') or 0, 2)} SOL" if spot else "dolar", None),
        ("İşlem başı", usd(k.get("islem_usd")), "tutar", None),
        ("Son 24 sa", f"{s24.get('n', 0)} işlem", f"kazanma %{100 * (s24.get('w') or 0) / s24['n']:.0f}" if s24.get("n") else "—", None),
        ("Oda", f"{d['oda']['n']}+{d['oda']['deneme']}/{d['oda']['max']}", f"aday {d['oda']['aday']}", None),
    ]
    hw, hh = IC // 4, 36
    t.d.rectangle([x0, y, x0 + IC - 1, y + 2 * hh - 1], fill=C["yuzey2"], outline=C["ince"], width=1)
    for i, (et, deger, alt, rk) in enumerate(hucre):
        cx, cy = x0 + (i % 4) * hw, y + (i // 4) * hh
        if i % 4:
            t.d.rectangle([cx, cy + 2, cx, cy + hh - 2], fill=C["kesik"])
        if i // 4:
            t.d.rectangle([cx + 2, cy, cx + hw - 2, cy], fill=C["kesik"])
        t.yazi(cx + 5, cy + 3, et, 9.5, C["soluk"], sigdir=hw - 8)
        t.yazi(cx + 5, cy + 13, deger, 12.5, rk or C["metin"], kalin=True, sigdir=hw - 8)
        t.yazi(cx + 5, cy + 26, alt, 9, C["soluk"], sigdir=hw - 8)
    y += 2 * hh + 8
    if gun is not None:
        return _gun_sonu(t, x0, y, gun, renk) + 8 - y0
    # ---- açık işlemler tablosu
    y = _tablo_bas(t, x0, y, f"AÇIK İŞLEMLER  {len(d['acik'])}", SUT_ACIK,
                   ("ana para" if spot else "teminat", "değer" if spot else "büyüklük", "K/Z $", "%"), renk)
    for i, a in enumerate(d["acik"][:ACIK_MAKS]):
        if i:
            _ayrac(t, x0, y, IC)
        yy = y + 3
        gx = t.yazi(x0, yy, a["sembol"] or "?", 12, C["metin"], kalin=True, sigdir=SUT_ACIK[0] - 120)
        if not spot:
            gx += 5 + t.rozet(x0 + gx + 5, yy, _yon(a), C["spot_a"] if a.get("yon") == "long" else (255, 217, 211))
        if a.get("deneme"):
            gx += 4 + t.rozet(x0 + gx + 4, yy, "D", (255, 224, 138))
        if a.get("ana_para"):
            t.rozet(x0 + gx + 4, yy, "AP", C["spot_a"])
        alt = (f"{a['trader']} · {sure(a['yas'])} · {sayi(a.get('x') or 1, 2)}x"
               + (f" · satılan {usd(a['gelen_usd'])}" if (a.get("gelen_usd") or 0) > 0.005 else "")) if spot else \
              (f"{a['trader']} · {sure(a['yas'])}" + (f" · liq %{a['liq_uzak'] * 100:.0f} uzak" if a.get("liq_uzak") is not None else ""))
        t.yazi(x0, yy + 15, alt, 9.5, C["soluk"], sigdir=SUT_ACIK[0] - 70)
        for sx, deger, rk in ((SUT_ACIK[0], usd(a.get("maliyet_usd") if spot else a.get("teminat")), C["metin"]),
                              (SUT_ACIK[1], usd(a.get("deger_usd") if spot else a.get("notional")), C["metin"]),
                              (SUT_ACIK[2], usd(a.get("pnl_usd"), True), renk_isaret(a.get("pnl_usd"))),
                              (SUT_ACIK[3], yuzde(a["sonuc"], 1), renk_isaret(a["sonuc"]))):
            t.yazi(x0 + sx, yy + 2, deger, 11.5, rk, kalin=True, sag=True)
        y += 30
    if len(d["acik"]) > ACIK_MAKS:
        t.yazi(x0, y + 2, f"+ {len(d['acik']) - ACIK_MAKS} işlem daha (toplama dahil)", 10, C["soluk"])
        y += 15
    if d["acik"]:
        _ayrac(t, x0, y, IC, kalin=True)
        yy = y + 5
        t.piksel(x0, yy + 2, f"TOPLAM {len(d['acik'])}", C["metin"])
        oran = (ao.get("pnl_usd") or 0) / ao["ana_usd"] if ao.get("ana_usd") else 0
        for sx, deger, rk in ((SUT_ACIK[0], usd(ao.get("ana_usd")), C["metin"]), (SUT_ACIK[1], usd(ao.get("deger_usd")), C["metin"]),
                              (SUT_ACIK[2], usd(ao.get("pnl_usd"), True), renk_isaret(ao.get("pnl_usd"))),
                              (SUT_ACIK[3], yuzde(oran, 1), renk_isaret(oran))):
            t.yazi(x0 + sx, yy, deger, 11.5, rk, kalin=True, sag=True)
        y += 22
    else:
        t.yazi(x0, y + 3, "Açık işlem yok — odadaki trader'ların ilk alımı bekleniyor.", 10.5, C["soluk"])
        y += 20
    # ---- son kapananlar tablosu
    y += 6
    y = _tablo_bas(t, x0, y, "SON KAPANAN", SUT_KAPALI, ("ana para", "K/Z $", "%"), renk)
    for i, c in enumerate(d["kapali"][:KAPALI_MAKS]):
        if i:
            _ayrac(t, x0, y, IC)
        yy = y + 3
        gx = t.yazi(x0, yy, c["sembol"] or "?", 11.5, C["metin"], kalin=True, sigdir=150)
        if not spot and c.get("yon"):
            gx += 5 + t.rozet(x0 + gx + 5, yy, _yon(c), C["spot_a"] if c.get("yon") == "long" else (255, 217, 211))
        t.yazi(x0 + max(gx + 10, 150), yy + 1, f"{c['neden']} · {sure(c['sure'])} · {c['trader']}", 9.5, C["soluk"],
               sigdir=SUT_KAPALI[0] - 70 - max(gx + 10, 150))
        for sx, deger, rk in ((SUT_KAPALI[0], usd(c.get("maliyet_usd")), C["metin"]),
                              (SUT_KAPALI[1], usd(c["pnl_usd"], True), renk_isaret(c["pnl_usd"])),
                              (SUT_KAPALI[2], yuzde(c["sonuc"], 1), renk_isaret(c["sonuc"]))):
            t.yazi(x0 + sx, yy, deger, 11.5, rk, kalin=True, sag=True)
        y += 19
    if not d["kapali"]:
        t.yazi(x0, y + 3, "Henüz kapanan işlem yok.", 10.5, C["soluk"])
        y += 20
    return y + 8 - y0


def _gun_sonu(t: Tuval, x, y, g: dict, renk) -> int:
    t.piksel(x, y, "BUGÜNÜN ÖZETİ", renk)
    y += 12
    t.d.rectangle([x, y, x + IC - 1, y + 40], fill=C["yuzey2"], outline=C["ince"], width=1)
    t.yazi(x + 6, y + 4, "Gerçekleşen kâr/zarar", 10.5, C["soluk"])
    t.sayi(x + 6, y + 17, usd(g["pnl_usd"], True), 17, renk_isaret(g["pnl_usd"]))
    oran = (g["kazanan"] / g["n"]) if g["n"] else 0
    t.yazi(x + IC - 6, y + 6, f"{g['acilan']} açıldı · {g['n']} kapandı", 11, C["metin"], sag=True)
    t.yazi(x + IC - 6, y + 22, f"kazanma %{oran * 100:.0f}", 11, C["soluk"], sag=True)
    y += 48
    for et, lst in (("EN İYİ", g["en_iyi"]), ("EN KÖTÜ", g["en_kotu"])):
        if not lst:
            continue
        y = _tablo_bas(t, x, y, et, SUT_KAPALI, ("ana para", "K/Z $", "%"), C["soluk"])
        for i, c in enumerate(lst):
            if i:
                _ayrac(t, x, y, IC)
            yy = y + 3
            t.yazi(x, yy, c["sembol"] or "?", 11.5, C["metin"], kalin=True, sigdir=140)
            t.yazi(x + 150, yy + 1, f"{c['neden']} · {c['trader']}", 9.5, C["soluk"], sigdir=SUT_KAPALI[0] - 220)
            for sx, deger, rk in ((SUT_KAPALI[0], usd(c.get("maliyet_usd")), C["metin"]),
                                  (SUT_KAPALI[1], usd(c["pnl_usd"], True), renk_isaret(c["pnl_usd"])),
                                  (SUT_KAPALI[2], yuzde(c["sonuc"], 1), renk_isaret(c["sonuc"]))):
                t.yazi(x + sx, yy, deger, 11.5, rk, kalin=True, sag=True)
            y += 19
        y += 6
    if not g["n"]:
        t.yazi(x, y + 3, "Bugün kapanan işlem olmadı.", 10.5, C["soluk"])
        y += 20
    return y


def ciz_kart(veri: dict, etiket: str = "canlı durum", gun: dict | None = None, bant: Image.Image | None = None) -> bytes:
    """veri = durum.tum(m); gun = {'spot': gun_ozeti, 'kaldirac': gun_ozeti}; bant = canlı ofis görüntüsü (1×)."""
    t = Tuval(W, 3000)
    y = baslik_seridi(t, tarih(veri.get("ts")), f"SOL {usd(veri.get('sol_usd'))} · {etiket}")
    if bant is not None:
        y += 8
        bw, bh = W - 2 * PAD, min(bant.height, 130)
        kes = bant.crop(((bant.width - bw) // 2, (bant.height - bh) // 2, (bant.width - bw) // 2 + bw,
                         (bant.height - bh) // 2 + bh))
        t.kutu(PAD, y, bw + 4, bh + 4)
        t.yapistir(kes, (PAD + 2, y + 2))
        y += bh + 4
    y += 10
    for d, ad, alt, rk, g in ((veri["spot"], "SPOT", "meme token · Solana", C["spot"], (gun or {}).get("spot")),
                              (veri["kaldirac"], "KALDIRAÇ", "Hyperliquid perps", C["kal"], (gun or {}).get("kaldirac"))):
        olc = Tuval(W, 3000)                      # önce ölç, sonra kutuyu tam boyda çiz
        h = _blok(olc, PAD, 0, d, ad, alt, rk, g)
        t.kutu(PAD, y, BW, h)
        _blok(t, PAD, y, d, ad, alt, rk, g)
        y += h + 12
    t.d.rectangle([PAD, y, W - PAD - 1, y], fill=C["ince"])
    t.piksel(PAD, y + 7, "ETRE V2 · TRADING OFFICE", C["soluk"])
    t.yazi(W - PAD, y + 5, "günün özeti 23:55" if gun else "her 5 dakikada bir · tutarlar dolar, SOL karşılığıyla", 11,
           C["soluk"], sag=True)
    return t.bitir(y + 22)
