"""Telegram durum kartı — TELEFON biçimi (28 Kas; kullanıcı: "kart daha dar olsun, telefonda görünmüyor"; sonra: "spotta açık
tüm işlemler görünsün, kaldıraç sığdığı kadar, bir tık daha geniş, S24 Ultra ekranına tam otursun, cepleri paylaşma, işlemleri
sıkıştırıp çift sıra sığdır").

Kart SABİT ORANLIDIR: 9 : 19,5 (Galaxy S24 Ultra, 1440 × 3120) — Telegram'da açılınca ekranı tam doldurur, yakınlaştırma gerekmez.
460 × 997 mantıksal piksel (çıktı 920 × 1994). İçerik yukarıdan aşağı: toplam + eğri, masalar tablosu, açık spot işlemlerinin
TAMAMI, açık kaldıraç işlemleri (sığdığı kadar; en çok oynayanlar), kalan yere son kapananlar. İşlemler iki sütun, tek satır.
Cepler kartta yok (panelde). Yatay pano kart.ciz_kart'ta durur. veri = durum.tum(m).
"""
from __future__ import annotations

from .bilanco import ARTI, CIZGI, EKSI, GRAFIT, KAL, KURSUN, MUREKKEP, SATIR, SILIK, SPOT, Kagit, renk_isaret
from .kart import n2, ns, pct, tarih

W = 460
H = round(W * 19.5 / 9)          # 997: S24 Ultra ekran oranı
PAD = 18
SAG = W - PAD
ARA = 14                         # iki işlem sütunu arası
SUTUN = (W - 2 * PAD - ARA) / 2
SATIR_H = 27
ALT = 30                         # dip notu için ayrılan yükseklik
KAPALI_MIN = 2                   # kapananlar için en az ayrılan satır (çift sütun: 4 işlem)
BAS_H = 14 + 25


def _bas(k: Kagit, y: float, sol: str, sag: str = "", renk=None) -> float:
    y += 14
    x = PAD
    if renk:
        k.kare(PAD, y + 6, 8, 8, renk)
        x += 15
    k.yazi(x, y, sol, 15, kalin=600)
    if sag:
        k.yazi(SAG, y + 2, sag, 12, KURSUN, mono=True, sag=True)
    y += 25
    k.cizgi(PAD, SAG, y, MUREKKEP)
    return y


def _hucre(k: Kagit, x: float, y: float, gen: float, a: dict, yon: bool) -> None:
    """Tek işlem hücresi (genişlik gen): token (+ L / S) | K/Z $ ve küçük %."""
    kz = a.get("pnl_usd")
    rk = renk_isaret(kz)
    yz = pct(a.get("sonuc"), 0 if abs(a.get("sonuc") or 0) >= 0.1 else 1)
    wy = k.olc(yz, 11.5, 400, mono=True)
    wk = k.olc(ns(kz), 14.5, 500, mono=True)
    k.yazi(x + gen, y + 3.5, yz, 11.5, rk, mono=True, sag=True)
    k.yazi(x + gen - wy - 7, y, ns(kz), 14.5, rk, mono=True, sag=True, kalin=500)
    bos = gen - wy - wk - 7 - 8 - (14 if yon else 0)
    w = k.yazi(x, y, a.get("sembol") or "?", 14.5, kalin=500, genislik=max(30, bos))
    if yon and a.get("yon"):
        k.yazi(x + w + 4, y + 3.5, "L" if a["yon"] == "long" else "S", 11, ARTI if a["yon"] == "long" else EKSI, mono=True, kalin=600)


def _izgara(k: Kagit, y: float, L: list[dict], yon: bool, nokta: bool = False) -> float:
    """İşlemleri iki sütuna dizer (soldan sağa, yukarıdan aşağı). nokta: hücre başında masa rengi karesi (karışık liste)."""
    for i in range(0, len(L), 2):
        y += 7
        for j, a in enumerate(L[i:i + 2]):
            x = PAD + j * (SUTUN + ARA)
            if nokta:
                k.kare(x, y + 6, 6, 6, SPOT if a.get("_t") == "spot" else KAL)
                _hucre(k, x + 11, y, SUTUN - 11, a, a.get("_t") != "spot")
            else:
                _hucre(k, x, y, SUTUN, a, yon)
        y += SATIR_H - 7
        k.cizgi(PAD, SAG, y, SATIR)
    return y


