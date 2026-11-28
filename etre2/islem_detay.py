"""9 Kas: işlem ayrıntısı (Terminal paneli) — tek bir ana defter işleminin tam hikâyesi: hangi sinyalle, hangi kuralla açıldı,
giriş fiyatı ve gecikme, kısmi satışlar, çıkış nedeni, maliyet dökümü, fiyat yolu (mum) ve Türkçe açıklama.
Ayrıca işlem defteri (blotter): iki tarafın kapanmış + açık işlemleri tek listede."""
from __future__ import annotations

import json
import logging
import time

from . import durum as DR
from . import kurallar as KR
from .kurallar import neden_tr
from .trader import ad

log = logging.getLogger("islem_detay")
_HL_ONBELLEK: dict = {}
KURAL_TR = {
    "kural_buyuk": "büyük alım kuralı", "genc_pilot": "genç havuz pilotu (küçük boy)", "kural_bant": "ek alım bandı", "kural_oran": "alım/likidite oranı kuralı",
    "cep_kosucu": "koşucu cebi",
    None: "kural kaydı yok",
}
ISLEM_TR = {"alim": "alım", "satim": "satış", "acilis": "açılış", "ekleme": "ekleme", "azaltma": "azaltma", "kapanis": "kapanış"}
ISLEM_NEDEN_TR = {"kopya": "kopya girişi", "ayna": "trader'ın satışına ayna", "ana_para": "ana para çıkarıldı",
                  "trader_satti": "trader tamamen sattı"}


def _js(s):
    try:
        return json.loads(s) if isinstance(s, str) else (s or {})
    except (TypeError, ValueError):
        return {}


def _sure(sn: float) -> str:
    sn = max(0, int(sn))
    if sn < 3600:
        return f"{sn // 60} dk"
    if sn < 86400:
        return f"{sn // 3600} sa {sn % 3600 // 60} dk"
    return f"{sn // 86400} g {sn % 86400 // 3600} sa"


def _para(x: float, birim: str) -> str:
    return f"{x:,.4f} SOL".replace(",", "X").replace(".", ",").replace("X", ".") if birim == "SOL" else \
        f"{x:,.2f} $".replace(",", "X").replace(".", ",").replace("X", ".")


def _yuz(x: float | None) -> str:
    if x is None:
        return "—"
    return f"{'+' if x > 0 else '−' if x < 0 else ''}%{abs(x) * 100:.1f}".replace(".", ",")


def _mumlar_spot(m, mint: str, t0: float, t1: float) -> list[dict]:
    """1 dk mumlar: ana DB (son 3 gün) + arşiv. Çok uzun işlemde ≤ 600 noktaya seyreltilir."""
    q = "SELECT ts, o, h, l, c FROM mum WHERE varlik=? AND ts>=? AND ts<=? ORDER BY ts"
    rows = {r["ts"]: dict(r) for r in m.arsiv.q(q, (mint, int(t0), int(t1)))}
    rows.update({r["ts"]: dict(r) for r in m.db.q(q, (mint, int(t0), int(t1)))})
    out = [rows[k] for k in sorted(rows)]
    return _seyrelt(out)


def _seyrelt(out: list[dict], n: int = 600) -> list[dict]:
    if len(out) <= n:
        return out
    adim = len(out) / n
    yeni = []
    for i in range(n):
        parca = out[int(i * adim): int((i + 1) * adim)] or [out[min(len(out) - 1, int(i * adim))]]
        yeni.append({"ts": parca[0]["ts"], "o": parca[0]["o"], "h": max(x["h"] for x in parca),
                     "l": min(x["l"] for x in parca), "c": parca[-1]["c"]})
    return yeni


