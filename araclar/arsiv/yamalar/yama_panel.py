"""21 Eki: panel — üst menü (1–9, 0 ofis tam ekran), Genel tek ekran (canlı akış yok), Keşif sayfası."""
from pathlib import Path

W = Path(__file__).resolve().parents[1] / "etre2" / "web"


def yama(ad, ciftler):
    p = W / ad
    s = p.read_text(encoding="utf-8")
    for eski, yeni in ciftler:
        assert eski in s, f"{ad}: bulunamadı: {eski[:60]}"
        s = s.replace(eski, yeni, 1)
    p.write_text(s, encoding="utf-8")


# ---------------- index.html
yama("index.html", [('''  <div class="rozetler">''', '''  <nav id="menu" aria-label="Bölümler"></nav>
  <div class="rozetler">''')])

# ---------------- uygulama.js
yama("uygulama.js", [
    ('''const Uygulama = {
  acikOda: null,''', '''// Üst menü: 1–9 tuşları bölüm açar, 0 ofisi tam ekran yapar (yazı yazarken tuşlar çalışmaz). Odalara ofisten tıklayarak da girilir.
const MENU = [
  ["1", "genel", "Genel"], ["2", "spot_masa", "Spot"], ["3", "kaldirac_masa", "Kaldıraç"], ["4", "spot_oda", "Spot trader"],
  ["5", "kaldirac_oda", "Kaldıraç trader"], ["6", "lab_spot", "Lab"], ["7", "kesif", "Keşif"], ["8", "finans", "Finans"],
  ["9", "sekreterlik", "Kurallar"], ["0", "ofis", "Ofis tam ekran"],
];
const Uygulama = {
  acikOda: null,
  menuCiz() {
    $("#menu").innerHTML = MENU.map(([t, k, ad]) => `<button class="menu-d" data-bolum="${k}" title="${ad} (${t} tuşu)"><kbd>${t}</kbd>${ad}</button>`).join("");
    $("#menu").addEventListener("click", (e) => { const b = e.target.closest("[data-bolum]"); if (b) this.bolum(b.dataset.bolum); });
    this.menuIsaret();
  },
  menuIsaret() {
    const aktif = document.body.classList.contains("ofis-tam") ? "ofis" : (this.acikOda || "genel");
    document.querySelectorAll("#menu .menu-d").forEach((b) => b.classList.toggle("aktif", b.dataset.bolum === aktif));
  },
  bolum(k) {
    if (k === "ofis") { document.body.classList.toggle("ofis-tam"); this.menuIsaret(); return; }
    document.body.classList.remove("ofis-tam");
    if (k === "genel") this.odaKapat(); else if (this.acikOda !== k) this.odaAc(k);
    this.menuIsaret();
  },'''),
    ('''    $("#canli").hidden = true; $("#oda-sayfa").hidden = false;''',
     '''    $("#canli").hidden = true; $("#oda-sayfa").hidden = false; document.body.classList.remove("genel");'''),
    ('''    await this.odaYenile();
  },''', '''    this.menuIsaret();
    await this.odaYenile();
  },'''),
    ('''  odaKapat() { this.acikOda = null; $("#oda-sayfa").hidden = true; $("#canli").hidden = false; },''',
     '''  odaKapat() { this.acikOda = null; $("#oda-sayfa").hidden = true; $("#canli").hidden = false; document.body.classList.add("genel"); this.menuIsaret(); },'''),
    ('''      if (o.kod === "spot_oda") ek = ` · ${c.spot.oda.n}/20 trader`;
      if (o.kod === "kaldirac_oda") ek = ` · ${c.kaldirac.oda.n}/20 trader`;''',
     '''      if (o.kod === "spot_oda") ek = ` · ${c.spot.oda.n}/${c.spot.oda.max} trader`;
      if (o.kod === "kaldirac_oda") ek = ` · ${c.kaldirac.oda.n}/${c.kaldirac.oda.max} trader`;'''),
    ('''    try { Canli.akis = await API.al("/api/akis"); } catch { /* */ }
''', ''),
    ('''  async baslat() {
''', '''  async baslat() {
    document.body.classList.add("genel"); this.menuCiz();
'''),
    ('''    document.addEventListener("keydown", (e) => { if (e.key === "Escape") { if (!$("#modal").hidden) this.modalKapat(); else this.odaKapat(); } });''',
     '''    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") { if (!$("#modal").hidden) this.modalKapat(); else { document.body.classList.remove("ofis-tam"); this.odaKapat(); } return; }
      const yaziyor = document.activeElement && ["INPUT", "SELECT", "TEXTAREA"].includes(document.activeElement.tagName);
      if (yaziyor || e.ctrlKey || e.altKey || e.metaKey || !$("#modal").hidden) return;
      const m = MENU.find(([t]) => t === e.key); if (m) { e.preventDefault(); this.bolum(m[1]); }
    });'''),
])

