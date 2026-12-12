r"""11 Kas: gerçek para senaryoları — çekim (çift gönderim yok, geç onay kayda geçer, fazla para yeniden hesap, kaldıraç elle),
büyük kasada spot tutar tavanları, tekrar eden çıkışta genişleyen kayma, HL boy yuvarlama / nonce, işlem yolu RPC önceliği,
dışarıdan yatırma taraması işaretçisi, gözetmen kalp yaşı. Ağ yok, gerçek anahtar yok.
Çalıştırma: .venv\Scripts\python.exe -X utf8 tests\test_11kas_gercek.py"""
from __future__ import annotations

import asyncio
import json
import sys
import tempfile
import time
import types
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

import logging  # noqa: E402

logging.getLogger().addHandler(logging.NullHandler())   # calistir içe aktarılınca gerçek gozetmen.log'a yazılmasın
import calistir as GZ  # noqa: E402
from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.hl.borsa import Borsa, boy_yuvarla  # noqa: E402
from etre2.kaldirac.masa import _kapat_kayma  # noqa: E402
from etre2.kasa import Kasa  # noqa: E402
from etre2.motor import Motor  # noqa: E402
from etre2.spot.masa import _cikis_kayma  # noqa: E402
from etre2.zincir.rpc import Bolusum  # noqa: E402
from etre2.zincir.yurutucu import Yurutucu  # noqa: E402

SOL = 100.0
GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


class SahteFiyat:
    async def sol_usd(self):
        return SOL

    def sol_usd_hizli(self):
        return SOL


class SahteYurutucu:
    def __init__(self, db):
        self.db, self.ucusta, self.cagri = db, set(), []
        self.sonuc = "belirsiz"

    async def aktar(self, hedef, sol, tamami=False, ek=None):
        self.cagri.append((hedef, sol))
        imza = f"IMZA{len(self.cagri)}"
        iid = self.db.ekle("islem", dict(ts=time.time(), tur="tx_aktarim", gercek=1, imza=imza, durum=self.sonuc,
                                         ham={"hedef": hedef, "lamport": int(round(sol * 1e9)), **(ek or {})}))
        return {"durum": self.sonuc, "imza": imza, "islem_id": iid}

    async def bakiye(self):
        return None


def sahte_motor(td):
    fm = types.SimpleNamespace()
    fm.ayar = Ayar(Path(td) / "s.json")
    fm.db = DB(Path(td) / "t.db", SEMA)
    fm.fiyat = SahteFiyat()
    fm.kasa = Kasa(fm.ayar, fm.db, fm.fiyat)
    fm.yurutucu = SahteYurutucu(fm.db)
    for ad in ("cekim_isle", "_cekim_aktarimlari", "_cekim_hata"):
        setattr(fm, ad, types.MethodType(getattr(Motor, ad), fm))
    return fm


HEDEF = "AnaCuzdan1111111111111111111111111111111111"

