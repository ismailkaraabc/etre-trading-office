"""Spot alım eşiği takibi (1 Kas, etre2/esik_takip.py; 2 Kas likidite 5 bant): bant × likidite hücreleri, token başına ilk gölge, süzgeçler, etiketler."""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from etre2 import esik_takip as ET  # noqa: E402

KALAN = []
GECEN = 0


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


def db():
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    c.executescript("""
    CREATE TABLE sinyal (id INTEGER PRIMARY KEY, usd REAL, kaynak TEXT);
    CREATE TABLE pozisyon (id INTEGER PRIMARY KEY, taraf TEXT, defter TEXT, durum TEXT, acilis_ts REAL, sinyal_id INTEGER,
      varlik TEXT, kayma_pct REAL, durum_json TEXT);
    CREATE TABLE lab_sonuc (pozisyon_id INTEGER, taraf TEXT, kol TEXT, sonuc REAL, acilis_ts REAL, kaynak TEXT DEFAULT 'v2');""")
    return c


SAY = [0]


def golge(c, ts, usd, lik, sonuc, varlik=None, kayma=0.0, kol="ana", kopya=None, kaynak="zincir-ws", acik=False):
    SAY[0] += 1
    i = SAY[0]
    c.execute("INSERT INTO sinyal VALUES (?,?,?)", (i, usd, kaynak))
    c.execute("INSERT INTO pozisyon VALUES (?,?,?,?,?,?,?,?,?)", (i, "spot", "lab", "acik" if acik else "kapali", ts, i,
                                                                  varlik or f"t{i}", kayma, json.dumps({"lik": lik})))
    if not acik:
        c.execute("INSERT INTO lab_sonuc (pozisyon_id, taraf, kol, sonuc, acilis_ts) VALUES (?,?,?,?,?)", (i, "spot", kol, sonuc, ts))
        if kopya is not None:
            c.execute("INSERT INTO lab_sonuc (pozisyon_id, taraf, kol, sonuc, acilis_ts) VALUES (?,?,?,?,?)", (i, "spot", "kopya", kopya, ts))


B = 1_000_000.0
c = db()
golge(c, B + 10, 600, 50000, 0.10)                    # 500–1000 likit
golge(c, B + 11, 600, 50000, -0.50, varlik="X")       # aynı token iki kez -> yalnız ilki
golge(c, B + 12, 900, 50000, 0.90, varlik="X")
golge(c, B + 13, 2500, 10000, 0.20)                   # 2000–3000 sığ
golge(c, B + 14, 400, 50000, 0.50)                    # 500 altı -> dışarıda
golge(c, B + 15, 1500, None, 0.50)                    # likidite bilinmiyor -> dışarıda
golge(c, B + 16, 1500, 50000, 0.50, kayma=0.05)       # bant dışı -> dışarıda
golge(c, B + 17, 1500, 50000, 0.50, kol="ana:kayip:gec")
golge(c, B + 18, 5000, 50000, 5.0, kopya=0.3, kaynak="akis")   # 3000+ likit, [-1,3] kırpılır
golge(c, B + 19, 5000, 50000, 0.1, acik=True)
r = ET.hesapla(c, B, B + 86400, simdi=B + 86400)
H = {(h["ad"], h["lik"]): h for h in r["hucreler"]}
ok(len(r["hucreler"]) == 20, "20 hücre")
a = H[("500–1000$", "30k–100k")]["ana"]
ok(a["n"] == 2 and abs(a["ort"] - (0.10 - 0.50) / 2) < 1e-9, f"token başına ilk gölge: {a}")
ok(H[("2000–3000$", "10k–30k")]["ana"]["n"] == 1, "sığ hücre")
ok(H[("1000–2000$", "30k–100k")]["ana"]["n"] == 0, "lik yok / bant dışı / :gec dışarıda")
k = H[("3000$+", "30k–100k")]
ok(k["ana"]["ort"] == 3.0 and k["kural"] and k["kopya"]["n"] == 1, "kırpma + kural işareti + kopya kolu")
ok(k["ana"]["akis_n"] == 1 and k["ana"]["zincir_ort"] is None, "kaynak ayrımı")
ok(r["acik"] == 1, "açık gölge sayısı")
ok([b["n"] for b in r["birikimli"]] == [3, 1, 1, 1], f"birikimli: {r['birikimli']}")
ok(all(h["etiket"] == "VERİ BİRİKİYOR" for h in r["hucreler"] if h["ana"]["n"] < 100), "az veri etiketi")

