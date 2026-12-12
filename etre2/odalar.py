"""Panel sayfalarının verisi (/api/oda/<kod>): Lab, Trader, Finans, Kurallar, Sistem, Arşiv, Telegram, Keşif, masalar.
10 Kas: ofis kaldırıldı; makam ve koridor sayfaları ile not listeleri çıktı (sayfa kodları eski adlarıyla kalır)."""
from __future__ import annotations

import json
import statistics as st
import threading
import time
from collections import Counter

from . import VERI
from . import durum as DR
from . import puan as PU
from .trader import DURUM_TR, ad
from .yardim import gun_basi


# 10 Kas: Arşiv sayfası her istekte her tabloda COUNT(*) yapıyordu: satır kimliksiz (WITHOUT ROWID) mum 11,9 M satır 48 sn,
# hl_dolum 3,4 M 12 sn -> sayfa 60–70 sn (panel zaman aşımı 20 sn). Artık satır kimlikli tablolar max(rowid) (anlık, arşiv
# yalnız eklenir) ile, satır kimliksizler arka planda en çok 6 saatte bir sayılıp önbellekten gösterilir.
_ARSIV_SAYIM: dict[str, tuple[int, float]] = {}
_ARSIV_KILIT = threading.Lock()
ARSIV_SAYIM_SN = 6 * 3600


def _arsiv_say_arkada(m, tablolar: list[str]):
    if not tablolar or not _ARSIV_KILIT.acquire(blocking=False):
        return

    def hesapla():
        try:
            c = m.arsiv.thread(ro=True)
            try:
                for t in tablolar:
                    _ARSIV_SAYIM[t] = (int(c.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]), time.time())
            finally:
                c.close()
        except Exception:  # noqa: BLE001
            pass
        finally:
            _ARSIV_KILIT.release()
    threading.Thread(target=hesapla, daemon=True, name="arsiv_sayim").start()


def arsiv_tablolari(m) -> list[dict]:
    out, eski = [], []
    for r in m.arsiv.q("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"):
        ad_ = r["name"]
        try:
            out.append({"ad": ad_, "satir": m.arsiv.val(f'SELECT MAX(rowid) FROM "{ad_}"', (), 0) or 0, "yaklasik": True})
        except Exception:  # noqa: BLE001  # satır kimliksiz tablo
            n, ts = _ARSIV_SAYIM.get(ad_, (None, 0.0))
            if time.time() - ts > ARSIV_SAYIM_SN:
                eski.append(ad_)
            out.append({"ad": ad_, "satir": n, "yaklasik": False, "sayim_ts": ts or None})
    _arsiv_say_arkada(m, eski)
    return out


_ILERI: tuple | None = None                            # ileri test özeti önbelleği (5 dk)
_ILERI_KILIT = threading.Lock()


def _ileri_ozet(m) -> dict:
    """29 Eki: ileri test (89 bin gölge + bootstrap, ~5 sn) istek yolunda hesaplanıyordu; Lab odası 20 sn'de zaman aşımına
    düşüyordu. Artık arka planda tek iş parçacığıyla yenilenir, sayfa elindeki son sonucu hemen gösterir."""
    global _ILERI

    def hesapla():
        global _ILERI
        try:
            from . import ileri_test as IT
            c = m.db.thread(ro=True)
            try:
                r = IT.degerlendir(c)
            finally:
                c.close()
            r["olcutler"] = [[a, bool(b)] for a, b in r.get("olcutler") or []]
            _ILERI = (time.time(), r)
        except Exception as e:  # noqa: BLE001
            _ILERI = (time.time(), {"hata": str(e)[:120]})
        finally:
            _ILERI_KILIT.release()

    if (not _ILERI or time.time() - _ILERI[0] > 300) and _ILERI_KILIT.acquire(blocking=False):
        threading.Thread(target=hesapla, name="ileri_test", daemon=True).start()
    return _ILERI[1] if _ILERI else {"hata": "hesaplanıyor (birkaç saniye)"}


_ESIK: tuple | None = None                             # eşik takibi önbelleği (10 dk)
_ESIK_KILIT = threading.Lock()