# ---------------- canli.js
p = W / "canli.js"
s = p.read_text(encoding="utf-8")
a, b = s.index("  blok(d, ad, alt, rk) {"), s.index("  akisBlok() {")
BLOK = r'''  blok(d, ad, alt, rk) {
    const k = d.kasa, b = d.bugun || {};
    const acikDeger = d.acik.reduce((s, a) => s + (a.deger_usd ?? ((a.teminat || 0) + (a.upnl || 0))), 0);
    const pnlBugun = (b.pnl || 0) * (d.taraf === "spot" ? d.sol_usd : 1);
    const cip = (et, deger, alt_) => `<div class="cip"><div class="et">${et}</div><div class="d">${deger}</div><div class="al">${alt_}</div></div>`;
    const acik = d.acik.map((a) => satir(renk(a.sonuc), `${E(a.sembol || "?")}${d.taraf === "kaldirac" ?
      ` · ${a.yon === "long" ? "LONG" : "SHORT"} ${sayi(a.kaldirac, 0)}x` : ""}`,
      `${E(a.trader)} · ${sure(a.yas)}${a.ana_para ? " · ana para alındı" : ""}`,
      `<span class="${renk(a.sonuc)}">${yuzde(a.sonuc)}</span>`, d.taraf === "spot" ? usd(a.deger_usd) : "teminat " + usd(a.teminat), rk)).join("")
      || '<div class="bos">Açık işlem yok — odadaki trader’ların ilk alımı bekleniyor.</div>';
    const kap = d.kapali.slice(0, 3).map((c) => satir(renk(c.pnl_usd), `${E(c.sembol || "?")}${c.yon ? ` · ${c.yon === "long" ? "LONG" : "SHORT"}` : ""}`,
      `${E(c.trader)} · ${E(cikisTr(c.neden))} · ${sure(c.sure)}`, `<span class="${renk(c.sonuc)}">${yuzde(c.sonuc)}</span>`,
      `<span class="${renk(c.pnl_usd)}">${usd(c.pnl_usd, true)}</span>`, rk)).join("") || '<div class="bos">Henüz kapanan işlem yok.</div>';
    const sol = d.taraf === "spot" ? `${sayi(k.toplam, 4)} SOL` : `≈ ${sayi(k.toplam, 3)} SOL`;
    return `<section class="blok genel-blok" style="--renk:${rk}">
      <div class="blok-bas"><b>${ad}</b><span class="alt">${alt}</span>${d.durdur ? '<span class="etiket kirmizi">GİRİŞ DURDU</span>' : ""}<span class="mod ${d.mod === "gercek" ? "gercek" : ""}">${d.mod === "gercek" ? "GERÇEK" : "SİM"}</span></div>
      <div class="ic">
        <div class="ust-sat">
          <div class="kasa-k"><div class="kucuk">KASA · ${sol}</div><div class="buyuk">${usd(k.toplam_usd)}</div></div>
          <div class="pc ${renk(k.kar_zarar_pct)}">${yuzde(k.kar_zarar_pct, 2)}<small>başlangıçtan</small></div>
          <canvas class="grafik" data-seri="${d.taraf}" title="Kasa getirisi % · başlangıçtan bu yana"></canvas>
        </div>
        <div class="cipler">${cip("Açık işlem", d.acik.length, usd(acikDeger))}${cip("Bugün", `<span class="${renk(pnlBugun)}">${usd(pnlBugun, true)}</span>`, `${b.acilan || 0} açıldı · ${b.n || 0} kapandı`)}${cip("Ana oda", `${d.oda.n}/${d.oda.max}`, `aday ${d.oda.aday} · lab ${d.oda.izlenen}`)}${cip("İşlem başı", usd(k.islem_usd), "tutar")}</div>
        <h3 class="bas">AÇIK İŞLEMLER <span>${d.acik.length}</span></h3><div class="kaydir">${acik}</div>
        <h3 class="bas">SON KAPANAN</h3><div class="kapanan">${kap}</div>
      </div></section>`;
  },
'''
s = s[:a] + BLOK + s[b:]
for eski, yeni in (('''    kap.innerHTML = this.akisBlok() + this.blok(v.spot, "SPOT", "meme token · Solana", "#0E9F7E")''',
                    '''    kap.innerHTML = this.blok(v.spot, "SPOT", "meme token · Solana", "#0E9F7E")'''),
                   ("// Sol ekran: canlı durum — tek sütun piksel satırlar. Üstte canlı akış, sonra SPOT ve KALDIRAÇ blokları (eşit yapı).",
                    "// Sol ekran (1 · Genel): SPOT ve KALDIRAÇ blokları tek ekrana sığar (sayfa kaymaz; uzun liste blok içinde kayar).")):
    assert eski in s, eski[:50]
    s = s.replace(eski, yeni, 1)
