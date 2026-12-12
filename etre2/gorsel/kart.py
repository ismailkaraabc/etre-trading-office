"""Telegram durum kartı (5 dk) ve gün sonu kartı — BİLANÇO tasarımı, telefonda okunur ve kısa (11 Kas, 2. sürüm).

640 px (2x = 1280 px), en küçük metin 12,5 px, oran ~1:2. Sıra: logo · saat · SOL · mod ▸ tek sıra özet (toplam varlık ·
bugün · işlem sonucu · SOL fiyat etkisi; spot kasası USDC ise 4. hücre nakit — birim kasa.birim'den) ▸ SPOT ve KALDIRAÇ alt alta: başlıkta kasa ve yatırılana göre yüzde, tek satır
bilanço, en başından bu yana kasa eğrisi (yatırılanın üstü yeşil, altı kırmızı, uçta yüzde), açık işlemler (en çok 6, en büyük
K/Z önce; token + yatırılan → içeride + K/Z + %, altında süre · katsayı ve durum: ana para alındı, kademe, kısmi satış…),
son 5 kapanan. Gün sonunda açıklar yerine günün en iyi / en kötü kapanışları.
"""
from __future__ import annotations

import time
from datetime import datetime

from ..yardim import sayi, sure
from .bilanco import OLCEK, ARTI, CIZGI, EKSI, GRAFIT, KAGIT, KAL, KURSUN, MUREKKEP, SATIR, SILIK, SPOT, VURGU, Kagit, renk_isaret

AY = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]
W, PAD = 640, 24
IC = W - 2 * PAD
SAG = W - PAD
ACIK_N, KAPALI_N = 6, 5          # 17 Kas (kullanıcı): Telegram kartında son 5 kapanan
X_DEGER, X_KZ = SAG - 196, SAG - 74          # sütun sağ kenarları: yatırılan → içeride · K/Z $ · %


def tarih(ts=None) -> str:
    d = datetime.fromtimestamp(ts or time.time())
    return f"{d.day} {AY[d.month-1]} {d.year} · {d:%H:%M}"


def _gun(ts) -> str:
    d = datetime.fromtimestamp(ts)
    return f"{d.day} {AY[d.month-1]}"


def n2(x, d: int = 2) -> str:
    return "—" if x is None else sayi(x, d)


def ns(x, d: int = 2) -> str:
    if x is None:
        return "—"
    return ("+" if x > 1e-9 else "") + sayi(x, d)


def pct(x, d: int = 1) -> str:
    """Türkçe yüzde: +%3,2 / −%9,6."""
    if x is None:
        return "—"
    v = x * 100
    return ("+" if v > 1e-9 else "−" if v < -1e-9 else "") + "%" + sayi(abs(v), d)


def _birim(T: dict) -> str:
    """Spot kasasının hesap birimi (SOL | USDC); eski veride yoksa SOL."""
    return str((T.get("kasa") or {}).get("birim") or (T.get("ayrim") or {}).get("birim") or "SOL").upper()


