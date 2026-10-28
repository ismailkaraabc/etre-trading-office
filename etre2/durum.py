"""Canlı durum verisi — panelin sol ekranı, Telegram 5 dk görseli ve gün sonu özeti AYNI veriden üretilir."""
from __future__ import annotations

import json
import time

from .kurallar import neden_tr
from .trader import ad
from .yardim import gun_basi


def _acik_spot(m, p: dict, su: float) -> dict:
    deger = (p["kalan"] or 0) * (p["son_fiyat"] or p["giris_fiyat"] or 0)
    maliyet_usd = (p["maliyet"] or 0) * (p["sol_usd_acilis"] or su)
    gelen_usd = (p["gelen"] or 0) * su
    toplam = (deger + gelen_usd) / maliyet_usd - 1 if maliyet_usd else 0
    t = m.kayit.get(p["trader_id"])
    return {"id": p["id"], "sembol": p["sembol"], "trader": ad(t), "yas": time.time() - p["acilis_ts"],
            "x": p.get("son_x") or 1.0, "sonuc": toplam, "deger_usd": deger, "maliyet_usd": maliyet_usd,
            "gelen_usd": gelen_usd, "pnl_usd": deger + gelen_usd - maliyet_usd,
            "zirve": p.get("zirve") or 1.0, "dip": p.get("dip") or 1.0,
            "ana_para": bool(p["ana_para"]), "deneme": bool(p["deneme"]), "mint": p["varlik"]}


def _acik_kal(m, p: dict) -> dict:
    long = p["yon"] == "long"
    upnl = ((p["son_fiyat"] or p["giris_fiyat"]) - p["giris_fiyat"]) * (p["kalan"] or 0) * (1 if long else -1)
    dj = json.loads(p["durum_json"] or "{}")
    r = (dj.get("gr", 0) + upnl - (p["ucret"] or 0) - (p["funding"] or 0)) / (p["maliyet"] or 1)
    t = m.kayit.get(p["trader_id"])
    return {"id": p["id"], "sembol": p["varlik"], "yon": p["yon"], "kaldirac": p["kaldirac"], "trader": ad(t),
            "yas": time.time() - p["acilis_ts"], "sonuc": r, "teminat": p["maliyet"], "upnl": upnl,
            "notional": (p["kalan"] or 0) * (p["son_fiyat"] or p["giris_fiyat"] or 0), "likidasyon": p["likidasyon"],
            "giris": p["giris_fiyat"], "son": p["son_fiyat"], "deneme": bool(p["deneme"]),
            "pnl_usd": r * (p["maliyet"] or 0),
            "liq_uzak": (abs((p["son_fiyat"] or 0) - p["likidasyon"]) / p["son_fiyat"]) if p["likidasyon"] and p["son_fiyat"] else None}


def _kapali(m, p: dict, su: float) -> dict:
    t = m.kayit.get(p["trader_id"])
    pnl_usd = (p["pnl"] or 0) * ((p["sol_usd_kapanis"] or su) if p["taraf"] == "spot" else 1)
    maliyet_usd = (p["maliyet"] or 0) * ((p["sol_usd_acilis"] or su) if p["taraf"] == "spot" else 1)
    return {"id": p["id"], "sembol": p["sembol"] or p["varlik"], "trader": ad(t), "sonuc": p["sonuc_pct"] or 0,
            "pnl_usd": pnl_usd, "maliyet_usd": maliyet_usd, "neden": neden_tr(p["cikis_neden"]), "sure": (p["kapanis_ts"] or 0) - p["acilis_ts"],
            "ts": p["kapanis_ts"], "yon": p.get("yon"), "kaldirac": p.get("kaldirac")}


