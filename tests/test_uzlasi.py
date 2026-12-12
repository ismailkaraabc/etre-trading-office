"""30 Eki: kaldıraç uzlaşı lab'ı — N farklı trader aynı coin/yön (6 sa) -> giriş; 24 sa bekleme; 4/12/24 sa sabit çıkış,
ücret + funding düşülür; yeniden başlatmada pencere veritabanından kurulur; kadro/ana masa tarafına yazılmaz.
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_uzlasi.py"""
from __future__ import annotations

import asyncio
import json
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from etre2.db import DB, SEMA  # noqa: E402
from etre2.kaldirac import uzlasi as U  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


class HL:
    def __init__(self):
        self.mids, self.mids_ts = {"BTC": 100.0, "ETH": 10.0}, time.time()

    async def mid(self, coin):
        return self.mids.get(coin)

    async def tum_mid(self):
        self.mids_ts = time.time()
        return self.mids


class M:
    def __init__(self, td):
        self.db = DB(Path(td) / "t.db", SEMA)
        self.hl = HL()
        self.hl_meta = {"BTC": {"funding": 0.0001}}
        self.ayar = {"kaldirac.uzlasi_lab": True}     # 12 Ara: uzlaşı ölçümü varsayılan kapalı; test açık haliyle


def olay(coin, yon, ts, eylem="open"):
    return {"eylem": eylem, "yon": yon, "coin": coin, "ts": ts}