def esik_ozet(m) -> dict:
    """1 Kas: spot alım eşiği takibi (etre2/esik_takip.py) — ileri test gibi arka planda, istek yolunu bekletmez.
    Ön kayıt etiketi 'KÂRLI ADAY'a geçen hücre bir kez olay (sistem, önem 2 -> Telegram bülteni) yazar."""
    global _ESIK

    def hesapla():
        global _ESIK
        try:
            from . import esik_takip as ET
            c = m.db.thread(ro=True)
            try:
                r = ET.ikisi(c)
            finally:
                c.close()
            _ESIK = (time.time(), r)
            aday = sorted(f"{h['ad']} / likidite {h['lik']}" for h in r["pencere"]["hucreler"]
                          if h["etiket"] == "KÂRLI ADAY")
            eski = m.db.meta("esik_aday") or []
            yeni = [a for a in aday if a not in eski]
            if yeni:
                m.db.olay("sistem", "Eşik takibi: " + ", ".join(yeni) + " bandı ön kayıt ölçütlerini geçti (KÂRLI ADAY)."
                          " Canlı eşik değişmedi; karar senin.", taraf="spot", onem=2)
            if aday != eski:
                m.db.meta_yaz("esik_aday", aday)
        except Exception as e:  # noqa: BLE001
            _ESIK = (time.time(), {"hata": str(e)[:120]})
        finally:
            _ESIK_KILIT.release()

    if (not _ESIK or time.time() - _ESIK[0] > 600) and _ESIK_KILIT.acquire(blocking=False):
        threading.Thread(target=hesapla, name="esik_takip", daemon=True).start()
    return _ESIK[1] if _ESIK else {"hata": "hesaplanıyor (birkaç saniye)"}


_KOLC: tuple | None = None                             # kaldıraç ölçümü önbelleği (10 dk)
_KOLC_KILIT = threading.Lock()


def kal_olcum_ozet(m) -> dict:
    """2 Kas: kaldıraç işlem ölçümü (inanç × büyüklük, etre2/kal_olcum.py) + uzlaşı (lab n6_h12 ve ana masa) — arka planda."""
    global _KOLC

    def hesapla():
        global _KOLC
        try:
            from . import kal_olcum as KO
            c = m.db.thread(ro=True)
            try:
                r = KO.ikisi(c)
                u = c.execute("SELECT COUNT(*), AVG(sonuc), SUM(sonuc>0) FROM lab_sonuc WHERE taraf='kaldirac_uzlasi'"
                              " AND kol='n6_h12' AND sonuc IS NOT NULL").fetchone()
                a = c.execute("SELECT COUNT(*), SUM(pnl), AVG(sonuc_pct) FROM pozisyon WHERE taraf='kaldirac' AND defter='ana'"
                              " AND trader_id=0 AND durum='kapali'").fetchone()
                ac = c.execute("SELECT COUNT(*) FROM pozisyon WHERE taraf='kaldirac' AND defter='ana' AND trader_id=0"
                               " AND durum='acik'").fetchone()
            finally:
                c.close()
            r["uzlasi"] = {"lab_n": u[0] or 0, "lab_ort": u[1], "lab_w": u[2] or 0,
                           "ana_n": a[0] or 0, "ana_pnl": a[1] or 0.0, "ana_ort": a[2], "ana_acik": ac[0] or 0}
            _KOLC = (time.time(), r)
        except Exception as e:  # noqa: BLE001
            _KOLC = (time.time(), {"hata": str(e)[:120]})
        finally:
            _KOLC_KILIT.release()

    if (not _KOLC or time.time() - _KOLC[0] > 600) and _KOLC_KILIT.acquire(blocking=False):
        threading.Thread(target=hesapla, name="kal_olcum", daemon=True).start()
    return _KOLC[1] if _KOLC else {"hata": "hesaplanıyor (birkaç saniye)"}


