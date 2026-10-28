"""Mete & Cüneyt çifti (+ Cem): ofise üç erkek karakter (10:00–16:00 kafe köşesi), Telegram saatlik kafe anı,
/ask komutu, panel ofisinde balon senaryoları. Tek seferde uygulanır (sıcak yeniden yükleme yarım dosya görmesin)."""
from pathlib import Path

KOK = Path(__file__).resolve().parents[1] / "etre2"


def yama(yol, degisim):
    p = KOK / yol
    s = p.read_text(encoding="utf-8")
    for eski, yeni in degisim:
        assert s.count(eski) == 1, (yol, eski[:80])
        s = s.replace(eski, yeni)
    return p, s


yazilacak = []

# ------------------------------------------------------------------ gorsel/izo.py
yazilacak.append(yama("gorsel/izo.py", [
    ('        g["beden"] = rk.choice(["ince", "normal"])\n    return P\n',
     '        g["beden"] = rk.choice(["ince", "normal"])\n'
     '    # 22 Eki (kullanıcı isteği): ofisin tatlı çifti Mete & Cüneyt + Mete\'ye flört eden Cem — kadın döngüsünden SONRA\n'
     '    # eklenir (erkek kalırlar; mevcut personelin rastgele görünümleri değişmez). Yalnız 10:00–16:00 kafe köşesinde.\n'
     '    ek("mete", "Mete", "Veri Analisti", "koridor", 27, 12, "gunduz", ten="E2B08A", sac="4A2C1E", sac_stil="kisa",\n'
     '       ust="3B6CE6", ust2="E9EEF5", alt="2A2F3A", beden="normal", ayakkabi="7A4428")\n'
     '    ek("cuneyt", "Cüneyt", "Yazılım Mühendisi", "koridor", 28, 12, "gunduz", ten="D49F78", sac="1E1A18", sac_stil="yan",\n'
     '       ust="E9EEF5", ust2="2D3F66", alt="34405A", desen="ceket", gozluk=True, sakal=True, boy="uzun", ayakkabi="2A2420")\n'
     '    ek("cem", "Cem", "Pazarlama", "koridor", 30, 13, "gunduz", ten="C68E66", sac="7A3B22", sac_stil="kivircik",\n'
     '       ust="F59A3B", ust2="2B2F36", alt="2A2F3A", desen="kapsonlu", beden="genis", ayakkabi="1E1A18")\n'
     '    for p in P[-3:]:\n'
     '        p["saat"] = list(ASK_SAAT)\n'
     '    return P\n'),
    ('AYAKTA = {"cayci", "temizlik", "guvenlik", "gozcu"}       # masasız roller (koltuk = durduğu yer)\n',
     'AYAKTA = {"cayci", "temizlik", "guvenlik", "gozcu", "mete", "cuneyt", "cem"}   # masasız roller (koltuk = durduğu yer)\n'
     'ASK_SAAT = (10, 16)                                        # Mete & Cüneyt & Cem ofiste: 10:00–16:00\n'),
    ('        burada = kisi["vardiya"] == v or (kisi["kod"] == "patron" and patron_burada)\n',
     '        burada = kisi["vardiya"] == v or (kisi["kod"] == "patron" and patron_burada)\n'
     '        if kisi.get("saat") and not (kisi["saat"][0] <= saat < kisi["saat"][1]):\n'
     '            burada = False\n'),
    ('def oda_resmi(m, oda: str | None, kod: str | None = None, olcek: int = 2, balonlar: int = 0) -> bytes | None:\n',
     'ASK_YER = {   # kafe köşesi sahnesi: kod -> (u, v, poz, ayna); Mete ile Cüneyt yüz yüze, Cem Mete\'nin önünde ona dönük\n'
     '    "mete": (27.5, 12.5, "on", True), "cuneyt": (28.5, 12.5, "arka", False), "cem": (27.5, 13.6, "arka", True)}\n'
     'ASK_RENK = {"mete": "2E6BD6", "cuneyt": "8A3FB8", "cem": "C46A12"}\n'
     '\n'
     '\n'
     'def ask_resmi(m, senaryo) -> bytes | None:\n'
     '    """Mete & Cüneyt (ve Cem) kafe köşesinde; senaryo = ((kod, metin), ...) sırayla numaralı balonlar.\n'
     '    Balonlar sondan başa çizilir: çakışan balon yukarı itildiği için ilk replik en üstte kalır."""\n'
     '    from ..sozler.ask import ADLAR\n'
     '    kim = {k for k, _ in senaryo} | {"mete", "cuneyt"}\n'
     '    ekstra = [(f"k_{k}_{ASK_YER[k][2]}_dur", ASK_YER[k][0], ASK_YER[k][1], ASK_YER[k][3]) for k in sorted(kim)]\n'
     '    merkez = _Pz(28, 13.4)\n'
     '    w, h = 460, 330\n'
     '    im = sahne(saat=12, ekstra=ekstra, gizle=set(ASK_YER), etiket=False, olcek=2, kirp=_kirp_kutu(merkez, w, h))\n'
     '    baslik = "Kafe köşesi · Mete & Cüneyt" + (" · Cem" if "cem" in kim else "")\n'
     '    t, ek, son = _kirpik_resim(m, im, merkez, w, h, baslik=baslik)\n'
     '    kac = []\n'
     '    for i in range(len(senaryo) - 1, -1, -1):\n'
     '        k, metin = senaryo[i]\n'
     '        u, v, _, _ = ASK_YER[k]\n'
     '        x, y = ek(u, v, 46)\n'
     '        balon(t, x, y, metin, kenar=hx(ASK_RENK[k]), ad=f"{i + 1}. {ADLAR[k]}",\n'
     '              yon={"mete": -1, "cuneyt": 1, "cem": 0}[k], kacin=kac)\n'
     '    return t.bitir(son)\n'
     '\n'
     '\n'
     'def oda_resmi(m, oda: str | None, kod: str | None = None, olcek: int = 2, balonlar: int = 0) -> bytes | None:\n'),
]))

