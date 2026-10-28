from pathlib import Path
p = Path("etre2/kesif.py")
b = p.read_bytes(); crlf = b"\r\n" in b; s = b.decode("utf-8").replace("\r\n", "\n")
eski = '''        izl = K.liste("kaldirac", ("izleniyor", "aday", "oda", "deneme", "elendi"))
        bos = int(self.m.ayar.get("lab_kaldirac.izle_max")) + 20 - len(izl)
        eklenen = geri = 0
        for sira, s in enumerate(rows):
            t = K.adla("kaldirac", s["adres"]) or next((x for x in izl if x["kimlik"] == s["adres"]), None)
            prm_ek = {"ay_roi": (s.get("month") or {}).get("roi"), "hafta_roi": (s.get("week") or {}).get("roi"),
                      "hesap": s.get("hesap"), "devir": s.get("devir"), "lider_ts": time.time(), "lider_sira": sira + 1}
            if t:
                prm = json.loads(t.get("param") or "{}")
                prm.update(prm_ek)
                K.param_yaz(t["id"], t.get("puan"), prm)
                # 24 Eki: ilk 150'deki çıkarılmış trader yeniden izlemeye (önceden liderlikte kalsa da geri gelmiyordu)
                if t["durum"] == "cikarildi" and sira < 150 and geri < 30:
                    K.durum(t["id"], "izleniyor", f"HL liderliğinde (#{sira + 1}): yeniden izlemeye alındı")
                    geri += 1
                continue
'''
yeni = '''        # 24 Eki: kimlik eşlemesi TÜM durumlar üzerinden (önceki liste yalnız aktifleri içeriyordu: çıkarılmış trader hiç
        # bulunmuyor, ekle() bekleme no-op'u "yeni" sayılıp 60'lık kota boşa gidiyordu; günlükte hep "0 yeniden")
        hepsi = {x["kimlik"]: x for x in K.liste("kaldirac")}
        aktif = sum(1 for x in hepsi.values() if x["durum"] in ("izleniyor", "aday", "oda", "deneme", "elendi"))
        bos = int(self.m.ayar.get("lab_kaldirac.izle_max")) + 20 - aktif
        eklenen = geri = 0
        for sira, s in enumerate(rows):
            t = hepsi.get(s["adres"]) or K.adla("kaldirac", s["adres"])
            prm_ek = {"ay_roi": (s.get("month") or {}).get("roi"), "hafta_roi": (s.get("week") or {}).get("roi"),
                      "hesap": s.get("hesap"), "devir": s.get("devir"), "lider_ts": time.time(), "lider_sira": sira + 1}
            if t:
                K.param_guncelle(t["id"], prm_ek)
                # ilk 150'deki çıkarılmış trader yeniden izlemeye (kapasite çıkarmasında 3 gün bekleme kuralıyla)
                if t["durum"] == "cikarildi" and sira < 150 and geri < 30 and \
                        K.geri_al(t, f"HL liderliğinde (#{sira + 1}): yeniden izlemeye alındı"):
                    geri += 1
                continue
'''
assert eski in s, "eşleşmedi"
s = s.replace(eski, yeni)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("tamam")