def _lider_takip(m) -> dict:
    """G9: liderlik kaynaklı trader'ların durumu (FOMO 7g/30g son 3 gün, HL ilk 150) ve son tur zamanları."""
    from collections import Counter as _C
    now = time.time()
    fomo, hl = _C(), _C()
    for t in m.kayit.liste("spot"):
        lid = (json.loads(t.get("param") or "{}") or {}).get("lider") or {}
        if any(now - float((v or {}).get("ts") or 0) < 3 * 86400 for v in lid.values()):
            fomo[t["durum"]] += 1
    for t in m.kayit.liste("kaldirac"):
        prm = json.loads(t.get("param") or "{}") or {}
        if int(prm.get("lider_sira") or 10 ** 9) <= 150 and now - float(prm.get("lider_ts") or 0) < 3 * 86400:
            hl[t["durum"]] += 1
    son = {k: m.db.meta(f"dongu_son:{k}") for k in ("kesif_spot", "hl_lider", "kolscan")}
    return {"fomo": dict(fomo), "hl": dict(hl), "son": son}


def _kadro_listesi(m, taraf, durumlar, n=40):
    out = []
    for t in sorted(m.kayit.liste(taraf, durumlar), key=lambda t: -(t.get("puan") or 0))[:n]:
        prm = json.loads(t.get("param") or "{}")
        out.append({"id": t["id"], "ad": ad(t), "durum": t["durum"], "durum_tr": DURUM_TR.get(t["durum"]),
                    "puan": t.get("puan"), "neden": t.get("durum_neden"), "n": prm.get("_n"), "ort": prm.get("_ort"),
                    "gunluk": prm.get("_gunluk"), "tutma": prm.get("_tutma_dk"), "bayrak": prm.get("bayrak"),
                    "kaynak": t.get("kaynak"), "durum_ts": t.get("durum_ts"), "cuzdan": t.get("cuzdan"),
                    "lider": prm.get("lider"), "lider_sira": prm.get("lider_sira")})
    return out


def _kararlar(m, taraf, saat=24):
    rows = m.db.q("SELECT karar, karar_neden, COUNT(*) n FROM sinyal WHERE taraf=? AND alinan_ts>=? AND karar IS NOT NULL"
                  " AND karar<>'v1' GROUP BY karar, karar_neden ORDER BY n DESC", (taraf, time.time() - saat * 3600))
    return rows


def kesif_verisi(m) -> dict:
    """Keşif sayfası: uzun dönem keşif kohortu, önceden sabit ölçüt, lab karşılaştırması, son analizler."""
    from . import uzun as U
    kohort, son = [], []
    for t in m.db.q("SELECT id, taraf, ad, kimlik, durum, param FROM trader WHERE param LIKE '%\"uzun\"%'"):
        p = json.loads(t["param"] or "{}")
        u = p.get("uzun") or {}
        satir = {"id": t["id"], "taraf": t["taraf"], "ad": t["ad"] or (t["kimlik"] or "")[:6] + "…", "durum": t["durum"],
                 "kohort": p.get("kohort"), "kohort_ts": p.get("kohort_ts"), "gecti": u.get("gecti"), "neden": u.get("neden"),
                 "hafta_n": u.get("hafta_n"), "pozitif_oran": u.get("pozitif_oran"), "medyan_hafta": u.get("medyan_hafta"),
                 "hafta_getiri": u.get("hafta_getiri"), "ts": u.get("ts")}
        if p.get("kohort") in ("uzun", "uzun_kontrol"):
            r = m.db.one("SELECT COUNT(*) n, AVG(MAX(-1, MIN(sonuc, 5))) ort FROM lab_sonuc WHERE trader_id=? AND kol='ana'"
                         " AND kaynak='v2' AND acilis_ts>=?", (t["id"], p.get("kohort_ts") or 0)) or {}
            satir.update(lab_n=r.get("n") or 0, lab_ort=r.get("ort"))
            kohort.append(satir)
        son.append(satir)
    son.sort(key=lambda x: -(x.get("ts") or 0))
    kohort.sort(key=lambda x: (x["kohort"] != "uzun", -(x.get("lab_n") or 0)))
    return {"surum": U.SURUM, "kriter": {"spot": U.SPOT_KRITER, "kal": U.KAL_KRITER, "deger": U.DEGER_KRITER},
            "deger": {t: U.degerlendir(m.db, t) for t in ("spot", "kaldirac")}, "kohort": kohort, "son": son[:40],
            "kuyruk": len(m.db.meta("uzun_kuyruk", []) or []), "say": getattr(getattr(m, "uzun", None), "say", {}),
            "analiz_n": len(son)}