def _mumlar_hl(coin: str, t0: float, t1: float) -> list[dict]:
    """Hyperliquid mumları (herkese açık uç). Aralık kadar aralık: ≤ 1 gün 5 dk, ≤ 4 gün 15 dk, üstü 1 sa. 60 sn önbellek."""
    import httpx
    sure = t1 - t0
    ara = "5m" if sure <= 86400 else "15m" if sure <= 4 * 86400 else "1h"
    k = (coin, ara, int(t0 // 60), int(t1 // 60))
    o = _HL_ONBELLEK.get(k)
    if o and time.time() - o[0] < 60:
        return o[1]
    for deneme in range(3):
        try:
            r = httpx.post("https://api.hyperliquid.xyz/info", timeout=15, json={
                "type": "candleSnapshot", "req": {"coin": coin, "interval": ara, "startTime": int(t0 * 1000),
                                                  "endTime": int(t1 * 1000)}}).json()
            out = [{"ts": x["t"] / 1000, "o": float(x["o"]), "h": float(x["h"]), "l": float(x["l"]), "c": float(x["c"])}
                   for x in r or []]
            if len(_HL_ONBELLEK) > 200:
                _HL_ONBELLEK.clear()
            _HL_ONBELLEK[k] = (time.time(), out)
            return out
        except Exception:  # noqa: BLE001
            time.sleep(1.0 * (deneme + 1))
    return []


def islem_detay(m, pid: int) -> dict | None:
    p = m.db.one("SELECT * FROM pozisyon WHERE id=?", (pid,))
    if not p:
        return None
    p = dict(p)
    spot = p["taraf"] == "spot"
    birim = (str(p.get("birim") or "SOL").upper() if spot else "USD")     # spot: pozisyonun hesap birimi (SOL | USDC)
    su = m.fiyat.sol_usd_hizli() if hasattr(m.fiyat, "sol_usd_hizli") else 0.0
    dj = _js(p.get("durum_json"))
    t = m.kayit.get(p["trader_id"]) if p.get("trader_id") else None
    s = m.db.one("SELECT * FROM sinyal WHERE id=?", (p["sinyal_id"],)) if p.get("sinyal_id") else None
    s = dict(s) if s else None
    sx = _js(s.get("ekstra")) if s else {}
    acik = p["durum"] != "kapali"
    ozet = (DR._acik_spot(m, p, su) if spot else DR._acik_kal(m, p)) if acik else DR._kapali(m, p, su)
    islemler = [dict(r) for r in m.db.q("SELECT id, ts, tur, miktar, fiyat, tutar, ucret, neden, gercek, durum, ham FROM islem"
                                        " WHERE pozisyon_id=? ORDER BY ts, id", (pid,))]
    # kısmi satışlarda trader'ın kendi satışı (ayna)
    for i in islemler:
        h = _js(i.pop("ham"))
        i["tur_tr"] = ISLEM_TR.get(i["tur"], i["tur"])
        i["neden_tr"] = ISLEM_NEDEN_TR.get(i["neden"]) or neden_tr(i["neden"]) if i.get("neden") else ""
        if h.get("sinyal"):
            ts_ = m.db.one("SELECT usd, oran, ts FROM sinyal WHERE id=?", (h["sinyal"],))
            if ts_:
                i["trader_satis"] = {"usd": ts_["usd"], "oran": ts_["oran"], "ts": ts_["ts"]}
        if spot and p.get("giris_fiyat") and i.get("fiyat"):
            i["x"] = i["fiyat"] / p["giris_fiyat"]
    olaylar = [dict(r) for r in m.db.q("SELECT ts, tur, metin FROM olay WHERE tur IN ('acilis','kismi','kapanis','uyari')"
                                       " AND json_extract(veri,'$.pozisyon')=? ORDER BY ts", (pid,))]
    t0 = (s["ts"] if s else p["acilis_ts"]) - 600
    t1 = (p["kapanis_ts"] or time.time()) + (900 if p["kapanis_ts"] else 0)
    try:
        mum = _mumlar_spot(m, p["varlik"], t0, t1) if spot else _mumlar_hl(p["varlik"], t0, t1)
    except Exception:  # noqa: BLE001
        log.exception("işlem mumları")
        mum = []

    # ---------------------------------------------------------------- açıklama (Türkçe, sade)
    A: list[str] = []
    tad = DR._tad(m, p)
    if spot:
        if s:
            gec = (p["acilis_ts"] - s["ts"]) if s.get("ts") else p.get("gecikme_sn")
            A.append(f"{tad}, {_para(s['usd'] or 0, 'USD')} tutarında {p['sembol'] or 'token'} aldı "
                     f"({'zincirden' if (s.get('kaynak') or '').startswith('zincir') else 'FOMO akışından'} yakalandı).")
            # 28 Kas (kullanıcı: "3000 üstü alımdan aldı diyor ama 354 $'lık almış"): açıklama HER işlemde büyük alım kuralının
            # koşullarını yazıyordu. Artık işlemin kendi kuralına göre (koşucu cebi / genç havuz pilotu / büyük alım).
            kn = s.get("karar_neden")
            oz = dj.get("oz") or {}
            if kn == "cep_kosucu" or oz.get("cep") == "kosucu":
                C = m.ayar["cep"]
                A.append(f"Giriş nedeni: koşucu cebi — piyasa değeri {float(C['kosucu_mcap_alt']) / 1000:.0f}–{float(C['kosucu_mcap_ust']) / 1000:.0f} bin $"
                         + (f" (girişte {_para(oz['mcap'], 'USD')})" if oz.get("mcap") else "")
                         + f", trader puanı ≥ {float(C['kosucu_min_puan']):.0f}" + (f" (girişte {float(oz['puan']):.0f})" if oz.get("puan") is not None else "")
                         + f", alım ≥ {float(C['kosucu_min_usd']):.0f} $; trader'ın bu tokende 24 saatteki ilk alımı. "
                           "Büyük alım kuralı bu alımı elemişti (küçük alım / sığ ya da genç havuz / trend); cep küçük sabit boyla alır.")
                Kk = KR.spot_kural_cep(KR.spot_kural(m.ayar), "kosucu")
                A.append(f"Çıkış kuralı (koşucu): stop −%{Kk.stop * 100:.0f}, ana para {Kk.ana_x:g}x'te yarısı, kademe "
                         f"{'·'.join(f'{x[0]:g}' for x in Kk.merdiven)}x"
                         + (f", zirveden −%{Kk.zirve_dusus * 100:.0f} düşüşte kalan" if Kk.zirve_dusus > 0 else "")
                         + "; süreli kâr yok; trader satınca aynı oranda.")
            elif kn == "genc_pilot":
                A.append("Giriş nedeni: genç havuz pilotu — havuz 24 saatten genç ve fiyat trader'ın alımından sonra kaçmış; çeyrek boy.")
            else:
                A.append(f"Giriş nedeni: {KURAL_TR.get(kn, kn)} — "
                         f"alım ≥ {m.ayar.get('spot.kopya_min_usd'):,.0f} $ ve likidite ≥ {m.ayar.get('spot.kopya_min_lik') / 1000:,.0f} bin $, "
                         "trader'ın bu tokende 24 saatteki ilk alımı.".replace(",", "."))
            if gec is not None:
                A.append(f"Trader'dan {gec:.1f} sn sonra girdik; giriş fiyatı trader'ın fiyatına göre {_yuz(p.get('kayma_pct'))}.")
        if birim == "SOL":
            A.append(f"Tutar {_para(p['maliyet'] or 0, 'SOL')} (≈ {_para((p['maliyet'] or 0) * (p.get('sol_usd_acilis') or su), 'USD')}).")
        else:                                              # USDC pozisyonu: tutar zaten dolar
            A.append(f"Tutar {_para(p['maliyet'] or 0, birim)}.")
        sat = [i for i in islemler if i["tur"] == "satim"]
        if sat:
            A.append("Satışlar: " + "; ".join(f"x{(i.get('x') or 0):.2f}'de {i['neden_tr'] or 'satış'}"
                                              + (f" (trader pozisyonunun %{(i['trader_satis']['oran'] or 0) * 100:.0f}'ını sattı)"
                                                 if i.get("trader_satis") and i["trader_satis"].get("oran") else "")
                                              for i in sat) + ".")
        if p.get("zirve") and p.get("dip"):
            A.append(f"Pozisyon açıkken en yüksek x{p['zirve']:.2f}, en düşük x{p['dip']:.2f} gördü.")
    else:
        if s:
            A.append(f"{tad} Hyperliquid'de {p['varlik']} {p['yon']} açtı (pozisyonu {_para(s['usd'] or 0, 'USD')}, "
                     f"kendi kaldıracı {sx.get('kaldirac', '—')}x, hesabı {_para(sx.get('hesap') or 0, 'USD')}).")
        if dj.get("secim"):
            A.append(f"Seçimli kopya: trader son {m.ayar.get('kaldirac.secim_gun')} günde kapattığı işlemlerde ortalama "
                     f"> %{m.ayar.get('kaldirac.secim_min_ort') * 100:.1f} getirmiş; coin hacimde ilk {m.ayar.get('kaldirac.secim_coin_n')} altcoin içinde.")
            if dj.get("cep") == "bant":
                A.append(f"Bant cebi: trader'ın ortalaması seçim eşiğinin hemen altında (%{float(m.ayar.get('kal_cep.bant_alt') or 0) * 100:g}–"
                         f"%{m.ayar.get('kaldirac.secim_min_ort') * 100:g}); cebin dönem anahtarı açık olduğu için küçük sınırla kopyalandı.")
            A.append(f"Kural: {p['kaldirac']:.0f}x, teminat {_para(p['maliyet'] or 0, 'USD')} (kasa × {float(m.ayar.get('kaldirac.secim_marj_oran') or 0.5):g} / "
                     f"{m.ayar.get('kaldirac.secim_maks_poz')} × kanıt çarpanı), {'fiyat %' + format(float(m.ayar.get('kaldirac.secim_stop_fiyat_pct') or 0), 'g') + ' aleyhe gelince stop' if float(m.ayar.get('kaldirac.secim_stop_fiyat_pct') or 0) > 0 else 'stop yok'}; "
                     f"trader kapatınca ya da {m.ayar.get('kaldirac.secim_maks_saat'):.0f} saat dolunca çıkılır.")
        elif dj.get("trend"):
            A.append("Trend modu pozisyonu (7/14/30 gün yön çoğunluğu).")
        A.append(f"Teminat {_para(p['maliyet'] or 0, 'USD')}, büyüklük {_para(p.get('notional') or 0, 'USD')}, giriş {p['giris_fiyat']:.6g}"
                 + (f", likidasyon {p['likidasyon']:.6g}" if p.get("likidasyon") else "") + ".")
        A.append(f"Ücret {_para(p.get('ucret') or 0, 'USD')}, fonlama {_para(p.get('funding') or 0, 'USD')}.")
    if p["kapanis_ts"]:
        A.append(f"Kapanış: {neden_tr(p['cikis_neden'])}, {_sure(p['kapanis_ts'] - p['acilis_ts'])} sonra. "
                 f"Sonuç {_yuz(p.get('sonuc_pct'))} ({_para(p.get('pnl') or 0, birim)}).")
    else:
        A.append(f"Hâlâ açık ({_sure(time.time() - p['acilis_ts'])}).")

    return {
        "id": pid, "taraf": p["taraf"], "birim": birim, "sembol": p["sembol"] or p["varlik"], "varlik": p["varlik"], "yon": p["yon"],
        "durum": p["durum"], "acilis_ts": p["acilis_ts"], "kapanis_ts": p["kapanis_ts"], "giris": p["giris_fiyat"],
        "trader_fiyat": p.get("trader_fiyat"), "son": p.get("son_fiyat"), "kaldirac": p.get("kaldirac"),
        "likidasyon": p.get("likidasyon"), "zirve": p.get("zirve"), "dip": p.get("dip"), "gecikme_sn": p.get("gecikme_sn"),
        "kayma_pct": p.get("kayma_pct"), "ucret": p.get("ucret"), "funding": p.get("funding"), "kira": p.get("kira"), "neden": neden_tr(p["cikis_neden"]) if p.get("cikis_neden") else None,
        "ozet": ozet, "trader": {"id": p.get("trader_id"), "ad": DR._tad(m, p), "kimlik": (t or {}).get("kimlik"),
                                 "durum": (t or {}).get("durum"), "puan": (t or {}).get("puan")},
        "sinyal": ({k: s.get(k) for k in ("ts", "alinan_ts", "usd", "fiyat_usd", "kaynak", "karar_neden")} | {"ekstra": sx}) if s else None,
        "islemler": islemler, "olaylar": olaylar, "mum": mum, "aciklama": A, "durum_json": dj,
        # 28 Kas: işlemin kendi çıkış seviyeleri (koşucu cebinde ana para 2x) ve giriş kuralının okunur adı
        "olcek": _olcek(m, dj) if spot else None,
        "kural_tr": KURAL_TR.get((s or {}).get("karar_neden"), (s or {}).get("karar_neden")) if spot else
                    ("bant cebi" if dj.get("cep") == "bant" else "seçimli kopya" if dj.get("secim") else None),
    }


def _olcek(m, dj: dict) -> list:
    """[stop katsayısı, ana para katsayısı] — pozisyonun cebine göre (panel grafiğindeki seviyeler)."""
    K = KR.spot_kural_cep(KR.spot_kural(m.ayar), "kosucu" if (dj.get("oz") or {}).get("cep") == "kosucu" else None)
    return [1 - K.stop, K.ana_x]


def islem_defteri(m, gun: float = 14, limit: int = 400) -> list[dict]:
    """İki tarafın ana defter işlemleri (açık + kapalı), en yeni önce; panelde filtrelenir."""
    su = m.fiyat.sol_usd_hizli() if hasattr(m.fiyat, "sol_usd_hizli") else 0.0
    bas = time.time() - gun * 86400
    out = []
    for p in m.db.q("SELECT * FROM pozisyon WHERE defter='ana' AND acilis_ts>=? ORDER BY acilis_ts DESC LIMIT ?", (bas, limit)):
        p = dict(p)
        spot = p["taraf"] == "spot"
        # 24 Kas (Neon denetimi): liste sim + gerçek kayıtları karıştırıyordu -> her masa yalnız geçerli modunun işlemleri
        if int(p.get("gercek") or 0) != (1 if m.kasa.mod(p["taraf"]) == "gercek" else 0):
            continue
        try:
            if p["durum"] == "kapali":
                o = DR._kapali(m, p, su)
            elif p["durum"] == "acik":
                o = DR._acik_spot(m, p, su) if spot else DR._acik_kal(m, p)
            else:
                continue
        except Exception:  # noqa: BLE001
            continue
        dj = _js(p.get("durum_json"))
        out.append({"id": p["id"], "taraf": p["taraf"], "sembol": p["sembol"] or p["varlik"], "yon": p["yon"],
                    "durum": p["durum"], "trader": o.get("trader"), "acilis": p["acilis_ts"], "kapanis": p["kapanis_ts"],
                    "sonuc": o.get("sonuc"), "pnl_usd": o.get("pnl_usd"), "maliyet_usd": o.get("maliyet_usd") or o.get("teminat"),
                    "neden": neden_tr(p["cikis_neden"]) if p.get("cikis_neden") else ("açık" if p["durum"] == "acik" else ""),
                    "kaldirac": p.get("kaldirac"), "gecikme": p.get("gecikme_sn"), "kayma": p.get("kayma_pct"),
                    "tur": "seçim" if dj.get("secim") else "trend" if dj.get("trend") else ("kural" if spot else "kopya")})
    return out