with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
    # ------------------------------------------------------------ spot tutar tavanları (büyük kasa)
    fm = sahte_motor(td)
    A, k = fm.ayar, fm.kasa
    fm.db.ekle("kasa_hareket", dict(ts=time.time(), taraf="spot", tur="yatirma", sol=200.0, usd=20000.0, mod="sim"))
    s, e = k.tutar("spot", oran=0.08)
    ok(e is None and abs(s - 5.0) < 1e-9, f"20k$ kasa, %8 -> 800$ ama spot.maks_islem_usd 500$ = 5 SOL ({s})")
    s, e = k.tutar("spot", oran=0.08, lik_usd=30000)
    ok(abs(s - 3.0) < 1e-9, f"likidite 30k$ -> en çok %1 = 300$ = 3 SOL ({s})")
    s, _ = k.tutar("spot", oran=0.08, lik_usd=0)
    ok(abs(s - 5.0) < 1e-9, "likidite bilinmiyorsa yalnız mutlak tavan")
    A.ayarla({"spot.maks_islem_usd": 0, "spot.maks_lik_pct": 0}, "test")
    s, _ = k.tutar("spot", oran=0.08, lik_usd=30000)
    ok(abs(s - 8.0) < 1e-9, "tavanlar 0 = kapalı (10k$ tavan × %8 = 800$)")
    A.ayarla({"spot.maks_islem_usd": 500.0, "spot.maks_lik_pct": 1.0}, "test")
    db0 = fm.db

    # küçük kasada tavanlar bağlamaz (ön kayıt penceresinde spot kuralı değişmesin)
    (Path(td) / "kucuk").mkdir()
    fm2 = sahte_motor(Path(td) / "kucuk")
    fm2.db.ekle("kasa_hareket", dict(ts=time.time(), taraf="spot", tur="yatirma", sol=1.0, usd=100.0, mod="sim"))
    s1, _ = fm2.kasa.tutar("spot", oran=0.08, lik_usd=30000)
    ok(abs(s1 - 0.08) < 1e-9, f"100$ kasada tutar değişmedi (0,08 SOL) ({s1})")

    # ------------------------------------------------------------ kaldıraç gerçek çekimi elle
    A.ayarla({"genel.mod_kaldirac": "gercek"}, "test")
    try:
        k.cekim_iste("kaldirac", 1.0, HEDEF)
        ok(False, "kaldıraç gerçek çekim talebi reddedilir")
    except ValueError as ex:
        ok("Withdraw" in str(ex), "kaldıraç gerçek çekim talebi reddedilir, yol tarifi döner")
    A.ayarla({"genel.mod_kaldirac": "sim"}, "test")

    # ------------------------------------------------------------ spot gerçek çekim: çift gönderim yok
    (Path(td) / "c").mkdir()
    fm = sahte_motor(Path(td) / "c")
    A, k, y = fm.ayar, fm.kasa, fm.yurutucu
    A.ayarla({"genel.mod_spot": "gercek", "anahtar.ana_cuzdan": HEDEF}, "test")
    fm.db.ekle("kasa_hareket", dict(ts=time.time(), taraf="spot", tur="yatirma", sol=5.0, usd=500.0, mod="gercek"))
    k.zincir_bakiye["spot"] = 5.0
    cid = k.cekim_iste("spot", 1.0, HEDEF)
    asyncio.run(fm.cekim_isle())
    asyncio.run(fm.cekim_isle())
    asyncio.run(fm.cekim_isle())
    ok(len(y.cagri) == 1, f"belirsiz aktarım varken yeniden gönderilmez ({len(y.cagri)} gönderim)")
    ok(fm.db.one("SELECT durum FROM cekim WHERE id=?", (cid,))["durum"] == "bekliyor", "talep bekliyor (kayıt yok)")
    for r in fm.db.q("SELECT id FROM islem WHERE tur='tx_aktarim'"):      # mutabakat zincirde onayı buldu (gerçek işaretleme)
        Yurutucu._isaretle(types.SimpleNamespace(db=fm.db), r["id"], "tamam", sonuc={"not": "basit işlem"})
    asyncio.run(fm.cekim_isle())
    c = fm.db.one("SELECT * FROM cekim WHERE id=?", (cid,))
    har = fm.db.q("SELECT * FROM kasa_hareket WHERE tur='cekim'")
    ok(c["durum"] == "tamam" and len(har) == 1 and abs(har[0]["sol"] + 1.0) < 1e-9 and har[0]["imza"] == "IMZA1",
       "geç onaylanan aktarım imzasıyla bir kez kayda geçti")
    asyncio.run(fm.cekim_isle())
    ok(len(fm.db.q("SELECT * FROM kasa_hareket WHERE tur='cekim'")) == 1 and len(y.cagri) == 1, "ikinci kez kaydedilmez/gönderilmez")

    # hedef değişince güncel ana cüzdan kullanılır; ana cüzdan yoksa tek uyarı
    y.sonuc = "tamam"
    k.zincir_bakiye["spot"] = 4.0
    cid2 = k.cekim_iste("spot", 0.5, "EskiHedef")
    A.ayarla({"anahtar.ana_cuzdan": ""}, "test")
    asyncio.run(fm.cekim_isle())
    asyncio.run(fm.cekim_isle())
    n_olay = fm.db.val("SELECT COUNT(*) FROM olay WHERE metin LIKE ?", (f"Çekim #{cid2} gönderilemedi%",), 0)
    ok(len(y.cagri) == 1 and n_olay == 1, f"ana cüzdan yok: gönderim yok, tek uyarı ({n_olay})")
    A.ayarla({"anahtar.ana_cuzdan": HEDEF}, "test")
    asyncio.run(fm.cekim_isle())
    ok(len(y.cagri) == 2 and y.cagri[-1][0] == HEDEF, "gönderim güncel ana cüzdana (talepteki eski hedefe değil)")

    # ------------------------------------------------------------ fazla para her parçada yeniden hesaplanır
    (Path(td) / "f").mkdir()
    fm = sahte_motor(Path(td) / "f")
    A, k, y = fm.ayar, fm.kasa, fm.yurutucu
    y.sonuc = "tamam"
    A.ayarla({"genel.mod_spot": "gercek", "anahtar.ana_cuzdan": HEDEF, "spot.kasa_pct": 8.0}, "test")
    fm.db.ekle("kasa_hareket", dict(ts=time.time(), taraf="spot", tur="yatirma", sol=100.0, usd=10000.0, mod="gercek"))
    k.zincir_bakiye["spot"] = 150.0                       # 15.000 $ -> fazla 5.000 $ = 50 SOL
    cid = k.cekim_iste("spot", None, HEDEF, hepsi_fazla=True)
    ok(abs(fm.db.one("SELECT istenen_sol FROM cekim WHERE id=?", (cid,))["istenen_sol"] - 50) < 1e-6, "fazla talebi 50 SOL")
    k.zincir_bakiye["spot"] = 102.0                       # kasa düştü: fazla artık 2 SOL
    asyncio.run(fm.cekim_isle())
    ok(len(y.cagri) == 1 and abs(y.cagri[0][1] - 2.0) < 1e-6, f"fazla yeniden hesaplandı: 2 SOL gönderildi ({y.cagri})")
    k.zincir_bakiye["spot"] = 99.0                        # tavanın altı
    asyncio.run(fm.cekim_isle())
    c = fm.db.one("SELECT * FROM cekim WHERE id=?", (cid,))
    ok(c["durum"] == "tamam" and len(y.cagri) == 1, "kasa tavanın altına inince fazla talebi kapanır, daha çok çekilmez")
    # tampon: fazla çekiminde kasada iki işlemlik nakit kalır
    k.zincir_bakiye["spot"] = 110.0                       # fazla 10 SOL ama nakit = 110 -> tampon 0.005 + 2×5 SOL
    cid = k.cekim_iste("spot", None, HEDEF, hepsi_fazla=True)
    asyncio.run(fm.cekim_isle())
    ok(abs(y.cagri[-1][1] - 10.0) < 1e-6, "nakit yeterliyse fazlanın tamamı")
    ok(abs(k.spot_islem_sol() - 5.0) < 1e-9, "standart işlem tutarı tavanlı (500$ = 5 SOL)")
    # gönderim hatasından sonra 'fazla para' işareti korunur
    k.zincir_bakiye["spot"] = 110.0
    cid = k.cekim_iste("spot", None, HEDEF, hepsi_fazla=True)
    A.ayarla({"anahtar.ana_cuzdan": ""}, "test")
    asyncio.run(fm.cekim_isle())
    ok((fm.db.one("SELECT notlar FROM cekim WHERE id=?", (cid,))["notlar"] or "").startswith("fazla para"),
       "hata notu yazılınca fazla işareti korunur")