def oda_verisi(m, kod: str, q: dict) -> dict:
    if kod == "kesif":
        v = kesif_verisi(m)
        v["lider_takip"] = _lider_takip(m)
        return v
    if kod == "sekreterlik":
        kurallar = m.ayar.kurallar()
        gruplar = {}
        for r in kurallar:
            gruplar.setdefault(r["bolum"], []).append(r)
        rows = m.db.q("SELECT * FROM oneri ORDER BY id DESC LIMIT 30")
        for r in rows:
            r["oylar"] = json.loads(r["oylar"] or "{}")
            r["degisiklik"] = json.loads(r["degisiklik"] or "{}")
        return {"kurallar": gruplar, "konsey": rows}
    if kod == "finans":
        ornek = [(k, m.kasa.islem_usd(k)) for k in (200, 500, 1000, 2000, 5000, 10000, 20000)]
        return {"spot": m.kasa.ozet("spot"), "kaldirac": m.kasa.ozet("kaldirac"),
                "seri": {t: [[r["ts"], r["deger_usd"]] for r in m.kasa.seri(t, 24 * 30)] for t in ("spot", "kaldirac")},
                "egri": ornek, "kira": m.kasa.kira_geliri("spot"),
                "cekimler": m.db.q("SELECT * FROM cekim ORDER BY id DESC LIMIT 20"),
                "hareket": m.db.q("SELECT * FROM kasa_hareket ORDER BY id DESC LIMIT 30"),
                "ana_cuzdan": m.ayar.get("anahtar.ana_cuzdan")}
    if kod == "denetim":
        satirlar = []
        try:
            with (VERI / "kayit" / "motor.log").open("rb") as f:
                f.seek(0, 2)
                f.seek(max(0, f.tell() - 60000))
                for s in f.read().decode("utf-8", "replace").splitlines()[-400:]:
                    if " WARNING " in s or " ERROR " in s:
                        satirlar.append(s[:260])
        except OSError:
            pass
        d = m.saglik()
        return {"saglik": d, "rpc3": bool(m.ayar.get("anahtar.rpc3_http")), "izleyici": [m.izleyici_oda.durum(), m.izleyici_aday.durum(), m.pump_akis.durum()], "hl": m.kal_izle.durum_ozet(),
                "fomo": m.fomo.durum(), "kayit": satirlar[-40:]}
    if kod == "haberlesme":
        gonderilen = m.db.q("SELECT ts, tur, taraf, metin FROM olay WHERE tg=1 ORDER BY id DESC LIMIT 30")
        return {"aktif": bool(m.ayar.get("telegram.aktif")), "token": bool(m.ayar.get("anahtar.telegram_token")),
                "saatlik": m.haberci.api.saatlik() if m.haberci else 0, "son": gonderilen,
                "son_durum": m.db.meta("tg_son_durum", 0), "ayar": m.ayar["telegram"]}
    if kod == "arsiv":
        return {"tablolar": arsiv_tablolari(m), "gunluk": m.arsiv.q("SELECT gun, tur FROM gunluk ORDER BY gun DESC LIMIT 30"),
                "raf": m.arsiv.q("SELECT * FROM raf ORDER BY gun DESC LIMIT 40"),
                "gecis": m.db.meta("gecis")}
    if kod in ("spot_oda", "kaldirac_oda"):
        taraf = "spot" if kod == "spot_oda" else "kaldirac"
        uye = _kadro_listesi(m, taraf, ("oda", "deneme"), 20)
        for u in uye:
            t = m.kayit.get(u["id"])
            u["test"] = m.kadro[taraf].test(t)
            u["acik"] = m.db.val("SELECT COUNT(*) FROM pozisyon WHERE taraf=? AND defter='ana' AND durum='acik' AND trader_id=?",
                                 (taraf, u["id"]), 0)
            r = m.db.one("SELECT COUNT(*) n, COALESCE(SUM(pnl),0) pnl FROM pozisyon WHERE taraf=? AND defter='ana' AND"
                         " durum='kapali' AND trader_id=?", (taraf, u["id"]))
            u["ana_n"], u["ana_pnl"] = r["n"], r["pnl"]
        olaylar = m.db.q("SELECT ts, metin FROM olay WHERE tur='kadro' AND taraf=? AND onem>=3 ORDER BY id DESC LIMIT 25", (taraf,))
        aday = _kadro_listesi(m, taraf, ("aday",), 30)
        for a in aday:                                   # 24 Eki: neden koltukta değil (koltuk kuralıyla aynı)
            t = m.kayit.get(a["id"])
            try:
                a["engel"] = m.kadro[taraf].koltuk_engeli(t)
                a["test"] = m.kadro[taraf].test(t)
            except Exception as e:  # noqa: BLE001
                a["engel"] = f"hesaplanamadı ({type(e).__name__})"
        A = m.ayar
        return {"taraf": taraf, "uye": uye, "aday": aday, "olay": olaylar, "ozet": m.kadro[taraf].son_ozet,
                "kural": {"test_n": A.get(f"lab_{taraf}.test_n"), "deneme_n": A.get(f"lab_{taraf}.deneme_n"),
                          "bosta": A.get(f"lab_{taraf}.oda_bosta_saat"), "oda_min": A.get(f"lab_{taraf}.oda_min")}}
    if kod in ("spot_masa", "kaldirac_masa"):
        taraf = "spot" if kod == "spot_masa" else "kaldirac"
        d = DR.taraf_durum(m, taraf, 20)
        acilan = m.db.q("SELECT gecikme_sn, kayma_pct FROM pozisyon WHERE taraf=? AND defter='ana' AND acilis_ts>=?",
                        (taraf, time.time() - 7 * 86400))
        gec = [r["gecikme_sn"] for r in acilan if r["gecikme_sn"] is not None]
        kay = [r["kayma_pct"] for r in acilan if r["kayma_pct"] is not None]
        km = m.db.one("SELECT metrik FROM model WHERE ajan=? AND ad='kollar'", (f"{taraf}_masa",))
        # 10 Kas: '+s.taraf' taraf indeksini devre dışı bırakır -> en yeni satırdan geriye yürüyüp 40'ta durur (5–24 sn -> 0,01 sn)
        return {"durum": d, "kararlar": _kararlar(m, taraf),
                "bant": {"ust": m.ayar.get(f"{taraf}.bant_ust_pct"), "alt": m.ayar.get(f"{taraf}.bant_alt_pct")},
                "son": m.db.q("SELECT s.alinan_ts, s.sembol, s.varlik, s.usd, s.karar, s.karar_neden, t.ad FROM sinyal s"
                              " LEFT JOIN trader t ON t.id=s.trader_id WHERE +s.taraf=? AND s.karar IS NOT NULL AND"
                              " s.karar<>'v1' ORDER BY s.id DESC LIMIT 40", (taraf,)),
                "yurutme": {"n": len(acilan), "gecikme_med": st.median(gec) if gec else None,
                            "kayma_med": st.median(kay) if kay else None},
                "kollar": json.loads((km or {}).get("metrik") or "{}")}
    if kod in ("lab_spot", "lab_kaldirac"):
        taraf = "spot" if kod == "lab_spot" else "kaldirac"
        say = Counter(t["durum"] for t in m.kayit.liste(taraf))
        mdl = m.db.one("SELECT metrik, agirlik, ts FROM model WHERE ajan=? AND ad='puan_agirlik'", (f"lab_{taraf}",))
        son = m.db.q("SELECT l.sonuc, l.cikis_ts, l.neden, t.ad, l.trader_id FROM lab_sonuc l LEFT JOIN trader t ON"
                     " t.id=l.trader_id WHERE l.taraf=? AND l.kol='ana' AND l.kaynak<>'gecmis' ORDER BY l.cikis_ts DESC LIMIT 30",
                     (taraf,))
        acik = m.db.val("SELECT COUNT(*) FROM pozisyon WHERE taraf=? AND defter='lab' AND durum='acik'", (taraf,), 0)
        gun = m.db.one("SELECT COUNT(*) n, AVG(MAX(-1.0, MIN(3.0, sonuc))) ort FROM lab_sonuc WHERE taraf=? AND kol='ana' AND cikis_ts>=?"
                       " AND kaynak<>'gecmis'", (taraf, time.time() - 86400))      # canlı gölge (geçmiş doldurma hariç)
        kol = m.spot_lab.kol_ozet() if taraf == "spot" else {}
        ileri = _ileri_ozet(m) if taraf == "spot" else None
        esik = esik_ozet(m) if taraf == "spot" else None
        kolc = kal_olcum_ozet(m) if taraf == "kaldirac" else None
        return {"taraf": taraf, "sayim": dict(say), "ust": _kadro_listesi(m, taraf, ("izleniyor", "aday", "oda", "deneme"), 60),
                "agirlik": m.kadro[taraf].agirlik(), "onsel": PU.ONSEL[taraf],
                "model": {"metrik": json.loads((mdl or {}).get("metrik") or "{}"), "ts": (mdl or {}).get("ts")},
                "son": son, "acik_golge": acik, "gun": gun, "kollar": kol,
                "params": PU.SPOT_P if taraf == "spot" else PU.KAL_P, "ileri": ileri, "esik": esik,
                "kal_olcum": kolc}
    raise KeyError(kod)


