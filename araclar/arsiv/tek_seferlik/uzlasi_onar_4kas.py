"""4 Kas 01:35 onarımı: uzlaşı lab'ı genişletilirken yeni kod eski pozisyonların 'n6_h4' (varyant önekli) kol anahtarını
tanımadı; 01:35–01:5x arasında açık (ya da o arada kapanan) eski pozisyonların h4/h12/h24 sonuçları ŞİMDİKİ fiyatla
yeniden yazıldı ve fiyat yolu kolları (tp/sl/iz/ts) geçmişi bilinmeyen eski pozisyonlara da açıldı.

Eski değerler pozisyonun durum_json.kollar['n6_h4'] alanında duruyor -> lab_sonuc geri yüklenir (cikis_ts = açılış + h sa),
eski pozisyonların yol kolu satırları silinir, durum_json'daki yanlış 'h4' / yol anahtarları kaldırılır; 01:35 sonrası
açılan pozisyonlara yol=1 işareti konur. Çalıştırma: .venv\\Scripts\\python -X utf8 araclar\\uzlasi_onar_4kas.py [--uygula]"""
import json
import sqlite3
import sys

DEPLOY = 1793745316.0          # 2026-11-04 01:35:16 (motor yeniden başlatma)
SURE = {"h4": 4, "h12": 12, "h24": 24}
uygula = "--uygula" in sys.argv
c = sqlite3.connect("veri/etre2.db" if uygula else "file:veri/etre2.db?mode=ro", uri=not uygula)
c.row_factory = sqlite3.Row
say = {"geri": 0, "sil": 0, "json": 0, "yol1": 0, "yeni_dogru": 0}
poz = {}
for r in c.execute("SELECT l.kol, l.pozisyon_id, p.acilis_ts, p.durum_json, p.durum FROM lab_sonuc l JOIN pozisyon p ON p.id=l.pozisyon_id"
                   " WHERE l.taraf='kaldirac_uzlasi' AND l.cikis_ts>=? ORDER BY l.pozisyon_id", (DEPLOY,)):
    if r["acilis_ts"] >= DEPLOY:
        continue
    dj = poz.setdefault(r["pozisyon_id"], json.loads(r["durum_json"] or "{}"))
    v = dj.get("v") or ""
    ek = r["kol"][len(v) + 1:]
    if ek in SURE:
        eski = dj.get("kollar", {}).get(f"{v}_{ek}")
        if eski is None:
            say["yeni_dogru"] += 1          # h eşiği 01:35'ten sonra aşıldı: ilk yazım doğru
            continue
        say["geri"] += 1
        if uygula:
            c.execute("UPDATE lab_sonuc SET sonuc=?, cikis_ts=?, neden='sure' WHERE pozisyon_id=? AND kol=?",
                      (eski, r["acilis_ts"] + SURE[ek] * 3600, r["pozisyon_id"], r["kol"]))
        dj["kollar"].pop(ek, None)
    else:
        say["sil"] += 1
        if uygula:
            c.execute("DELETE FROM lab_sonuc WHERE pozisyon_id=? AND kol=?", (r["pozisyon_id"], r["kol"]))
        dj.get("kollar", {}).pop(ek, None)
for pid, dj in poz.items():
    say["json"] += 1
    ek = {"durum_json": json.dumps(dj)}
    if dj.get("kollar", {}).get(f"{dj.get('v')}_h12") is not None:
        ek["sonuc_pct"] = dj["kollar"][f"{dj['v']}_h12"]
    if uygula:
        c.execute(f"UPDATE pozisyon SET {','.join(k + '=?' for k in ek)} WHERE id=?", (*ek.values(), pid))
for r in c.execute("SELECT id, durum_json FROM pozisyon WHERE taraf='kaldirac' AND defter='uzlasi' AND acilis_ts>=?", (DEPLOY,)):
    dj = json.loads(r["durum_json"] or "{}")
    if not dj.get("yol"):
        dj["yol"] = 1
        say["yol1"] += 1
        if uygula:
            c.execute("UPDATE pozisyon SET durum_json=? WHERE id=?", (json.dumps(dj), r["id"]))
if uygula:
    c.commit()
print(("UYGULANDI " if uygula else "KURU ÇALIŞMA ") + json.dumps(say))
