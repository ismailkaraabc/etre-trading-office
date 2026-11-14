"""5 Kas akşam: DB yedeği tek adımda (canlı yazımda baştan başlamıyordu bitmiyordu), budama yalnız günlük yedekler; 3000$ eşiği sent yuvarlamalı."""
from pathlib import Path
K = Path(__file__).resolve().parents[1]
def deg(y, a, b):
    t = (K / y).read_text(encoding="utf-8")
    assert t.count(a) == 1, a
    (K / y).write_text(t.replace(a, b), encoding="utf-8")
deg("etre2/db.py", "import logging\nimport sqlite3\n", "import logging\nimport re\nimport sqlite3\n")
deg("etre2/db.py", '''        tmp = hedef.with_suffix(".db.tmp")
        kaynak = _baglan(self.yol, ro=True)
''', '''        # 5 Kas: yarım kalan önceki denemeler (motor yedek sürerken yeniden başlarsa .tmp ve WAL'i kalıyordu, 7,9 GB birikti)
        for eski in klasor.glob(f"{self.yol.stem}_*.db.tmp*"):
            try:
                eski.unlink()
            except OSError:
                pass
        tmp = hedef.with_suffix(".db.tmp")
        kaynak = _baglan(self.yol, ro=True)
''')
deg("etre2/db.py", '''                kaynak.backup(dst, pages=4096, sleep=0.01)
''', '''                # 5 Kas: parça parça kopya kaynak başka bağlantıdan her yazıldığında baştan başlıyordu (2 Kas 8149 sn, 4–5 Kas hiç
                # bitmedi). Tek adımda tutarlı anlık görüntü; WAL'da yazımı durdurmaz.
                kaynak.backup(dst)
''')
deg("etre2/db.py", '''        for eski in sorted(klasor.glob(f"{self.yol.stem}_*.db"))[:-tut]:
''', '''        # 5 Kas: budama yalnız günlük yedekler (etre2_YYYYMMDD.db); kasa sıfırlama öncesi yedekleri elle silinir
        gunluk = [p for p in klasor.glob(f"{self.yol.stem}_*.db") if re.fullmatch(r".*_\\d{8}\\.db", p.name)]
        for eski in sorted(gunluk)[:-tut]:
''')
deg("etre2/spot/masa.py", '''        if havuz and (s.get("usd") or 0) < taban:
''', '''        if havuz and round(s.get("usd") or 0, 2) < taban:        # 5 Kas: 2999,999999$ gibi kayan nokta artığı 3000$ sayılır
''')
deg("etre2/spot/masa.py", '''                usd = s.get("usd") or 0
                if usd >= sp["kopya_min_usd"]''', '''                usd = round(s.get("usd") or 0, 2)
                if usd >= sp["kopya_min_usd"]''')
deg("tests/test_veri.py", '''    ok(db.yedekle(yk, tut=3)[1] == "zaten var", "aynı gün ikinci yedek alınmaz")
    db.kapat()
''', '''    ok(db.yedekle(yk, tut=3)[1] == "zaten var", "aynı gün ikinci yedek alınmaz")
    # 5 Kas: sürekli yazım altında yedek biter, yarım dosyalar temizlenir, sıfırlama yedeği budanmaz
    db.x("CREATE TABLE IF NOT EXISTS dolgu (v TEXT)")
    for _ in range(3000):
        db.x("INSERT INTO dolgu VALUES (?)", ("x" * 2000,))
    yk2 = Path(td) / "yedek2"
    yk2.mkdir()
    for ad in ("etre2_20261001.db", "etre2_20261002.db", "etre2_20261003.db", "etre2_20261001_0900_kasa_sifirlama_oncesi.db"):
        (yk2 / ad).write_bytes(b"x")
    (yk2 / "etre2_20261001.db.tmp").write_bytes(b"x")
    (yk2 / "etre2_20261001.db.tmp-wal").write_bytes(b"x")
    dur = threading.Event()

    def yazar():
        y = sqlite3.connect(Path(td) / "etre2.db", timeout=30)
        while not dur.is_set():
            y.execute("INSERT INTO dolgu VALUES ('y')")
            y.commit()
        y.close()

    th = threading.Thread(target=yazar)
    th.start()
    t0 = time.time()
    dosya, kontrol = db.yedekle(yk2, tut=3)
    sure = time.time() - t0
    dur.set()
    th.join()
    ok(kontrol == "ok" and sure < 20, f"sürekli yazım altında yedek bitti ({kontrol}, {sure:.1f} sn)")
    ok(not list(yk2.glob("*.tmp*")), "yarım yedek dosyaları temizlendi")
    ok((yk2 / "etre2_20261001_0900_kasa_sifirlama_oncesi.db").exists(), "sıfırlama yedeği budanmadı")
    ok(not (yk2 / "etre2_20261001.db").exists() and (yk2 / "etre2_20261002.db").exists(), "günlük budama sürüyor")
    db.kapat()
''')
deg("tests/test_veri.py", "import tempfile\nfrom pathlib import Path\n", "import tempfile\nimport threading\nimport time\nfrom pathlib import Path\n")
deg("tests/test_havuz_kopya.py", '''        # 5 Kas: taze büyük alım — tokende''', '''        # 5 Kas: 2999,999999$ kayan nokta artığı 3000$ sayılır
        m.fiyat.px["YV"], m.fiyat.lik["YV"] = 0.001, 50000.0
        syv = sinyal(m, izl, "YV", "yv", 2999.999999)
        await m.spot_masa.sinyal(syv, izl, True)
        ok(neden(m, syv) not in ("kucuk_alim", "dusuk_likidite"), f"2999,999999$ büyük alım sayılır ({neden(m, syv)})")
        # 5 Kas: taze büyük alım — tokende''')