def taraf_durum(m, taraf: str, son_n: int = 8, saat: float = 168) -> dict:
    k = m.kasa.ozet(taraf)
    su = k["sol_usd"]
    gercek = 1 if k["mod"] == "gercek" else 0
    acik = m.db.q("SELECT * FROM pozisyon WHERE taraf=? AND defter='ana' AND durum='acik' AND gercek=? ORDER BY acilis_ts DESC",
                  (taraf, gercek))
    kap = m.db.q("SELECT * FROM pozisyon WHERE taraf=? AND defter='ana' AND durum='kapali' AND gercek=?"
                 " ORDER BY kapanis_ts DESC LIMIT ?", (taraf, gercek, son_n))
    bugun = m.kasa.bugun(taraf)
    oda = m.kayit.liste(taraf, ("oda",))
    deneme = m.kayit.liste(taraf, ("deneme",))
    aday = m.kayit.liste(taraf, ("aday",))
    son24 = m.db.one("SELECT COUNT(*) n, COALESCE(SUM(pnl > 0),0) w FROM pozisyon WHERE taraf=? AND defter='ana' AND"
                     " durum='kapali' AND gercek=? AND kapanis_ts>=?", (taraf, gercek, time.time() - 86400))
    acik_l = [_acik_spot(m, p, su) if taraf == "spot" else _acik_kal(m, p) for p in acik]
    # açık işlemler toplamı (panel/Telegram tablo alt satırı): spot ana para/değer, kaldıraç teminat/büyüklük; K/Z dolar
    acik_ozet = {"n": len(acik_l), "pnl_usd": sum(a["pnl_usd"] for a in acik_l),
                 "ana_usd": sum((a.get("maliyet_usd") if taraf == "spot" else a.get("teminat")) or 0 for a in acik_l),
                 "deger_usd": sum((a.get("deger_usd") if taraf == "spot" else a.get("notional")) or 0 for a in acik_l)}
    return {
        "taraf": taraf, "mod": k["mod"], "kasa": k, "sol_usd": su, "acik_ozet": acik_ozet,
        "acik": acik_l,
        "kapali": [_kapali(m, p, su) for p in kap], "bugun": bugun,
        # 23 Eki: 7 günlük "seri" kaldırıldı (panel ve görsel yalnız seri_tum çizer; her 4 sn ~93 KB boşa gidiyordu)
        "seri_birim": "SOL" if taraf == "spot" else "USD",
        "seri_tum": _seri_tum(m, taraf),
        "oda": {"n": len(oda), "deneme": len(deneme), "aday": len(aday), "max": m.ayar.get(f"lab_{taraf}.oda_max"),
                "izlenen": len(m.kayit.liste(taraf, ("izleniyor", "aday", "oda", "deneme", "elendi")))},
        "son24": son24, "durdur": bool(m.ayar.get(f"genel.durdur_{taraf}")),
    }


_SERI_ONBELLEK: dict = {}


def _seri_tum(m, taraf: str, nokta: int = 900) -> list:
    """Kasanın başlangıçtan bugüne serisi, en çok `nokta` noktaya seyreltilmiş (aylar sonra da hafif ve okunur).
    60 sn önbellek: tablo hiç küçülmez, panel 4 sn'de bir ister (kasa_seri yazımı dakikalarca bir)."""
    anahtar = (taraf, m.kasa.mod(taraf), nokta)
    o = _SERI_ONBELLEK.get(anahtar)
    if o and time.time() - o[0] < 60:
        return o[1]
    deger = "deger" if taraf == "spot" else "deger_usd"
    r = m.db.q(f"SELECT ts, {deger} v FROM kasa_seri WHERE taraf=? AND mod=? ORDER BY ts", (taraf, m.kasa.mod(taraf)))
    if len(r) > nokta:
        adim = len(r) / nokta
        r = [r[int(i * adim)] for i in range(nokta)] + [r[-1]]
    out = [[x["ts"], x["v"]] for x in r]
    _SERI_ONBELLEK[anahtar] = (time.time(), out)
    return out


def tum(m) -> dict:
    return {"ts": time.time(), "spot": taraf_durum(m, "spot"), "kaldirac": taraf_durum(m, "kaldirac"),
            "sol_usd": m.fiyat.sol_usd_hizli(), "bas": gun_basi()}


def gun_ozeti(m, taraf: str) -> dict:
    bas = gun_basi()
    gercek = 1 if m.kasa.mod(taraf) == "gercek" else 0
    rows = m.db.q("SELECT * FROM pozisyon WHERE taraf=? AND defter='ana' AND durum='kapali' AND gercek=? AND kapanis_ts>=?"
                  " ORDER BY pnl DESC", (taraf, gercek, bas))
    su = m.fiyat.sol_usd_hizli()
    kap = [_kapali(m, p, su) for p in rows]
    return {"n": len(kap), "kazanan": sum(1 for x in kap if x["pnl_usd"] > 0),
            "pnl_usd": sum(x["pnl_usd"] for x in kap), "en_iyi": kap[:3], "en_kotu": kap[-3:][::-1] if len(kap) > 3 else [],
            "acilan": m.db.val("SELECT COUNT(*) FROM pozisyon WHERE taraf=? AND defter='ana' AND gercek=? AND acilis_ts>=?",
                               (taraf, gercek, bas), 0)}
