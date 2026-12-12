"""21 Eki: odalar güvenli şekilde 10–20 kişiye tamamlanır (iki taraf).
- Tam üyelik kuralı aynı (son 5 canlı gölge toplamı > 0). oda_max 20.
- Oda 10'un altındaysa boşluk DENEME koltuğu ile dolar: yarım tutar, ayrı maruziyet tavanı (kasanın %25'i).
  Deneme şartı (sıkı): en az deneme_n canlı gölge (spot 3, kaldıraç 2), her sonuç +30%'la sınırlanınca toplam > 0,
  sonuçların en az 2/3'ü kârlı, son oda_bosta_saat içinde alım, spot'ta cüzdan. Testsiz/izlenen dolgu YOK:
  yetmezse koltuk boş kalır.
- Deneme üye her lab sonucunda ve her turda yeniden sınanır; şart bozulunca hemen adaya döner.
  5/5 tam testi geçen deneme üye normal yoldan odaya yükselir. Üst üste 2 zarar kuralı deneme için de geçerli."""
from pathlib import Path

KOK = Path(__file__).resolve().parents[1] / "etre2"


def yama(yol, ciftler):
    p = KOK / yol
    s = p.read_text(encoding="utf-8")
    for eski, yeni in ciftler:
        assert s.count(eski) == 1, f"{yol}: {s.count(eski)} eşleşme: {eski[:70]}"
        s = s.replace(eski, yeni, 1)
    p.write_text(s, encoding="utf-8")


# ---------------------------------------------------------------- ayarlar
yama("ayar.py", [
    ('"min_sol": 0.02, "deneme_kat": 0.5, "maks_acik_oran": 0.90,',
     '"min_sol": 0.02, "deneme_kat": 0.5, "deneme_maks_oran": 0.25, "maks_acik_oran": 0.90,'),
    ('"lab_spot": {\n        "izle_max": 500, "aday_max": 100, "oda_max": 10, "oda_min": 0,',
     '"lab_spot": {\n        "izle_max": 500, "aday_max": 100, "oda_max": 20, "oda_min": 10, "deneme_n": 3,'),
    ('"lab_kaldirac": {\n        "izle_max": 500, "aday_max": 100, "oda_max": 10, "oda_min": 0,',
     '"lab_kaldirac": {\n        "izle_max": 500, "aday_max": 100, "oda_max": 20, "oda_min": 10, "deneme_n": 2,'),
    ('"boyut.deneme_kat": "Ana odaya yalnız lab testini geçen trader girer, boş koltuk zorla doldurulmaz (deneme koltuğu kapalı; açılırsa deneme trader\'lar {deneme_kat} kat tutarla kopyalanır).",',
     '"boyut.deneme_kat": "Deneme koltuğundaki trader\'lar {deneme_kat} kat tutarla kopyalanır; deneme işlemlerinin toplam maliyeti kasanın {deneme_maks_oran} katını geçemez.",'),
    ('"lab_spot.izle_max": "Spot lab sürekli {izle_max} trader izler, en iyi {aday_max} aday kadroda; ana odada lab testini geçen en iyi en çok {oda_max} trader (en az {oda_min}, boş koltuk zorla doldurulmaz).",',
     '"lab_spot.izle_max": "Spot lab sürekli {izle_max} trader izler, en iyi {aday_max} aday kadroda; ana odada lab testini geçen en çok {oda_max} trader. Oda {oda_min} kişinin altındaysa boşluk deneme koltuğuyla dolar: en az {deneme_n} canlı gölgesi olan, kazançlar +%30\'la sınırlanınca toplamı artı, 2/3\'ü kârlı, aktif aday. Yetmezse koltuk boş kalır.",'),
    ('"lab_kaldirac.izle_max": "Kaldıraç lab Hyperliquid\'de sürekli {izle_max} trader izler, en iyi {aday_max} aday; ana odada kanıtlanmış en çok {oda_max} trader (en az {oda_min}).",',
     '"lab_kaldirac.izle_max": "Kaldıraç lab Hyperliquid\'de sürekli {izle_max} trader izler, en iyi {aday_max} aday; ana odada kanıtlanmış en çok {oda_max} trader. {oda_min} kişinin altında boşluk deneme koltuğuyla dolar (en az {deneme_n} canlı gölge, sınırlı toplam artı, 2/3 kârlı).",'),
])