def ciz_kart_mobil(veri: dict, etiket: str = "canlı durum", gun: dict | None = None) -> bytes:
    G = veri.get("genel") or {}
    S, K = veri["spot"], veri["kaldirac"]
    k = Kagit(W, H + 40)
    mod = "GERÇEK" if any(veri[t].get("mod") == "gercek" for t in ("spot", "kaldirac")) else "SİM"
    y = 16
    k.logo(PAD, y, 22)
    k.yazi(SAG, y + 4, f"{'gün sonu' if gun else 'durum'} · {tarih(veri.get('ts'))} · {mod}", 12, GRAFIT, mono=True, sag=True)
    y += 38
    k.cizgi(PAD, SAG, y, MUREKKEP)

    # ---- toplam + eğri
    top = float(G.get("toplam_usd") or (S["kasa"]["toplam_usd"] + K["kasa"]["toplam_usd"]))
    deg = G.get("degisim_usd")
    y += 14
    w = k.yazi(PAD, y, n2(top), 42, kalin=500, aralik=-0.04)
    k.yazi(PAD + w + 5, y + 20, "$", 20, KURSUN)
    if deg is not None:
        k.yazi(SAG, y + 7, f"{ns(deg)} $", 18, renk_isaret(deg), mono=True, sag=True, kalin=500)
        k.yazi(SAG, y + 31, f"{pct(G.get('degisim_pct'), 2)} · yatırılan {n2(G.get('yatirilan_usd'))}", 11.5, KURSUN, mono=True, sag=True)
    y += 60
    seri = list(G.get("seri") or [])
    if len(seri) > 1:
        k.egri(PAD, y, W - 2 * PAD - 6, 70, seri + [[veri.get("ts") or seri[-1][0], top]], G.get("yatirilan_usd"))
        y += 76

    # ---- masalar: tek tablo
    if G:
        kol = [SAG - 252, SAG - 166, SAG - 82, SAG]
        y += 4
        for x, ad in zip(kol, ("kasa", "açık", "bugün", "7 gün")):
            k.yazi(x, y, ad, 11.5, KURSUN, mono=True, sag=True)
        y += 19
        k.cizgi(PAD, SAG, y, CIZGI)
        A, B, Hf = G["acik"], G["bugun"], G["hafta"]
        for ad, renk, kasa, acik, bugun, hafta in (
                ("Spot", SPOT, S["kasa"]["toplam_usd"], A["spot"]["kz_usd"], B["spot"], Hf["spot"]),
                ("Kaldıraç", KAL, K["kasa"]["toplam_usd"], A["kaldirac"]["kz_usd"], B["kaldirac"], Hf["kaldirac"]),
                ("Toplam", None, top, A["kz_usd"], B["kz_usd"], Hf["kz_usd"])):
            y += 8
            if renk:
                k.kare(PAD, y + 6, 8, 8, renk)
            k.yazi(PAD + (15 if renk else 0), y, ad, 14.5, kalin=500 if renk else 600)
            k.yazi(kol[0], y, n2(kasa), 14.5, MUREKKEP, mono=True, sag=True, kalin=400 if renk else 500)
            for x, v in zip(kol[1:], (acik, bugun, hafta)):
                k.yazi(x, y, ns(v), 14.5, renk_isaret(v), mono=True, sag=True, kalin=400 if renk else 500)
            y += 24
            k.cizgi(PAD, SAG, y, SATIR if renk else CIZGI)

    # ---- işlemler. Yer hesabı: spot açıkların HEPSİ; kaldıraç sığdığı kadar; kapananlara en az KAPALI_MIN satır; kalan yer kapananlara.
    def sirala(L):
        return sorted(L, key=lambda a: -(a.get("pnl_usd") or 0))

    SA, KA = sirala(S.get("acik") or []), list(K.get("acik") or [])
    if gun is not None:
        KP = []
        for t in ("spot", "kaldirac"):
            g = gun.get(t) or {}
            KP += [dict(a, _t=t) for a in (g.get("en_iyi") or []) + (g.get("en_kotu") or [])]
        kp_bas = f"Bugün kapanan · {sum((gun.get(t) or {}).get('n') or 0 for t in ('spot', 'kaldirac'))}"
        kp_sag = f"net {ns(sum((gun.get(t) or {}).get('pnl_usd') or 0 for t in ('spot', 'kaldirac')))} $"
    else:
        KP = [dict(a, _t="spot") for a in (S.get("kapali") or [])[:12]] + [dict(a, _t="kaldirac") for a in (K.get("kapali") or [])[:12]]
        KP.sort(key=lambda a: -(a.get("kapanis_ts") or a.get("ts") or 0))
        kp_bas, kp_sag = "Son kapananlar", ""
    kalan = H - ALT - y
    spot_h = BAS_H + ((len(SA) + 1) // 2) * SATIR_H if SA else 0
    kp_min = BAS_H + min(KAPALI_MIN, (len(KP) + 1) // 2) * SATIR_H if KP else 0
    kal_satir = min((len(KA) + 1) // 2, max(0, int((kalan - spot_h - kp_min - BAS_H - 20) // SATIR_H))) if KA else 0

    if SA:
        y = _bas(k, y, f"Spot · {len(SA)} açık", f"K/Z {ns(sum(a.get('pnl_usd') or 0 for a in SA))} $", SPOT)
        y = _izgara(k, y, SA, False)
    if KA and kal_satir > 0:
        y = _bas(k, y, f"Kaldıraç · {len(KA)} açık", f"K/Z {ns(sum(a.get('pnl_usd') or 0 for a in KA))} $", KAL)
        # hepsi sığmıyorsa en çok oynayanlar gösterilir (başlıktaki K/Z toplamı hepsini içerir)
        goster = KA if kal_satir * 2 >= len(KA) else sorted(KA, key=lambda a: -abs(a.get("pnl_usd") or 0))[:kal_satir * 2]
        y = _izgara(k, y, sirala(goster), True)
        if len(goster) < len(KA):
            y += 5
            k.yazi(PAD, y, f"+{len(KA) - len(goster)} işlem daha · toplama dahil", 11.5, KURSUN, mono=True)
            y += 12
    if not SA and not KA:
        y += 18
        k.yazi(PAD, y, "Açık işlem yok", 13.5, KURSUN)
        y += 14
    satir = int((H - ALT - y - BAS_H) // SATIR_H)
    if KP and satir > 0:
        goster = KP[:satir * 2]
        if gun is None:
            kp_sag = f"net {ns(sum(a.get('pnl_usd') or 0 for a in goster))} $"
        y = _bas(k, y, kp_bas, kp_sag)
        y = _izgara(k, y, goster, True, nokta=True)
    k.yazi(PAD, H - 22, "tutarlar $ · ayrıntı panelde", 11, SILIK, mono=True)
    k.yazi(SAG, H - 22, "günün özeti" if gun else "5 dk'da bir", 11, SILIK, mono=True, sag=True)
    return k.bitir(H)