async def cuzdan_verisi(m) -> dict:
    out = {"spot": {"adres": m.spot_cuzdan.adres, "mod": m.ayar.get("genel.mod_spot")},
           "kaldirac": {"adres": m.kal_cuzdan.adres, "mod": m.ayar.get("genel.mod_kaldirac")},
           "ana": {"adres": m.ayar.get("anahtar.ana_cuzdan")}, "ana_evm": {"adres": m.ayar.get("anahtar.ana_cuzdan_evm")},
           "sol_usd": m.fiyat.sol_usd_hizli()}
    su = out["sol_usd"]
    try:
        bal = await m.yurutucu.bakiye()
        out["spot"]["sol"] = bal
        out["spot"]["usd"] = (bal or 0) * su
        toks = [t for t in await m.yurutucu.tokenlar() if t["ham"] > 0]
        fy = await m.fiyat.fiyatlar([t["mint"] for t in toks], oncelik="lab") if toks else {}
        acik = {p["varlik"] for p in m.db.q("SELECT varlik FROM pozisyon WHERE taraf='spot' AND defter='ana' AND"
                                            " durum='acik' AND gercek=1")}
        out["spot"]["tokenlar"] = [{"mint": t["mint"], "miktar": t["miktar"], "usd": t["miktar"] * fy.get(t["mint"], 0),
                                    "sembol": (m.fiyat.bilgi.get(t["mint"]) or {}).get("sembol") or
                                    (m.fiyat.token(t["mint"]) or {}).get("sembol"), "acik_islem": t["mint"] in acik}
                                   for t in toks]
    except Exception as e:  # noqa: BLE001
        out["spot"]["hata"] = str(e)[:120]
    sim = m.db.q("SELECT sembol, varlik, kalan, son_fiyat FROM pozisyon WHERE taraf='spot' AND defter='ana' AND durum='acik'"
                 " AND gercek=0")
    out["spot"]["sim_tokenlar"] = [{"mint": p["varlik"], "sembol": p["sembol"], "miktar": p["kalan"],
                                    "usd": (p["kalan"] or 0) * (p["son_fiyat"] or 0)} for p in sim]
    try:
        if m.kal_cuzdan.adres:
            stt = await m.hl.durum(m.kal_cuzdan.adres)
            from .hl.api import hesap_degeri, pozisyonlar
            out["kaldirac"]["usd"] = hesap_degeri(stt)
            out["kaldirac"]["pozisyonlar"] = pozisyonlar(stt)
    except Exception as e:  # noqa: BLE001
        out["kaldirac"]["hata"] = str(e)[:120]
    out["kaldirac"]["sim_pozisyonlar"] = m.db.q("SELECT varlik, yon, kaldirac, kalan, giris_fiyat, son_fiyat, maliyet FROM"
                                                " pozisyon WHERE taraf='kaldirac' AND defter='ana' AND durum='acik' AND gercek=0")
    a = out["ana"]["adres"]
    if a:
        try:
            r = await m.rpc.call("getBalance", [a, {"commitment": "confirmed"}])
            out["ana"]["sol"] = ((r or {}).get("value") or 0) / 1e9
            out["ana"]["usd"] = out["ana"]["sol"] * su
        except Exception:  # noqa: BLE001
            pass
    out["kasa"] = {t: m.kasa.ozet(t) for t in ("spot", "kaldirac")}
    return out