async def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = M(td)
        u = U.Uzlasi(m)
        now = time.time()
        for i in range(3):
            await u.olay(olay("BTC", "long", now - 100 + i), {"id": i + 1})
        await u.olay(olay("BTC", "long", now - 50), {"id": 1})          # aynı trader ikinci kez sayılmaz
        await u.olay(olay("BTC", "short", now - 40), {"id": 9})         # ters yön ayrı sayılır
        ok(not m.db.q("SELECT * FROM pozisyon"), "3 farklı trader: tetik yok")
        await u.olay(olay("BTC", "long", now - 30), {"id": 4})
        p = m.db.q("SELECT * FROM pozisyon WHERE defter='uzlasi'")
        ok(len(p) == 1 and json.loads(p[0]["durum_json"])["v"] == "n4" and p[0]["yon"] == "long",
           "4. farklı trader: n4 açıldı")
        ok(p[0]["trader_id"] == 0 and p[0]["taraf"] == "kaldirac", "trader_id 0, defter uzlasi")
        await u.olay(olay("BTC", "long", now - 20), {"id": 5})
        await u.olay(olay("BTC", "long", now - 10), {"id": 6})
        vs = sorted(json.loads(x["durum_json"])["v"] for x in m.db.q("SELECT * FROM pozisyon"))
        # 4 Kas: 5. trader n5, 6. trader n6 + n6y/n6w3/n6w12/n6b6 (hepsi 6 kişi, 6 sa içinde); n4 24 sa beklemede
        ok(vs == ["n4", "n5", "n6", "n6b6", "n6w12", "n6w3", "n6y"], f"6. trader: n6 ailesi açıldı, n4 beklemede ({vs})")
        await u.olay(olay("BTC", "short", now - 5, "close"), {"id": 7})
        ok(len(m.db.q("SELECT * FROM pozisyon")) == 7, "close olayı sayılmaz")
        # 4 Kas: yön duyarlı bekleme — aynı coinde TERS yön 6 trader: n6 24 sa beklemede, n6y hemen girer
        for i in range(6):
            await u.olay(olay("BTC", "short", now - 4 + i * 0.1), {"id": 100 + i})
        vs2 = sorted(json.loads(x["durum_json"])["v"] for x in m.db.q("SELECT * FROM pozisyon WHERE yon='short'"))
        ok(vs2 == ["n6y"], f"ters yönde yalnız n6y açıldı ({vs2})")
        eski = [olay("ETH", "short", now - 7 * 3600 + i, "flip") for i in range(4)]
        for i, e in enumerate(eski):
            await u.olay(e, {"id": 20 + i})
        await u.olay(olay("ETH", "short", now), {"id": 30})
        eth = sorted(json.loads(x["durum_json"])["v"] for x in m.db.q("SELECT * FROM pozisyon WHERE varlik='ETH'"))
        # 4. eski flip kendi anında n4'ü açar (acilis_ts gerçek zaman); şimdiki tek açılış 6 sa penceresinde 1 kişi -> yeni tetik yok
        ok(eth == ["n4"], f"6 saatten eski açılışlar pencereden düşer; 12 sa penceresinde 5 < 6 ({eth})")

        # çıkış: 4 sa geçti -> yalnız h4 yazılır; 24 sa -> hepsi, pozisyon kapanır
        pid = m.db.q("SELECT id FROM pozisyon WHERE json_extract(durum_json,'$.v')='n6'")[0]["id"]
        dj = json.loads(m.db.one("SELECT durum_json FROM pozisyon WHERE id=?", (pid,))["durum_json"])
        dj["f_h"] -= 5
        m.db.guncelle("pozisyon", pid, {"acilis_ts": now - 5 * 3600, "durum_json": dj})
        m.hl.mids["BTC"] = 110.0
        await u.izle()
        r = m.db.q("SELECT kol, sonuc FROM lab_sonuc WHERE pozisyon_id=? ORDER BY kol", (pid,))
        kl = [x["kol"] for x in r]
        # 4 Kas: 5 saatte +%10: h4 (süre), tp2_h12 / tp4_h24 / sl2_tp4_h24 (kâr al); stop/iz/ts kolları ve h12/h24 açık
        ok(kl == ["n6_h4", "n6_sl2_tp4_h24", "n6_tp2_h12", "n6_tp4_h24"], f"5 saatte h4 + kâr-al kolları ({kl})")
        beklenen = 0.10 - U.UCRET - 0.0001 * 5
        ok(all(abs(x["sonuc"] - beklenen) < 1e-9 for x in r), f"sonuç = getiri − ücret − funding ({r[0]['sonuc']} vs {beklenen})")
        ok(m.db.val("SELECT taraf FROM lab_sonuc WHERE pozisyon_id=?", (pid,)) == U.TARAF, "taraf kaldirac_uzlasi")
        m.db.guncelle("pozisyon", pid, {"acilis_ts": now - 25 * 3600})
        await u.izle()
        ok(m.db.val("SELECT durum FROM pozisyon WHERE id=?", (pid,)) == "kapali", "24 sa: kapandı")
        ok(m.db.val("SELECT COUNT(*) FROM lab_sonuc WHERE pozisyon_id=?", (pid,)) == len(U.KOLLAR),
           f"bütün kollar yazıldı ({m.db.val('SELECT COUNT(*) FROM lab_sonuc WHERE pozisyon_id=?', (pid,))}/{len(U.KOLLAR)})")
        # 4 Kas: yol kolları — stop ve zirveden iz
        m.db.x("DELETE FROM pozisyon"); m.db.x("DELETE FROM lab_sonuc")
        uy = U.Uzlasi(m); uy.yuklendi = True
        m.hl.mids["BTC"] = 100.0
        for i in range(4):
            await uy.olay(olay("BTC", "long", now + i), {"id": 70 + i})
        pid = m.db.q("SELECT id FROM pozisyon")[0]["id"]
        m.hl.mids["BTC"] = 105.0
        await uy.izle()                                      # zirve %5
        m.hl.mids["BTC"] = 102.0
        await uy.izle()                                      # zirveden 3 puan düşüş: iz2 ve iz3 çıkar; tp4 zaten çıkmıştı
        kl = sorted(x["kol"] for x in m.db.q("SELECT kol FROM lab_sonuc WHERE pozisyon_id=?", (pid,)))
        ok(kl == ["n4_iz2_h24", "n4_iz3_h24", "n4_sl2_tp4_h24", "n4_tp2_h12", "n4_tp4_h24"], f"zirveden iz kolları ({kl})")
        iz = m.db.val("SELECT sonuc FROM lab_sonuc WHERE pozisyon_id=? AND kol='n4_iz2_h24'", (pid,))
        ok(abs(iz - (0.02 - U.UCRET)) < 1e-9, f"iz çıkışı o anki fiyatla (+%2) ({iz})")
        m.hl.mids["BTC"] = 97.0
        await uy.izle()
        sl = m.db.val("SELECT sonuc FROM lab_sonuc WHERE pozisyon_id=? AND kol='n4_sl2_h12'", (pid,))
        ok(sl is not None and abs(sl - (-0.03 - U.UCRET)) < 1e-9, f"stop %2: −%3'te çıktı ({sl})")
        m.db.guncelle("pozisyon", pid, {"acilis_ts": now - 4.5 * 3600})
        await uy.izle()
        ts = m.db.val("SELECT sonuc FROM lab_sonuc WHERE pozisyon_id=? AND kol='n4_ts4_h12'", (pid,))
        ok(ts is not None and abs(ts - (-0.03 - U.UCRET)) < 1e-9, f"zamanlı stop 4 sa: eksideyken çıktı ({ts})")
        ok(m.db.val("SELECT sonuc FROM lab_sonuc WHERE pozisyon_id=? AND kol='n4_h12'", (pid,)) is None, "h12 hâlâ açık")
        # 4 Kas: eski biçim pozisyon (kollar 'n6_h4' anahtarlı, yol yok): h4 yeniden yazılmaz, yol kolları açılmaz, h24'te kapanır
        m.db.x("DELETE FROM pozisyon"); m.db.x("DELETE FROM lab_sonuc")
        pid = m.db.ekle("pozisyon", dict(taraf="kaldirac", defter="uzlasi", trader_id=0, varlik="BTC", sembol="BTC", yon="long",
                                         durum="acik", acilis_ts=now - 25 * 3600, giris_fiyat=100.0, miktar=1.0, kalan=1.0,
                                         maliyet=1.0, kaldirac=1.0, son_fiyat=100.0, son_fiyat_ts=now, birim="ORAN",
                                         durum_json={"v": "n6", "n": 6, "fnd": 0.0, "f_h": int(now // 3600),
                                                     "kollar": {"n6_h4": 0.0123}}))
        m.hl.mids["BTC"] = 97.0
        await uy.izle()
        kl = sorted(x["kol"] for x in m.db.q("SELECT kol FROM lab_sonuc WHERE pozisyon_id=?", (pid,)))
        ok(kl == ["n6_h12", "n6_h24"], f"eski biçim: h4 korunur, yol kolu yok ({kl})")
        ok(m.db.val("SELECT durum FROM pozisyon WHERE id=?", (pid,)) == "kapali", "eski biçim: süre kolları bitince kapanır")

        # short getirisi işareti
        m.db.x("DELETE FROM pozisyon")
        u2 = U.Uzlasi(m)
        u2.yuklendi = True
        for i in range(4):
            await u2.olay(olay("ETH", "short", now + i), {"id": 40 + i})
        pid = m.db.q("SELECT id FROM pozisyon")[0]["id"]
        m.db.guncelle("pozisyon", pid, {"acilis_ts": now - 4.1 * 3600})
        m.hl.mids["ETH"] = 9.0
        await u2.izle()
        s = m.db.val("SELECT sonuc FROM lab_sonuc WHERE pozisyon_id=? AND kol='n4_h4'", (pid,))
        ok(s is not None and abs(s - (0.10 - U.UCRET)) < 1e-9, f"short: fiyat düşünce artı ({s})")

        # yeniden başlatma: pencere sinyal tablosundan kurulur
        m.db.x("DELETE FROM pozisyon")
        for i in range(3):
            m.db.ekle("sinyal", dict(uid=f"s{i}", taraf="kaldirac", trader_id=50 + i, ts=now - 600 + i, alinan_ts=now,
                                     yon="open", varlik="SOL", ekstra={"yon": "long"}, kaynak="hl-poll"))
        m.hl.mids["SOL"] = 5.0
        u3 = U.Uzlasi(m)
        await u3.olay(olay("SOL", "long", now), {"id": 60})
        ok(len(m.db.q("SELECT * FROM pozisyon WHERE varlik='SOL'")) == 1, "yeniden başlatmada önceki 3 açılış sayıldı")

    print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
    sys.exit(1 if KALAN else 0)


if __name__ == "__main__":
    asyncio.run(main())