# ---------------------------------------------------------------- kasa: deneme tavanı
yama("kasa.py", [
    ('    def tutar(self, taraf: str, carpan: float = 1.0) -> tuple[float, str | None]:\n'
     '        """Yeni işlem tutarı (spot: SOL, kaldıraç: teminat USD) ve engel nedeni (None = uygun)."""\n'
     '        o = self.ozet(taraf)\n',
     '    def tutar(self, taraf: str, carpan: float = 1.0, deneme: bool = False) -> tuple[float, str | None]:\n'
     '        """Yeni işlem tutarı (spot: SOL, kaldıraç: teminat USD) ve engel nedeni (None = uygun).\n'
     '        deneme=True: deneme koltuğu işlemleri toplamı kasanın boyut.deneme_maks_oran katını geçemez."""\n'
     '        o = self.ozet(taraf)\n'
     '        if deneme:\n'
     '            dm = self.db.val("SELECT COALESCE(SUM(maliyet),0) FROM pozisyon WHERE taraf=? AND defter=\'ana\' AND deneme=1"\n'
     '                             " AND durum IN (\'acik\',\'aciliyor\') AND gercek=?", (taraf, 1 if o["mod"] == "gercek" else 0), 0) or 0\n'
     '            tavan = (o["toplam"] if taraf == "spot" else o["toplam_usd"]) * float(self.ayar.get("boyut.deneme_maks_oran"))\n'
     '        else:\n'
     '            dm, tavan = 0.0, float("inf")\n'),
    ('            if acik_maliyet + s > o["toplam"] * float(b["maks_acik_oran"]):\n                return s, "maruziyet"\n            return s, None\n',
     '            if acik_maliyet + s > o["toplam"] * float(b["maks_acik_oran"]):\n                return s, "maruziyet"\n'
     '            if dm + s > tavan:\n                return s, "deneme_tavani"\n            return s, None\n'),
    ('        if o["acik_deger"] + marj > o["toplam_usd"] * float(b["maks_acik_oran"]):\n            return marj, "maruziyet"\n        return marj, None\n',
     '        if o["acik_deger"] + marj > o["toplam_usd"] * float(b["maks_acik_oran"]):\n            return marj, "maruziyet"\n'
     '        if dm + marj > tavan:\n            return marj, "deneme_tavani"\n        return marj, None\n'),
])
yama("spot/masa.py", [('sol, engel = self.m.kasa.tutar("spot", carpan)',
                       'sol, engel = self.m.kasa.tutar("spot", carpan, deneme=t["durum"] == "deneme")')])
yama("kaldirac/masa.py", [('marj, engel = self.m.kasa.tutar("kaldirac", carpan)',
                           'marj, engel = self.m.kasa.tutar("kaldirac", carpan, deneme=t["durum"] == "deneme")')])