def _hucreler(veri: dict, kisa: bool = False) -> list:
    """Özet hücreleri (durum.genel_ozet'ten): (başlık, ek, büyük rakam, renk değeri, [(ad, orta, değer, renk değeri)])."""
    G = veri.get("genel")
    if not G:
        return []
    A, C, D = G["acik"], G["kapanan"], G["sol"]
    gercek = any(veri[t].get("mod") == "gercek" for t in ("spot", "kaldirac"))
    hucre = [
        ("Toplam varlık", "", n2(G["toplam_usd"]), None,
         [("Yatırılan", "gerçek" if gercek else "simülasyon", n2(G["yatirilan_usd"]), None),
          ("Fark", pct(G.get("degisim_pct"), 2) if G.get("degisim_pct") is not None else "", ns(G["degisim_usd"]), G["degisim_usd"])]),
        ("Açık · K/Z" if kisa else "Açık işlemler · K/Z", "adet · içeride" if kisa else "", ns(A["kz_usd"]), A["kz_usd"],
         [("Spot", f"{A['spot']['n']} · {n2(A['spot']['deger_usd'], 0 if kisa else 2)} $" + ("" if kisa else " içeride"),
           ns(A["spot"]["kz_usd"]), A["spot"]["kz_usd"]),
          ("Kaldıraç", f"{A['kaldirac']['n']} · {n2(A['kaldirac']['teminat_usd'], 0 if kisa else 2)} $" + ("" if kisa else " teminat"),
           ns(A["kaldirac"]["kz_usd"]),
           A["kaldirac"]["kz_usd"])]),
        ("Kapanan · K/Z" if kisa else "Kapanan işlemler · K/Z", "kârlı/adet" if kisa else "", ns(C["kz_usd"]), C["kz_usd"],
         [("Spot", _kar(C["spot"], kisa, sade=True), ns(C["spot"]["kz_usd"]), C["spot"]["kz_usd"]),
          ("Kaldıraç", _kar(C["kaldirac"], kisa, sade=True), ns(C["kaldirac"]["kz_usd"]),
           C["kaldirac"]["kz_usd"])]),
        ("SOL fiyat etkisi", "", ns(D["etki_usd"]), D["etki_usd"],
         [("SOL", "", f"{n2(D.get('bas'))} → {n2(D.get('simdi'))}", None),
          ("Zincir farkı", "" if kisa else "kira · gaz", ns(D.get("zincir_farki_usd") or 0), D.get("zincir_farki_usd") or 0)]),
    ]
    for ad, G2 in (("Bugün", G["bugun"]), ("Son 7 gün", G["hafta"])):
        hucre.append((ad, _kar(G2, kisa, "kapanış"), ns(G2["kz_usd"]), G2["kz_usd"],
                      [("Spot", "", ns(G2["spot"]), G2["spot"]), ("Kaldıraç", "", ns(G2["kaldirac"]), G2["kaldirac"])]))
    return hucre


def _kar(D: dict, kisa: bool, ad: str = "", sade: bool = False) -> str:
    """'11 kapanış · 6 kârlı' / pano dar hücrede '6/11 kârlı' (sade: '6/11', başlıkta 'kârlı/adet')."""
    if kisa and sade:
        return f"{D['kazanan']}/{D['n']}"
    return f"{D['kazanan']}/{D['n']} kârlı" if kisa else f"{D['n']}{' ' + ad if ad else ''} · {D['kazanan']} kârlı"


def _ozet(k: Kagit, y: float, veri: dict) -> float:
    """17 Kas (kullanıcı): 3×2 özet — toplam varlık · açık işlemler · kapanan işlemler · SOL etkisi · bugün · son 7 gün.
    Her hücrede büyük rakam + iki hizalı satır (ad · ayrıntı · değer). Rakamlar durum.genel_ozet'ten (panel bandıyla aynı)."""
    hucre = _hucreler(veri)
    if not hucre:
        return _ozet_eski(k, y, veri)
    return _hucre_izgara(k, y, hucre, 2, PAD, SAG)