p.write_text(s, encoding="utf-8")

# ---------------- odalar.js: Keşif sayfası
KESIF = r'''ODALAR.kesif = (v) => {
  const K = v.kriter, grp = (d, g) => d.grup[g] || { n: 0 };
  const taraf = (t, ad, rk) => {
    const d = v.deger[t], f = d.fark;
    const g = (x, et) => olcu(et, x.n >= 2 ? `<span class="${renk(x.ort)}">${yuzde(x.ort, 2)}</span> <small>n${x.n} · ${x.trader} trader</small>` : `n${x.n || 0}`);
    const karar = d.gecti ? '<span class="etiket yesil">GEÇTİ</span>' : (d.yeterli ? '<span class="etiket kirmizi">GEÇMEDİ</span>' : '<span class="etiket altin">VERİ BİRİKİYOR</span>');
    return kart(`${ad} · KOHORT ↔ HAVUZ`, izgara(g(grp(d, "uzun"), "Kohort (tutarlı)"), g(grp(d, "uzun_kontrol"), "Kontrol grubu"), g(grp(d, "havuz"), "Havuzun geri kalanı"),
        olcu("Fark (kohort − havuz)", f ? `${sayi(f.ort * 100, 2)} puan <small>[${sayi(f.alt * 100, 1)} … ${sayi(f.ust * 100, 1)}]</small>` : "—", f ? renk(f.ort) : ""),
        olcu("Gün (kohort önde)", `${Object.keys(d.gun_fark).length} (${Object.values(d.gun_fark).filter((x) => x > 0).length})`), olcu("Karar", karar)),
      `Kohort etiketinden SONRA açılan lab gölgeleri. Karar ölçütü önceden sabit: ≥${K.deger.min_gun} gün, ≥${K.deger.min_golge} gölge, ≥${K.deger.min_trader} trader, fark aralığı 0'ın üstünde, günlerin %${K.deger.gun_oran * 100}'inde kohort önde.`, rk);
  };
  const hafta = (h) => (h || []).slice(0, 12).reverse().map((x) => `<i class="hb ${x > 0 ? "a" : "e"}" style="height:${Math.min(14, 3 + Math.abs(x) * 60)}px" title="${yuzde(x, 1)}"></i>`).join("");
  const ts = (x) => satir(x.gecti ? "arti" : "", `<a href="#" data-trader="${x.id}">${E(x.ad)}</a> <span class="etiket ${x.taraf === "spot" ? "yesil" : ""}">${x.taraf === "spot" ? "SPOT" : "KALDIRAÇ"}</span>${x.kohort === "uzun_kontrol" ? ' <span class="etiket altin">KONTROL</span>' : ""}`,
    `${x.hafta_n ?? 0} hafta · kârlı %${Math.round((x.pozitif_oran || 0) * 100)} · ${E(x.neden || "")}`,
    x.lab_n != null ? `<span class="${renk(x.lab_ort)}">${x.lab_n ? yuzde(x.lab_ort) : "—"}</span>` : `<span class="hafta">${hafta(x.hafta_getiri)}</span>`,
    x.lab_n != null ? `lab n${x.lab_n}` : "haftalar", _oRenk);
  return taraf("spot", "SPOT", ODA_RENK.spot) + taraf("kaldirac", "KALDIRAÇ", ODA_RENK.kaldirac)
    + kart("KOHORT VE KONTROL", liste(v.kohort, ts, "Henüz ölçütü geçen yok — kuyruk işleniyor."),
      "Tutarlı bulunan trader'lar lab'da izlenir; para açmaz. Kontrol grubu: aynı kaynaktan (GeckoTerminal) gelen ama ölçütü GEÇEMEYEN rastgele cüzdanlar — işe yarayanın kural mı kaynak mı olduğunu ayırır.")
    + kart("SON ANALİZLER", liste(v.son, ts), `${v.analiz_n} cüzdan analiz edildi · kuyrukta ${v.kuyruk} cüzdan · ölçüt sürümü ${E(v.surum)}. Sağdaki çubuklar haftalık getiri (yeşil kâr, kırmızı zarar).`)
    + kart("ÖLÇÜTLER (DONMUŞ)", `<p class="acikla">SPOT tutarlı: son ${K.spot.hafta} haftada ≥${K.spot.min_hafta} ölçülebilir hafta (her biri ≥${K.spot.min_tur_hafta} tur), kârlı hafta ≥%${K.spot.pozitif_oran * 100}, en iyi işlem hariç kâr &gt; 0, medyan tutma ≥${K.spot.min_tutma_dk} dk, günde ≤${K.spot.maks_token_gun} token.<br>
      KALDIRAÇ tutarlı: son ${K.kal.hafta} haftada ≥${K.kal.min_hafta} hafta, kârlı hafta ≥%${K.kal.pozitif_oran * 100}, en kötü hafta ≥ %${K.kal.en_kotu_hafta * 100}.</p>`);
};
'''
yama("odalar.js", [
    ('''  kaldirac_oda: "KALDIRAÇ TRADER ODASI",
};''', '''  kaldirac_oda: "KALDIRAÇ TRADER ODASI", kesif: "KEŞİF · KALICI KAZANAN ARAYIŞI",
};'''),
    ('''for (const [k, f, t] of [["spot_oda", "oda", "spot"],''', KESIF + '''for (const [k, f, t] of [["spot_oda", "oda", "spot"],'''),
    ('''return kart(`ANA ODA · ${v.uye.length} / 20`''', '''return kart(`ANA ODA · ${v.uye.length}`'''),
])

