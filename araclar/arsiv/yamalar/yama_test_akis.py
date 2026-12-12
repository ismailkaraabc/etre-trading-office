from pathlib import Path

p = Path(__file__).resolve().parent.parent / "tests" / "test_akis.py"
s = p.read_text(encoding="utf-8")
eski = s[s.index("        # ---------------- art arda iki zarar -> aday"):s.index("        # ---------------- kaldıraç")]
yeni = '''        # ---------------- art arda iki zarar -> aday (MINT3 stop + MINT4 zarar)
        ok(m.kayit.get(t["id"])["durum"] == "oda", "tek zarar (kâr + stop): odada kalır")
        m.fiyat.px["MINT4"] = 0.002
        s7 = yeni(s, uid="u7", varlik="MINT4", fiyat_usd=0.002)
        s7["id"] = m.db.ekle("sinyal", s7)
        m.spot_masa.son_alimlar.clear()
        await m.spot_masa.sinyal(s7, m.kayit.get(t["id"]), True)
        m.fiyat.px["MINT4"] = 0.0011
        await m.spot_masa.izle()
        ok(m.kayit.get(t["id"])["durum"] == "aday", "üst üste 2 zarar -> aday kadro")
        m.fiyat.px["MINT5"] = 0.002
        s8 = yeni(s, uid="u8", varlik="MINT5", fiyat_usd=0.002)
        s8["id"] = m.db.ekle("sinyal", s8)
        await m.spot_masa.sinyal(s8, m.kayit.get(t["id"]), True)
        ok(m.db.val("SELECT COUNT(*) FROM pozisyon WHERE varlik='MINT5' AND defter='ana'") == 0,
           "aday kadrodaki trader kopyalanmaz")
'''
s = s.replace(eski, yeni)
p.write_text(s, encoding="utf-8")
print("tamam")