# ------------------------------------------------------------------ telegram/bot.py
yazilacak.append(yama("telegram/bot.py", [
    ('    ("flort", "Patron şu an kime iltifat ediyor? Anlık görsel"),\n',
     '    ("flort", "Patron şu an kime iltifat ediyor? Anlık görsel"),\n'
     '    ("gay", "Mete & Cüneyt kafe köşesinde ne konuşuyor? Her seferinde yeni sahne"),\n'),
    ('                    await self._cift_zamani()\n',
     '                    await self._cift_zamani()\n'
     '                    await self._ask_zamani()\n'),
    ('    async def _cift_zamani(self):\n',
     '    async def ask_hazirla(self):\n'
     '        """Sıradaki Mete & Cüneyt (ve Cem) senaryosu: 300\'lük karışık sıra, tekrarsız; bitince yeni karışık sıra."""\n'
     '        from ..gorsel import izo\n'
     '        from ..sozler.ask import ADLAR, ASK\n'
     '        sira = self.m.db.meta("ask_sira") or []\n'
     '        i = int(self.m.db.meta("ask_i", 0) or 0)\n'
     '        if not sira or i >= len(sira) or len(sira) != len(ASK):\n'
     '            sira, i = random.sample(range(len(ASK)), len(ASK)), 0\n'
     '            self.m.db.meta_yaz("ask_sira", sira)\n'
     '        sen = ASK[sira[i]]\n'
     '        self.m.db.meta_yaz("ask_i", i + 1)\n'
     '        png = await asyncio.to_thread(izo.ask_resmi, self.m, sen)\n'
     '        if not png:\n'
     '            return None\n'
     '        return (chr(10).join(f"<b>{ADLAR[k]}</b>: “{MT.E(t)}”" for k, t in sen), png)\n'
     '\n'
     '    async def _ask_zamani(self):\n'
     '        """10:00–16:00 arası her saat, o saate özgü rastgele bir dakikada bir kafe anı (dakika tarih+saatten\n'
     '        tohumlanır: yeniden başlatma onu değiştirmez; gönderilen saat meta\'da; kaçan saat sonradan telafi edilmez)."""\n'
     '        simdi = datetime.now()\n'
     '        if self.m.ayar.get("telegram.ask_saatlik") is False or not (izo_ask_saat()[0] <= simdi.hour < izo_ask_saat()[1]):\n'
     '            return\n'
     '        anahtar = simdi.strftime("%Y-%m-%d %H")\n'
     '        if simdi.minute < random.Random(anahtar).randint(2, 57) or self.m.db.meta("tg_ask") == anahtar:\n'
     '            return\n'
     '        self.m.db.meta_yaz("tg_ask", anahtar)\n'
     '        r = await self.ask_hazirla()\n'
     '        if r:\n'
     '            await self.api.foto(r[1], r[0])\n'
     '\n'
     '    async def _cift_zamani(self):\n'),
    ('        if k == "flort":\n',
     '        if k in ("gay", "ask"):\n'
     '            r = await self.ask_hazirla()\n'
     '            return r or "Mete ile Cüneyt\'in görseli şu an çizilemedi."\n'
     '        if k == "flort":\n'),
    ('log = logging.getLogger("haberci")\n',
     'log = logging.getLogger("haberci")\n'
     '\n'
     '\n'
     'def izo_ask_saat():\n'
     '    from ..gorsel.izo import ASK_SAAT\n'
     '    return ASK_SAAT\n'),
]))

