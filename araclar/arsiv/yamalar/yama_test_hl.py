from pathlib import Path
p = Path("tests/test_akis.py")
b = p.read_bytes(); crlf = b"\r\n" in b; s = b.decode("utf-8").replace("\r\n", "\n")
eski = '''        m.kayit.durum(AK["id"], "elendi", "test")
        m.db.kapat()
'''
yeni = '''        m.kayit.durum(AK["id"], "elendi", "test")
        # 24 Eki: HL liderlik çıkarılmış trader'ı kimliğinden bulur ve geri alır; bekleme no-op'u "yeni" sayılmaz
        import subprocess as _sp
        import etre2.kesif as KM
        HG = m.kayit.ekle("kaldirac", "0xgeri", "hlgeri", "0xgeri", "hl-lider", takip="hl")
        HB = m.kayit.ekle("kaldirac", "0xbekle", "hlbekle", "0xbekle", "hl-lider", takip="hl")
        m.kayit.durum(HG["id"], "cikarildi", "hareketsiz")
        m.kayit.durum(HB["id"], "cikarildi", "izleme kapasitesi doldu: en zayıf/hareketsiz")
        (Path(td) / "hl_lider.json").write_text(json.dumps([{"adres": "0xgeri"}, {"adres": "0xbekle"}]), encoding="utf-8")
        eski_veri, eski_run = KM.VERI, KM.subprocess.run
        KM.VERI = Path(td)
        KM.subprocess.run = lambda *a, **k: _sp.CompletedProcess(a, 0, "", "")
        ks.say = {"hl_ekle": 0}
        try:
            await ks.hl_lider()
        finally:
            KM.VERI, KM.subprocess.run = eski_veri, eski_run
        ok(m.kayit.get(HG["id"])["durum"] == "izleniyor" and json.loads(m.kayit.get(HG["id"])["param"]).get("lider_sira") == 1,
           "HL liderlik: çıkarılmış trader kimlikten bulunup geri alınır")
        ok(m.kayit.get(HB["id"])["durum"] == "cikarildi" and ks.say["hl_ekle"] == 0,
           "HL liderlik: kapasite beklemesi korunur, kota boşa sayılmaz")
        m.db.kapat()
'''
assert eski in s
s = s.replace(eski, yeni)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("tamam")
