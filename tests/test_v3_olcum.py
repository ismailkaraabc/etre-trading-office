"""v3 (15 Kas): panel Ölçüm sayfası (etre2/olcum.py). Küçük geçici veritabanında bölümlerin tanımları: kural büyüklüğü süzgeci,
eşli fark, stop30 başvurusunun 15 Kas öncesi 'ana' kolundan alınması, kontrol grubunun sabit ufuklu getirisi, sinyal anındaki
kadro durumu (gelecekten bilgi yok), bozuk bölümün diğerlerini düşürmemesi."""
from __future__ import annotations

import json
import sqlite3
import sys
import tempfile
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2 import olcum as OL  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


def yakin(a, b, e=1e-9):
    return a is not None and abs(a - b) < e


SEMA = """
CREATE TABLE pozisyon(id INTEGER PRIMARY KEY, taraf TEXT, defter TEXT, durum TEXT, acilis_ts REAL, varlik TEXT, trader_id INTEGER,
  sinyal_id INTEGER, giris_fiyat REAL, durum_json TEXT);
CREATE TABLE sinyal(id INTEGER PRIMARY KEY, usd REAL);
CREATE TABLE lab_sonuc(pozisyon_id INTEGER, taraf TEXT, kol TEXT, sonuc REAL, acilis_ts REAL, kaynak TEXT);
CREATE TABLE trader_log(trader_id INTEGER, ts REAL, yeni TEXT);
CREATE TABLE trader(id INTEGER PRIMARY KEY, taraf TEXT, durum TEXT);
CREATE TABLE mum(varlik TEXT, ts INTEGER, c REAL);
"""


class Kur:
    def __init__(self):
        self.yol = Path(tempfile.mkdtemp()) / "t.db"
        self.c = sqlite3.connect(self.yol)
        self.c.executescript(SEMA)
        self.n = 0

    def golge(self, t, tok, kollar, usd=5000.0, lik=50000.0, tr=1, dj=None, durum="kapali", giris=1.0):
        self.n += 1
        d = {"lik": lik, **(dj or {})}
        self.c.execute("INSERT INTO sinyal VALUES (?,?)", (self.n, usd))
        self.c.execute("INSERT INTO pozisyon VALUES (?,?,?,?,?,?,?,?,?,?)", (self.n, "spot", "lab", durum, t, tok, tr, self.n, giris, json.dumps(d)))
        for k, s in kollar.items():
            self.c.execute("INSERT INTO lab_sonuc VALUES (?,?,?,?,?,?)", (self.n, "spot", k, s, t, "v2"))
        return self.n

    def bitir(self):
        self.c.commit()
        self.c.close()
        return self.yol


