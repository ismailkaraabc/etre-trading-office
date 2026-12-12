"""5 Ara: borsada duran yedek stop (masa._borsa_stop_bak, hl/borsa.stop_emri). Ağ yok.
Kapalıyken emir yok · açılınca pozisyon başına tek reduce-only tetik emri (yön, tetik yazılım stopu ile likidasyon arasında) ·
yinelenmez · maks_n sınırı · kapanışta iptal · borsada çalışan stop -> defter borsa dolumundan eşitlenir (çıkış 'borsa_stop') ·
yetim bot tetik emri iptal, yabancı emir kalır · boy büyüyünce yenilenir · emir düşmüş pozisyon duruyorsa yeniden konur.
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_5ara_borsa_stop.py  (çıkış 0 = geçti)"""
from __future__ import annotations

import asyncio
import json
import sys
import tempfile
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.hl.borsa import CLOID_ONEK, Borsa, fiyat_yuvarla  # noqa: E402
from etre2.kaldirac.masa import KaldiracMasa  # noqa: E402
from etre2.kasa import Kasa  # noqa: E402
from etre2.sim import Dolum  # noqa: E402
from etre2.trader import Kayit  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


class SahteFiyat:
    def sol_usd_hizli(self):
        return 100.0

    async def sol_usd(self):
        return 100.0


class SahteHL:
    def __init__(self):
        self.mids = {"AAA": 100.0, "BBB": 50.0}
        self.hesap: dict[str, float] = {}
        self.dolum: list = []

    async def mid(self, coin):
        return self.mids.get(coin)

    async def durum(self, adres, dex=None, ek=0):
        return {"assetPositions": [{"position": {"coin": c, "szi": str(s), "entryPx": "100", "leverage": {"value": 4}}}
                                   for c, s in self.hesap.items() if s]}

    async def dolumlar(self, adres, bas_ms):
        return self.dolum


class SahteBorsa:
    def __init__(self, hl):
        self.hl, self.acik, self.iptal, self.sira, self.red = hl, {}, [], 1000, False

    async def kaldirac_ayarla(self, coin, lev):
        return {}

    async def piyasa(self, coin, alis, boy, kayma=0.01, azalt=False):
        self.hl.hesap[coin] = self.hl.hesap.get(coin, 0.0) + boy * (1 if alis else -1)
        return {"durum": "tamam", "dolan_boy": boy, "ort_fiyat": self.hl.mids[coin], "ham": {}}

    async def stop_emri(self, coin, alis, boy, tetik_px, kayma=0.10):
        if self.red:
            raise RuntimeError("stop emri kabul edilmedi: test")
        self.sira += 1
        self.acik[self.sira] = {"oid": self.sira, "coin": coin, "isTrigger": True, "reduceOnly": True, "sz": str(boy),
                                "side": "B" if alis else "A", "triggerPx": str(tetik_px), "cloid": CLOID_ONEK + "ab" * 12}
        return {"oid": self.sira, "tetik": tetik_px, "boy": boy, "cloid": None}

    async def acik_emirler(self):
        return list(self.acik.values())

    async def emir_iptal(self, coin, oid):
        self.iptal.append((coin, int(oid)))
        if int(oid) not in self.acik:
            raise RuntimeError("HL borsa: Order was never placed, already canceled, or filled")
        del self.acik[int(oid)]


class M:
    def __init__(self, td):
        self.ayar = Ayar(Path(td) / "s.json")
        self.db = DB(Path(td) / "t.db", SEMA)
        self.fiyat = SahteFiyat()
        self.hl = SahteHL()
        self.borsa = SahteBorsa(self.hl)
        self.hl_meta = {"AAA": {"maks_kaldirac": 10, "funding": 0.0}, "BBB": {"maks_kaldirac": 10, "funding": 0.0}}
        self.dolum = Dolum()
        self.kayit = Kayit(self.db)
        self.kasa = Kasa(self.ayar, self.db, self.fiyat)
        self.kal_cuzdan = type("C", (), {"adres": "0xbiz"})()
        self.kal_masa = KaldiracMasa(self)

    def kadro_sonuc(self, taraf, tid, s):
        pass


