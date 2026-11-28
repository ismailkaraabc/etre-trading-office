"""Canlı durum verisi — panelin sol ekranı, Telegram 5 dk görseli ve gün sonu özeti AYNI veriden üretilir."""
from __future__ import annotations

import json
import logging
import time

from . import muhasebe as MH
from .kurallar import neden_tr
from .trader import ad


def _tad(m, p: dict) -> str:
    """4 Kas: uzlaşı pozisyonları sanal trader 0 ile açılır (kaldirac.masa.UZLASI); panel ve Telegram '?' gösteriyordu
    -> 'UZLAŞI ×n' (n: tetikteki trader sayısı, pozisyonda varsa)."""
    if not p.get("trader_id"):
        try:
            dj = json.loads(p.get("durum_json") or "{}")
            n = dj.get("uzlasi_n")
        except (TypeError, ValueError):
            n, dj = None, {}
        if dj.get("trend"):
            return "TREND"
        return f"UZLAŞI ×{int(n)}" if n else "UZLAŞI"
    return ad(m.kayit.get(p["trader_id"]))
from .yardim import gun_basi


def durum_etiket(m, taraf: str, a: dict, p: dict) -> list[str]:
    """11 Kas (kullanıcı: "ne olduğu ne yapıldığı açıkça görülebilmeli"): açık işlemin şu anki hali, kısa etiketler.
    Panel (Genel) ve Telegram kartı aynı listeyi gösterir."""
    et, h = [], a.get("h") or {}
    yas_sa = (a.get("yas") or 0) / 3600
    if taraf == "spot":
        x, z = float(a.get("x") or 1), float(a.get("zirve") or 1)
        alt = 1 - float(m.ayar.get("spot.stop_pct")) / 100
        kademe = int(p.get("merdiven") or 0)
        if a.get("ana_para"):
            et.append("ana para alındı")
        if kademe:
            et.append(f"{kademe}. kademe satıldı")
        if (h.get("geri_usd") or 0) > 0 and not a.get("ana_para") and not kademe:
            et.append(f"kısmi satış · %{(h.get('ic_pay') or 0) * 100:.0f} içeride")
        if x < alt + 0.12:
            et.append(f"stopa %{max(0.0, (x - alt) / x * 100):.0f}")
        if z >= float(m.ayar.get("spot.zirve_kur_x") or 1.2) and x < z * 0.85:
            et.append(f"zirve {z:.2f}x'ten geri".replace(".", ","))
        maks = float(m.ayar.get("spot.maks_saat") or 48)
    else:
        kal = (p.get("kalan") or 0) / (p.get("miktar") or 1) if p.get("miktar") else 1
        if (h.get("geri_usd") or 0) > 0 and kal < 0.999:
            et.append(f"trader azalttı · %{kal * 100:.0f} içeride")
        lu = a.get("liq_uzak")
        if lu is not None and lu < 0.3:
            et.append(f"likidasyona %{lu * 100:.0f}")
        maks = float(m.ayar.get("kaldirac.secim_maks_saat") or 48)
    if a.get("deneme"):
        et.append("deneme · yarım tutar")
    if maks and yas_sa >= maks - 6:
        kalan = maks - yas_sa
        et.append(f"{maks:.0f} sa sınırı doldu · kapanıyor" if kalan <= 0 else
                  f"{maks:.0f} sa sınırına <1 sa" if kalan < 1 else f"{maks:.0f} sa sınırına {kalan:.0f} sa")
    return et


def _acik_spot(m, p: dict, su: float) -> dict:
    """2 Kas: rakamlar muhasebe.spot_islem'den (yatırılan / geri alınan / içeride / içerideki K/Z / toplam K/Z)."""
    h = MH.spot_islem(m, p, su)
    t = m.kayit.get(p["trader_id"])
    return {"id": p["id"], "sembol": p["sembol"], "trader": _tad(m, p), "yas": time.time() - p["acilis_ts"],
            "x": p.get("son_x") or 1.0, "sonuc": h["kz_pct"], "deger_usd": h["ic_usd"], "maliyet_usd": h["yatirilan_usd"],
            "gelen_usd": h["geri_usd"], "pnl_usd": h["kz_usd"], "h": h,
            "zirve": p.get("zirve") or 1.0, "dip": p.get("dip") or 1.0,
            "ana_para": bool(p["ana_para"]), "deneme": bool(p["deneme"]), "mint": p["varlik"],
            # 29 Eki (kullanıcı): fiyat değişimi ayrı gösterilir (sonuç kısmi satış ve ücretleri de içerir)
            "fiyat_deg": (p["son_fiyat"] / p["giris_fiyat"] - 1) if p["son_fiyat"] and p["giris_fiyat"] else None,
            "giris": p["giris_fiyat"], "son": p["son_fiyat"], "tid": p["trader_id"]}