# ------------------------------------------------------------ çıkış kaymaları
A0 = Ayar(Path(tempfile.mkdtemp()) / "s.json")
ok([_cikis_kayma(A0, n) for n in (0, 1, 2, 5)] == [1500, 2500, 4000, 4000], "spot tam çıkış kayması 15 -> 25 -> 40%")
ok([_kapat_kayma(n) for n in (0, 1, 2, 3, 9)] == [0.02, 0.04, 0.08, 0.08, 0.08], "HL kapatma kayması 2 -> 4 -> 8% (5 Ara)")

# ------------------------------------------------------------ HL boy yuvarlama ve nonce
ok(boy_yuvarla(0.12341, 2, yukari=True) == 0.13 and boy_yuvarla(0.12341, 2) == 0.12, "girişte boy yukarı yuvarlanır")
ok(boy_yuvarla(0.13, 2, yukari=True) == 0.13, "tam adımda yukarı yuvarlama boyu büyütmez")
b = Borsa(None, None)
ns = [b._nonce() for _ in range(50)]
ok(all(x < y_ for x, y_ in zip(ns, ns[1:])), "nonce kesin artan (aynı ms'de bile)")


# ------------------------------------------------------------ işlem yolu RPC önceliği
class R:
    def __init__(self, ad, dolu=False):
        self.ad, self.dolu = ad, dolu

    def url_fn(self):
        return "https://x"

    def kota_dolu(self):
        return self.dolu


ana, ikinci = R("ana"), R("ikinci", dolu=True)
ok(Bolusum(ana, ikinci)._sec("getBalance", False).ad == "ikinci", "genel trafik: ikinci (kota dolu da olsa; yedeğe düşer)")
ok(Bolusum(ana, ikinci, oncelikli=True)._sec("getBalance", False).ad == "ana", "işlem yolu: ikinci kotası doluysa ana")
ok(Bolusum(ana, R("ikinci"), oncelikli=True)._sec("getBalance", False).ad == "ikinci", "işlem yolu: ikinci sağlamsa ikinci")
ok(Bolusum(R("ana", dolu=True), ikinci, oncelikli=True)._sec("getBalance", False).ad == "ikinci",
   "ikisi de doluysa eski davranış")