def _hucre_izgara(k: Kagit, y: float, hucre: list, sutun: int, sol: float, sag: float, sh: float = 108) -> float:
    """17 Kas: özet hücrelerini `sutun` sütunlu ızgaraya çizer (dikey kart 2, yatay pano 6)."""
    gw = (sag - sol) / sutun
    satir_n = (len(hucre) + sutun - 1) // sutun
    for i, (et, ek, d, kz, satirlar) in enumerate(hucre):
        su_, sat = i % sutun, i // sutun
        x0 = sol + su_ * gw + (16 if su_ else 0)
        x1 = sol + (su_ + 1) * gw - (0 if su_ == sutun - 1 else 16)
        yy = y + sat * sh
        w = k.yazi(x0, yy + 12, et, 12.5, GRAFIT)
        if ek:
            k.yazi(x0 + w + 8, yy + 13, ek, 11, KURSUN, mono=True, genislik=x1 - x0 - w - 8)
        dw = k.yazi(x0, yy + 30, d, 22, MUREKKEP if kz is None else renk_isaret(kz), kalin=500, aralik=-0.03)
        k.yazi(x0 + dw + 3, yy + 37, "$", 13, KURSUN)
        for j, (sa, orta, deger, sk) in enumerate(satirlar):
            sy = yy + 64 + j * 18
            aw = k.yazi(x0, sy, sa, 12, GRAFIT, kalin=500)
            dgw = k.olc(deger, 12.5, 500, mono=True) if deger else 0
            if orta:
                k.yazi(x0 + aw + 6, sy + 0.5, orta, 11.5, KURSUN, mono=True, genislik=max(10, x1 - x0 - aw - dgw - 14))
            if deger:
                k.yazi(x1, sy, deger, 12.5, MUREKKEP if sk is None else renk_isaret(sk), mono=True, sag=True, kalin=500)
        if su_:
            k.dikey(sol + su_ * gw, yy + 8, yy + sh - 8)
        if sat < satir_n - 1:
            k.cizgi(sol, sag, yy + sh, SATIR)
    y += satir_n * sh
    k.cizgi(sol, sag, y)
    return y


def _ozet_eski(k: Kagit, y: float, veri: dict) -> float:
    S, K = veri["spot"], veri["kaldirac"]
    usdc = _birim(S) == "USDC"
    # spot tutarını $'a çeviren fiyat: SOL kasada SOL fiyatı, USDC kasada 1 (veri["sol_usd"] her zaman gerçek SOL fiyatıdır)
    su = 1.0 if usdc else (veri.get("sol_usd") or S.get("sol_usd") or 0)
    AS, AK = S.get("ayrim") or {}, K.get("ayrim") or {}
    top = S["kasa"]["toplam_usd"] + K["kasa"]["toplam_usd"]
    yat = (AS.get("net_yatirilan_usd") or 0) + (AK.get("net_yatirilan_usd") or 0)
    islem = (AS.get("islem_kari_usd") or 0) + (AK.get("islem_kari_usd") or 0)
    solet = AS.get("sol_etkisi_usd") or 0
    bS, bK = S.get("bugun") or {}, K.get("bugun") or {}
    bugun = (bS.get("pnl") or 0) * su + (bK.get("pnl") or 0)
    bn, bw = (bS.get("n") or 0) + (bK.get("n") or 0), (bS.get("kazanan") or 0) + (bK.get("kazanan") or 0)
    hucre = [("Toplam varlık", n2(top), MUREKKEP, f"yatırılan {n2(yat, 0)}"),
             ("Bugün", ns(bugun), renk_isaret(bugun), f"{bw}/{bn} kârlı"),
             ("İşlem sonucu", ns(islem), renk_isaret(islem), f"S {ns(AS.get('islem_kari_usd'), 1)} · K {ns(AK.get('islem_kari_usd'), 1)}"),
             ("SOL etkisi", ns(solet), renk_isaret(solet), f"SOL {n2(AS.get('sol_usd_bas'), 0)} → {n2(su, 0)}")]
    if usdc:                                   # USDC kasada SOL fiyat etkisi yok: yerine işlemde olmayan para
        ns_, nk_ = S["kasa"].get("nakit") or 0, K["kasa"].get("nakit") or 0
        hucre[3] = ("Nakit", n2(ns_ + nk_), MUREKKEP, f"S {n2(ns_, 0)} · K {n2(nk_, 0)}")
    gw = IC / 4
    for i, (et, d, rk, alt) in enumerate(hucre):
        x = PAD + i * gw + (12 if i else 0)
        k.yazi(x, y + 12, et, 12.5, GRAFIT)
        w = k.yazi(x, y + 30, d, 22, rk, kalin=500, aralik=-0.03)
        k.yazi(x + w + 3, y + 37, "$", 13, KURSUN)
        k.yazi(x, y + 62, alt, 11.5, KURSUN, mono=True, genislik=gw - 16)
        if i:
            k.dikey(PAD + i * gw, y + 8, y + 82)
    k.cizgi(PAD, SAG, y + 90)
    return y + 90