def _acik_kal(m, p: dict) -> dict:
    long = p["yon"] == "long"
    upnl = ((p["son_fiyat"] or p["giris_fiyat"]) - p["giris_fiyat"]) * (p["kalan"] or 0) * (1 if long else -1)
    dj = json.loads(p["durum_json"] or "{}")
    r = (dj.get("gr", 0) + upnl - (p["ucret"] or 0) - (p["funding"] or 0)) / (p["maliyet"] or 1)
    t = m.kayit.get(p["trader_id"])
    h = MH.kal_islem(p, dj.get("gr", 0), upnl)
    return {"id": p["id"], "sembol": p["varlik"], "yon": p["yon"], "h": h, "kaldirac": p["kaldirac"], "trader": _tad(m, p),
            "yas": time.time() - p["acilis_ts"], "sonuc": r, "teminat": p["maliyet"], "upnl": upnl,
            "notional": (p["kalan"] or 0) * (p["son_fiyat"] or p["giris_fiyat"] or 0), "likidasyon": p["likidasyon"],
            "giris": p["giris_fiyat"], "son": p["son_fiyat"], "deneme": bool(p["deneme"]),
            "pnl_usd": r * (p["maliyet"] or 0), "tid": p["trader_id"],
            # 29 Eki (kullanıcı: 57$ büyüklük, %63 ama 6$ kâr?): % teminata göredir; ham fiyat değişimi ayrıca verilir
            "fiyat_deg": (p["son_fiyat"] / p["giris_fiyat"] - 1) if p["son_fiyat"] and p["giris_fiyat"] else None,
            "liq_uzak": (abs((p["son_fiyat"] or 0) - p["likidasyon"]) / p["son_fiyat"]) if p["likidasyon"] and p["son_fiyat"] else None}


def _kapali(m, p: dict, su: float) -> dict:
    t = m.kayit.get(p["trader_id"])
    h = MH.spot_islem(m, p, su) if p["taraf"] == "spot" else MH.kal_islem(p, 0.0, 0.0)
    if (p.get("birim") or "SOL") == "USDC":
        su = 1.0                                            # v3: USDC pozisyonu zaten dolar
    pnl_usd = (p["pnl"] or 0) * ((p["sol_usd_kapanis"] or su) if p["taraf"] == "spot" else 1)
    maliyet_usd = (p["maliyet"] or 0) * ((p["sol_usd_acilis"] or su) if p["taraf"] == "spot" else 1)
    return {"id": p["id"], "sembol": p["sembol"] or p["varlik"], "trader": _tad(m, p), "sonuc": p["sonuc_pct"] or 0,
            "pnl_usd": pnl_usd, "maliyet_usd": maliyet_usd, "neden": neden_tr(p["cikis_neden"]), "sure": (p["kapanis_ts"] or 0) - p["acilis_ts"],
            "ts": p["kapanis_ts"], "yon": p.get("yon"), "kaldirac": p.get("kaldirac"), "tid": p["trader_id"],
            "neden_kod": p["cikis_neden"], "acilis": p["acilis_ts"], "deneme": bool(p.get("deneme")), "h": h,
            "mint": p.get("varlik")}


def _sayi(x: float) -> str:
    """Kural etiketi sayısı: 1,5 · 30 · 3.000 (Türkçe, gereksiz ondalık yok)."""
    x = float(x)
    if abs(x - round(x)) < 1e-9:
        return f"{int(round(x)):,}".replace(",", ".")
    return f"{x:.2f}".rstrip("0").replace(".", ",")


