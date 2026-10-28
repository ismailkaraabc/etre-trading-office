"""Arşiv: kayıt/ölçüm/not/mesaj/öneri/karar/oda olayı, sorgular, araştırma, rafa kaldırma ve budama."""
import json
import os
import tempfile
import time
from pathlib import Path

from _ortak import check, bitir
from etre.arsiv import Arsiv

d = tempfile.mkdtemp()
ar = Arsiv(Path(d) / "a.db")
now = time.time()
i = ar.kaydet("kasadar", "kasa", {"nav": 1.2, "cash": 0.5}, "snapshot")
check("kaydet id", i >= 1)
ar.kaydet_coklu("lab1", "token", [("1", {"liq": 5}), ("2", {"liq": 7})])
r = ar.son("kasadar", "kasa")
check("son kayıt veri çözüldü", r and r["veri"]["nav"] == 1.2)
check("sorgu filtre", len(ar.sorgu("lab1", "token")) == 2 and ar.sorgu(anahtar="1")[0]["veri"]["liq"] == 5)
ar.olc("kasa.nav", 1.0)
ar.olc_coklu([("kasa.nav", 1.1, None), ("hl.spread_bps", 2.5, "BTC"), ("x", None, None)])
check("seri", [v for _, v, _ in ar.seri("kasa.nav", 0)] == [1.0, 1.1])
check("seri etiket", ar.seri("hl.spread_bps", 0, etiket="BTC")[0][1] == 2.5)
check("seri_son", ar.seri_son("kasa.nav")[1] == 1.1)
check("seriler", {s["seri"] for s in ar.seriler()} == {"kasa.nav", "hl.spread_bps"})
ar.not_yaz("gozcu", "oda", "Harko odaya girdi", {"tid": 5}, 2)
ar.not_yaz("gozcu", "islem", "kapandı", None, 1)
n = ar.notlar("gozcu", 0)
check("notlar", len(n) == 2 and n[1]["veri"]["tid"] == 5)
mid = ar.mesaj_gonder("gozcu", "lab1", "kadro", "Harko girdi")
inbox = ar.gelen_kutusu("lab1")
check("gelen kutusu", len(inbox) == 1 and inbox[0]["kimden"] == "gozcu")
ar.mesaj_okundu([mid])
check("okundu", not ar.gelen_kutusu("lab1"))
ar.mesaj_gonder("denetci", "*", "yorum", "herkese")
check("herkese mesaj", len(ar.gelen_kutusu("kasadar")) == 1)
oid = ar.oneri_ekle("lab1", "X çıkarılsın", "gerekçe", {"tur": "canli_api", "path": "/api/traders/5"})
check("öneri bekliyor", ar.oneriler("bekliyor")[0]["id"] == oid and ar.oneri(oid)["uygula"]["tur"] == "canli_api")
ar.oneri_karar(oid, "onaylandi", "panel", "canlı 200", {"a": 1})
check("karar", ar.oneri(oid)["durum"] == "onaylandi" and ar.kararlar()[0]["oneri_id"] == oid and not ar.oneriler("bekliyor"))
ar.oda_olay_ekle("trader", "Harko", "girdi", "lab +12%")
check("oda olayı", ar.oda_olaylari("trader")[0]["kim"] == "Harko")
ar.rapor_yaz("toplanti", "Akşam", "metin", {"x": 1})
check("rapor", ar.raporlar("toplanti")[0]["baslik"] == "Akşam")
ar.set_meta("k", 5)
check("meta", ar.get_meta("k") == "5" and ar.get_meta("yok", "d") == "d")
env = ar.envanter()
check("envanter", env["tablolar"]["kayit"] == 3 and any(k["kaynak"] == "lab1" for k in env["kaynaklar"]))
res = ar.ara("Harko")
check("ara", len(res["notlar"]) == 1 and len(res["mesajlar"]) == 1)
# iş parçacığı bağlantısı
with ar.thread_conn():
    ar.olc("t.x", 1)
check("thread_conn yazdı", ar.seri_son("t.x")[1] == 1)
# rafa kaldırma: dünkü kayıtlar
yday = now - 86400
ar.x("INSERT INTO kayit(ts, kaynak, tur, anahtar, veri) VALUES (?,?,?,?,?)", (yday, "x", "y", "z", "{}"))
ar.x("INSERT INTO olcum(ts, seri, deger, etiket) VALUES (?,?,?,?)", (yday, "old.s", 1, None))
out = ar.rafa_kaldir(folder=Path(d) / "raf")
check("rafa kaldırıldı", out.get("kayit") == 1 and out.get("olcum") == 1)
files = list((Path(d) / "raf").rglob("*.jsonl.gz"))
check("raf dosyaları", len(files) == 2)
import gzip
with gzip.open(files[0], "rt", encoding="utf-8") as f:
    line = json.loads(f.readline())
check("raf içeriği json", "ts" in line)
check("rafa iki kez kaldırma idempotent", ar.rafa_kaldir(folder=Path(d) / "raf") == {})
n = ar.buda(0)
check("budama rafa kaldırılanı sildi", n == 2 and ar.one("SELECT COUNT(*) n FROM kayit")["n"] == 3)
ar.close()
bitir()