# ------------------------------------------------------------ dışarıdan yatırma taraması: okunamayan imzada işaretçi durur
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
    fm = sahte_motor(td)
    fm.ayar.ayarla({"genel.mod_spot": "gercek"}, "test")
    fm.spot_cuzdan = types.SimpleNamespace(adres="Bot111")
    fm.db.meta_yaz("yatirma_son_imza", "S0")

    class RpcY:
        def __init__(self):
            self.opts = []

        async def call(self, method, params, tries=3):
            self.opts.append(params[1])
            return [{"signature": s} for s in ("S3", "S2", "S1")]

        async def tx(self, imza):
            if imza == "S1":            # token hareketi: takas sayılır, atlanır
                return {"meta": {"preTokenBalances": [{"owner": "Bot111"}], "postTokenBalances": []}}
            return None                 # S2 okunamadı

    fm.rpc = RpcY()
    fm.yatirma_tara = types.MethodType(Motor.yatirma_tara, fm)
    asyncio.run(fm.yatirma_tara())
    ok(fm.db.meta("yatirma_son_imza") == "S1", f"okunamayan S2'de işaretçi S1'de kaldı ({fm.db.meta('yatirma_son_imza')})")
    ok(fm.rpc.opts[0].get("until") == "S0" and fm.rpc.opts[0].get("limit") == 100, "sorgu son imzaya kadar (until) sayfalı")

# ------------------------------------------------------------ kaldıraç: borsada yok -> yalnız geçerli yanıt + kapanış dolumu
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
    fm = sahte_motor(td)
    fm.ayar.ayarla({"genel.mod_kaldirac": "gercek"}, "test")
    fm.kal_cuzdan = types.SimpleNamespace(adres="0xbiz")
    fm.db.ekle("pozisyon", dict(taraf="kaldirac", defter="ana", varlik="ETH", sembol="ETH", yon="long", durum="acik",
                                acilis_ts=time.time() - 3600, kalan=0.01, miktar=0.01, maliyet=10, kaldirac=2, gercek=1))

    class HLs:
        yanit = None

        async def durum(self, a, dex=None, ek=0):
            return self.yanit

    class KM:
        def __init__(self):
            self.dolum, self.bekle = None, []

        async def _borsa_kapanis(self, p):
            return self.dolum

        def _kapat_bekle(self, p, neden):
            self.bekle.append(neden)

    fm.hl, fm.kal_masa = HLs(), KM()
    fm.hesap_mutabakat = types.MethodType(Motor.hesap_mutabakat, fm)
    fm.kal_liq_esitle = types.MethodType(Motor.kal_liq_esitle, fm)          # 9 Ara: mutabakat likidasyonu HL'den eşitler
    fm.hl.yanit = None                                   # okunamayan yanıt
    asyncio.run(fm.hesap_mutabakat())
    ok(not (fm.db.meta("kal_borsa_yok", {}) or {}), "geçersiz yanıt 'borsada yok' sayılmaz")
    fm.hl.yanit = {"assetPositions": [], "marginSummary": {"accountValue": "50"}}
    asyncio.run(fm.hesap_mutabakat())
    fm.db.meta_yaz("kal_borsa_yok", {"ETH": time.time() - 300})
    s = asyncio.run(fm.hesap_mutabakat())
    ok(not fm.kal_masa.bekle and any("dolumu" in x[2] for x in s), "kapanış dolumu yoksa kapatılmaz, uyarılır")
    fm.kal_masa.dolum = (1900.0, 0.01)
    fm.db.meta_yaz("kal_borsa_yok", {"ETH": time.time() - 300})
    asyncio.run(fm.hesap_mutabakat())
    ok(fm.kal_masa.bekle == ["borsada_yok"], "geçerli yanıt + kapanış dolumu: kapatma sırasına alındı")

# ------------------------------------------------------------ gözetmen kalp yaşı
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
    GZ.KALP = Path(td) / "kalp.json"
    now = time.time()
    ok(abs(GZ.kalp_yasi(now - 1000, now) - 1000) < 1, "kalp yok: başlatmadan beri geçen süre")
    GZ.KALP.write_text(json.dumps({"ts": now - 400, "pid": 1}), encoding="utf-8")
    ok(abs(GZ.kalp_yasi(now - 1000, now) - 400) < 1, "bu başlatmadan sonraki kalp: yaşı")
    ok(abs(GZ.kalp_yasi(now - 100, now) - 100) < 1, "önceki motordan kalan kalp sayılmaz")

print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
