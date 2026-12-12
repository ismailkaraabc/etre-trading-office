"""24 Eki (kullanıcı kararı "Şimdi"): oda kararları puan yerine gölge testine dayanır (kadro._oda / _tur / koltuk_engeli)."""
import io
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
p = KOK / "etre2" / "kadro.py"
s = io.open(p, encoding="utf-8").read()


def degis(a, b):
    global s
    assert s.count(a) == 1, (a[:80], s.count(a))
    s = s.replace(a, b)


degis('''        # odadakiler puanla düşerse: oda -> aday. Kayan eşik (esik, aday sayısını tutmak için yükselir) değil, sabit
        # taban esik_min: 22 Eki gece 4 kanıtlanmış üye kayan eşikle düştü, deneme koltukları zincirleme değişti,
        # yeni gelen işlem yapamadan gitti. Zarar / boş koltuk / daha iyisi kuralları ayrıca geçerli.
        taban = float(self.ayar("esik_min"))
        for t in K.liste(self.taraf, ("oda",)):           # deneme koltukları zaten eşik altı; _oda yönetir
            if puanlar.get(t["id"], 0) < taban and not bayrak.get(t["id"]):
                K.durum(t["id"], "aday" if puanlar.get(t["id"], 0) >= esik - 10 else "izleniyor",
                        f"puan {puanlar.get(t['id'], 0):.0f} taban eşiğin ({taban:.0f}) altına düştü")
''', '''        # 24 Eki (kullanıcı kararı): odadan çıkış artık puana değil gölge testine bağlı (_oda içinde). Puan sonraki sonucu
        # öngörmüyordu (rho ~0); puan yalnız aday havuzu ve izleme kapasitesi için kullanılır.
''')

degis('''        for t in K.liste(self.taraf, ("oda",)):
            if now - (t.get("durum_ts") or now) >= bosta * 3600 and bos_mu(t):
                K.durum(t["id"], "aday", f"{bosta:.0f} saattir alım yok: koltuk aktif bir trader'a")
        oda = K.liste(self.taraf, ("oda",))
        adaylar = sorted(K.liste(self.taraf, ("aday", "deneme")), key=lambda t: -puanlar.get(t["id"], 0))
        gecenler = []
        taban = float(self.ayar("esik_min"))
        for t in adaylar:
            if self.taraf == "spot" and not self._cuzdan_hazir(t):
                continue                       # zincirden izlenemeyen / doğrulanmamış cüzdan kopyalanamaz
            if puanlar.get(t["id"], 0) < taban:
                # 24 Eki: odadan çıkış kuralıyla (puan < taban) aynı şart; yoksa testi geçen ama puanı tabanın altındaki
                # trader her turda girip çıkıyordu (Putrick 23 Eki 06:58/07:43/08:28 üç kez)
                continue
            ts = self.test(t)
            if ts["gecti"] and not bos_mu(t):
                gecenler.append((t, ts))
        for t, ts in gecenler:
            oda = K.liste(self.taraf, ("oda",))
            p = puanlar.get(t["id"], 0)
            neden = (f"{t['durum']} + lab testi geçti (son {ts['n']} gölge işlemi toplam {ts['toplam']*100:+.1f}%), puan {p:.0f}")
            if len(oda) < mx:
                K.durum(t["id"], "oda", neden, veri={"puan": p, "test": ts})
                continue
            en_kotu = min(oda, key=lambda x: puanlar.get(x["id"], 0))
            if p > puanlar.get(en_kotu["id"], 0) + 3:
                K.durum(en_kotu["id"], "aday", f"oda dolu, daha iyisi geldi ({t.get('ad') or t['id']} puan {p:.0f} >"
                                               f" {puanlar.get(en_kotu['id'], 0):.0f})")
                K.durum(t["id"], "oda", neden + " · en kötünün yerine", veri={"puan": p, "test": ts})
        # tavan: oda_max düşürüldüyse fazlalar (en düşük puan) adaya döner
        oda = K.liste(self.taraf, ("oda",))
        if len(oda) > mx:
            for t in sorted(oda, key=lambda x: puanlar.get(x["id"], 0))[:len(oda) - mx]:
                K.durum(t["id"], "aday", f"oda tavanı {mx}: en düşük puanlılardan (puan {puanlar.get(t['id'], 0):.0f}), "
                                         "açık işlemleri kurallarla kapanır")''',
'''        # 24 Eki (kullanıcı kararı): oda GÖLGE TESTİNE dayanır, puana değil.
        #   giriş: aday/deneme/izlenen + oda testi geçer (kırpık toplam > 0, kazanma, en iyi hariç > 0) + aktif (+ spot cüzdan)
        #   çıkış: güncel test penceresinde kırpık toplam ≤ 0 (girişin üç şartından yalnız temeli: aradaki fark histerezis;
        #          çıkınca lab_giris_ts sıfırlanır, yeniden giriş için test_n YENİ gölge gerekir -> gir-çık döngüsü yok)
        #   sıralama / yer değiştirme / tavan: kırpık toplam (eşitlikte gölge sayısı); yer değiştirme için açık fark gerekir
        for t in K.liste(self.taraf, ("oda",)):
            if now - (t.get("durum_ts") or now) >= bosta * 3600 and bos_mu(t):
                K.durum(t["id"], "aday", f"{bosta:.0f} saattir alım yok: koltuk aktif bir trader'a")
                continue
            ts = self.test(t)
            if ts["n"] >= ts["gerek"] and ts["kirpik"] <= 0:
                K.durum(t["id"], "aday", f"oda testi bozuldu: son {ts['n']} gölge kırpık toplam {ts['kirpik']*100:+.1f}%",
                        veri={"test": ts})
        oda = K.liste(self.taraf, ("oda",))
        skor = {t["id"]: _skor(self.test(t)) for t in oda}
        gecenler = []
        for t in K.liste(self.taraf, ("aday", "deneme", "izleniyor")):
            if json.loads(t.get("param") or "{}").get("bayrak"):
                continue
            ts = self.test(t)
            if not ts["gecti"]:
                continue
            if self.taraf == "spot" and not self._cuzdan_hazir(t):
                continue                       # zincirden izlenemeyen / doğrulanmamış cüzdan kopyalanamaz
            if not bos_mu(t):
                gecenler.append((t, ts))
        gecenler.sort(key=lambda x: _skor(x[1]), reverse=True)
        for t, ts in gecenler:
            oda = K.liste(self.taraf, ("oda",))
            neden = (f"{t['durum']} + oda testi geçti (son {ts['n']} gölge: kırpık toplam {ts['kirpik']*100:+.1f}%, "
                     f"kazanma %{ts['kazanma']*100:.0f})")
            if len(oda) < mx:
                K.durum(t["id"], "oda", neden, veri={"test": ts, "puan": puanlar.get(t["id"])})
                skor[t["id"]] = _skor(ts)
                continue
            en_kotu = min(oda, key=lambda x: skor.get(x["id"], (0.0, 0)))
            k_eski = skor.get(en_kotu["id"], (0.0, 0))[0]
            if ts["kirpik"] >= k_eski + ODA_DEGIS_FARK:
                K.durum(en_kotu["id"], "aday", f"oda dolu, daha iyisi geldi ({t.get('ad') or t['id']} kırpık toplam "
                                               f"{ts['kirpik']*100:+.0f}% > {k_eski*100:+.0f}%)")
                K.durum(t["id"], "oda", neden + " · en zayıfın yerine", veri={"test": ts, "puan": puanlar.get(t["id"])})
                skor.pop(en_kotu["id"], None)
                skor[t["id"]] = _skor(ts)
        # tavan: oda_max düşürüldüyse fazlalar (en düşük kırpık toplam) adaya döner
        oda = K.liste(self.taraf, ("oda",))
        if len(oda) > mx:
            for t in sorted(oda, key=lambda x: skor.get(x["id"], (0.0, 0)))[:len(oda) - mx]:
                K.durum(t["id"], "aday", f"oda tavanı {mx}: gölge testi en zayıflardan (kırpık toplam "
                                         f"{skor.get(t['id'], (0.0, 0))[0]*100:+.0f}%), açık işlemleri kurallarla kapanır")''')

