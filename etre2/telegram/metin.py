"""Olay -> Telegram metni. İlke: ilk satır başlık · varlık · tutar; altında teknik ayrıntılar; emoji yok."""
from __future__ import annotations

import html
import json

from ..kurallar import neden_tr
from ..yardim import sayi, sure, usd, yuzde

E = html.escape


def _fiyat(x) -> str:
    if not x:
        return "—"
    if x >= 1000:
        return "$" + sayi(x, 0)
    if x >= 1:
        return "$" + sayi(x, 3)
    from math import floor, log10
    nd = min(12, max(2, -int(floor(log10(abs(x)))) + 3))
    return "$" + sayi(x, nd)


def _mod(v: dict) -> str:
    return "GERÇEK" if v.get("gercek") else "SİM"


def spot_acilis(v: dict) -> str:
    bant = v.get("bant_fark")
    satir = [f"<b>SPOT · ALIM</b> · {E(str(v.get('sembol')))} · {usd(v.get('usd'))} ({sayi(v.get('sol'), 4)} SOL)",
             f"Trader {E(str(v.get('trader')))}" + (f" ({usd(v.get('trader_usd'))} alım)" if v.get("trader_usd") else "")
             + f" · {E(str(v.get('kaynak') or ''))} · gecikme {sayi(v.get('gecikme') or 0, 1)} sn"
             + (" · deneme koltuğu (yarım tutar)" if v.get("deneme") else ""),
             f"Giriş {_fiyat(v.get('fiyat'))} · trader {_fiyat(v.get('trader_fiyat'))}"
             + (f" · bant {yuzde(bant, 2)}" if bant is not None else "")
             + (f" · kayma {yuzde(v.get('kayma'), 2)}" if v.get("kayma") is not None else ""),
             f"Ücret {sayi(v.get('ucret') or 0, 5)} SOL · kira {sayi(v.get('kira') or 0, 5)} SOL (kapanınca geri) · {_mod(v)}",
             f"<code>{E(str(v.get('mint')))}</code>"]
    return "\n".join(satir)


def spot_kapanis(v: dict) -> str:
    p = v.get("pnl_usd") or 0
    return "\n".join([
        f"<b>SPOT · SATIŞ</b> · {E(str(v.get('sembol')))} · {usd(p, True)} ({yuzde(v.get('sonuc'), 1)})",
        f"Neden {neden_tr(v.get('neden'))} · süre {sure(v.get('sure'))} · trader {E(str(v.get('trader')))}",
        f"Yatırılan {sayi(v.get('maliyet_sol') or 0, 4)} SOL → dönen {sayi(v.get('toplam_gelen') or 0, 4)} SOL"
        f" + kira iadesi {sayi(v.get('kira') or 0, 5)} · {_mod(v)}"])


def spot_kismi(v: dict) -> str:
    n = v.get("neden") or ""
    baslik = "ANA PARA ALINDI" if n == "ana_para" else ("KÂR SATIŞI" if n.startswith("kar_") else "KISMİ SATIŞ")
    return "\n".join([
        f"<b>SPOT · {baslik}</b> · {E(str(v.get('sembol')))} · %{sayi((v.get('oran') or 0) * 100, 0)} satıldı → "
        f"{usd(v.get('gelen_usd'))}",
        f"{neden_tr(n)} · fiyat {_fiyat(v.get('fiyat'))} · trader {E(str(v.get('trader')))} · {_mod(v)}"])


def kal_acilis(v: dict) -> str:
    return "\n".join([
        f"<b>KALDIRAÇ · AÇILIŞ</b> · {E(str(v.get('sembol')))} {'LONG' if v.get('yon') == 'long' else 'SHORT'} "
        f"{sayi(v.get('kaldirac') or 1, 0)}x · teminat {usd(v.get('teminat'))}"
        + (f" ({sayi(v.get('sol_karsilik'), 3)} SOL)" if v.get("sol_karsilik") else ""),
        f"Trader {E(str(v.get('trader')))} (kendi kaldıracı {sayi(v.get('trader_kaldirac') or 0, 0)}x, tavan 5x) · "
        f"gecikme {sayi(v.get('gecikme') or 0, 1)} sn" + (" · deneme koltuğu" if v.get("deneme") else ""),
        f"Giriş {_fiyat(v.get('fiyat'))} · trader {_fiyat(v.get('trader_fiyat'))} · bant {yuzde(v.get('bant_fark'), 2)}",
        f"Boy {usd(v.get('notional'))} · likidasyon {_fiyat(v.get('likidasyon'))} · ücret {usd(v.get('ucret'))} · {_mod(v)}"])