# etiketler: 120 kârlı token (kopya da kârlı, her gün artı) -> KÂRLI ADAY; 120 zararlı -> ZARARDA; pencere bitmeden aday yok
c = db()
for i in range(120):
    ts = B + i * 3600
    golge(c, ts, 1500, 50000, 0.10 + 0.01 * (i % 5), kopya=0.05 if i < 40 else None)
    golge(c, ts, 2500, 50000, -0.20 - 0.01 * (i % 5))
bit = B + 120 * 3600
r = ET.hesapla(c, B, bit, simdi=bit + 1)
H = {(h["ad"], h["lik"]): h for h in r["hucreler"]}
ok(H[("1000–2000$", "30k–100k")]["etiket"] == "KÂRLI ADAY", f"kârlı aday: {H[('1000–2000$', '30k–100k')]['olcutler']}")
ok(H[("2000–3000$", "30k–100k")]["etiket"] == "ZARARDA", "zararda")
r2 = ET.hesapla(c, B, bit, simdi=bit - 10)
ok({h["ad"]: h["etiket"] for h in r2["hucreler"] if h["lik"] == "30k–100k"}["1000–2000$"] == "VERİ BİRİKİYOR", "pencere sürerken aday yok")
c.execute("DELETE FROM lab_sonuc WHERE kol='kopya'")
r3 = ET.hesapla(c, B, bit, simdi=bit + 1)
ok({h["ad"]: h["etiket"] for h in r3["hucreler"] if h["lik"] == "30k–100k"}["1000–2000$"] == "BELİRSİZ", "kopya teyidi yoksa aday değil")
s = ET.tg_satir({"gecmis": r, "pencere": r})
ok("Eşik takibi" in s and "1000–2000$/30k–100k +12.0%" in s and "KÂRLI ADAY: 1000–2000$/30k–100k" in s, s)
ok(ET.olcut()["pencere"]["baslangic_ts"] == 1793566800 and ET.olcut()["ad"] == "esik_v2", "ön kayıt esik_v2, 2 Kas 00:00")

# likidite bantları: 0 = havuz yok, sınırlar [alt, üst), 30k+ bantlar likit (kural)
ok([ET.lik_ad(b) for b in ET.LIK_BANTLAR] == ["0 (havuz yok)", "<10k", "10k–30k", "30k–100k", "100k+"], "likidite adları")
ok(ET._lik_bant(0) == (0, 0) and ET._lik_bant(1) == (0, 10000) and ET._lik_bant(10000) == (10000, 30000)
   and ET._lik_bant(30000) == (30000, 100000) and ET._lik_bant(5e6) == (100000, None), "likidite sınırları")
c = db()
golge(c, B + 1, 3500, 0, 0.2)
golge(c, B + 2, 3500, 250000, 0.4, varlik="Y")
golge(c, B + 3, 700, 40000, -0.4, varlik="Y")          # aynı token iki likit bantta: birikimlide bir kez (ilk)
r = ET.hesapla(c, B, B + 86400, simdi=B + 86400)
H = {(h["ad"], h["lik"]): h for h in r["hucreler"]}
ok(H[("3000$+", "0 (havuz yok)")]["ana"]["n"] == 1 and not H[("3000$+", "0 (havuz yok)")]["kural"], "havuz yok hücresi, kural dışı")
ok(H[("3000$+", "100k+")]["kural"] and H[("3000$+", "100k+")]["likit"], "100k+ kural içinde")
ok(r["birikimli"][0]["n"] == 1 and abs(r["birikimli"][0]["ort"] - 0.4) < 1e-9, f"birikimli token tekil: {r['birikimli']}")

print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
