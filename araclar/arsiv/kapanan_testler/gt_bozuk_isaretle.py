"""24 Eki: GeckoTerminal boşluk mumları havuzun BASE tokenının fiyatıydı (ör. ORE/MINECAT havuzunda ORE 150$) ->
lab boşluk oynatması bu sahte fiyatlarla merdiven satışı yaptı (+%4 milyona varan sonuçlar). Sonuca bakmayan kural:
  pozisyon ömrü içinde bir GT mumu (v ondalıklı) KENDİ örneğimizden (v tam sayı, aynı token, en yakın zaman; yoksa
  giriş fiyatı) 20 kattan uzaksa o spot lab gölgesi hariç tutulur.
Kapanmış sonuçlar: kol -> kol||':gtbozuk:gec'. Açık olanlar: durum_json.gt_bozuk=1 (kapanınca öyle yazılır).
Bozuk GT mumları silinir (önbellek; yeniden oynatılmasın).
Kullanım: python araclar/gt_bozuk_isaretle.py           (kuru çalıştırma, değişiklik yok)
          python araclar/gt_bozuk_isaretle.py --uygula  (uygular, veri/gt_bozuk_24eki.json'a geri alma listesi)
Geri alma: listedeki pozisyonlar için kol'dan ':gtbozuk:gec' çıkarılır, durum_json.gt_bozuk silinir (silinen mumlar
geri gelmez; yanlış veriydi)."""
import json
import sqlite3
import sys
import time
from bisect import bisect_left
from collections import Counter
from pathlib import Path

KAT = 20.0
VERI = Path(__file__).resolve().parents[1] / "veri"
UYGULA = "--uygula" in sys.argv
c = sqlite3.connect(VERI / "etre2.db", timeout=60)


def kendi_seri(mint):
    rows = c.execute("SELECT ts, c FROM mum WHERE varlik=? AND v=CAST(v AS INTEGER) AND c>0 ORDER BY ts", (mint,)).fetchall()
    return [r[0] for r in rows], [r[1] for r in rows]


def yakin(ts_list, c_list, ts):
    if not ts_list:
        return None
    i = bisect_left(ts_list, ts)
    adaylar = [j for j in (i - 1, i) if 0 <= j < len(ts_list)]
    return c_list[min(adaylar, key=lambda j: abs(ts_list[j] - ts))]


mintler = [r[0] for r in c.execute("SELECT DISTINCT varlik FROM pozisyon WHERE taraf='spot'")]
bozuk_mum: list[tuple[str, int]] = []
bozuk_aralik: dict[str, list[int]] = {}
for m in mintler:
    gt = c.execute("SELECT ts, h, l, c FROM mum WHERE varlik=? AND v<>CAST(v AS INTEGER)", (m,)).fetchall()
    if not gt:
        continue
    ts_l, c_l = kendi_seri(m)
    giris = c.execute("SELECT giris_fiyat FROM pozisyon WHERE varlik=? AND giris_fiyat>0 ORDER BY acilis_ts LIMIT 1",
                      (m,)).fetchone()
    for ts, h, l, cc in gt:
        ref = yakin(ts_l, c_l, ts) or (giris[0] if giris else None)
        if not ref:
            continue
        if h > ref * KAT or l < ref / KAT or cc > ref * KAT or cc < ref / KAT:
            bozuk_mum.append((m, ts))
            bozuk_aralik.setdefault(m, []).append(ts)

poz = []
for m, tss in bozuk_aralik.items():
    for pid, d, durum, a, k in c.execute("SELECT id, defter, durum, acilis_ts, COALESCE(kapanis_ts, 9e18) FROM pozisyon"
                                         " WHERE taraf='spot' AND varlik=?", (m,)):
        if any(a - 60 <= t <= k for t in tss):
            poz.append((pid, d, durum))
lab = [p for p in poz if p[1] == "lab"]
ana = [p for p in poz if p[1] == "ana"]
print(f"bozuk GT mumu: {len(bozuk_mum)} ({len(bozuk_aralik)} token) · etkilenen pozisyon: lab {len(lab)} "
      f"(açık {sum(1 for p in lab if p[2] == 'acik')}), ana defter {len(ana)} (ana defter mum kullanmaz, dokunulmaz)")
ids = [p[0] for p in lab]
print("pozisyonlar:", sorted(ids))
if ids:
    q = ",".join("?" * len(ids))
    print("kol dağılımı:", dict(Counter(r[0] for r in c.execute(
        f"SELECT kol FROM lab_sonuc WHERE taraf='spot' AND kol NOT LIKE '%:gec' AND pozisyon_id IN ({q})", ids))))
    print("ana kol sonuçları (ilk 20):", [round(r[0], 2) for r in c.execute(
        f"SELECT sonuc FROM lab_sonuc WHERE taraf='spot' AND kol='ana' AND pozisyon_id IN ({q}) ORDER BY sonuc DESC", ids)][:20])
    print("ana kol, 24 Eki 05:30 sonrası açılan:", c.execute(
        f"SELECT COUNT(*) FROM lab_sonuc WHERE taraf='spot' AND kol='ana' AND acilis_ts>=? AND pozisyon_id IN ({q})",
        [time.mktime(time.strptime("2026-10-24 05:30", "%Y-%m-%d %H:%M"))] + ids).fetchone()[0])
if not UYGULA:
    print("KURU ÇALIŞTIRMA — değişiklik yok (--uygula ile uygula)")
    sys.exit(0)
(VERI / "gt_bozuk_24eki.json").write_text(json.dumps({"ts": time.time(), "kural": f"GT mumu kendi örneğimizden >{KAT}x",
                                                       "pozisyon": ids, "acik": [p[0] for p in lab if p[2] == "acik"],
                                                       "silinen_mum": len(bozuk_mum)}), encoding="utf-8")
with c:
    n = 0
    for i in range(0, len(ids), 500):
        parca = ids[i:i + 500]
        q = ",".join("?" * len(parca))
        n += c.execute(f"UPDATE lab_sonuc SET kol=kol||':gtbozuk:gec' WHERE taraf='spot' AND kol NOT LIKE '%:gec'"
                       f" AND pozisyon_id IN ({q})", parca).rowcount
    for pid in [p[0] for p in lab if p[2] == "acik"]:
        dj = json.loads(c.execute("SELECT durum_json FROM pozisyon WHERE id=?", (pid,)).fetchone()[0] or "{}")
        dj["gt_bozuk"] = 1
        c.execute("UPDATE pozisyon SET durum_json=? WHERE id=?", (json.dumps(dj), pid))
    c.executemany("DELETE FROM mum WHERE varlik=? AND ts=? AND v<>CAST(v AS INTEGER)", bozuk_mum)
print(f"uygulandı: işaretlenen lab_sonuc satırı {n}, silinen mum {len(bozuk_mum)}")
