"""Telegram durum SAYFALARI (28 Kas, kullanıcı: "inanılmaz bir tasarım; telefonum yüksek çözünürlüklü; spot ve kaldıracın grafiği
görünsün; uzun yıllar kullanabileceğim, iki bölümle ilgili işlem detaylarını içeren bir tasarım"; sonra: "ayrı ayrı olsun ama biraz
daha küçültelim, toplam grafiğini de göster"; sonra: "boşluklar çok fazla, yazılar biraz büyük, daha keskin olsun").

İKİ sayfa (albüm; kaydırılır): 1 Spot · 2 Kaldıraç. Her sayfa aynı iskelet, yukarıdan aşağı KESİNTİSİZ:
  başlık · masa adı + kasa + yatırılana göre değişim · MASANIN KASA EĞRİSİ (yatırılan kesikli çizgi; üstü yeşil / altı kırmızı)
  · dört gösterge · AÇIK İŞLEMLER · SON KAPANANLAR (8 Ara: ikisi de iki sütun, iki satırlık hücre) · TOPLAM (rakam + toplam kasa eğrisi).
Sayfa yüksekliği İÇERİĞE GÖRE kesilir (altta boşluk kalmaz); en çok 9 : 19,5 (telefon tam ekran). İçerik sığmazsa açık işlemlerde
en büyük |K/Z|'ler kalır, kapananlar kısalır. 540 mantıksal piksel genişlik, 3 kat ölçek = 1620 piksel. Açık tema, tek yazı ailesi; renk yalnız
anlam taşır (yeşil / kırmızı = K/Z, mavi = spot, turuncu = kaldıraç). veri = durum.tum(m); gun = {taraf: durum.gun_ozeti}.
"""
from __future__ import annotations

import time

from ..yardim import sure
from .bilanco import ARTI, CIZGI, EKSI, GRAFIT, KAL, KURSUN, MUREKKEP, SATIR, SILIK, SPOT, Kagit, renk_isaret
from .kart import _gun, n2, ns, pct, tarih

OLCEK = 3
W = 540
H_MAKS = round(W * 19.5 / 9)     # 1170: telefon tam ekran oranı (üst sınır)
PAD = 22
SAG = W - PAD
GEN = W - 2 * PAD
GRAFIK_H = 118
ALT_BANT = 74                    # toplam varlık + toplam kasa eğrisi
BAS_H = 28                       # bölüm başlığı
YESIL_TON, KIRMIZI_TON = (229, 243, 234), (250, 232, 232)
MASA = {"spot": ("Spot", "Solana · meme token kopyası", SPOT), "kaldirac": ("Kaldıraç", "Hyperliquid · trend 6–40 gün", KAL)}   # 6 Ara: trend modu
NEDEN_KISA = {"kar_kilidi": "kâr kilidi", "maks_sure": "süre doldu", "trader_satti": "trader sattı", "trader_kapatti": "trader kapattı",
              "trader_azaltti": "trader azalttı", "sureli_stop": "süreli stop", "borsa_stop": "borsa yedek stopu", "sureli_kar": "süreli kâr", "zirve": "zirveden düşüş",
              "ters_sinyal": "ters sinyal", "yon_degisti": "yön değişti", "ana_para": "ana para", "likidasyon": "likidasyon", "elle": "elle",
              "trend_don": "trend döndü", "trend_belirsiz": "trend belirsiz", "trend_liste": "listeden çıktı", "trend_gecis": "trend geçişi", "trend_risk": "risk taşıma", "liste_cikti": "listeden çıktı"}


def _kim(a: dict) -> str:
    """6 Ara: trend pozisyonunda trader yok (sanal ad "TREND") -> kısa "trend" yazılır."""
    t = a.get("trader")
    return "trend" if str(t or "").upper() == "TREND" else t


def _neden(a: dict) -> str:
    kod = a.get("neden_kod") or ""
    if kod in NEDEN_KISA:
        return NEDEN_KISA[kod]
    return str(a.get("neden") or kod or "—").split(" (")[0]


def _kisalt(s, n: int) -> str:
    s = str(s or "—")
    return s if len(s) <= n else s[:n - 1] + "…"


def _yz(v) -> str:
    return pct(v, 1 if abs(v or 0) < 0.1 else 0)


