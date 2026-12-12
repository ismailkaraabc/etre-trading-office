"""Kuru çalıştırma: oda 10–20 güvenli doldurma için her iki tarafta kaç aday hangi eşiği geçer."""
import json
import sqlite3
import time
from pathlib import Path

DB = Path(__file__).resolve().parents[1] / "veri" / "etre2.db"
c = sqlite3.connect(DB)
c.row_factory = sqlite3.Row
now = time.time()
for taraf, bosta in (("spot", 24), ("kaldirac", 72)):
    yon = "AND yon='buy'" if taraf == "spot" else ""
    rows = c.execute("SELECT * FROM trader WHERE taraf=? AND durum IN ('oda','aday','deneme','izleniyor')", (taraf,)).fetchall()
    sayac = {}
    print(f"\n=== {taraf} ===")
    detay = []
    for t in rows:
        t = dict(t)
        rs = c.execute("SELECT sonuc FROM lab_sonuc WHERE trader_id=? AND kol='ana' AND cikis_ts>=? AND kaynak<>'gecmis' ORDER BY cikis_ts",
                       (t["id"], t.get("lab_giris_ts") or 0)).fetchall() if t["durum"] != "izleniyor" else []
        son = [r[0] for r in rs][-5:]
        top = sum(son)
        sonal = c.execute(f"SELECT MAX(ts) FROM sinyal WHERE trader_id=? {yon}", (t["id"],)).fetchone()[0] or 0
        aktif = now - sonal < bosta * 3600
        cuz = taraf != "spot" or bool(t.get("cuzdan"))
        k = (t["durum"], len(son), top > 0, aktif, cuz)
        detay.append((t["durum"], t.get("puan") or 0, len(son), round(top * 100, 1), aktif, cuz, t.get("ad") or t["id"]))
    for d in ("oda", "deneme", "aday"):
        L = [x for x in detay if x[0] == d]
        print(d, len(L))
    A = [x for x in detay if x[0] == "aday"]
    for esik in (5, 4, 3, 2):
        ok = [x for x in A if x[2] >= esik and x[3] > 0 and x[4] and x[5]]
        print(f"  aday n>={esik} toplam>0 aktif cüzdan: {len(ok)}")
    print("  aday aktif+cüzdan (testsiz):", len([x for x in A if x[4] and x[5]]))
    for x in sorted(A, key=lambda x: -x[1])[:25]:
        print("   ", x)

print("\n--- sıkı kural: kazanç tavanı +30%, çoğunluk kârlı ---")
for taraf, bosta, dn in (("spot", 24, 3), ("kaldirac", 72, 2)):
    yon = "AND yon='buy'" if taraf == "spot" else ""
    ok = []
    for t in c.execute("SELECT * FROM trader WHERE taraf=? AND durum='aday'", (taraf,)).fetchall():
        t = dict(t)
        rs = [r[0] for r in c.execute("SELECT sonuc FROM lab_sonuc WHERE trader_id=? AND kol='ana' AND cikis_ts>=? AND kaynak<>'gecmis' ORDER BY cikis_ts", (t["id"], t.get("lab_giris_ts") or 0))][-5:]
        sonal = c.execute(f"SELECT MAX(ts) FROM sinyal WHERE trader_id=? {yon}", (t["id"],)).fetchone()[0] or 0
        if len(rs) < dn or now - sonal >= bosta * 3600 or (taraf == "spot" and not t.get("cuzdan")):
            continue
        kaz = sum(1 for r in rs if r > 0)
        if sum(min(r, 0.30) for r in rs) > 0 and kaz * 3 >= len(rs) * 2:
            ok.append((t.get("ad"), len(rs), kaz, [round(r * 100) for r in rs]))
    print(taraf, len(ok))
    for x in ok:
        print("   ", x)