def _bolum_bas(k: Kagit, y: float, sol: str, deger_bas: str, ek: str = "", ek_renk=GRAFIT) -> float:
    """Bölüm başlığı + sütun başlıkları (yatırılan → içeride / geri · K/Z $ · %)."""
    w = k.yazi(PAD, y, sol, 14.5, kalin=600)
    if ek:
        k.yazi(PAD + w + 8, y + 2, ek, 13, ek_renk, mono=True, kalin=500)
    k.yazi(X_DEGER, y + 3, deger_bas, 11.5, GRAFIT, sag=True)
    k.yazi(X_KZ, y + 3, "K/Z $", 11.5, GRAFIT, sag=True)
    k.yazi(SAG, y + 3, "%", 11.5, GRAFIT, sag=True)
    k.cizgi(PAD, SAG, y + 24, MUREKKEP)
    return y + 25


def _etiketler(k: Kagit, x: float, y: float, etiket: list[str]) -> None:
    for e in etiket:
        ew = k.olc(e, 12, 500) + 12
        if x + ew > SAG:
            break
        k.kare(x, y, ew, 19, SATIR, 0)
        k.yazi(x + 6, y + 2.5, e, 12, MUREKKEP, kalin=500)
        x += ew + 5


def _satir(k: Kagit, y: float, ad: str, yon: str | None, deger: str, kz: float | None, yz: str, alt: str,
           etiket: list[str] | None = None) -> float:
    """İşlem satırı: üstte token · yatırılan → içeride/geri · K/Z $ · %, altta küçük ayrıntı (+ durum etiketleri)."""
    y += 8
    w = k.yazi(PAD, y, ad, 15, kalin=500, genislik=150)
    if yon:
        k.yazi(PAD + w + 6, y + 3, yon.upper(), 10.5, EKSI if yon == "short" else ARTI, mono=True, kalin=500)
    rk = renk_isaret(kz)
    k.yazi(X_DEGER, y + 1, deger, 13, MUREKKEP, mono=True, sag=True)
    k.yazi(X_KZ, y + 1, ns(kz), 13.5, rk, mono=True, sag=True, kalin=500)
    k.yazi(SAG, y + 1, yz, 13.5, rk, mono=True, sag=True)
    y += 22
    aw = k.yazi(PAD, y, alt, 12, KURSUN, mono=True, genislik=IC * 0.55)
    if etiket:
        _etiketler(k, PAD + aw + 10, y - 2, etiket)
    y += 22
    k.cizgi(PAD, SAG, y, SATIR)
    return y