def _kanit_etiket(m, taraf: str) -> tuple[float, str | None]:
    """(boy çarpanı, etiket): kanıta bağlı boy açıksa masanın düzeyi, ör. 'kanıt: pilot ×0,5 · 4/30'."""
    r = getattr(m, "risk", None)
    if r is None or not m.ayar.get("risk.aktif"):
        return 1.0, None
    try:
        k = r.karne(taraf)
    except Exception:  # noqa: BLE001
        return 1.0, None
    ad = {"pilot": "pilot", "zayif": "zayıf", "aday": "aday", "kanit": "kanıtlı"}.get(k["duzey"], k["duzey"])
    et = f"kanıt: {ad} ×{_sayi(k['carpan'])}"
    if k["duzey"] == "pilot":
        et += f" · {k['n']}/{_sayi(m.ayar.get('risk.min_n') or 30)}"
    if k.get("dusus_etkin"):
        et += " · düşüş"
    return float(k["carpan"]), et


def kural_ozet(m, taraf: str) -> dict:
    """11 Kas (Bilanço tasarımı): taraf başlığındaki giriş / çıkış etiketleri, canlı ayarlardan (panel + Telegram aynı).
    14 Kas: boy etiketi kanıt çarpanıyla gerçek boyu gösterir (önce %8 yazıp %4 açıyordu), kanıt düzeyi etiketi eklendi,
    kaldıraçta 'stop yok' yerine yürürlükteki fiyat stopu."""
    A = m.ayar
    rk, kanit = _kanit_etiket(m, taraf)
    if taraf == "spot":
        giris = [f"alım ≥{_sayi(A.get('spot.kopya_min_usd'))} $", f"likidite ≥{_sayi(float(A.get('spot.kopya_min_lik')) / 1000)} bin $"]
        if float(A.get("spot.kopya_maks_lik") or 0) > 0:          # 19 Kas: üst sınır
            giris[-1] = (f"likidite {_sayi(float(A.get('spot.kopya_min_lik')) / 1000)} bin–"
                         f"{_sayi(float(A.get('spot.kopya_maks_lik')) / 1e6)} M $")
        if A.get("spot.kopya_min_puan"):
            giris.append(f"puan ≥{_sayi(A.get('spot.kopya_min_puan'))}")
        if A.get("spot.trend_suzgec"):
            giris.append(f"trend {_sayi(A.get('spot.trend_saat') or 12)} sa ↑")
        if A.get("spot.kalabalik_24sa"):
            giris.append(f"kalabalık <{_sayi(A.get('spot.kalabalik_24sa'))}/24 sa")
        if float(A.get("spot.kopya_min_yas_sa") or 0) > 0:        # 19 Kas: genç havuz süzgeci
            giris.append(f"havuz ≥{_sayi(float(A.get('spot.kopya_min_yas_sa')) / 24)} gün")
        # 28 Kas: spot cepleri (spot/cep.py) — boy, çekirdeğin dönem anahtarı çarpanıyla gerçek boyu gösterir (önce %4 yazıp %2
        # açıyordu); dönem anahtarının durumu ve koşucu cebi ayrı etiketlerde.
        sc = getattr(m, "spot_cep", None)
        cep_acik = bool(sc and sc.aktif())
        ck = sc.kat_cekirdek() if cep_acik else 1.0
        giris.append(f"boy %{_sayi(float(A.get('spot.kasa_pct') or 0) * rk * ck)}")
        if kanit:
            giris.append(kanit)
        if cep_acik:
            giris.append("dönem anahtarı açık: tam boy" if sc.anahtar("cekirdek") else f"dönem anahtarı kapalı: boy ×{_sayi(ck)}")
            C = A["cep"]
            if C.get("kosucu_aktif"):
                kosucu_acik = sc.anahtar("kosucu")
                giris.append(f"koşucu cebi: piyasa değeri {_sayi(float(C['kosucu_mcap_alt']) / 1000)}–{_sayi(float(C['kosucu_mcap_ust']) / 1000)} bin $"
                             f" · puan ≥{_sayi(C['kosucu_min_puan'])} · alım ≥{_sayi(C['kosucu_min_usd'])} $")
                giris.append(f"koşucu boy %{_sayi(C['kosucu_boy_pct' if kosucu_acik else 'kosucu_boy_pct_tohum'])}"
                             f" · en çok {_sayi(C['kosucu_maks_acik' if kosucu_acik else 'kosucu_maks_acik_tohum'])} açık"
                             f" · günde {_sayi(C['kosucu_gunluk' if kosucu_acik else 'kosucu_gunluk_tohum'])}"
                             f" · bütçe −{_sayi(C['kosucu_butce'])}")
        cikis = [f"stop −%{_sayi(A.get('spot.stop_pct'))}", f"ana para {_sayi(A.get('spot.ana_para_x'))}x"]
        mer = [_sayi(x[0]) for x in (A.get("spot.merdiven") or [])]
        if mer:
            cikis.append(f"kademe {'·'.join(mer)}x")
        if float(A.get("spot.zirve_dusus_pct") or 0) > 0:
            cikis.append(f"zirveden −%{_sayi(A.get('spot.zirve_dusus_pct'))}")
        cikis += ["ayna satış", f"{_sayi(A.get('spot.maks_saat'))} sa"]
        if cep_acik and A["cep"].get("kosucu_aktif"):
            from . import kurallar as KR
            Kk = KR.spot_kural_cep(KR.spot_kural(A), "kosucu")
            cikis.append(f"koşucu: ana para {_sayi(Kk.ana_x)}x'te yarım · kademe {'·'.join(_sayi(x[0]) for x in Kk.merdiven)}x · süreli kâr yok")
        # seviye çubuğunun uçları: stop katsayısı ↔ ana paranın geri alındığı katsayı
        return {"giris": giris, "cikis": cikis,
                "olcek": [1 - float(A.get("spot.stop_pct")) / 100, float(A.get("spot.ana_para_x"))]}
    if not A.get("kaldirac.secim_ana"):
        return {"giris": ["seçimli kopya kapalı"], "cikis": []}
    # 28 Kas: kaldıraç cepleri (kaldirac/cep.py) — pozisyon ve net yön sınırı dönem anahtarına göre YÜRÜRLÜKTEKİ değerle yazılır
    # (önce ayardaki 15 / 8 yazıyordu, anahtar kapalıyken masa 9 / 4 uyguluyor). Teminat hesabındaki bölen ayardaki sayıdır.
    kc = getattr(m, "kal_cep", None)
    cep_acik = bool(kc and kc.aktif())
    n_ayar, net_ayar = int(A.get("kaldirac.secim_maks_poz") or 10), int(A.get("kaldirac.secim_net") or 0)
    n_lim = kc.poz_siniri(n_ayar) if cep_acik else n_ayar
    net_lim = kc.net_siniri(net_ayar) if cep_acik else net_ayar
    giris = [f"{_sayi(A.get('kaldirac.secim_gun'))} gün getiri >%{_sayi(float(A.get('kaldirac.secim_min_ort')) * 100)}", "altcoin",
             f"{_sayi(A.get('kaldirac.secim_kaldirac'))}x", f"en çok {_sayi(n_lim)}", f"net yön ≤{_sayi(net_lim)}"]
    n = float(n_ayar)
    giris.append(f"teminat %{_sayi(float(A.get('kaldirac.secim_marj_oran') or 0.5) / n * 100 * rk)}")
    if kanit:
        giris.append(kanit)
    if cep_acik:
        giris.append(f"dönem anahtarı açık: {_sayi(n_ayar)} / {_sayi(net_ayar)}" if kc.anahtar("cekirdek")
                     else f"dönem anahtarı kapalı (açıkken {_sayi(n_ayar)} / {_sayi(net_ayar)})")
        C = A["kal_cep"]
        if C.get("bant_aktif"):
            bant = f"bant cebi: getiri %{_sayi(float(C['bant_alt']) * 100)}–{_sayi(float(A.get('kaldirac.secim_min_ort')) * 100)}"
            giris.append(bant + (f" · açık, en çok {_sayi(C['bant_maks_poz'])} · bütçe −{_sayi(C['bant_butce'])} $" if kc.anahtar("bant")
                                 else " · kapalı (gölgede ölçülüyor)"))
    stop = float(A.get("kaldirac.secim_stop_fiyat_pct") or 0)
    cikis = ["trader kapatınca", "azaltınca orantılı", f"stop fiyat −%{_sayi(stop)}" if stop > 0 else "stop yok",
             f"{_sayi(A.get('kaldirac.secim_maks_saat'))} sa"]
    return {"giris": giris, "cikis": cikis}


