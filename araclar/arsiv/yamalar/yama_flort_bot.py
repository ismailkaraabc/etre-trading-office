"""21 Eki: Telegram — flört döngüsü (100 replik karışık sırayla tekrarsız; gündüz günde ~telegram.flort_gunluk görsel),
/flort komutu, akşam 18:30 çift çıkışı ve sabah 08:50 çift girişi görselleri (günde bir kez), /ofis balonlu."""
from pathlib import Path

K = Path(__file__).resolve().parents[1] / "etre2"


def yama(yol, ciftler):
    p = K / yol
    s = p.read_text(encoding="utf-8")
    for eski, yeni in ciftler:
        assert eski in s, f"{yol}: bulunamadı: {eski[:70]}"
        s = s.replace(eski, yeni, 1)
    p.write_text(s, encoding="utf-8")


yama("telegram/bot.py", [
    ('''    ("uzun", "Uzun dönem keşif''', '''    ("flort", "Patron şu an kime iltifat ediyor? Anlık görsel"),
    ("uzun", "Uzun dönem keşif'''),
    ('''            png = await asyncio.to_thread(oda_resmi, m, oda)''',
     '''            png = await asyncio.to_thread(oda_resmi, m, oda, None, 2, 0 if oda else 3)'''),
    ('''        if k == "patron":''', '''        if k == "flort":
            r = await self.flort_hazirla()
            return r or "Patron şu an ofiste değil."
        if k == "patron":'''),
    ('''                    await self._sahne_zamani()''', '''                    await self._sahne_zamani()
                    await self._flort_zamani()
                    await self._cift_zamani()'''),
    ('''    async def _sahne_zamani(self):''', '''    async def flort_hazirla(self):
        """Sıradaki flört repliği (100'lük karışık sıra, tekrarsız; bitince yeni karışık sıra) + o an ofisteki bir kadın."""
        from ..gorsel import izo
        from ..sozler.flort import FLORT
        sira = self.m.db.meta("flort_sira") or []
        i = int(self.m.db.meta("flort_i", 0) or 0)
        if not sira or i >= len(sira) or len(sira) != len(FLORT):
            sira, i = random.sample(range(len(FLORT)), len(FLORT)), 0
            self.m.db.meta_yaz("flort_sira", sira)
        p_, k_ = FLORT[sira[i]]
        self.m.db.meta_yaz("flort_i", i + 1)
        sa = datetime.now().hour
        v = "gunduz" if 8 <= sa < 18 else ("aksam" if sa >= 18 or sa < 2 else "gece")
        kadinlar = [x for x in izo._personel() if x["gorunum"].get("kadin") and x["vardiya"] == v
                    and x["kod"] not in izo.AYAKTA]
        if not kadinlar:
            return None
        hedef = random.choice(kadinlar)
        png = await asyncio.to_thread(izo.flort_resmi, self.m, hedef["kod"], p_, k_)
        if not png:
            return None
        alt = (f"<b>Etre</b> → <b>{MT.E(hedef['ad'])}</b> ({MT.E(hedef['unvan'])}): “{MT.E(p_)}”\\n"
               f"<b>{MT.E(hedef['ad'])}</b>: “{MT.E(k_)}”")
        return (alt, png)

    async def _flort_zamani(self):
        """Patron ofisteyken (09–18) günde ~telegram.flort_gunluk flört anı; iki an arası en az 20 dk."""
        dk = int(time.time() // 60)
        if getattr(self, "_son_flort_dk", 0) == dk:
            return
        self._son_flort_dk = dk
        sa = datetime.now().hour
        if not (9 <= sa < 18) or time.time() - getattr(self, "_son_flort", 0) < 20 * 60:
            return
        hedef = float(self.m.ayar.get("telegram.flort_gunluk") or 0)
        if hedef <= 0 or random.random() > hedef / (9 * 60):
            return
        r = await self.flort_hazirla()
        if r:
            self._son_flort = time.time()
            await self.api.foto(r[1], r[0])

    async def _cift_zamani(self):
        """Akşam 18:30 patron günün çiftiyle çıkar; sabah 08:50 dünün çiftiyle gelir (her biri günde bir kez)."""
        from ..gorsel import izo
        from ..sozler.flort import CIKIS, GIRIS
        simdi = datetime.now()
        bugun, hm = simdi.strftime("%Y-%m-%d"), simdi.strftime("%H:%M")
        for anahtar, saat, giris in (("tg_cift_giris", "08:50", True), ("tg_cift_cikis", "18:30", False)):
            if hm < saat or hm >= ("10:00" if giris else "20:00") or self.m.db.meta(anahtar) == bugun:
                continue
            self.m.db.meta_yaz(anahtar, bugun)
            gun = izo.gun_no()
            kod = izo.cift(gun - 1 if giris else gun)
            if not kod:
                continue
            kim = next((x for x in izo._personel() if x["kod"] == kod), {"ad": kod})
            p_, k_ = random.choice(GIRIS if giris else CIKIS)
            png = await asyncio.to_thread(izo.kapi_resmi, self.m, kod, p_, k_, giris)
            bas = "Patron ve " + kim["ad"] + (" ofise birlikte geldi" if giris else " birlikte çıktı")
            alt = f"<b>{MT.E(bas)}</b>\\n<b>Etre</b>: “{MT.E(p_)}”\\n<b>{MT.E(kim['ad'])}</b>: “{MT.E(k_)}”"
            if png:
                await self.api.foto(png, alt)

    async def _sahne_zamani(self):'''),
])
yama("ayar.py", [('"soz_gunluk": 35, "sahne_gunluk": 5,', '"soz_gunluk": 35, "sahne_gunluk": 5, "flort_gunluk": 12,')])
yama("sunucu.py", [('''        return _js({"para": SH.PARA, "puro": SH.PURO, "sekreter": SH.SEKRETER})''',
                    '''        from .sozler import flort as FL
        return _js({"para": SH.PARA, "puro": SH.PURO, "sekreter": SH.SEKRETER, "flort": FL.FLORT,
                    "kadin_soz": FL.KADIN_SOZ, "cikis": FL.CIKIS, "giris": FL.GIRIS})''')])
print("bot tamam")