def _grafik(k: Kagit, x: float, y: float, w: float, h: float, seri: list, taban: float | None, bicim, kisa: bool = False) -> None:
    """Kasa eğrisi: yatırılan (taban) kesikli çizgi, eğrinin üstü yeşil / altı kırmızı + hafif dolgu. kisa: etiketsiz küçük eğri."""
    if not seri or len(seri) < 2:
        if not kisa:
            k.yazi(x, y + h / 2 - 8, "eğri için yeterli veri yok", 11, SILIK)
        return
    o = k.o
    adim = max(1, len(seri) // 360)
    p = seri[::adim]
    if p[-1] is not seri[-1]:
        p = p + [seri[-1]]
    v = [q[1] for q in p]
    lo, hi = min(v + ([taban] if taban is not None else [])), max(v + ([taban] if taban is not None else []))
    ar = (hi - lo) or abs(hi) * 0.01 or 1.0
    pay = 0.06 if kisa else 0.16                        # uç etiketleri çizim alanının içinde kalsın
    lo, hi = lo - ar * pay, hi + ar * pay
    yy = lambda z: y + h - (z - lo) / (hi - lo) * h  # noqa: E731
    xx = lambda i: x + i / (len(p) - 1) * w  # noqa: E731
    if not kisa:
        for i in range(1, 4):
            k.cizgi(x, x + w, y + h * i / 4, SATIR)
    pts = [(xx(i) * o, yy(q[1]) * o) for i, q in enumerate(p)]
    t0 = yy(taban) * o if taban is not None else (y + h) * o
    kal = max(2, round((1.15 if kisa else 1.5) * o))
    bolumler = []
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        a0, a1 = y0 <= t0, y1 <= t0
        if a0 == a1 or y1 == y0:
            bolumler.append(((x0, y0), (x1, y1), a0))
        else:
            xm = x0 + (x1 - x0) * (t0 - y0) / (y1 - y0)
            bolumler += [((x0, y0), (xm, t0), a0), ((xm, t0), (x1, y1), a1)]
    if taban is not None:
        for a, b, ust in bolumler:
            k.d.polygon([a, b, (b[0], t0), (a[0], t0)], fill=YESIL_TON if ust else KIRMIZI_TON)
        cx = x
        while cx < x + w:
            k.cizgi(cx, min(x + w, cx + 3), t0 / o, SILIK)
            cx += 6
    for a, b, ust in bolumler:
        k.d.line([a, b], fill=(ARTI if ust else EKSI) if taban is not None else MUREKKEP, width=kal)
    sx, sy = pts[-1]
    son_renk = (ARTI if sy <= t0 else EKSI) if taban is not None else MUREKKEP
    k.nokta(sx / o, sy / o, 3.8 if kisa else 4.8, (255, 255, 255))
    k.nokta(sx / o, sy / o, 2.5 if kisa else 3.2, son_renk)
    if kisa:
        return
    i_hi, i_lo = max(range(len(v)), key=lambda i: v[i]), min(range(len(v)), key=lambda i: v[i])
    for i, ust in ((i_hi, True), (i_lo, False)):
        et = bicim(v[i])
        ew = k.olc(et, 9.5, 400, mono=True)
        k.yazi(min(max(xx(i) - ew / 2, x), x + w - ew), yy(v[i]) + (-15 if ust else 3), et, 9.5, KURSUN, mono=True)
    k.yazi(x, y + h + 4, _gun(p[0][0]), 9.5, SILIK, mono=True)
    k.yazi(x + w, y + h + 4, "şimdi", 9.5, SILIK, mono=True, sag=True)
    if taban is not None:
        et = f"yatırılan {bicim(taban)}"
        ex = x + (w - k.olc(et, 9.5, 400, mono=True) - 20) / 2
        for i in range(3):
            k.cizgi(ex + i * 6, ex + i * 6 + 3, y + h + 10, SILIK)
        k.yazi(ex + 20, y + h + 4, et, 9.5, SILIK, mono=True)


def _bolum(k: Kagit, y: float, sol: str, sag: str = "", sag_renk=KURSUN) -> float:
    k.yazi(PAD, y + 9, sol, 11.5, kalin=600)
    if sag:
        k.yazi(SAG, y + 10, sag, 10.5, sag_renk, mono=True, sag=True)
    k.cizgi(PAD, SAG, y + BAS_H - 1, MUREKKEP)
    return y + BAS_H


def _kalan(ts, simdi) -> str:
    return sure(max(0.0, float(ts) - float(simdi))) if ts else "—"


def _oku_kare(k: Kagit, x: float, y: float, oku, w: float = 6.0, h: float = 9.0) -> float:
    """8 Ara: dönem okumaları — her gün sayısı bir kare: yeşil long oyu (fiyat o günden yukarıda), kırmızı short, gri eşit."""
    for i, o in enumerate(oku or []):
        k.kare(x + i * (w + 1.5), y, w, h, ARTI if o > 0 else EKSI if o < 0 else CIZGI, r=1)
    return len(oku or []) * (w + 1.5)


def _oy(oku) -> str:
    return f"{sum(1 for o in oku if o > 0)}–{sum(1 for o in oku if o < 0)}" if oku else ""


TREND_SATIR = 15


def _trend_bolum(k: Kagit, y: float, T: dict, simdi) -> float:
    """8 Ara (kullanıcı: "coinlerin dönemlere göre okumaları short mu long mu; okumaya ve coin seçmeye ne kadar kaldı"):
    iki sütun coin · 9 dönem karesi · hedef yön · long–short oy sayısı; başlıkta sıradaki okuma ve aylık coin seçimi."""
    gun = T.get("gunler") or []
    sag = f"okuma {_kalan(T.get('sonraki_ts'), simdi)}" + (f" · coin seçimi {_kalan(T.get('evren_sonraki_ts'), simdi)}" if T.get("evren_n") else "")
    y = _bolum(k, y + 4, f"Trend okumaları · {gun[0] if gun else ''}–{gun[-1] if gun else ''} gün", sag)
    C = T.get("coinler") or []

    def _renk(v):
        return ARTI if v == "long" else EKSI if v == "short" else KURSUN

    def _don(c):
        return bool(c.get("simdi_yon")) and c.get("simdi_yon") != c.get("yon")

    # 11 Ara (kullanıcı: "şimdi okunsaydı kaç long kaç short oy çıkardı"): özet + toplam oy çubuğu; kareler şimdiki fiyatla
    A = [c for c in C if c.get("simdi")]
    if A:
        nl = sum(1 for c in A if c.get("simdi_yon") == "long")
        ns_ = sum(1 for c in A if c.get("simdi_yon") == "short")
        nd = sum(1 for c in A if _don(c))
        L = sum(1 for c in A for o in c["simdi"] if o > 0)
        S = sum(1 for c in A for o in c["simdi"] if o < 0)
        yy = y + 5
        x = PAD + k.yazi(PAD, yy, "Şimdi okunsa", 9.5, KURSUN)
        x += 6 + k.yazi(x + 6, yy, f"{nl} long", 9.5, ARTI, mono=True, kalin=600)
        x += 4 + k.yazi(x + 4, yy, "·", 9.5, SILIK)
        x += 4 + k.yazi(x + 4, yy, f"{ns_} short", 9.5, EKSI, mono=True, kalin=600)
        if len(A) - nl - ns_:
            x += 6 + k.yazi(x + 6, yy, f"· {len(A) - nl - ns_} belirsiz", 9.5, KURSUN, mono=True)
        k.yazi(x + 6, yy, f"· {nd} coin döner" if nd else "· dönen yok", 9.5, MUREKKEP if nd else KURSUN, mono=True, kalin=600 if nd else 400)
        ow = k.yazi(SAG, yy, f"oy {L}–{S}", 9.5, KURSUN, mono=True, sag=True)
        bw, bx = 110.0, SAG - ow - 8 - 110.0
        top = max(1, L + S)
        k.kare(bx, yy + 3, bw, 7, CIZGI, r=1.5)
        if L:
            k.kare(bx, yy + 3, bw * L / top, 7, ARTI, r=1.5)
        if S:
            k.kare(bx + bw * L / top, yy + 3, bw * S / top, 7, EKSI, r=1.5)
        y += 21
    yarim = (len(C) + 1) // 2
    sw = GEN / 2
    for i, c in enumerate(C):
        x = PAD + (i // yarim) * (sw + 4)
        yy = y + 4 + (i % yarim) * TREND_SATIR
        k.yazi(x, yy, _kisalt(c.get("coin"), 6), 9.5, kalin=600, mono=True)
        ox = x + 46
        ok = c.get("simdi") or c.get("oku")
        ow = _oku_kare(k, ox, yy + 1.5, ok)
        if not ok:
            ow = k.yazi(ox, yy, "bekleniyor", 8.5, SILIK, mono=True)
        k.yazi(ox + ow + 5, yy + 0.5, _oy(ok), 8.5, KURSUN, mono=True)
        y_ = c.get("yon")
        et = "LONG" if y_ == "long" else "SHORT" if y_ == "short" else "—"
        tw = k.yazi(ox + ow + 32, yy + 0.5, et, 8.5, _renk(y_), mono=True, kalin=600)
        if _don(c):
            sy = c.get("simdi_yon")
            k.yazi(ox + ow + 32 + tw + 4, yy + 0.5, "→ " + ("LONG" if sy == "long" else "SHORT" if sy == "short" else "BELİRSİZ"),
                   8.5, _renk(sy), mono=True, kalin=600)
    y += 4 + yarim * TREND_SATIR + 2
    k.yazi(PAD, y, "kare = gün (" + "·".join(str(g) for g in gun) + ")" + (" şimdiki fiyatla" if A else " son okuma")
           + " · yeşil yukarıda · kırmızı aşağıda · etiket tutulan yön · → şimdi okunsa döner",
           8, SILIK, genislik=GEN)
    return y + 14


def _yon(k: Kagit, x: float, y: float, yon: str | None) -> float:
    if not yon:
        return 0.0
    return 5 + k.yazi(x + 5, y + 3, "LONG" if yon == "long" else "SHORT", 8.5, ARTI if yon == "long" else EKSI, mono=True, kalin=600)


SATIR_IKI, SUTUN_ARA = 30, 16     # 8 Ara: iki sütunlu işlem hücresi (iki satır)


def _hucre(k: Kagit, x: float, y: float, w: float, a: dict, t: str, alt: str) -> None:
    """8 Ara (kullanıcı: "açık ve kapanan işlemler çift sütun"): coin · yön · K/Z $ / alt bilgi · %."""
    kz, rk = a.get("pnl_usd"), renk_isaret(a.get("pnl_usd"))
    wk = k.yazi(x + w, y + 3, ns(kz), 12, rk, mono=True, sag=True, kalin=500)
    ws = k.yazi(x, y + 3, _kisalt(a.get("sembol"), 11), 12, kalin=600, genislik=w - wk - 34)
    if t == "kaldirac":
        _yon(k, x + ws, y + 2.5, a.get("yon"))
    wp = k.yazi(x + w, y + 17.5, _yz(a.get("sonuc")), 9, rk, mono=True, sag=True)
    k.yazi(x, y + 17.5, alt, 8.5, KURSUN, mono=True, genislik=w - wp - 6)
    k.cizgi(x, x + w, y + SATIR_IKI - 1, SATIR)


def _iki_sutun(k: Kagit, y: float, L: list, t: str, alt) -> float:
    """Liste sütun sütun: sol sütun ilk yarı, sağ sütun ikinci yarı (sıra korunur)."""
    if not L:
        return y
    R = (len(L) + 1) // 2
    cw = (GEN - SUTUN_ARA) / 2
    for i, a in enumerate(L):
        _hucre(k, PAD + (i // R) * (cw + SUTUN_ARA), y + (i % R) * SATIR_IKI, cw, a, t, alt(a))
    if len(L) > 1:
        k.dikey(PAD + cw + SUTUN_ARA / 2, y + 3, y + R * SATIR_IKI - 4, SATIR)
    return y + R * SATIR_IKI


def _acik_alt(a: dict, t: str) -> str:
    kim = _kim(a)
    if t == "spot":
        return " · ".join(x for x in (_kisalt(kim, 10), f"{n2(a.get('maliyet_usd'), 1)} $", f"x{n2(a.get('x') or 1)}", sure(a.get("yas"))) if x)
    return " · ".join(x for x in ("" if kim == "trend" else _kisalt(kim, 8), f"{n2(a.get('teminat'), 1)} $",
                                  (f"stop %{n2(a['stop_uzak'] * 100, 0)}" if a.get("stop_uzak") is not None   # 12 Ara: yedek stopa uzaklık
                                   else f"lik %{n2((a.get('liq_uzak') or 0) * 100, 0)}"), sure(a.get("yas"))) if x)


def _sayfa(veri: dict, t: str, no: int, gun: dict | None) -> bytes:
    G = veri.get("genel") or {}
    T = veri[t]
    kasa = T["kasa"]
    ad, alt, renk = MASA[t]
    spot = t == "spot"
    k = Kagit(W, H_MAKS + 10, olcek=OLCEK)
    mod = "GERÇEK" if T.get("mod") == "gercek" else "SİM"

    # ---- başlık
    k.logo(PAD, 13, 17)
    k.yazi(SAG, 15, f"{'gün sonu' if gun else 'durum'} · {tarih(veri.get('ts'))} · {mod} · {no}/2", 10, GRAFIT, mono=True, sag=True)
    y = 39
    k.cizgi(PAD, SAG, y, MUREKKEP)

    # ---- masa + kasa (tek blok)
    y += 10
    k.kare(PAD, y + 5, 8, 8, renk, r=1.5)
    w = k.yazi(PAD + 14, y, ad, 14, kalin=600)
    k.yazi(PAD + 14 + w + 8, y + 3.5, alt, 10, KURSUN)
    y += 21
    top = float(kasa.get("toplam_usd") or 0)
    ay = T.get("ayrim") or {}
    deg, yat = ay.get("degisim_usd"), ay.get("net_yatirilan_usd")
    w = k.yazi(PAD, y, n2(top), 34, kalin=500, aralik=-0.04)
    k.yazi(PAD + w + 5, y + 16, "$", 16, KURSUN)
    if deg is not None:
        k.yazi(SAG, y + 3, f"{ns(deg)} $", 16, renk_isaret(deg), mono=True, sag=True, kalin=500)
        k.yazi(SAG, y + 25, f"{pct(deg / yat if yat else None, 2)} · yatırılan {n2(yat)} $", 9.5, KURSUN, mono=True, sag=True)
    y += 43
    if spot:
        k.yazi(PAD, y, f"{n2(kasa.get('toplam'), 4)} SOL · SOL {n2(kasa.get('sol_usd'))} $", 9.5, KURSUN, mono=True)
        # 2 Ara (kullanıcı: "spotta solana etkisi görünmüyor"): başlangıçtan değişimin ayrımı — işlem kârı + SOL fiyat etkisi
        ik, se = ay.get("islem_kari_usd"), ay.get("sol_etkisi_usd")
        if ik is not None and se is not None:
            sb, sn = ay.get("sol_usd_bas"), ay.get("sol_usd")
            k.yazi(SAG, y, f"işlem {ns(ik)} $ · SOL etkisi {ns(se)} $"
                   + (f" ({n2(sb, 0)}→{n2(sn, 0)})" if sb and sn else ""), 9.5, KURSUN, mono=True, sag=True)
        K = T.get("koruma")
        if K:
            # 8 Ara (kullanıcı: "kasa SOL'de mi USDC'de mi görünsün"): SOL koruması — kasa yeri + SOL'ün dönem okumaları
            y += 15
            if K.get("yer") == "USDC":
                w = k.yazi(PAD, y, "kasa yeri: USDC", 9.5, EKSI, mono=True, kalin=600)
                k.yazi(PAD + w + 5, y, f"{n2(K.get('u'))} USDC (≈{n2(K.get('park_sol'), 3)} SOL) · cüzdan {n2(K.get('cuzdan_sol'), 3)} SOL",
                       9.5, KURSUN, mono=True)
            else:
                k.yazi(PAD, y, "kasa yeri: SOL", 9.5, ARTI, mono=True, kalin=600)
            y += 15
            yk = K.get("yon")
            w = k.yazi(PAD, y, "SOL trendi", 9.5, KURSUN, mono=True)
            w += 6 + k.yazi(PAD + w + 6, y, "LONG" if yk == "long" else "SHORT" if yk == "short" else "—", 9.5,
                            ARTI if yk == "long" else EKSI if yk == "short" else KURSUN, mono=True, kalin=600)
            w += 6 + _oku_kare(k, PAD + w + 6, y + 1.5, K.get("oku"))
            k.yazi(PAD + w + 6, y, _oy(K.get("oku")), 9.5, KURSUN, mono=True)
            k.yazi(SAG, y, f"okuma {_kalan(K.get('sonraki_ts'), veri.get('ts') or time.time())} · short → USDC", 9.5, KURSUN, mono=True, sag=True)
    else:
        k.yazi(PAD, y, f"serbest {n2(kasa.get('serbest'))} $ · açıkta {n2(kasa.get('acik_deger'))} $ (K/Z dahil)", 9.5, KURSUN, mono=True)
    y += 20

    # ---- masanın kasa eğrisi — 8 Ara: $ ve yalnız kapanan işlemler (spotta SOL fiyatı dahil); son nokta sunucuda 'şimdi'
    seri = [list(q) for q in (T.get("seri_tum") or [])]
    _grafik(k, PAD, y, GEN, GRAFIK_H, seri, T.get("seri_taban") or kasa.get("yatirilan"), lambda z: f"{n2(z)} $")
    y += GRAFIK_H + 21

    # ---- dört gösterge
    k.cizgi(PAD, SAG, y, CIZGI)
    kap = (G.get("kapanan") or {}).get(t) or {}
    bug = T.get("bugun") or {}
    gost = [("Bugün", (G.get("bugun") or {}).get(t), f"{bug.get('n') or 0} kapanış"),
            ("7 gün", (G.get("hafta") or {}).get(t), ""),
            ("Kapanan", kap.get("kz_usd"), f"{kap.get('n') or 0} · %{round(100 * (kap.get('kazanan') or 0) / kap['n']) if kap.get('n') else 0} kârlı"),
            ("Açık", ((G.get("acik") or {}).get(t) or {}).get("kz_usd"), f"{len(T.get('acik') or [])} işlem")]
    gw = GEN / 4
    for i, (et, val, alt_) in enumerate(gost):
        gx = PAD + i * gw
        if i:
            k.dikey(gx - 7, y + 7, y + 38, SATIR)
        k.yazi(gx, y + 6, et, 9, KURSUN, mono=True)
        k.yazi(gx, y + 18, ns(val), 13, renk_isaret(val), mono=True, kalin=500)
        if alt_:
            k.yazi(gx, y + 35, alt_, 8.5, SILIK, mono=True, genislik=gw - 10)
        else:
            k.yazi(gx, y + 35, "son 7 gün", 8.5, SILIK, mono=True)
    y += 50
    k.cizgi(PAD, SAG, y, CIZGI)
    if not spot and T.get("trend"):
        y = _trend_bolum(k, y, T["trend"], veri.get("ts") or time.time())

    # ---- işlemler: önce yer hesabı (üst sınır telefon oranı)
    AC = sorted(T.get("acik") or [], key=lambda a: -(a.get("pnl_usd") or 0))
    if gun is not None:
        g = gun.get(t) or {}
        gor: set = set()
        KP = [a for a in (g.get("en_iyi") or []) + (g.get("en_kotu") or []) if not (a.get("id") in gor or gor.add(a.get("id")))]
        kp_bas, kp_sag, kp_renk = f"Bugün kapanan · {g.get('n') or 0}", f"net {ns(g.get('pnl_usd'))} $", renk_isaret(g.get("pnl_usd"))
    else:
        KP = list(T.get("kapali") or [])
        kp_bas, kp_sag, kp_renk = "Son kapananlar", "", KURSUN
    # 8 Ara (kullanıcı): açık ve kapanan işlemler İKİ SÜTUN. Sığmazsa açıklarda en büyük |K/Z|'ler kalır, kapananlar kısalır.
    alan = H_MAKS - ALT_BANT - 6 - y
    kp_min = BAS_H + min(2, (len(KP) + 1) // 2) * SATIR_IKI if KP else 0
    ac_satir = max(0, int((alan - kp_min - BAS_H - 15) // SATIR_IKI))
    n_ac = min(len(AC), ac_satir * 2)
    if AC:
        toplam_kz = sum(a.get("pnl_usd") or 0 for a in AC)
        bas = f"Açık işlemler · {len(AC)}"
        if t != "spot":           # 12 Ara: toplam büyüklük ve net yön (18 short / 2 long gibi tek yöne yığılma görünsün)
            brut = sum(a.get("notional") or 0 for a in AC)
            net = sum((a.get("notional") or 0) * (-1 if a.get("yon") == "short" else 1) for a in AC)
            bas += f" · büyüklük {n2(brut, 0)} $ · net {'short' if net < 0 else 'long'} {n2(abs(net), 0)} $"
        y = _bolum(k, y, bas, f"K/Z {ns(toplam_kz)} $", renk_isaret(toplam_kz))
        goster = AC if n_ac >= len(AC) else sorted(sorted(AC, key=lambda a: -abs(a.get("pnl_usd") or 0))[:n_ac], key=lambda a: -(a.get("pnl_usd") or 0))
        y = _iki_sutun(k, y, goster, t, lambda a: _acik_alt(a, t))
        if len(goster) < len(AC):
            k.yazi(PAD, y + 3, f"+{len(AC) - len(goster)} işlem daha · toplama dahil", 9.5, KURSUN, mono=True)
            y += 15
    else:
        y = _bolum(k, y, "Açık işlem yok")
    n_kp = 2 * max(0, int((H_MAKS - ALT_BANT - 6 - y - 4 - BAS_H) // SATIR_IKI))
    if KP and n_kp > 0:
        goster = KP[:min(n_kp, 10)]
        if gun is None:
            net = sum(a.get("pnl_usd") or 0 for a in goster)
            kp_sag, kp_renk = f"son {len(goster)} · net {ns(net)} $", renk_isaret(net)
        y = _bolum(k, y + 4, kp_bas, kp_sag, kp_renk)
        y = _iki_sutun(k, y, goster, t, lambda a: f"{_neden(a)} · {sure(a.get('sure'))}")

    # ---- TOPLAM: rakamlar solda, toplam kasa eğrisi sağda (iki sayfada aynı). İçeriğin hemen altına oturur: boşluk yok.
    by = y + 6
    k.cizgi(PAD, SAG, by, MUREKKEP)
    ttop, tdeg = G.get("toplam_usd"), G.get("degisim_usd")
    k.yazi(PAD, by + 8, "toplam varlık", 9, KURSUN, mono=True)
    w = k.yazi(PAD, by + 21, f"{n2(ttop)} $", 17, kalin=600, aralik=-0.02)
    if tdeg is not None:
        k.yazi(PAD, by + 45, f"{ns(tdeg)} $ · {pct(G.get('degisim_pct'), 2)}", 10.5, renk_isaret(tdeg), mono=True, kalin=500)
    diger = "kaldirac" if spot else "spot"
    dv = float(veri[diger]["kasa"].get("toplam_usd") or 0)
    dd = (veri[diger].get("ayrim") or {}).get("degisim_usd")
    dx = PAD + 152
    k.yazi(dx, by + 8, MASA[diger][0].lower(), 9, KURSUN, mono=True)
    k.yazi(dx, by + 24, f"{n2(dv)} $", 12, GRAFIT, kalin=500)
    if dd is not None:
        k.yazi(dx, by + 45, f"{ns(dd)} $", 10.5, renk_isaret(dd), mono=True)
    tseri = [list(q) for q in (G.get("seri") or [])]
    if len(tseri) > 1 and ttop is not None:
        gx = PAD + 246
        _grafik(k, gx, by + 10, SAG - gx - 5, ALT_BANT - 24, tseri, G.get("yatirilan_usd"), lambda z: f"{n2(z)} $", kisa=True)
    return k.bitir(min(H_MAKS, by + ALT_BANT))


def ciz_sayfalar(veri: dict, gun: dict | None = None) -> list[bytes]:
    """[spot sayfası, kaldıraç sayfası] (PNG)."""
    return [_sayfa(veri, "spot", 1, gun), _sayfa(veri, "kaldirac", 2, gun)]


def ciz_onizleme(veri: dict, gun: dict | None = None) -> bytes:
    """Panel önizlemesi: iki sayfa yan yana tek görsel."""
    import io

    from PIL import Image
    S = [Image.open(io.BytesIO(b)) for b in ciz_sayfalar(veri, gun)]
    ara = 24 * OLCEK
    im = Image.new("RGB", (S[0].width + S[1].width + ara, max(s.height for s in S)), (236, 236, 236))
    im.paste(S[0], (0, 0))
    im.paste(S[1], (S[0].width + ara, 0))
    b = io.BytesIO()
    im.save(b, "PNG", optimize=True)
    return b.getvalue()
