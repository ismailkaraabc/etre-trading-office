"""Telegram işlem bülteni görseli: kısa bir pencerede biriken olaylar (alım, satış, kâr satışı, oda giriş/çıkış,
uyarı, para çekme, konsey) TEK görselde. Her satır teknik ayrıntılı; başlıklar piksel yazı, ayrıntılar okunur yazı."""
from __future__ import annotations

import json
import time

from ..kurallar import neden_tr
from ..yardim import sayi, sure, usd, yuzde
from .kart import tarih
from .pui import C, Tuval, baslik_seridi

W, PAD = 560, 10


def _renk(v):
    if v is None or abs(v) < 1e-9:
        return C["soluk"]
    return C["arti"] if v > 0 else C["eksi"]


def _fiyat(x):
    if not x:
        return "—"
    if x >= 1000:
        return "$" + sayi(x, 0)
    if x >= 1:
        return "$" + sayi(x, 3)
    from math import floor, log10
    return "$" + sayi(x, min(12, max(2, -int(floor(log10(abs(x)))) + 3)))


def _satirlar(o: dict, kayit) -> dict | None:
    """Olay -> {renk, baslik, sag, sag_renk, satirlar[]}."""
    v = json.loads(o.get("veri") or "{}")
    if v.get("sembol"):
        v["sembol"] = str(v["sembol"]).upper()
    tur, taraf = o["tur"], o.get("taraf")
    rk = C["spot"] if taraf == "spot" else (C["kal"] if taraf == "kaldirac" else C["altin"])
    mod = "GERÇEK" if v.get("gercek") else "SİM"
    if tur == "acilis" and taraf == "spot":
        return {"renk": rk, "baslik": f"SPOT ALIM · {v.get('sembol')}", "sag": usd(v.get("usd")), "sag_renk": C["metin"],
                "satirlar": [f"{v.get('trader')} · trader {usd(v.get('trader_usd'))} aldı · gecikme {sayi(v.get('gecikme') or 0, 1)} sn"
                             + (" · deneme (yarım tutar)" if v.get("deneme") else ""),
                             f"giriş {_fiyat(v.get('fiyat'))} · trader {_fiyat(v.get('trader_fiyat'))} · bant "
                             f"{yuzde(v.get('bant_fark'), 2)} · kayma {yuzde(v.get('kayma'), 2)}",
                             f"{sayi(v.get('sol'), 4)} SOL · ücret {sayi(v.get('ucret') or 0, 5)} · kira {sayi(v.get('kira') or 0, 4)} (geri gelir) · {mod}"]}
    if tur == "acilis":
        return {"renk": rk, "baslik": f"KALDIRAÇ AÇILIŞ · {v.get('sembol')} {'LONG' if v.get('yon') == 'long' else 'SHORT'} "
                                      f"{sayi(v.get('kaldirac') or 1, 0)}X",
                "sag": usd(v.get("teminat")), "sag_renk": C["metin"],
                "satirlar": [f"{v.get('trader')} · trader {sayi(v.get('trader_kaldirac') or 0, 0)}x kullanıyor (tavan 5x) · gecikme "
                             f"{sayi(v.get('gecikme') or 0, 1)} sn" + (" · deneme" if v.get("deneme") else ""),
                             f"giriş {_fiyat(v.get('fiyat'))} · trader {_fiyat(v.get('trader_fiyat'))} · bant {yuzde(v.get('bant_fark'), 2)}",
                             f"boy {usd(v.get('notional'))} · likidasyon {_fiyat(v.get('likidasyon'))} · ücret {usd(v.get('ucret'))} · {mod}"]}
    if tur == "kapanis":
        p = v.get("pnl_usd")
        if taraf == "spot":
            alt = (f"yatırılan {sayi(v.get('maliyet_sol') or 0, 4)} SOL → dönen {sayi(v.get('toplam_gelen') or 0, 4)} SOL"
                   f" + kira {sayi(v.get('kira') or 0, 4)} · {mod}")
            bas = f"SPOT SATIŞ · {v.get('sembol')}"
        else:
            alt = (f"giriş {_fiyat(v.get('giris'))} → çıkış {_fiyat(v.get('fiyat'))} · ücret {usd(v.get('ucret_top'))} · "
                   f"funding {usd(-(v.get('funding') or 0), True)} · {mod}")
            bas = f"KALDIRAÇ KAPANIŞ · {v.get('sembol')} {'LONG' if v.get('yon') == 'long' else 'SHORT'}"
        return {"renk": rk, "baslik": bas, "sag": f"{usd(p, True)}  {yuzde(v.get('sonuc'), 1)}", "sag_renk": _renk(p),
                "satirlar": [f"neden: {neden_tr(v.get('neden'))} · süre {sure(v.get('sure'))} · {v.get('trader')}", alt]}
    if tur == "kismi":
        n = v.get("neden") or ""
        b = "ANA PARA" if n == "ana_para" else ("KÂR SATIŞI" if n.startswith("kar_") else "KISMİ SATIŞ")
        sag = usd(v.get("gelen_usd")) if taraf == "spot" else usd(v.get("parca_pnl"), True)
        return {"renk": rk, "baslik": f"{'SPOT' if taraf == 'spot' else 'KALDIRAÇ'} {b} · {v.get('sembol')}", "sag": sag,
                "sag_renk": C["arti"],
                "satirlar": [f"%{sayi((v.get('oran') or 0) * 100, 0)} satıldı · {neden_tr(n)} · fiyat {_fiyat(v.get('fiyat'))} · "
                             f"{v.get('trader')} · {mod}"]}
    if tur == "kadro":
        eski, yeni = v.get("eski"), v.get("yeni")
        girdi = yeni in ("oda", "deneme") and eski not in ("oda", "deneme")
        cikti = eski in ("oda", "deneme") and yeni not in ("oda", "deneme")
        if not (girdi or cikti):
            return None
        t = kayit.get(int(o["kim"])) if str(o.get("kim") or "").isdigit() else None
        ad = ((t or {}).get("ad") or ((t or {}).get("kimlik") or "?")[:10]).upper()
        return {"renk": C["arti"] if girdi else C["eksi"],
                "baslik": f"ODAYA {'GİRDİ' if girdi else 'ÇIKTI'} · {'SPOT' if taraf == 'spot' else 'KALDIRAÇ'} · {ad}",
                "sag": "deneme" if yeni == "deneme" else ("aday kadro" if yeni == "aday" else ""), "sag_renk": C["soluk"],
                "satirlar": [str(v.get("neden") or "")]}
    if tur in ("uyari", "cekim", "karar", "ara") or (tur == "sistem" and (o.get("onem") or 0) >= 2):
        et = {"uyari": "UYARI", "cekim": "PARA ÇEKME", "karar": "KONSEY", "ara": "FREN", "sistem": "SİSTEM"}[tur]
        return {"renk": C["eksi"] if tur == "uyari" else C["altin"], "baslik": et, "sag": "", "sag_renk": C["soluk"],
                "satirlar": [o.get("metin") or ""]}
    return None