def _taraf(k: Kagit, y: float, T: dict, t: str, su: float, gun: dict | None) -> float:
    spot = t == "spot"
    kas, A = T["kasa"], T.get("ayrim") or {}
    y += 22
    k.kare(PAD, y + 6, 11, 11, SPOT if spot else KAL, 2)
    k.yazi(PAD + 19, y, "Spot" if spot else "Kaldıraç", 19, kalin=600, aralik=-0.015)
    ek = ("GERÇEK" if T.get("mod") == "gercek" else "") + (" · girişler durdu" if T.get("durdur") else "")
    if ek.strip(" ·"):
        k.yazi(PAD + 19 + k.olc("Kaldıraç", 19, 600) + 10, y + 5, ek.strip(" ·"), 12, EKSI if T.get("durdur") else MUREKKEP, mono=True)
    kw = k.yazi(SAG, y - 6, f"{n2(kas['toplam_usd'])} $", 28, kalin=500, sag=True, aralik=-0.04)
    sol_kasa = spot and _birim(T) == "SOL"
    yuz = pct(kas.get("kar_zarar_pct"), 2) + (" SOL" if sol_kasa else "")
    k.yazi(SAG - kw - 12, y + 6, yuz, 13.5, renk_isaret(kas.get("kar_zarar_pct")), mono=True, sag=True, kalin=500)
    y += 36
    if spot and not sol_kasa:                  # USDC kasa: SOL etkisi satırı yok, nakit ve içerideki değer $
        bil = (f"yatırılan {n2(A.get('net_yatirilan_usd'))} · işlem {ns(A.get('islem_kari_usd'))} · nakit {n2(kas.get('nakit'))}"
               f" · içeride {n2(kas.get('acik_deger'))} · USDC")
    elif spot:
        bil = (f"yatırılan {n2(A.get('net_yatirilan_usd'))} · işlem {ns(A.get('islem_kari_usd'))} · SOL etkisi "
               f"{ns(A.get('sol_etkisi_usd'))}"
               + (f" · zincir {ns(A.get('zincir_farki_usd'))}" if abs(A.get("zincir_farki_usd") or 0) >= 0.005 else "")
               + f" · nakit {n2(kas.get('nakit'), 4)} SOL")
    else:
        uz = sum(1 for a in T["acik"] if a.get("yon") == "long")
        bil = (f"yatırılan {n2(A.get('net_yatirilan_usd'))} · işlem {ns(A.get('islem_kari_usd'))} · serbest {n2(kas.get('nakit'))}"
               f" · {uz} long {len(T['acik']) - uz} short")
    k.yazi(PAD, y, bil, 12.5, GRAFIT, mono=True, genislik=IC)
    y += 26
    # kasa eğrisi: en başından bu yana, yatırılana göre yeşil / kırmızı
    seri = T.get("seri_tum") or []
    taban = T.get("seri_taban") or A.get("net_yatirilan_usd")        # 8 Ara: eğri $, yalnız kapanan işlemler
    if len(seri) > 1:
        sonuc = k.egri(PAD, y, IC - 8, 78, seri, taban)
        if sonuc and taban:
            sx, sy, srk = sonuc
            etk = pct(seri[-1][1] / taban - 1, 2)           # 8 Ara: eğrinin kendi sonu (kapanan işlemler)
            ew = k.olc(etk, 13, 500, mono=True)
            ly = sy - 26 if sy - y > 30 else sy + 8
            k.kare(sx - ew - 14, ly, ew + 8, 19, KAGIT)
            k.yazi(sx - 10, ly + 2, etk, 13, srk, mono=True, sag=True, kalin=500)
        y += 84
        v = [p[1] for p in seri]
        yzf = (lambda z: pct(z / taban - 1, 1)) if taban else (lambda z: n2(z))
        k.yazi(PAD, y, _gun(seri[0][0]), 12, KURSUN, mono=True)
        k.yazi(PAD + IC / 2, y, f"en düşük {yzf(min(v))} · en yüksek {yzf(max(v))}", 12, KURSUN, mono=True, orta=True)
        k.yazi(SAG, y, "şimdi", 12, KURSUN, mono=True, sag=True)
        y += 24

    if gun is None:
        L = sorted(T["acik"], key=lambda a: -abs(a.get("pnl_usd") or 0))
        kz = sum(a.get("pnl_usd") or 0 for a in L)
        y += 8
        y = _bolum_bas(k, y, f"Açık işlemler · {len(L)}", "yatırılan → içeride")
        if not L:
            k.yazi(PAD, y + 10, "Açık işlem yok", 13.5, KURSUN)
            y += 36
        for a in sorted(L[:ACIK_N], key=lambda a: -(a.get("pnl_usd") or 0)):
            h = a.get("h") or {}
            geri = h.get("geri_usd") or 0
            deger = f"{n2(h.get('yatirilan_usd'))} → {n2(h.get('ic_usd'))}"
            alt = f"{sure(a.get('yas'))} · " + (f"{n2(a.get('x'), 2)}x" if spot else f"{n2(a.get('kaldirac') or 1, 0)}x ${n2(a.get('notional'), 0)}") \
                + (f" · geri {n2(geri)}" if geri else "")
            y = _satir(k, y, a.get("sembol") or "?", None if spot else a.get("yon"), deger, a.get("pnl_usd"), pct(a.get("sonuc")),
                       alt, a.get("etiket"))
        if len(L) > ACIK_N:
            y += 8
            k.yazi(PAD, y, f"+{len(L) - ACIK_N} işlem daha · toplama dahil · tamamı panelde", 12.5, KURSUN)
            y += 20
        if L:
            y += 8
            k.yazi(PAD, y, "Toplam", 13.5, kalin=500)
            top = f"{n2(sum((a.get('h') or {}).get('yatirilan_usd') or 0 for a in L))} → {n2(sum((a.get('h') or {}).get('ic_usd') or 0 for a in L))}"
            k.yazi(X_DEGER, y + 1, top, 13, MUREKKEP, mono=True, sag=True, kalin=500)
            k.yazi(X_KZ, y + 1, ns(kz), 13.5, renk_isaret(kz), mono=True, sag=True, kalin=500)
            y += 24
    if gun is not None:
        C = (gun.get("en_iyi") or []) + (gun.get("en_kotu") or [])
        net = gun.get("pnl_usd") or 0
        bas = f"Bugün · {gun.get('kazanan', 0)}/{gun.get('n', 0)} kârlı"
        C = C[:6]
    else:
        C = (T.get("kapali") or [])[:KAPALI_N]
        net = sum(a.get("pnl_usd") or 0 for a in C)
        bas = f"Kapananlar · son {len(C)}"
    y += 14
    y = _bolum_bas(k, y, bas, "yatırılan → geri", f"net {ns(net)} $" if C else "", renk_isaret(net))
    if not C:
        k.yazi(PAD, y + 10, "Kapanan işlem yok", 13.5, KURSUN)
        y += 36
    for a in C:
        h = a.get("h") or {}
        deger = f"{n2(h.get('yatirilan_usd', a.get('maliyet_usd')))} → {n2(h.get('geri_usd'))}"
        alt = f"{a.get('neden') or ''} · {sure(a.get('sure'))}"
        y = _satir(k, y, a.get("sembol") or "?", None if spot else a.get("yon"), deger, a.get("pnl_usd"), pct(a.get("sonuc")), alt)
    y += 14
    k.cizgi(PAD, SAG, y, CIZGI)
    return y


