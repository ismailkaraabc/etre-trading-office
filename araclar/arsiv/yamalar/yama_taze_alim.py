"""5 Kas: spot 'taze büyük alım' filtresi — aynı tokende son taze_saat içinde başka izlenen ≥taze_usd alım varsa girilmez."""
from pathlib import Path
K = Path(__file__).resolve().parents[1]
def deg(y, a, b):
    t = (K / y).read_text(encoding="utf-8")
    assert t.count(a) == 1, a
    (K / y).write_text(t.replace(a, b), encoding="utf-8")
deg("etre2/ayar.py", '''        "ek_bantlar": [],
''', '''        "ek_bantlar": [],
        # 5 Kas: taze büyük alım — aynı tokende son taze_saat içinde izlenenlerden ≥taze_usd alım varsa girilmez (0 = kapalı).
        # Gerçek teklif kolu 29 Eki–5 Kas: tekrar −%3,3 n274 GA[−5,6;−1,1], taze +%12,8 n26 (kâr birkaç büyük kazananda)
        "taze_saat": 0.0, "taze_usd": 1000.0,
''')
deg("etre2/ayar.py", '''    "spot.maks_uzlasi":"Kalabalık''', '''    "spot.taze_saat": "Taze büyük alım: aynı tokende son {taze_saat} saatte izlenen biri {taze_usd}$+ aldıysa girilmez (tekrar eden alımlar zarar ediyor).",
    "spot.maks_uzlasi":"Kalabalık''')
deg("etre2/spot/masa.py", '''            gec = time.time() - (s.get("ts") or time.time())
            # 22 Eki: fiyatı bilinen''', '''            # 5 Kas: tokende son taze_saat içinde başka büyük alım varsa sinyal bayat (aynı balinanın tekrar turları zarar ediyor)
            if havuz and float(sp.get("taze_saat") or 0) > 0:
                sts = s.get("ts") or time.time()
                n = self.m.db.val("SELECT COUNT(*) FROM sinyal WHERE taraf='spot' AND yon='buy' AND varlik=? AND usd>=?"
                                  " AND ts>=? AND ts<? AND id!=?",
                                  (mint, sp["taze_usd"], sts - float(sp["taze_saat"]) * 3600, sts - 1, s.get("id") or 0), 0) or 0
                if n:
                    return self._atla(s, t, "taze_degil", f"({n} büyük alım / {sp['taze_saat']:g} sa)")
            gec = time.time() - (s.get("ts") or time.time())
            # 22 Eki: fiyatı bilinen''')
deg("etre2/gorsel/bulten.py", '''"kural_bant": "kural: 1000–2000$ bandı · "''', '''"kural_bant": "kural: 1000$+ likit token · "''')
deg("tests/test_havuz_kopya.py", '''        m.ayar.ayarla({"spot.ek_bantlar": []}, "test")

        n = m.db.val''', '''        m.ayar.ayarla({"spot.ek_bantlar": []}, "test")
        # 5 Kas: taze büyük alım — tokende son 24 sa içinde ≥1000$ alım varsa girilmez; küçük alım ve eski alım tazeliği bozmaz
        m.ayar.ayarla({"spot.taze_saat": 24.0}, "test")
        for k in ("TA", "TB", "TC"):
            m.fiyat.px[k], m.fiyat.lik[k] = 0.001, 50000.0
        eski = sinyal(m, izl, "TA", "taeski", 2000.0)
        m.db.x("UPDATE sinyal SET ts=ts-7200, karar='atlandi' WHERE id=?", (eski["id"],))
        kucuk = sinyal(m, izl, "TB", "tbkucuk", 900.0)
        m.db.x("UPDATE sinyal SET ts=ts-7200, karar='atlandi' WHERE id=?", (kucuk["id"],))
        cokeski = sinyal(m, izl, "TC", "tceski", 5000.0)
        m.db.x("UPDATE sinyal SET ts=ts-90000, karar='atlandi' WHERE id=?", (cokeski["id"],))
        sta, stb, stc = (sinyal(m, izl, k, k.lower() + "yeni", 4000.0) for k in ("TA", "TB", "TC"))
        for x in (sta, stb, stc):
            await m.spot_masa.sinyal(x, izl, True)
        ok(neden(m, sta) == "taze_degil", f"taze: 2 sa önce 2000$ alım varken girilmez ({neden(m, sta)})")
        ok(m.db.val("SELECT karar FROM sinyal WHERE id=?", (stb["id"],)) == "acildi", "taze: 900$ önceki alım tazeliği bozmaz")
        ok(m.db.val("SELECT karar FROM sinyal WHERE id=?", (stc["id"],)) == "acildi", "taze: 25 sa önceki alım tazeliği bozmaz")
        m.ayar.ayarla({"spot.taze_saat": 0.0}, "test")

        n = m.db.val''')