# ---------------- stil.css
CSS = r'''
/* ---------- 21 Eki: üst menü (1–9 · 0) ---------- */
#menu { display: flex; gap: 4px; margin-left: 6px; overflow-x: auto; scrollbar-width: none; }
.menu-d { display: flex; align-items: center; gap: 5px; background: #3A3157; color: #E9E2FF; border: 2px solid #000; box-shadow: 2px 2px 0 #000;
  padding: 3px 8px 2px 4px; cursor: pointer; font: 600 11.5px var(--mono); white-space: nowrap; }
.menu-d kbd { font: 15px/1 var(--px); background: #E9E2FF; color: var(--cizgi); padding: 1px 4px 0; border: 1px solid #000; }
.menu-d:hover { background: #4A3F70; }
.menu-d.aktif { background: var(--altin); color: #1b1b1b; }
.menu-d.aktif kbd { background: #fff; }
body.ofis-tam main { grid-template-columns: 0 1fr; }
body.ofis-tam #sol { display: none; }
/* ---------- 1 · Genel: tek ekran (sayfa kaymaz; uzun liste blok içinde kayar) ---------- */
body.genel #sol { overflow: hidden; padding-bottom: 10px; }
body.genel #canli { display: flex; flex-direction: column; gap: 9px; height: 100%; }
#canli .genel-blok { flex: 1 1 0; min-height: 0; display: flex; flex-direction: column; margin: 0 3px 0 0; }
#canli .genel-blok .ic { flex: 1; min-height: 0; display: flex; flex-direction: column; padding: 6px 8px 6px; }
#canli .ust-sat { display: grid; grid-template-columns: auto auto 1fr; gap: 8px; align-items: center; }
#canli .ust-sat .buyuk { font: 800 22px/1.05 var(--mono); letter-spacing: -.02em; }
#canli .ust-sat .kucuk { font-size: 10.5px; color: var(--soluk); }
#canli .ust-sat .pc { font: 700 14px/1.1 var(--mono); text-align: right; }
#canli .ust-sat .pc small { display: block; font: 400 10px var(--mono); color: var(--soluk); }
#canli .ust-sat canvas.grafik { height: 64px; margin: 0; }
#canli .cipler { display: grid; grid-template-columns: repeat(4, 1fr); gap: 4px; margin: 6px 0 2px; }
#canli .cip { background: var(--yuzey2); border: 2px solid var(--cizgi); padding: 2px 5px 3px; min-width: 0; }
#canli .cip .et { font-size: 10px; color: var(--soluk); }
#canli .cip .d { font: 700 13.5px/1.2 var(--mono); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
#canli .cip .al { font-size: 9.5px; color: var(--soluk); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
#canli .kaydir { flex: 1; min-height: 0; overflow-y: auto; scrollbar-width: thin; }
#canli .kapanan { flex: 0 0 auto; }
#canli h3.bas { margin: 5px 0 2px; }
/* Keşif sayfası haftalık çubukları */
.hafta { display: inline-flex; align-items: flex-end; gap: 1px; height: 14px; }
.hafta .hb { display: inline-block; width: 4px; }
.hafta .hb.a { background: var(--arti); } .hafta .hb.e { background: var(--eksi); }
'''
p = W / "stil.css"
p.write_text(p.read_text(encoding="utf-8") + CSS, encoding="utf-8")
print("panel tamam")