def ciz_kart_dikey(veri: dict, etiket: str = "canlı durum", gun: dict | None = None) -> bytes:
    """Eski dikey kart (640 px). veri = durum.tum(m); gun = {'spot': gun_ozeti, 'kaldirac': gun_ozeti} (gün sonu kartı)."""
    k = Kagit(W, 3600)
    su = veri.get("sol_usd") or 0
    mod = "GERÇEK" if any(veri[t].get("mod") == "gercek" for t in ("spot", "kaldirac")) else "SİM"
    y = 22
    k.logo(PAD, y, 24)
    k.yazi(PAD + 100, y + 3, "gün sonu" if gun else "durum", 14, GRAFIT)
    # SOL fiyatı yalnız spot kasası SOL tutulurken sonucu etkiler; USDC kasada başlıkta gösterilmez
    sol_fiyat = f" · SOL {n2(su)}" if _birim(veri["spot"]) == "SOL" else ""
    k.yazi(SAG, y + 4, f"{tarih(veri.get('ts'))}{sol_fiyat} · {mod}", 12.5, GRAFIT, mono=True, sag=True)
    y += 40
    k.cizgi(PAD, SAG, y, MUREKKEP)
    y = _ozet(k, y, veri)
    for t in ("spot", "kaldirac"):
        y = _taraf(k, y, veri[t], t, su, (gun or {}).get(t) if gun else None)
    y += 14
    k.yazi(PAD, y, "K/Z = geri alınan + içeride − yatırılan − ücret · tutarlar $", 11.5, SILIK, mono=True)
    k.yazi(SAG, y, "günün özeti" if gun else "5 dk'da bir", 11.5, SILIK, mono=True, sag=True)
    return k.bitir(y + 28)