def main():
    # ---- özet ve hüküm (saf)
    E = [{"r": 0.1 * (i % 3), "t": i, "tok": f"T{i % 8}"} for i in range(40)]
    o = OL.ozet(E)
    ok(o["n"] == 40 and yakin(o["ort"], sum(e["r"] for e in E) / 40), "özet: n ve ortalama")
    ok(o["ga"] and o["ga"][0] <= o["ort"] <= o["ga"][1], "özet: aralık ortalamayı kapsar")
    ok(o["tok"] == 8 and o["h3"] is not None and o["h3"] < o["ort"], "özet: token sayısı, en iyi 3 hariç daha düşük")
    ok(OL.ozet([]) == {"n": 0}, "özet: boş")
    ok(OL.ozet(E[:4])["ga"] is None, "özet: 5'ten az token -> aralık yok")
    ok(OL._hukum({"n": 7})["kod"] == "az", "hüküm: veri az")
    ok(OL._hukum({"n": 80, "ga": [0.01, 0.05], "y1": 0.02, "y2": 0.03, "h3": 0.01})["kod"] == "arti", "hüküm: sağlam artı")
    ok(OL._hukum({"n": 80, "ga": [0.01, 0.05], "y1": -0.02, "y2": 0.08, "h3": 0.01})["kod"] == "kirilgan", "hüküm: tek yarıya bağlı")
    ok(OL._hukum({"n": 80, "ga": [0.01, 0.05], "y1": 0.02, "y2": 0.03, "h3": -0.01})["kod"] == "kirilgan", "hüküm: en iyi 3'e bağlı")
    ok(OL._hukum({"n": 80, "ga": [-0.05, -0.01]})["kod"] == "eksi", "hüküm: eksi")
    ok(OL._hukum({"n": 80, "ga": [-0.01, 0.02]})["kod"] == "belirsiz", "hüküm: sıfırdan ayrılmıyor")

    # ---- veritabanı
    k = Kur()
    t0 = OL.DIP_BAS + 3600
    for i in range(6):          # geri çekilen 6 gölge: dipq − kopya = +0.05, dip3 − kopya = +0.10
        k.golge(t0 + i * 60, f"A{i}", {"ana": 0.02, "kopya": -0.05, "dip3": 0.05, "dipq": 0.0, "stop20": -0.01, "stop25": 0.0, "stop40": 0.04},
                dj={"dx": 0.97, "dqf": 0.03, "dqn": None, "oz": {"puan": 60, "m": 1}})
    for i in range(3):          # çekilmeyen
        k.golge(t0 + 1000 + i, f"B{i}", {"ana": -0.02, "kopya": -0.04, "stop20": -0.02, "stop25": -0.02, "stop40": -0.02}, dj={"dipn": "girmedi"})
    k.golge(t0 + 5, "KUCUK", {"ana": 9.0, "kopya": 9.0, "dip3": 9.0, "dipq": 9.0}, usd=500, dj={"dx": 0.9})           # kural altı alım
    k.golge(t0 + 6, "SIG", {"ana": 9.0, "kopya": 9.0, "dip3": 9.0, "dipq": 9.0}, lik=5000, dj={"dx": 0.9})            # sığ havuz
    k.golge(t0 + 7, "GEC", {"ana": 9.0, "kopya": 9.0, "dip3": 9.0, "dipq": 9.0}, dj={"dx": 0.9, "gec_akis": 1})       # geç akış
    k.golge(t0 + 8, "ACIK", {"kopya": 9.0}, dj={"dx": 0.9}, durum="acik")                                               # kapanmamış
    # 15 Kas sonrası: ana = stop40; ayrı stop30 kolu başvuru
    y = k.golge(OL.STOP40_TS + 100, "Y1", {"ana": 0.10, "stop30": 0.02, "stop40": 0.10, "kopya": 0.0}, dj={"oz": {"puan": 50, "m": 1}})
    k.golge(OL.STOP40_TS + 200, "Y2", {"ana": 0.10, "stop40": 0.10, "kopya": 0.0})                                     # stop30 kolu yok -> sayılmaz
    k.golge(OL.STOP40_TS + 300, "Y3", {"ana": 0.0, "stop30": 0.0, "stop40": 0.0, "kopya": 0.0}, dj={"oz": {"puan": 20, "m": 1}})   # masa dışı (puan)
    # kadro: trader 1 baştan oda; trader 2 sinyalden SONRA odaya girdi (sinyal anında aday)
    k.c.executemany("INSERT INTO trader_log VALUES (?,?,?)", [(1, OL.LAB_BAS, "oda"), (2, OL.LAB_BAS, "aday"), (2, t0 + 50000, "oda")])
    k.c.executemany("INSERT INTO trader VALUES (?,?,?)", [(1, "spot", "oda"), (2, "spot", "oda"), (3, "spot", "aday")])
    for i in range(4):
        k.golge(t0 + 2000 + i, f"C{i}", {"ana": 0.0, "kopya": -0.10}, tr=2)
    # kontrol grubu: simdi = s; gölgeler 3 saat önce; mumlar +30 dk ve +2 sa
    s = OL.STOP40_TS + 86400
    for i in range(3):
        tok = f"K{i}"
        k.golge(s - 3 * 3600, tok, {}, tr=0, dj={"kontrol": 1, "ausd": 4000}, usd=0, durum="acik", giris=2.0)
        k.c.executemany("INSERT INTO mum VALUES (?,?,?)", [(tok, int(s - 3 * 3600 + 1800), 2.2), (tok, int(s - 3 * 3600 + 7200), 1.8)])
    tok = "IZ"
    k.golge(s - 2.9 * 3600, tok, {"ana": 0.0}, tr=1, durum="acik", giris=1.0)
    k.c.executemany("INSERT INTO mum VALUES (?,?,?)", [(tok, int(s - 2.9 * 3600 + 1800), 1.05), (tok, int(s - 2.9 * 3600 + 7200 + 3000), 9.0)])
    yol = k.bitir()

    d = OL.hesapla(yol, simdi=s)
    D = d["dip"]
    ok("hata" not in D and D["cekilen"] == 6 and D["cekilmeyen"] == 3, "dip: çekilen / çekilmeyen sayısı (kural altı, sığ, geç akış, açık dışarıda)")
    es = {x["ad"]: x for x in D["esli"]}
    ok(es["dipq − kopya"]["n"] == 6 and yakin(es["dipq − kopya"]["ort"], 0.05), "dip: eşli dipq − kopya")
    ok(yakin(es["dip3 − kopya"]["ort"], 0.10) and yakin(es["dipq − dip3"]["ort"], -0.05), "dip: eşli dip3 − kopya, dipq − dip3")
    ok(D["hukum"]["kod"] == "az", "dip: 6 eşli gölge -> veri az")
    ok(D["dqf"]["n"] == 6 and yakin(D["dqf"]["med"], 0.03) and D["dqf"]["pahali"] == 1.0, "dip: teklif / dip okuması")
    ok(D["karar"].get("acildi") == 6, "dip: dipq kararları")
    kol = {x["ad"]: x for x in D["kollar"]}
    ok(kol["çekilmeyenler"]["n"] == 3 and yakin(kol["çekilmeyenler"]["ort"], -0.04), "dip: çekilmeyenlerin gerçek teklif sonucu")

    S = d["stop"]
    se = {x["ad"]: x for x in S["esli"]}
    ok("hata" not in S and S["golge"] == 6 + 3 + 1 + 4 + 2, "stop: stop30 başvurusu olan gölgeler (Y2 dışarıda; araçtaki gibi geç akış süzülmez)")
    tum = se["stop40 − stop30 · bütün trader'lar"]
    ok(tum["n"] == 11 and yakin(tum["ort"], (6 * 0.02 + 3 * 0.0 + 0.08 + 0.0) / 11), "stop: 15 Kas öncesi 'ana' = stop30, sonrası ayrı kol")
    yeni = se["stop40 − stop30 · değişiklikten sonra"]
    ok(yeni["n"] == 1 and yakin(yeni["ort"], 0.08), "stop: değişiklikten sonra yalnız masa kümesi (puan 20 dışarıda)")
    ok(yakin(se["stop20 − stop30 · masa kümesi"]["ort"], (6 * -0.03 + 3 * 0.0) / 9), "stop: stop20 − stop30 (kolu olmayan gölge sayılmaz)")

    Q = d["kadro"]
    qs = {x["ad"]: x for x in Q["satir"]}
    ok("hata" not in Q and Q["simdi"] == {"oda": 2, "aday": 1}, "kadro: bugünkü sayılar")
    ok(qs["kadro dışı · gerçek teklif"]["n"] == 4 and yakin(qs["kadro dışı · gerçek teklif"]["ort"], -0.10),
       "kadro: sonradan odaya giren trader sinyal anında kadro dışı")
    ok(qs["kadro · gerçek teklif"]["n"] == 6 + 3 + 1 + 3, "kadro: trader 1 baştan oda (kapalı, kural büyüklüğü)")

    K = d["kontrol"]
    ok("hata" not in K and K["kontrol"] == 3 and K["kontrol_token"] == 3 and K["izlenen"] == 1, "kontrol: gölge sayıları (izlenen aynı dönemden)")
    u = {x["ad"]: x for x in K["ufuk"]}
    ok(yakin(u["30 dk"]["kontrol"]["ort"], 0.10) and yakin(u["2 sa"]["kontrol"]["ort"], -0.10), "kontrol: 30 dk ve 2 sa getirisi")
    ok(yakin(u["30 dk"]["izlenen"]["ort"], 0.05) and u["2 sa"]["izlenen"]["n"] == 0, "kontrol: mum 10 dk'dan uzaksa ölçülmez")
    ok(u["6 sa"]["kontrol"]["n"] == 0 and u["30 dk"]["fark"] is None, "kontrol: ufuk dolmadıysa yok, az veride fark yok")
    ok(K["hukum"]["kod"] == "az", "kontrol: veri az")
    ok(d["sure"] >= 0 and d["esik"]["usd"] == 3000.0, "hesapla: süre ve eşik")
    ok(y > 0, "kurulum")

    # ---- bozuk bölüm diğerlerini düşürmez
    c = sqlite3.connect(yol)
    c.execute("DROP TABLE mum")
    c.commit()
    c.close()
    d2 = OL.hesapla(yol, simdi=s)
    ok("hata" in d2["kontrol"] and "hata" not in d2["dip"] and "hata" not in d2["stop"], "bir bölüm hata verirse diğerleri döner")

    # ---- panel ve sunucu bağlantısı
    js = (KOK / "etre2" / "web" / "terminal.js").read_text(encoding="utf-8")
    sn = (KOK / "etre2" / "sunucu.py").read_text(encoding="utf-8")
    ok('"/api/olcum"' in sn and "asyncio.to_thread(OL.hesapla" in sn, "sunucu: uç ayrı iş parçacığında")
    ok('["olcum", "Spot ölçüm"' in js and "function olcumCiz()" in js and 'k === "olcum" ? olcumCiz()' in js, "panel: menü ve sayfa")

    print(f"test_v3_olcum: {GECEN} geçti, {len(KALAN)} kaldı")
    return 1 if KALAN else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
