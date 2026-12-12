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


def _birim(v: dict) -> str:
    """Spot olayının hesap birimi (SOL | USDC); eski kayıtlarda yok -> SOL."""
    return str(v.get("birim") or (v.get("h") or {}).get("birim") or "SOL").upper()


def _tutar(x, birim: str, ondalik: int = 4, isaret: bool = False) -> str:
    """Hesap birimi tutarı: SOL kasada '0,1600 SOL', USDC kasada '$13,00' (ücret / kira gibi küçük tutarlar da $)."""
    if birim == "SOL":
        return f"{sayi(x or 0, ondalik, isaret)} SOL"
    return usd(x or 0, isaret, 2 if abs(x or 0) >= 1 else 3)


def spot_acilis(v: dict) -> str:
    bant = v.get("bant_fark")
    b = _birim(v)
    # 28 Kas: kısa biçim — başlık (cep dahil) · kim / ne kadar / ne kadar geç · fiyat · mint. Ücret ve kira kapanış iletisinde.
    cep = "koşucu cebi · " if v.get("kural") == "cep_kosucu" else "seçim cebi · " if v.get("kural") == "cep_secim" else ""
    satir = [f"<b>Spot · alım</b> · {cep}{E(str(v.get('sembol')))} · {usd(v.get('usd'))}"
             + (f" ({sayi(v.get('sol'), 4)} SOL)" if b == "SOL" else ""),
             f"Trader {E(str(v.get('trader')))}" + (f" {usd(v.get('trader_usd'))} aldı" if v.get("trader_usd") else "")
             + f" · {sayi(v.get('gecikme') or 0, 1)} sn sonra"
             + (" · deneme koltuğu (yarım tutar)" if v.get("deneme") else ""),
             f"Giriş {_fiyat(v.get('fiyat'))}"
             + (f" · bant {yuzde(bant, 2)}" if bant is not None else "")
             + (f" · kayma {yuzde(v.get('kayma'), 2)}" if v.get("kayma") is not None else "") + f" · {_mod(v)}",
             f"<code>{E(str(v.get('mint')))}</code>"]
    return "\n".join(satir)


def spot_kapanis(v: dict) -> str:
    p = v.get("pnl_usd") or 0
    h = v.get("h") or {}
    b = _birim(v)
    if h:
        return "\n".join([
            f"<b>Spot · kapandı</b> · {E(str(v.get('sembol')))} · {usd(p, True)} ({yuzde(v.get('sonuc'), 1)})",
            f"Yatırılan {usd(h.get('yatirilan_usd'))} → geri alınan {usd(h.get('geri_usd'))} · işlem kârı "
            f"{usd(h.get('kz_usd'), True)}" + (f" ({sayi(h.get('kz_sol') or 0, 4, True)} SOL)" if b == "SOL" else ""),
            f"Son satış {neden_tr(v.get('neden'))} · süre {sure(v.get('sure'))} · kira iadesi {_tutar(h.get('kira_sol'), b, 4)} · {_mod(v)}"])
    return "\n".join([
        f"<b>Spot · satış</b> · {E(str(v.get('sembol')))} · {usd(p, True)} ({yuzde(v.get('sonuc'), 1)})",
        f"Neden {neden_tr(v.get('neden'))} · süre {sure(v.get('sure'))} · trader {E(str(v.get('trader')))}",
        f"Yatırılan {_tutar(v.get('maliyet_sol'), b, 4)} → dönen {_tutar(v.get('toplam_gelen'), b, 4)}"
        f" + kira iadesi {sayi(v.get('kira') or 0, 5) if b == 'SOL' else _tutar(v.get('kira'), b)} · {_mod(v)}"])


def spot_kismi(v: dict) -> str:
    n = v.get("neden") or ""
    baslik = "ana para alındı" if n == "ana_para" else ("kâr satışı" if n.startswith("kar_") else "kısmi satış")
    return "\n".join([
        f"<b>Spot · {baslik}</b> · {E(str(v.get('sembol')))} · %{sayi((v.get('oran') or 0) * 100, 0)} satıldı → "
        f"{usd(v.get('gelen_usd'))}",
        f"{neden_tr(n)} · fiyat {_fiyat(v.get('fiyat'))} · trader {E(str(v.get('trader')))} · {_mod(v)}"])