# ------------------------------------------------------------------ ayar.py
yazilacak.append(yama("ayar.py", [
    ('"flort_gunluk": 12, "gece_az"', '"flort_gunluk": 12, "ask_saatlik": True, "gece_az"'),
]))

# ------------------------------------------------------------------ sunucu.py
yazilacak.append(yama("sunucu.py", [
    ('        from .sozler import flort as FL\n        return _js({"para": SH.PARA,',
     '        from .sozler import flort as FL\n        from .sozler.ask import ASK\n        return _js({"ask": ASK, "para": SH.PARA,'),
]))

# ------------------------------------------------------------------ web/ofis.js
yazilacak.append(yama("web/ofis.js", [
    ('let SAHNE = { para: [], puro: [], sekreter: [], flort: [], kadin_soz: [], cikis: [], giris: [] };',
     'let SAHNE = { para: [], puro: [], sekreter: [], flort: [], kadin_soz: [], cikis: [], giris: [], ask: [] };'),
    ('  let tiklaCb = () => {};\n',
     '  let tiklaCb = () => {};\n'
     '  const ASK_ES = { mete: "cuneyt", cuneyt: "mete", cem: "mete" };          // Mete & Cüneyt çifti, Cem Mete\'ye gönüllü\n'
     '  const ASK_RENK = { mete: "#2E6BD6", cuneyt: "#8A3FB8", cem: "#C46A12" };\n'),
    ('      if (p.kod === "patron") burada = patronBurada;\n',
     '      if (p.kod === "patron") burada = patronBurada;\n'
     '      if (p.saat && !(h >= p.saat[0] && h < p.saat[1])) burada = false;             // Mete/Cüneyt/Cem: 10–16\n'),
    ('    if (Math.random() < 0.18) {                         // bir arkadaşının masasına sohbete\n',
     '    if (ASK_ES[a.kod]) {                                // çift birbirinin yanına gider; Cem Mete\'nin etrafında dolaşır\n'
     '      const es = aktorler.get(ASK_ES[a.kod]);\n'
     '      if (es && es.durum === "oturuyor" && Math.random() < 0.5) { git(a, [es.koltuk[0], es.koltuk[1] + 1]); return; }\n'
     '      if (Math.random() < 0.4) git(a, sec(NOKTA().slice(0, 4)));\n'
     '      return;\n'
     '    }\n'
     '    if (Math.random() < 0.18) {                         // bir arkadaşının masasına sohbete\n'),
    ('      const a = sec(adaylar); if (!a) continue;\n',
     '      const a = sec(adaylar); if (!a) continue;\n'
     '      if (ASK_ES[a.kod] && SAHNE.ask.length) {          // Mete & Cüneyt (ve Cem) senaryosu: replikler sırayla\n'
     '        const s = sec(SAHNE.ask.filter((x) => x.every(([k]) => aktorler.has(k) && !aktorler.get(k).balon)));\n'
     '        if (s) s.forEach(([k, m], i) => setTimeout(() => balon(k, m, ASK_RENK[k], 6), i * 3400));\n'
     '        continue;\n'
     '      }\n'),
]))

for p, s in yazilacak:
    gec = p.with_suffix(p.suffix + ".yama.tmp")
    gec.write_text(s, encoding="utf-8")
for p, _ in yazilacak:
    p.with_suffix(p.suffix + ".yama.tmp").replace(p)
print("tamam:", ", ".join(p.name for p, _ in yazilacak))