def ciz_bulten(olaylar: list[dict], kayit, ozet: str) -> bytes | None:
    """Biriken olaylar tek piksel görselde: her olay renk şeritli bir blok, sağ üstte tutar, altında teknik satırlar."""
    kartlar = [k for k in (_satirlar(o, kayit) for o in olaylar) if k]
    if not kartlar:
        return None
    olc = Tuval(W, 10)
    for k in kartlar:
        sat = []
        for s_ in k["satirlar"]:
            sat += olc.sar(s_, W - 2 * PAD - 24, 13)
        k["_sat"] = sat[:6]
    H = 60 + sum(30 + 16 * len(k["_sat"]) + 10 for k in kartlar) + 30
    t = Tuval(W, H)
    y = baslik_seridi(t, tarih(time.time()), "işlem bülteni") + 8
    t.yazi(PAD, y, ozet, 11, C["soluk"], sigdir=W - 2 * PAD)
    y += 18
    for k in kartlar:
        h = 26 + 16 * len(k["_sat"])
        t.kutu(PAD, y, W - 2 * PAD - 3, h)
        t.d.rectangle([PAD + 1, y + 1, PAD + 3, y + h - 2], fill=k["renk"])
        t.piksel(PAD + 14, y + 6, k["baslik"], k["renk"])
        if k["sag"]:
            t.yazi(W - PAD - 10, y + 3, k["sag"], 13, k["sag_renk"], kalin=True, sag=True)
        yy = y + 19
        for s_ in k["_sat"]:
            t.yazi(PAD + 14, yy, s_, 13, C["metin"])
            yy += 16
        y += h + 10
    t.d.rectangle([PAD, y, W - PAD - 1, y], fill=C["ince"])
    t.piksel(PAD, y + 7, "ETRE V2 · İŞLEM BÜLTENİ", C["soluk"])
    return t.bitir(y + 22)