def kal_acilis(v: dict) -> str:
    # 28 Kas: kısa biçim (3 satır); bant cebi başlıkta
    if str(v.get("trader") or "").upper() == "TREND":          # 6 Ara: trend modu (trader yok)
        return "\n".join([
            f"<b>Trend · açılış</b> · {E(str(v.get('sembol')))} {'LONG' if v.get('yon') == 'long' else 'SHORT'} "
            f"{sayi(v.get('kaldirac') or 1, 0)}x · teminat {usd(v.get('teminat'))}",
            "Yön: fiyat 6–40 gün önceki 9 noktaya göre çoğunluk (5–4 ise belirsiz, pozisyon yok) · çıkış yön dönünce",
            f"Giriş {_fiyat(v.get('fiyat'))} · boy {usd(v.get('notional'))} · likidasyon {_fiyat(v.get('likidasyon'))} · {_mod(v)}"])
    cep = "bant cebi · " if v.get("cep") == "bant" else ""
    return "\n".join([
        f"<b>Kaldıraç · açılış</b> · {cep}{E(str(v.get('sembol')))} {'LONG' if v.get('yon') == 'long' else 'SHORT'} "
        f"{sayi(v.get('kaldirac') or 1, 0)}x · teminat {usd(v.get('teminat'))}",
        # tavan sabit sayı değildir (kaldirac.secim_kaldirac ve coin azamisinin 1 altı): yalnız olay verisinde varsa yazılır
        f"Trader {E(str(v.get('trader')))} (kendi kaldıracı {sayi(v.get('trader_kaldirac') or 0, 0)}x"
        + (f", tavan {sayi(v.get('kaldirac_tavan'), 0)}x" if v.get("kaldirac_tavan") else "") + ") · "
        f"{sayi(v.get('gecikme') or 0, 1)} sn sonra" + (" · deneme koltuğu" if v.get("deneme") else ""),
        f"Giriş {_fiyat(v.get('fiyat'))} · bant {yuzde(v.get('bant_fark'), 2)} · boy {usd(v.get('notional'))} · "
        f"likidasyon {_fiyat(v.get('likidasyon'))} · {_mod(v)}"])


def kal_kapanis(v: dict) -> str:
    tr = str(v.get("trader") or "").upper() == "TREND"          # 6 Ara: trend modu
    return "\n".join([
        f"<b>{'Trend' if tr else 'Kaldıraç'} · kapanış</b> · {E(str(v.get('sembol')))} {'LONG' if v.get('yon') == 'long' else 'SHORT'} · "
        f"{usd(v.get('pnl_usd'), True)} ({yuzde(v.get('sonuc'), 1)} teminata göre)",
        f"Neden {neden_tr(v.get('neden'))} · süre {sure(v.get('sure'))} · " + ("trend" if tr else f"trader {E(str(v.get('trader')))}"),
        f"Giriş {_fiyat(v.get('giris'))} → çıkış {_fiyat(v.get('fiyat'))} · ücret {usd(v.get('ucret_top'))} · "
        f"funding {usd(-(v.get('funding') or 0), True)} · {_mod(v)}"])


def kal_kismi(v: dict) -> str:
    return (f"<b>Kaldıraç · {'ana para alındı' if v.get('neden') == 'ana_para' else 'azaltma'}</b> · "
            f"{E(str(v.get('sembol')))} · %{sayi((v.get('oran') or 0) * 100, 0)} kapatıldı · parça {usd(v.get('parca_pnl'), True)}\n"
            f"{neden_tr(v.get('neden'))} · fiyat {_fiyat(v.get('fiyat'))} · trader {E(str(v.get('trader')))} · {_mod(v)}")


def olay_metni(o: dict, kayit) -> str | None:
    v = json.loads(o.get("veri") or "{}")
    tur, taraf = o["tur"], o.get("taraf")
    if tur == "acilis":
        return spot_acilis(v) if taraf == "spot" else kal_acilis(v)
    if tur == "kapanis":
        return spot_kapanis(v) if taraf == "spot" else kal_kapanis(v)
    if tur == "kismi":
        return spot_kismi(v) if taraf == "spot" else kal_kismi(v)
    if tur == "cekim":
        return f"<b>Para çekme</b> · {E(o['metin'])}"
    if tur == "uyari":
        return f"<b>Uyarı</b> · {E(o['metin'])}"
    if tur == "karar":
        return f"<b>Karar</b> · {E(o['metin'])}"
    if tur == "ara":
        return f"<b>Fren</b> · {E(o['metin'])}"
    if tur == "sistem" and (o.get("onem") or 0) >= 2:
        return f"<b>Sistem</b> · {E(o['metin'])}"
    return None