def trader_karnesi(m, tid: int) -> dict:
    t = m.kayit.get(tid)
    if not t:
        return {"hata": "yok"}
    prm = json.loads(t.get("param") or "{}")
    lab = m.spot_lab if t["taraf"] == "spot" else m.kal_lab
    return {"trader": {k: t.get(k) for k in ("id", "taraf", "ad", "kimlik", "cuzdan", "kaynak", "durum", "durum_neden",
                                             "puan", "eklenme_ts", "lab_giris_ts", "son_islem_ts")},
            "param": prm, "test": m.kadro[t["taraf"]].test(t), "lab": lab.sonuclar(tid, 30)[-40:],
            "ana": m.db.q("SELECT id, sembol, varlik, acilis_ts, kapanis_ts, sonuc_pct, pnl, cikis_neden, durum FROM pozisyon"
                          " WHERE trader_id=? AND defter='ana' ORDER BY id DESC LIMIT 30", (tid,)),
            "log": m.db.q("SELECT ts, eski, yeni, neden FROM trader_log WHERE trader_id=? ORDER BY id DESC LIMIT 20", (tid,)),
            "params": PU.SPOT_P if t["taraf"] == "spot" else PU.KAL_P, "bugun": gun_basi(), "karar": karar_ozeti(m, t)}