PANO_W = 2 * W        # 17 Kas: yatay pano 1280 px (2x çıktı 2560 px)
TOPLAM_H = 178        # 20 Kas: toplam kasa eğrisi bölümünün yüksekliği


def _toplam_egri(k: Kagit, y: float, veri: dict, seri: list, sol: float, sag: float) -> float:
    """20 Kas (kullanıcı: "tüm kasam ne yapıyor"): iki masanın $ toplamı, en başından (gerçeğe geçiş) bu yana; yatırılanın üstü
    yeşil, altı kırmızı. Uç canlı toplamla biter (son seri kaydı birkaç dakika geride kalabilir)."""
    G = veri.get("genel") or {}
    top, yat = float(G.get("toplam_usd") or 0), float(G.get("yatirilan_usd") or 0)
    # 8 Ara: eğri yalnız kapanan işlemler (+ SOL fiyatı); son nokta sunucuda 'şimdi', canlı toplam eklenmez
    ikisi = all(veri[t].get("mod") == "gercek" for t in ("spot", "kaldirac"))
    y += 20
    k.yazi(sol, y, "Toplam kasa", 17, kalin=600, aralik=-0.015)
    k.yazi(sol + k.olc("Toplam kasa", 17, 600) + 12, y + 4,
           f"spot + kaldıraç · $ · eğri: kapanan işlemler · {'gerçeğe geçişten beri' if ikisi else 'dönem başından beri'}", 12, GRAFIT, mono=True)
    fark = top - yat
    fw = k.yazi(sag, y + 1, f"{ns(fark)} $ · {pct(G.get('degisim_pct'), 2)}", 14, renk_isaret(fark), mono=True, sag=True, kalin=500)
    k.yazi(sag - fw - 14, y - 3, f"{n2(top)} $", 20, kalin=500, sag=True, aralik=-0.03)
    y += 34
    w = sag - sol
    sonuc = k.egri(sol, y, w - 8, 96, seri, yat or None)
    if sonuc and yat:
        sx, sy, srk = sonuc
        etk = pct(seri[-1][1] / yat - 1, 2)
        ew = k.olc(etk, 13, 500, mono=True)
        ly = sy - 26 if sy - y > 30 else sy + 8
        k.kare(sx - ew - 14, ly, ew + 8, 19, KAGIT)
        k.yazi(sx - 10, ly + 2, etk, 13, srk, mono=True, sag=True, kalin=500)
    y += 102
    v = [p[1] for p in seri]
    k.yazi(sol, y, _gun(seri[0][0]), 12, KURSUN, mono=True)
    k.yazi(sol + w / 2, y, f"yatırılan {n2(yat)} · en düşük {n2(min(v))} · en yüksek {n2(max(v))}", 12, KURSUN, mono=True, orta=True)
    k.yazi(sag, y, "şimdi", 12, KURSUN, mono=True, sag=True)
    y += 22
    k.cizgi(sol, sag, y, CIZGI)
    return y