def ac(m, coin, yon="long", lev=4.0, boy=1.0):
    """Gerçek açık pozisyon satırı (giriş yolu ayrı testlerde; burada yalnız yedek stop)."""
    px = m.hl.mids[coin]
    from etre2.sim import hl_likidasyon
    pid = m.db.ekle("pozisyon", dict(taraf="kaldirac", defter="ana", trader_id=1, varlik=coin, sembol=coin, yon=yon, durum="acik",
                                     acilis_ts=time.time() - 60, gercek=1, kaldirac=lev, birim="USD", maliyet=boy * px / lev,
                                     giris_fiyat=px, miktar=boy, kalan=boy, notional=boy * px, ucret=0.0, son_fiyat=px,
                                     likidasyon=hl_likidasyon(px, lev, yon == "long", 10),
                                     durum_json={"gr": 0.0, "z": 0.0, "a": 0, "maks_lev": 10, "secim": 1,
                                                 "f_h": int(time.time() // 3600)}))
    m.hl.hesap[coin] = m.hl.hesap.get(coin, 0.0) + boy * (1 if yon == "long" else -1)
    return pid


def P(m, pid):
    return m.db.one("SELECT * FROM pozisyon WHERE id=?", (pid,))


def dj(m, pid):
    return json.loads(P(m, pid)["durum_json"] or "{}")


async def tur(K):
    K._bs_son = 0.0
    await K._borsa_stop_bak()


async def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = M(td)
        m.ayar.ayarla({"genel.mod_kaldirac": "gercek"}, "test")
        m.db.ekle("kasa_hareket", dict(ts=time.time(), taraf="kaldirac", tur="yatirma", sol=2, usd=200.0, mod="gercek"))
        K, B = m.kal_masa, m.borsa
        a = ac(m, "AAA")

        # 1) kapalıyken emir konmaz
        ok(m.ayar.get("kaldirac.borsa_stop") is False, "varsayılan kapalı")
        await tur(K)
        ok(not B.acik and "bs_oid" not in dj(m, a), "kapalıyken emir yok")

        # 2) açılınca tek emir: satış yönü, tetik giriş ile likidasyon arasında, yazılım stopunun ötesinde
        m.ayar.ayarla({"kaldirac.borsa_stop": True}, "test")
        await tur(K)
        p, d = P(m, a), dj(m, a)
        o = B.acik.get(d.get("bs_oid"))
        ok(len(B.acik) == 1 and o and o["side"] == "A", "long için tek satış tetik emri")
        from etre2 import kurallar as KR
        yazilim = K._kural_p(p, KR.kaldirac_kural(m.ayar)).stop / p["kaldirac"]
        uzak = 1 - d["bs_px"] / p["giris_fiyat"]
        ok(p["likidasyon"] < d["bs_px"] < p["giris_fiyat"] and uzak > yazilim, f"tetik likidasyon ile yazılım stopu arasında (%{uzak * 100:.1f} > %{yazilim * 100:.1f})")
        ok(abs(d["bs_boy"] - 1.0) < 1e-12, "emir boyu = kalan")
        await tur(K)
        ok(len(B.acik) == 1 and dj(m, a)["bs_oid"] == d["bs_oid"], "ikinci turda yinelenmez")

        # 3) short: alış yönü, tetik girişin üstünde; maks_n = 1 iken ikinci pozisyona konmaz
        m.ayar.ayarla({"kaldirac.borsa_stop_maks_n": 1}, "test")
        b = ac(m, "BBB", yon="short")
        await tur(K)
        ok("bs_oid" not in dj(m, b) and len(B.acik) == 1, "maks_n 1: ikinci pozisyona emir yok")
        m.ayar.ayarla({"kaldirac.borsa_stop_maks_n": 0}, "test")
        await tur(K)
        db_ = dj(m, b)
        ob = B.acik.get(db_.get("bs_oid"))
        ok(ob and ob["side"] == "B" and P(m, b)["giris_fiyat"] < db_["bs_px"] < P(m, b)["likidasyon"], "short: alış tetik emri girişin üstünde")

        # 4) boy büyürse emir yenilenir
        m.db.guncelle("pozisyon", b, {"kalan": 1.5, "miktar": 1.5})
        eski = db_["bs_oid"]
        await tur(K)
        ok(dj(m, b)["bs_oid"] != eski and eski not in B.acik and abs(dj(m, b)["bs_boy"] - 1.5) < 1e-12, "boy büyüdü: emir yenilendi")

        # 5) kapanışta emir iptal edilir
        oid_b = dj(m, b)["bs_oid"]
        await K._kapat(P(m, b), 1.0, "trader_kapatti")
        ok(P(m, b)["durum"] == "kapali" and oid_b not in B.acik and ("BBB", oid_b) in B.iptal, "kapanışta yedek stop iptal edildi")
        ok("bs_oid" not in dj(m, b), "kapalı pozisyonda emir kimliği kalmaz")

        # 6) yetim bot tetik emri iptal, yabancı emir ve bot limit emri kalır
        B.acik[5001] = {"oid": 5001, "coin": "BBB", "isTrigger": True, "cloid": CLOID_ONEK + "cd" * 12}
        B.acik[5002] = {"oid": 5002, "coin": "BBB", "isTrigger": True, "cloid": None}
        B.acik[5003] = {"oid": 5003, "coin": "BBB", "isTrigger": False, "cloid": CLOID_ONEK + "ef" * 12}
        await tur(K)
        ok(5001 not in B.acik and 5002 in B.acik and 5003 in B.acik, "yetim bot tetik emri iptal; yabancı / limit emir kaldı")
        ok(dj(m, a)["bs_oid"] in B.acik, "açık pozisyonun emri korunur")

        # 7) emir borsada düşmüş ama pozisyon duruyor -> yeniden konur
        eski = dj(m, a)["bs_oid"]
        del B.acik[eski]
        await tur(K)
        ok(dj(m, a).get("bs_oid") not in (None, eski) and dj(m, a)["bs_oid"] in B.acik, "düşen emir yeniden kondu")

        # 8) borsa reddederse bir saat yeniden denenmez, pozisyon etkilenmez
        c = ac(m, "BBB")
        B.red = True
        await tur(K)
        ok("bs_oid" not in dj(m, c) and dj(m, c).get("bs_red_ts"), "ret: iz yazıldı")
        B.red = False
        await tur(K)
        ok("bs_oid" not in dj(m, c), "ret sonrası bir saat yeniden denenmez")
        await K._kapat(P(m, c), 1.0, "test")

        # 9) stop borsada çalıştı: emir ve pozisyon yok -> defter borsa dolumundan eşitlenir, çıkış 'borsa_stop'
        oid_a = dj(m, a)["bs_oid"]
        del B.acik[oid_a]
        m.hl.hesap["AAA"] = 0.0
        m.hl.mids["AAA"] = 95.0                                     # fiyat geri döndü: yazılım stopu tetiklenmez
        m.hl.dolum = [{"coin": "AAA", "dir": "Close Long", "sz": "1.0", "px": "90.5", "fee": "0.04", "time": int(time.time() * 1000)}]
        await tur(K)
        ok(dj(m, a).get("kapat_bekle") == "borsa_stop" and P(m, a)["durum"] == "acik", "çalışan stop: kapatma sırasına alındı")
        await K.izle()
        q = P(m, a)
        ok(q["durum"] == "kapali" and q["cikis_neden"] == "borsa_stop", f"defter eşitlendi ({q['durum']} / {q['cikis_neden']})")
        ok(abs(q["son_fiyat"] - 90.5) < 1e-9 and q["pnl"] < -9.0, f"kapanış borsa dolum fiyatından ({q['son_fiyat']}, pnl {q['pnl']:.2f})")

        # 9b) 6 Ara: borsa dolumu TASFİYE ise çıkış nedeni 'likidasyon' (stop istatistiğine karışmaz)
        m.hl.mids["BBB"] = 50.0
        d2 = ac(m, "BBB")
        await tur(K)
        del B.acik[dj(m, d2)["bs_oid"]]
        m.hl.hesap["BBB"] = 0.0
        m.hl.dolum = [{"coin": "BBB", "dir": "Liquidated Isolated Long", "sz": "1.0", "px": "41.0", "fee": "0.0", "time": int(time.time() * 1000)}]
        await tur(K)
        await K.izle()
        q = P(m, d2)
        ok(q["durum"] == "kapali" and q["cikis_neden"] == "likidasyon" and abs(q["son_fiyat"] - 41.0) < 1e-9,
           f"tasfiye dolumu: çıkış 'likidasyon', fiyat borsadan ({q['cikis_neden']}, {q['son_fiyat']})")

        # 9c) 6 Ara (Neon): yazılım kapatması dolmamışken (kapat_bekle) yedek stop İPTAL EDİLMEZ; yenisi de konmaz
        m.hl.mids["BBB"] = 50.0
        e2 = ac(m, "BBB")
        await tur(K)
        oid_e = dj(m, e2)["bs_oid"]
        K._dj_yaz(e2, kapat_bekle="stop", kb_ts=time.time(), kb_n=1)
        n_iptal = len(B.iptal)
        await tur(K)
        ok(oid_e in B.acik and dj(m, e2).get("bs_oid") == oid_e and len(B.iptal) == n_iptal, "kapat_bekle varken yedek stop yerinde kalır")
        # 9d) tur tasfiye düzeyini gördü (likide_px) ama pozisyonu borsada yedek stop kapatmış: gerçek dolumdan yazılır, −%100 değil
        K._dj_yaz(e2, kapat_bekle=None, kb_ts=None, kb_n=None)
        del B.acik[oid_e]
        m.hl.hesap["BBB"] = 0.0
        m.hl.dolum = [{"coin": "BBB", "dir": "Close Long", "sz": "1.0", "px": "45.0", "fee": "0.02", "time": int(time.time() * 1000)}]
        q0 = P(m, e2)
        await K._kapat(q0, 1.0, "likidasyon", likide_px=q0["likidasyon"])
        q = P(m, e2)
        ok(q["durum"] == "kapali" and q["cikis_neden"] == "borsa_stop" and abs(q["son_fiyat"] - 45.0) < 1e-9 and q["pnl"] > -q0["maliyet"] * 0.6,
           f"tasfiye sanılan kapanış gerçek dolumdan ({q['cikis_neden']}, {q['son_fiyat']}, pnl {q['pnl']:.2f} / teminat {q0['maliyet']:.2f})")

    # 10) gerçek Borsa.stop_emri: emir biçimi (reduce-only tetikli piyasa, 'sl'), yuvarlama, yanıttan oid
    class HLs:
        async def meta(self):
            return [{"name": "AAA", "szDecimals": 1, "maxLeverage": 10}], None

    gonderilen = []
    bo = Borsa.__new__(Borsa)
    bo.hl, bo.evren, bo._son_nonce, bo.cloid_acik = HLs(), {}, 0, True

    async def sahte_emir(emir):
        gonderilen.append(emir)
        return {"response": {"data": {"statuses": [{"resting": {"oid": 77}}]}}}, "0xc"

    bo._emir_gonder = sahte_emir
    r = await bo.stop_emri("AAA", False, 1.23, 87.123456)
    e = gonderilen[0]
    ok(r["oid"] == 77 and e["r"] is True and e["b"] is False and e["s"] == "1.3", f"reduce-only satış, boy yukarı yuvarlı ({e['s']})")
    ok(list(e.keys()) == ["a", "b", "p", "s", "r", "t"] and list(e["t"]["trigger"].keys()) == ["isMarket", "triggerPx", "tpsl"],
       "alan sırası imza biçimiyle aynı")
    tp = fiyat_yuvarla(87.123456, 1)
    ok(e["t"]["trigger"] == {"isMarket": True, "triggerPx": f"{tp:g}", "tpsl": "sl"} and float(e["p"]) < tp,
       f"tetik {e['t']['trigger']['triggerPx']}, sınır fiyatı tetiğin altında ({e['p']})")

    async def sahte_red(emir):
        return {"response": {"data": {"statuses": [{"error": "Order must have minimum value of $10"}]}}}, None

    bo._emir_gonder = sahte_red
    try:
        await bo.stop_emri("AAA", False, 1.0, 87.0)
        ok(False, "ret RuntimeError vermeli")
    except RuntimeError:
        ok(True, "ret RuntimeError")


asyncio.run(main())
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