def karar_ozeti(m, t: dict) -> dict:
    """19 Kas (kullanıcı: "lab puanı ve kuralları yeni sisteme göre olsun"): kartta kararı GERÇEKTEN veren bilgiler.
    Spot: puan eşiği (kopya_min_puan) + gerçek teklifli 'kopya' gölgeleri. Kaldıraç: seçim ölçütleri (sunucu ekler) + canlı masa
    ikizi 'canli' gölgeleri, masanın kaldıracına çevrilmiş (sonuc / gölge kaldıracı × secim_kaldirac)."""
    bas = time.time() - 30 * 86400
    if t["taraf"] == "spot":
        esik = float(m.ayar.get("spot.kopya_min_puan") or 0)
        # 24 Kas (Neon denetimi): kart "≥3000 $ alımlar" diyordu ama bütün boyutları ortalıyordu -> kural büyüklüğü süzgeci
        rows = m.db.q("SELECT l.sonuc, l.acilis_ts, l.cikis_ts, l.neden FROM lab_sonuc l JOIN pozisyon p ON p.id=l.pozisyon_id"
                      " LEFT JOIN sinyal s ON s.id=p.sinyal_id WHERE l.taraf='spot' AND l.trader_id=? AND l.kol='kopya'"
                      " AND l.sonuc IS NOT NULL AND l.cikis_ts>=? AND COALESCE(s.usd, 0)>=? ORDER BY l.cikis_ts",
                      (t["id"], bas, float(m.ayar.get("spot.kopya_min_usd") or 0)))
        return {"tur": "spot", "esik": esik, "gecer": t.get("puan") is None or float(t["puan"]) >= esik,
                "kol": "kopya", "golge": rows[-40:]}
    lev = float(m.ayar.get("kaldirac.secim_kaldirac") or 2)
    rows = m.db.q("SELECT l.sonuc / MAX(1.0, COALESCE(p.kaldirac, 1)) * ? AS sonuc, l.acilis_ts, l.cikis_ts, l.neden"
                  " FROM lab_sonuc l JOIN pozisyon p ON p.id=l.pozisyon_id WHERE l.taraf='kaldirac' AND l.trader_id=?"
                  " AND l.kol='canli' AND l.sonuc IS NOT NULL AND l.cikis_ts>=? ORDER BY l.cikis_ts", (lev, t["id"], bas))
    return {"tur": "kaldirac", "kol": "canli", "kaldirac": lev, "stop_pct": float(m.ayar.get("kaldirac.secim_stop_fiyat_pct") or 0),
            "maks_saat": float(m.ayar.get("kaldirac.secim_maks_saat") or 48), "golge": rows[-40:]}