def kal_kapanis(v: dict) -> str:
    return "\n".join([
        f"<b>KALDIRAÇ · KAPANIŞ</b> · {E(str(v.get('sembol')))} {'LONG' if v.get('yon') == 'long' else 'SHORT'} · "
        f"{usd(v.get('pnl_usd'), True)} ({yuzde(v.get('sonuc'), 1)} teminata göre)",
        f"Neden {neden_tr(v.get('neden'))} · süre {sure(v.get('sure'))} · trader {E(str(v.get('trader')))}",
        f"Giriş {_fiyat(v.get('giris'))} → çıkış {_fiyat(v.get('fiyat'))} · ücret {usd(v.get('ucret_top'))} · "
        f"funding {usd(-(v.get('funding') or 0), True)} · {_mod(v)}"])


def kal_kismi(v: dict) -> str:
    return (f"<b>KALDIRAÇ · {'ANA PARA ALINDI' if v.get('neden') == 'ana_para' else 'AZALTMA'}</b> · "
            f"{E(str(v.get('sembol')))} · %{sayi((v.get('oran') or 0) * 100, 0)} kapatıldı · parça {usd(v.get('parca_pnl'), True)}\n"
            f"{neden_tr(v.get('neden'))} · fiyat {_fiyat(v.get('fiyat'))} · trader {E(str(v.get('trader')))} · {_mod(v)}")


def kadro(o: dict, t: dict | None) -> str | None:
    v = json.loads(o.get("veri") or "{}")
    eski, yeni = v.get("eski"), v.get("yeni")
    taraf = "spot" if o.get("taraf") == "spot" else "kaldıraç"
    ad = E((t or {}).get("ad") or (t or {}).get("kimlik", "?")[:10])
    girdi = yeni in ("oda", "deneme") and eski not in ("oda", "deneme")
    cikti = eski in ("oda", "deneme") and yeni not in ("oda", "deneme")
    if not (girdi or cikti):
        return None
    prm = json.loads((t or {}).get("param") or "{}") if t else {}
    ek = []
    if t and t.get("puan") is not None:
        ek.append(f"puan {sayi(t['puan'], 0)}")
    if prm.get("_n"):
        ek.append(f"{prm['_n']} gölge işlem, ort {yuzde(prm.get('_ort'), 1)}")
    if prm.get("_gunluk") is not None and taraf == "spot":
        ek.append(f"günde {sayi(prm['_gunluk'], 1)} yeni token")
    if girdi:
        b = "ANA ODA · GİRDİ" + (" (DENEME)" if yeni == "deneme" else "")
    else:
        b = "ANA ODA · ÇIKTI" + (" → aday kadro" if yeni == "aday" else "")
    alt = "Açık işlemleri kurallarla kapanacak." if cikti else ""
    return "\n".join(x for x in [f"<b>{b}</b> · {taraf} · {ad}", f"Neden: {E(v.get('neden') or '')}",
                                 " · ".join(ek), alt] if x)


def olay_metni(o: dict, kayit) -> str | None:
    v = json.loads(o.get("veri") or "{}")
    tur, taraf = o["tur"], o.get("taraf")
    if tur == "acilis":
        return spot_acilis(v) if taraf == "spot" else kal_acilis(v)
    if tur == "kapanis":
        return spot_kapanis(v) if taraf == "spot" else kal_kapanis(v)
    if tur == "kismi":
        return spot_kismi(v) if taraf == "spot" else kal_kismi(v)
    if tur == "kadro":
        t = kayit.get(int(o["kim"])) if o.get("kim") and str(o["kim"]).isdigit() else None
        return kadro(o, t)
    if tur == "cekim":
        return f"<b>PARA ÇEKME</b> · {E(o['metin'])}"
    if tur == "uyari":
        return f"<b>UYARI</b> · {E(o['metin'])}"
    if tur == "karar":
        return f"<b>KONSEY</b> · {E(o['metin'])}"
    if tur == "ara":
        return f"<b>FREN</b> · {E(o['metin'])}"
    if tur == "sistem" and (o.get("onem") or 0) >= 2:
        return f"<b>SİSTEM</b> · {E(o['metin'])}"
    return None