def _cepler(k: Kagit, y: float, veri: dict, sol: float, sag: float) -> float:
    """28 Kas: cepler şeridi — spot çekirdek / koşucu, kaldıraç çekirdek / bant. Kare dolu = dönem anahtarı açık."""
    C, KC = veri.get("cep") or {}, veri.get("kal_cep") or {}
    H = []
    if C.get("aktif"):
        c, q = C.get("cekirdek") or {}, C.get("kosucu") or {}
        b = q.get("butce") or {}
        H.append(("Spot · çekirdek", bool(c.get("anahtar")), "tam boy" if c.get("anahtar") else f"boy × {n2(c.get('kat') or 0.5)}"))
        H.append(("Spot · koşucu", bool(q.get("anahtar")), f"{'açık' if q.get('anahtar') else 'tohum'} · {b.get('acik', 0)} açık · net {ns(b.get('net') or 0, 3)}"))
    if KC.get("aktif"):
        c, q = KC.get("cekirdek") or {}, KC.get("bant") or {}
        b = q.get("butce") or {}
        H.append(("Kaldıraç · çekirdek", bool(c.get("anahtar")), f"en çok {c.get('poz_siniri', '—')} poz · tek yön {c.get('net_siniri', '—')}"))
        H.append(("Kaldıraç · bant", bool(q.get("anahtar")), f"{b.get('acik', 0)} açık · net {ns(b.get('net') or 0)} $" if q.get("anahtar") else "kapalı · gölgede"))
    if not H:
        return y
    gen = (sag - sol) / len(H)
    for i, (ad, acik, alt) in enumerate(H):
        x = sol + i * gen
        k.kare(x, y + 17, 9, 9, VURGU if acik else SILIK)
        if not acik:
            k.kare(x + 1, y + 18, 7, 7, KAGIT)
        k.yazi(x + 17, y + 12, ad, 13, MUREKKEP, kalin=500)
        k.yazi(x + 17, y + 31, k.sigdir(alt, gen - 30, 11.5, mono=True), 11.5, KURSUN, mono=True)
    y += 58
    k.cizgi(sol, sag, y, CIZGI)
    return y


def ciz_kart(veri: dict, etiket: str = "canlı durum", gun: dict | None = None) -> bytes:
    """17 Kas (kullanıcı: "görsel çok ince uzun ve küçük kalıyor"): YATAY PANO. Üstte 6 hücreli özet tek sırada; altında Spot ve
    Kaldıraç sütunları yan yana (her biri dikey kartın bölümüyle aynı çizim). 640×~1800 yerine ~1280×~1000: masaüstü Telegram'da
    tıklayınca tam ekran ve keskin açılır. `genel` yoksa eski dikey kart."""
    hucre = _hucreler(veri, kisa=True)
    if not hucre:
        return ciz_kart_dikey(veri, etiket, gun)
    su = veri.get("sol_usd") or 0
    sutunlar = []
    for t in ("spot", "kaldirac"):
        kk = Kagit(W, 2600)
        yy = _taraf(kk, 0, veri[t], t, su, (gun or {}).get(t) if gun else None)
        sutunlar.append((kk.im, yy))
    h = max(yy for _, yy in sutunlar)
    sag = PANO_W - PAD
    G = veri.get("genel") or {}
    tseri = list(G.get("seri") or [])
    th = TOPLAM_H if len(tseri) > 1 else 0
    k = Kagit(PANO_W, int(62 + 108 + 60 + th + h + 80))
    mod = "GERÇEK" if any(veri[t].get("mod") == "gercek" for t in ("spot", "kaldirac")) else "SİM"
    y = 22
    k.logo(PAD, y, 24)
    k.yazi(PAD + 100, y + 3, "gün sonu" if gun else "durum", 14, GRAFIT)
    sol_fiyat = f" · SOL {n2(su)}" if _birim(veri["spot"]) == "SOL" else ""
    k.yazi(sag, y + 4, f"{tarih(veri.get('ts'))}{sol_fiyat} · {mod}", 12.5, GRAFIT, mono=True, sag=True)
    y += 40
    k.cizgi(PAD, sag, y, MUREKKEP)
    y = _hucre_izgara(k, y, hucre, 6, PAD, sag)
    y = _cepler(k, y, veri, PAD, sag)
    if th:
        y = _toplam_egri(k, y, veri, tseri, PAD, sag)
    for i, (im, yy) in enumerate(sutunlar):
        k.im.paste(im.crop((0, 0, W * OLCEK, int(yy * OLCEK))), (i * W * OLCEK, int(y * OLCEK)))
    k.dikey(W, y + 18, y + h)
    y += h + 14
    k.yazi(PAD, y, "K/Z = geri alınan + içeride − yatırılan − ücret · tutarlar $", 11.5, SILIK, mono=True)
    k.yazi(sag, y, "günün özeti" if gun else "5 dk'da bir", 11.5, SILIK, mono=True, sag=True)
    return k.bitir(y + 28)