# ---------------------------------------------------------------- kadro
yama("kadro.py", [
    ('        return {"n": len(son), "gerek": n, "toplam": top, "gecti": len(son) >= n and top > 0}\n',
     '        return {"n": len(son), "gerek": n, "toplam": top, "gecti": len(son) >= n and top > 0}\n\n'
     '    def deneme_test(self, t: dict) -> dict:\n'
     '        """Deneme koltuğu şartı (tam testten önce, sıkı): en az deneme_n canlı gölge; her sonuç +30%\'la\n'
     '        sınırlanınca toplam > 0 (tek bir uç kazanç zararları örtmesin); sonuçların en az 2/3\'ü kârlı."""\n'
     '        n, dn = int(self.ayar("test_n")), int(self.ayar("deneme_n") or 3)\n'
     '        lab = self.m.spot_lab if self.taraf == "spot" else self.m.kal_lab\n'
     '        son = [r["sonuc"] for r in lab.sonuclar(t["id"], bas_ts=t.get("lab_giris_ts") or 0, canli=True)][-n:]\n'
     '        sinirli = sum(min(r, 0.30) for r in son)\n'
     '        kaz = sum(1 for r in son if r > 0)\n'
     '        return {"n": len(son), "gerek": dn, "toplam": sum(son), "sinirli": sinirli, "kar": kaz,\n'
     '                "gecti": len(son) >= dn and sinirli > 0 and kaz * 3 >= len(son) * 2}\n'),
    # deneme bloğu: testsiz/izlenen dolgu kaldırıldı, sıkı şart + yeniden sınama
    ('''        # deneme: oda < mn
        oda = K.liste(self.taraf, ("oda",))
        deneme = K.liste(self.taraf, ("deneme",))
        bos = mn - len(oda)
        if bos <= 0:''', '''        # deneme: oda < mn -> boşluk yalnız sıkı deneme şartını geçen aktif adaylarla dolar (yarım tutar)
        oda = K.liste(self.taraf, ("oda",))
        for t in K.liste(self.taraf, ("deneme",)):
            dt = self.deneme_test(t)
            if not dt["gecti"]:
                K.durum(t["id"], "aday", f"deneme şartı bozuldu (son {dt['n']} gölge: {dt['kar']} kârlı, sınırlı toplam "
                                         f"{dt['sinirli']*100:+.1f}%)")
            elif now - (t.get("durum_ts") or now) >= bosta * 3600 and bos_mu(t):
                K.durum(t["id"], "aday", f"{bosta:.0f} saattir alım yok: deneme koltuğu aktif bir trader'a")
        deneme = K.liste(self.taraf, ("deneme",))
        bos = mn - len(oda)
        if bos <= 0:'''),
    ('''        aday_sira = [t for t in sorted(K.liste(self.taraf, ("aday",)), key=lambda t: -puanlar.get(t["id"], 0))
                     if self.taraf != "spot" or t.get("cuzdan")]
        if len(aday_sira) < bos - len(deneme):
            # aday yetmiyor: en yüksek puanlı izlenenler (verisi olan, elenmemiş, spot'ta cüzdanı bilinen)
            ek = []
            for t in sorted(K.liste(self.taraf, ("izleniyor",)), key=lambda t: -puanlar.get(t["id"], 0)):
                prm = json.loads(t.get("param") or "{}")
                if prm.get("bayrak") or (self.taraf == "spot" and not t.get("cuzdan")):
                    continue
                if self.taraf == "kaldirac" and not (prm.get("lider_ts") or prm.get("dogrula_ts")):
                    continue
                if not (prm.get("_n") or prm.get("ay_roi") is not None):
                    continue
                ek.append(t)
            aday_sira += ek
        for t in aday_sira[:bos - len(deneme)]:
            ts = self.test(t)
            K.durum(t["id"], "deneme", f"oda {len(oda)} kişi (< {mn}): en iyi adaylardan, yarım tutar · puan "
                                       f"{puanlar.get(t['id'], 0):.0f} · test {ts['n']}/{ts['gerek']}")''',
     '''        # testsiz aday / izlenen ile dolgu YOK: şartı geçen yetmezse koltuk boş kalır
        uygun = []
        for t in sorted(K.liste(self.taraf, ("aday",)), key=lambda t: -puanlar.get(t["id"], 0)):
            if self.taraf == "spot" and not t.get("cuzdan"):
                continue
            if json.loads(t.get("param") or "{}").get("bayrak") or bos_mu(t):
                continue
            dt = self.deneme_test(t)
            if dt["gecti"]:
                uygun.append((t, dt))
            if len(uygun) >= bos - len(deneme):
                break
        for t, dt in uygun:
            K.durum(t["id"], "deneme", f"oda {len(oda)} kişi (< {mn}): deneme koltuğu, yarım tutar · puan "
                                       f"{puanlar.get(t['id'], 0):.0f} · son {dt['n']} gölge {dt['kar']} kârlı, toplam "
                                       f"{dt['toplam']*100:+.1f}% (sınırlı {dt['sinirli']*100:+.1f}%)")'''),
    # hafif: deneme üye lab sonucuyla hemen sınanır
    ('''        if not t or t["durum"] not in ("aday", "deneme"):
            return
        if self.test(t)["gecti"]''', '''        if not t or t["durum"] not in ("aday", "deneme"):
            return
        if t["durum"] == "deneme" and not self.test(t)["gecti"]:
            dt = self.deneme_test(t)
            if not dt["gecti"]:
                self.m.kayit.durum(tid, "aday", f"deneme şartı bozuldu (son {dt['n']} gölge: {dt['kar']} kârlı, sınırlı "
                                                f"toplam {dt['sinirli']*100:+.1f}%)")
                return
        if self.test(t)["gecti"]'''),
])
print("oda doldurma yaması tamam")
