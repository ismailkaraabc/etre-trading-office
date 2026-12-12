"""21 Eki: panel ofisi — patron kadınların masalarına uğrayıp flört eder (100 replik), kadınlar arada patrona laf atar,
akşam günün çiftiyle birlikte çıkar, sabah dünün çiftiyle birlikte gelir (ikisi de girerken/çıkarken konuşur).
Gün sayısı Python izo.gun_no() ile aynı formül; sıra plan.cift_sira."""
from pathlib import Path

p = Path(__file__).resolve().parents[1] / "etre2" / "web" / "ofis.js"
s = p.read_text(encoding="utf-8")


def degistir(eski, yeni):
    global s
    assert eski in s, f"bulunamadı: {eski[:70]}"
    s = s.replace(eski, yeni, 1)


degistir('''  let SAHNE = { para: [], puro: [], sekreter: [] };     // patron sahnesi replikleri (/api/sahne)''',
         '''  let SAHNE = { para: [], puro: [], sekreter: [], flort: [], kadin_soz: [], cikis: [], giris: [] };   // /api/sahne
  const gunNo = () => Math.floor((Date.now() - new Date().getTimezoneOffset() * 60000) / 86400000);
  const ciftKod = (gun) => { const sr = (P && P.cift_sira) || []; return sr.length ? sr[((gun % sr.length) + sr.length) % sr.length] : null; };
  const kadinMi = (kod) => P.personel.some((p) => p.kod === kod && p.gorunum && p.gorunum.kadin);''')

degistir('''  function personelGuncelle(ilk = false) {
    const v = vardiya(), h = new Date().getHours() + new Date().getMinutes() / 60;
    for (const p of P.personel) {
      let burada = p.vardiya === v;
      if (p.kod === "patron") burada = h >= 8.75 && h < 18.5;''',
         '''  function personelGuncelle(ilk = false) {
    const v = vardiya(), h = new Date().getHours() + new Date().getMinutes() / 60;
    const patronBurada = h >= 8.75 && h < 18.5, gun = gunNo();
    const aksamCift = ciftKod(gun), sabahCift = ciftKod(gun - 1);
    const patronOnce = aktorler.get("patron");
    for (const p of P.personel) {
      let burada = p.vardiya === v;
      if (p.kod === "patron") burada = patronBurada;
      if (p.kod === aksamCift && h >= 18 && h < 18.5) burada = true;             // akşam çifti patronu bekler
      if (p.kod === sabahCift && p.vardiya === "gunduz" && h < 9) burada = patronBurada;   // sabah onunla gelir''')
degistir('''      else if (!burada && a && !a.ayrilacak) { if (ilk) aktorler.delete(p.kod); else cik(a); }
    }
  }''', '''      else if (!burada && a && !a.ayrilacak) { if (ilk) aktorler.delete(p.kod); else cik(a); }
    }
    if (ilk) return;
    const patronSimdi = aktorler.get("patron");
    if (patronOnce && !patronOnce.ayrilacak && patronSimdi && patronSimdi.ayrilacak) {     // akşam: çiftiyle çıkar
      const c = aktorler.get(aksamCift);
      if (c) { if (!c.ayrilacak) cik(c); const [pl, kl] = sec(SAHNE.cikis) || ["Hadi çıkalım.", "Geliyorum!"];
        balon(patronSimdi, pl, "#B0306A", 7); setTimeout(() => balon(c, kl, "#B0306A", 7), 2500); }
    }
    if (!patronOnce && patronSimdi) {                                                       // sabah: çiftiyle gelir
      const c = aktorler.get(sabahCift);
      const [pl, kl] = sec(SAHNE.giris) || ["Günaydın ofis!", "Günaydın!"];
      balon(patronSimdi, pl, "#B0306A", 7); if (c) setTimeout(() => balon(c, kl, "#B0306A", 7), 2500);
    }
  }''')

# patron: sekreter yerine herhangi bir kadının masasına flört ziyareti
degistir('''      if (r < 0.72 && aktorler.has("sekreter")) { a.sekreterde = true; git(a, P.noktalar.sekreter_ziyaret || [14, 2]); return; }''',
         '''      if (r < 0.72) {                                 // flört: oturan bir kadının masasının yanına
        const hedef = sec([...aktorler.values()].filter((x) => x.durum === "oturuyor" && kadinMi(x.kod)));
        if (hedef) {
          const [kx, ky] = hedef.koltuk;
          for (const [dx, dy] of [[1, 0], [-1, 0], [0, -1], [1, -1], [-1, -1], [0, 1], [1, 1], [-1, 1]]) {
            const nx = kx + dx, ny = ky + dy;
            if (nx < 0 || ny < 0 || nx >= P.w || ny >= P.h || !P.yurur[ny][nx]) continue;
            if (git(a, [nx, ny])) { a.flortHedef = hedef; return; }
          }
        }
      }''')
degistir('''        if (a.sekreterde) {''', '''        if (a.flortHedef) {                             // flört: hedefe dön, iltifat et; o da cevap versin
          const h = a.flortHedef, dx = h.x - a.x, dy = h.y - a.y;
          if (Math.abs(dx) >= Math.abs(dy)) { a.gor = dx < 0 ? "arka" : "on"; a.ayna = dx > 0; } else { a.gor = dy > 0 ? "on" : "arka"; a.ayna = dy < 0; }
          const [p_, k_] = sec(SAHNE.flort) || ["Bugün çok şıksın.", "Teşekkürler Patron Bey."];
          balon(a, p_, "#B0306A", 6); setTimeout(() => balon(h, k_, "#B0306A", 6), 3200);
          a.flortHedef = null; a.bekle = now + 11000;
        }
        if (a.sekreterde) {''')

# kadınlar arada patrona laf atar (patron ofisteyken)
degistir('''      const a = sec(adaylar); if (!a) continue;
      try { const j = await API.al(`/api/soz/${a.kod}`); if (j.metin) balon(a, j.metin, "#2B2440", 7); } catch { /* */ }''',
         '''      const a = sec(adaylar); if (!a) continue;
      if (aktorler.has("patron") && kadinMi(a.kod) && Math.random() < 0.35 && SAHNE.kadin_soz.length) {
        balon(a, sec(SAHNE.kadin_soz), "#B0306A", 7); continue;
      }
      try { const j = await API.al(`/api/soz/${a.kod}`); if (j.metin) balon(a, j.metin, "#2B2440", 7); } catch { /* */ }''')
p.write_text(s, encoding="utf-8")
print("panel tamam")