degis('''        if len(deneme) > bos:
            for t in sorted(deneme, key=lambda x: puanlar.get(x["id"], 0))[:len(deneme) - bos]:''',
'''        if len(deneme) > bos:
            for t in sorted(deneme, key=lambda x: self.deneme_test(x)["sinirli"])[:len(deneme) - bos]:''')

degis('''        for t in sorted(K.liste(self.taraf, havuz), key=lambda t: (t["durum"] != "aday", -puanlar.get(t["id"], 0))):
            cuzdansiz = self.taraf == "spot" and not self._cuzdan_hazir(t)
            if cuzdansiz and not cuzdansiz_ok:
                continue
            if json.loads(t.get("param") or "{}").get("bayrak") or bos_mu(t):
                continue
            dt = self.deneme_test(t)
            if dt["gecti"] and (not cuzdansiz or self.test(t)["gecti"]):
                uygun.append((t, dt, cuzdansiz))
            if len(uygun) >= bos - len(deneme):
                break
        for t, dt, cuzdansiz in uygun:''',
'''        for t in K.liste(self.taraf, havuz):
            if json.loads(t.get("param") or "{}").get("bayrak"):
                continue
            dt = self.deneme_test(t)                   # 24 Eki: sıra puana göre değil, gölge sonucuna (sınırlı toplam) göre
            if not dt["gecti"]:
                continue
            cuzdansiz = self.taraf == "spot" and not self._cuzdan_hazir(t)
            if cuzdansiz and (not cuzdansiz_ok or not self.test(t)["gecti"]):
                continue
            if not bos_mu(t):
                uygun.append((t, dt, cuzdansiz))
        uygun.sort(key=lambda x: (x[1]["sinirli"], x[1]["n"]), reverse=True)
        for t, dt, cuzdansiz in uygun[:max(0, bos - len(deneme))]:''')

degis('''        if ts["gecti"] and not cuzdansiz:
            taban = float(self.ayar("esik_min"))
            if (t.get("puan") or 0) < taban:
                return f"oda testini geçti ama puan {(t.get('puan') or 0):.0f} oda tabanının ({taban:.0f}) altında"
            return "oda testini geçti: bir sonraki turda odaya girer (oda doluysa en düşük puanlıyla +3 farkla yer değişir)"''',
'''        if ts["gecti"] and not cuzdansiz:
            return (f"oda testini geçti (kırpık toplam {ts['kirpik']*100:+.0f}%): bir sonraki turda odaya girer (oda doluysa "
                    f"en zayıf üyeden en az {ODA_DEGIS_FARK*100:.0f} puan iyiyse yer değişir)")''')

degis('''log = logging.getLogger("kadro")
''', '''log = logging.getLogger("kadro")
ODA_DEGIS_FARK = 0.10     # oda doluyken yer değiştirme: yeni gelenin kırpık toplamı en zayıf üyeninkinden en az bu kadar iyi


def _skor(ts: dict) -> tuple:
    """Oda sıralaması: gölge testinin kırpık toplamı, eşitlikte gölge sayısı (puan değil)."""
    return (float(ts.get("kirpik") or 0.0), int(ts.get("n") or 0))
''')
io.open(p, "w", encoding="utf-8").write(s)
print("tamam")