def taraf_durum(m, taraf: str, son_n: int = 10, saat: float = 168) -> dict:   # 17 Kas: panel son 10 kapanan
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
    for a, p in zip(acik_l, acik):
        try:
            a["kademe"] = int(p.get("merdiven") or 0)
            a["etiket"] = durum_etiket(m, taraf, a, p)
        except Exception:  # noqa: BLE001  (etiket yalnız gösterim; durum ucunu düşürmesin)
            a["etiket"] = []
    # açık işlemler toplamı (panel/Telegram tablo alt satırı): spot ana para/değer, kaldıraç teminat/büyüklük; K/Z dolar
    acik_ozet = {"n": len(acik_l), "pnl_usd": sum(a["pnl_usd"] for a in acik_l),
                 "ana_usd": sum((a.get("maliyet_usd") if taraf == "spot" else a.get("teminat")) or 0 for a in acik_l),
                 "deger_usd": sum((a.get("deger_usd") if taraf == "spot" else a.get("notional")) or 0 for a in acik_l)}
    return {
        "taraf": taraf, "mod": k["mod"], "kasa": k, "sol_usd": su, "acik_ozet": acik_ozet,
        "acik": acik_l,
        "kapali": [_kapali(m, p, su) for p in kap], "bugun": bugun,
        # 23 Eki: 7 günlük "seri" kaldırıldı (panel ve görsel yalnız seri_tum çizer; her 4 sn ~93 KB boşa gidiyordu)
        "seri_birim": k["birim"] if taraf == "spot" else "USD",
        "seri_tum": _seri_tum(m, taraf),
        "oda": {"n": len(oda), "deneme": len(deneme), "aday": len(aday), "max": m.ayar.get(f"lab_{taraf}.oda_max"),
                "izlenen": len(m.kayit.liste(taraf, ("izleniyor", "aday", "oda", "deneme", "elendi")))},
        "son24": son24, "durdur": bool(m.ayar.get(f"genel.durdur_{taraf}")),
        "ayrim": MH.kasa_ayrimi(m, taraf),
        "kural": kural_ozet(m, taraf),
        "kopya": {"kaynak": m.ayar.get("spot.kopya_kaynak"), "min_usd": m.ayar.get("spot.kopya_min_usd"),
                  "min_lik": m.ayar.get("spot.kopya_min_lik"), "kasa_pct": m.ayar.get("spot.kasa_pct"),
                  "oran": m.ayar.get("spot.oran_min") if m.ayar.get("spot.oran_kural") else None,
                  "bantlar": m.ayar.get("spot.ek_bantlar") or [],
                  "min_puan": m.ayar.get("spot.kopya_min_puan"), "trend": bool(m.ayar.get("spot.trend_suzgec")),
                  "trend_saat": m.ayar.get("spot.trend_saat"),
                  "tavan_pct": 100 * float(m.ayar.get("boyut.maks_acik_oran") or 0)} if taraf == "spot" else
                 # 10 Kas: kaldıraç için de gönderilir (panel "N/10" sınırını sabit 10 yazıyordu)
                 {"kaynak": "secim" if m.ayar.get("kaldirac.secim_ana") else "kapali", "maks": m.ayar.get("kaldirac.secim_maks_poz"),
                  "net": m.ayar.get("kaldirac.secim_net"), "kaldirac": m.ayar.get("kaldirac.secim_kaldirac"),
                  "maks_saat": m.ayar.get("kaldirac.secim_maks_saat")},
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


def _seri_toplam(m, nokta: int = 900) -> list:
    """20 Kas (kullanıcı: "tüm kasam ne yapıyor, gerçeğe geçtiğimizden beri"): iki masanın $ toplamı. Her masa kendi geçerli
    modundan; iki masa aynı damgada yazılır (motor kasa_seri turu), damga eşleşmeyen nokta atlanır. Spot da $ (deger_usd: SOL
    fiyat etkisi dahil, toplam varlığın kendisi). Başlangıç = iki masanın da bu modda kaydı olduğu ilk an. 60 sn önbellek."""
    ms, mk = m.kasa.mod("spot"), m.kasa.mod("kaldirac")
    anahtar = ("toplam", ms, mk, nokta)
    o = _SERI_ONBELLEK.get(anahtar)
    if o and time.time() - o[0] < 60:
        return o[1]
    # 24 Kas: 0,1 sn yuvarlama sınırında eşleşmeyen nokta düşüyordu -> saniye + komşu saniye
    S = {int(x["ts"]): x["v"] for x in m.db.q("SELECT ts, deger_usd v FROM kasa_seri WHERE taraf='spot' AND mod=?"
                                                    " AND deger_usd IS NOT NULL", (ms,))}
    r = []
    for x in m.db.q("SELECT ts, deger_usd v FROM kasa_seri WHERE taraf='kaldirac' AND mod=? AND deger_usd IS NOT NULL"
                    " ORDER BY ts", (mk,)):
        t_ = int(x["ts"])
        s = S.get(t_, S.get(t_ - 1, S.get(t_ + 1)))
        if s is not None:
            r.append([x["ts"], s + x["v"]])
    if len(r) > nokta:
        adim = len(r) / nokta
        r = [r[int(i * adim)] for i in range(nokta)] + [r[-1]]
    _SERI_ONBELLEK[anahtar] = (time.time(), r)
    return r


def _kapanan(m, taraf: str, su: float, bas: float | None = None) -> dict:
    """Kapanan işlemlerin $ K/Z'si (geçerli mod). Spot SOL biriminde kapanıştaki SOL fiyatıyla, USDC'de olduğu gibi."""
    gercek = 1 if m.kasa.mod(taraf) == "gercek" else 0
    usd = ("pnl * CASE WHEN COALESCE(birim,'SOL')='SOL' THEN COALESCE(sol_usd_kapanis, ?) ELSE 1 END"
           if taraf == "spot" else "pnl + 0*?")
    r = m.db.one(f"SELECT COUNT(*) n, COALESCE(SUM(pnl > 0),0) w, COALESCE(SUM({usd}),0) kz FROM pozisyon WHERE taraf=?"
                 " AND defter='ana' AND durum='kapali' AND gercek=? AND kapanis_ts>=?",
                 (su, taraf, gercek, bas or 0)) or {}
    return {"n": int(r.get("n") or 0), "kazanan": int(r.get("w") or 0), "kz_usd": float(r.get("kz") or 0)}


def genel_ozet(m, out: dict) -> dict:
    """17 Kas (kullanıcı): üst band + Telegram kartı aynı rakamları gösterir — yatırılan / mevcut, açık işlemler (spot içerideki
    değer, kaldıraç teminat; ikisinin K/Z'si), kapanan işlemler (spot / kaldıraç), SOL fiyat etkisi, bugün, son 7 gün."""
    S, K = out["spot"], out["kaldirac"]
    su = out.get("sol_usd") or S.get("sol_usd") or 0
    AS, AK = S.get("ayrim") or {}, K.get("ayrim") or {}
    top = (S["kasa"].get("toplam_usd") or 0) + (K["kasa"].get("toplam_usd") or 0)
    yat = (AS.get("net_yatirilan_usd") or 0) + (AK.get("net_yatirilan_usd") or 0)
    oS, oK = S.get("acik_ozet") or {}, K.get("acik_ozet") or {}
    kS, kK = _kapanan(m, "spot", su), _kapanan(m, "kaldirac", su)

    def donem(bas: float) -> dict:
        a, b = _kapanan(m, "spot", su, bas), _kapanan(m, "kaldirac", su, bas)
        return {"n": a["n"] + b["n"], "kazanan": a["kazanan"] + b["kazanan"], "kz_usd": a["kz_usd"] + b["kz_usd"],
                "spot": a["kz_usd"], "kaldirac": b["kz_usd"]}

    return {
        "toplam_usd": top, "yatirilan_usd": yat, "degisim_usd": top - yat, "degisim_pct": (top / yat - 1) if yat else None,
        "acik": {"spot": {"n": oS.get("n", 0), "deger_usd": oS.get("deger_usd", 0), "maliyet_usd": oS.get("ana_usd", 0),
                          "kz_usd": oS.get("pnl_usd", 0)},
                 "kaldirac": {"n": oK.get("n", 0), "teminat_usd": oK.get("ana_usd", 0), "buyukluk_usd": oK.get("deger_usd", 0),
                              "kz_usd": oK.get("pnl_usd", 0)},
                 "kz_usd": (oS.get("pnl_usd") or 0) + (oK.get("pnl_usd") or 0)},
        "kapanan": {"spot": kS, "kaldirac": kK, "kz_usd": kS["kz_usd"] + kK["kz_usd"],
                    "n": kS["n"] + kK["n"], "kazanan": kS["kazanan"] + kK["kazanan"]},
        "sol": {"etki_usd": AS.get("sol_etkisi_usd") or 0, "bas": AS.get("sol_usd_bas"), "simdi": su,
                "zincir_farki_usd": AS.get("zincir_farki_usd") or 0,
                "birim": (S.get("kasa") or {}).get("birim") or "SOL"},
        "bugun": donem(gun_basi()), "hafta": donem(time.time() - 7 * 86400),
        "seri": _seri_toplam(m),          # 20 Kas: toplam kasa eğrisi (panel + Telegram)
    }


def tum(m) -> dict:
    out = {"ts": time.time(), "spot": taraf_durum(m, "spot"), "kaldirac": taraf_durum(m, "kaldirac"),
           "sol_usd": m.fiyat.sol_usd_hizli(), "bas": gun_basi()}
    try:
        out["genel"] = genel_ozet(m, out)
    except Exception:  # noqa: BLE001  (yalnız gösterim; durum ucunu düşürmesin)
        logging.getLogger(__name__).exception("genel özet hesaplanamadı")
    r = getattr(m, "risk", None)
    if r is not None:
        try:
            out["risk"] = r.ozet()                     # v3: kanıt düzeyi ve boy çarpanı (panel / kart)
        except Exception:  # noqa: BLE001
            pass
    for ad, nesne in (("cep", "spot_cep"), ("kal_cep", "kal_cep")):      # 28 Kas: cepler (dönem anahtarı, sınır, bütçe)
        c = getattr(m, nesne, None)
        if c is not None:
            try:
                out[ad] = c.ozet()
            except Exception:  # noqa: BLE001
                pass
    return out


SONUC_KOVA = [-1.0, -0.5, -0.3, -0.2, -0.1, 0.0, 0.1, 0.2, 0.3, 0.5, 1.0]


def detay(m, taraf: str, gun: int = 14) -> dict:
    """29 Eki (kullanıcı): tam ekran Detay modu — kasa döneminin (kasa serisi başı) kapanan işlemlerinden
    istatistik, günlük K/Z, sonuç dağılımı, çıkış nedenleri, trader katkısı ve uzun kapanan listesi."""
    gercek = 1 if m.kasa.mod(taraf) == "gercek" else 0
    seri = _seri_tum(m, taraf)
    bas = seri[0][0] if seri else 0
    su = m.fiyat.sol_usd_hizli()
    rows = m.db.q("SELECT * FROM pozisyon WHERE taraf=? AND defter='ana' AND durum='kapali' AND gercek=? AND kapanis_ts>=?"
                  " ORDER BY kapanis_ts DESC", (taraf, gercek, bas))
    kap = [_kapali(m, p, su) for p in rows]
    kaz = [x for x in kap if x["pnl_usd"] > 0]
    kay = [x for x in kap if x["pnl_usd"] <= 0]
    kz_top, ky_top = sum(x["pnl_usd"] for x in kaz), -sum(x["pnl_usd"] for x in kay)
    sonuclar = sorted(x["sonuc"] for x in kap)
    # en büyük düşüş: kasa serisinde zirveden en derin iniş (yatırma/çekme ayrıca düzeltilmez)
    zirve, dusus = 0.0, 0.0
    for _, v in seri:
        zirve = max(zirve, v or 0)
        if zirve > 0:
            dusus = min(dusus, (v or 0) / zirve - 1)
    gunler: dict = {}
    g0 = gun_basi() - (gun - 1) * 86400
    for i in range(gun):
        gunler[time.strftime("%Y-%m-%d", time.localtime(g0 + i * 86400 + 3600))] = {"pnl": 0.0, "n": 0, "w": 0}
    for x in kap:
        g = gunler.get(time.strftime("%Y-%m-%d", time.localtime(x["ts"] or 0)))
        if g is not None:
            g["pnl"] += x["pnl_usd"]
            g["n"] += 1
            g["w"] += x["pnl_usd"] > 0
    kova = [0] * (len(SONUC_KOVA) + 1)
    for s in sonuclar:
        kova[sum(1 for e in SONUC_KOVA if s >= e)] += 1
    neden: dict = {}
    trader: dict = {}
    saatler = [{"saat": f"{h:02d}", "pnl": 0.0, "n": 0, "w": 0} for h in range(24)]
    for x in kap:
        if x.get("ts"):
            h = time.localtime(x["ts"]).tm_hour
            saatler[h]["pnl"] += x["pnl_usd"]
            saatler[h]["n"] += 1
            saatler[h]["w"] += int(x["pnl_usd"] > 0)
        for d, k in ((neden, x["neden"]), (trader, x["tid"])):
            e = d.setdefault(k, {"n": 0, "pnl": 0.0, "w": 0, "toplam": 0.0, "ad": x["trader"]})
            e["n"] += 1
            e["pnl"] += x["pnl_usd"]
            e["w"] += x["pnl_usd"] > 0
            e["toplam"] += x["sonuc"]
    return {
        "bas": bas, "n": len(kap), "kazanan": len(kaz),
        "pnl_usd": kz_top - ky_top, "kazanc_usd": kz_top, "kayip_usd": ky_top,
        "pf": (kz_top / ky_top) if ky_top > 0 else None,
        "ort": sum(sonuclar) / len(sonuclar) if sonuclar else None,
        "medyan": sonuclar[len(sonuclar) // 2] if sonuclar else None,
        "ort_kazanc": sum(x["sonuc"] for x in kaz) / len(kaz) if kaz else None,
        "ort_kayip": sum(x["sonuc"] for x in kay) / len(kay) if kay else None,
        "ort_sure": sum(x["sure"] for x in kap) / len(kap) if kap else None,
        "en_iyi": max(kap, key=lambda x: x["pnl_usd"]) if kap else None,
        "en_kotu": min(kap, key=lambda x: x["pnl_usd"]) if kap else None,
        "maks_dusus": dusus,
        "gunluk": [{"gun": g, **v} for g, v in gunler.items()],
        "saatlik": saatler,
        "kova": {"sinir": SONUC_KOVA, "n": kova},
        "neden": sorted(({"ad": k, "n": v["n"], "pnl": v["pnl"], "w": v["w"], "ort": v["toplam"] / v["n"]}
                         for k, v in neden.items()), key=lambda x: -x["n"]),
        "trader": sorted(({"id": k, "ad": v["ad"], "n": v["n"], "pnl": v["pnl"], "w": v["w"], "ort": v["toplam"] / v["n"]}
                          for k, v in trader.items()), key=lambda x: -x["pnl"]),
        "son": kap[:60],
    }


def gun_ozeti(m, taraf: str) -> dict:
    bas = gun_basi()
    gercek = 1 if m.kasa.mod(taraf) == "gercek" else 0
    rows = m.db.q("SELECT * FROM pozisyon WHERE taraf=? AND defter='ana' AND durum='kapali' AND gercek=? AND kapanis_ts>=?"
                  " ORDER BY pnl DESC", (taraf, gercek, bas))
    su = m.fiyat.sol_usd_hizli()
    kap = [_kapali(m, p, su) for p in rows]
    return {"n": len(kap), "kazanan": sum(1 for x in kap if x["pnl_usd"] > 0),
            "pnl_usd": sum(x["pnl_usd"] for x in kap), "en_iyi": kap[:3], "en_kotu": kap[3:][-3:][::-1],
            "acilan": m.db.val("SELECT COUNT(*) FROM pozisyon WHERE taraf=? AND defter='ana' AND gercek=? AND acilis_ts>=?",
                               (taraf, gercek, bas), 0)}
