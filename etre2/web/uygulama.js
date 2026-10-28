// Uygulama: başlık, yenileme döngüleri, oda aç/kapat, gerçeğe geçiş sihirbazı
"use strict";
// Üst menü: 1–9 tuşları bölüm açar, 0 ofisi tam ekran yapar (yazı yazarken tuşlar çalışmaz). Odalara ofisten tıklayarak da girilir.
const MENU = [
  ["1", "genel", "Genel"], ["2", "spot_masa", "Spot"], ["3", "kaldirac_masa", "Kaldıraç"], ["4", "spot_oda", "Spot trader"],
  ["5", "kaldirac_oda", "Kaldıraç trader"], ["6", "lab_spot", "Lab"], ["7", "kesif", "Keşif"], ["8", "finans", "Finans"],
  ["9", "sekreterlik", "Kurallar"], ["0", "ofis", "Ofis tam ekran"],
];
// 24 Eki (kullanıcı): ofis görseli kapatılabilir. Tercih bu pencerede saklanır (localStorage). Kapalıyken ofis kodu hiç
// başlamaz: görseller yüklenmez, kare döngüsü ve ofis istekleri yok. Aç/kapat sayfayı yeniler (bellek tümüyle bırakılır).
function ofisKapali() { try { return localStorage.getItem("etre_ofis") === "kapali"; } catch { return false; } }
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
  ofisAyarla(kapali) {
    try {
      localStorage.setItem("etre_ofis", kapali ? "kapali" : "acik");
      // masaüstü uygulaması kapalı modda pencereyi sol panelin bugünkü genişliğine daraltır (EtreV2.pyw pencere_duzeni)
      if (kapali) localStorage.setItem("etre_sol_gen", String($("#sol").getBoundingClientRect().width | 0));
    } catch { /* */ }
    try { sessionStorage.setItem("etre_oda", this.acikOda || ""); sessionStorage.setItem("etre_kaydir", String($("#sol").scrollTop)); } catch { /* */ }
    location.reload();
  },
  bolum(k) {
    if (k === "ofis") {
      if (ofisKapali()) return this.ofisAyarla(false);      // kapalıyken 0: ofisi aç
      document.body.classList.toggle("ofis-tam"); this.menuIsaret(); return;
    }
    document.body.classList.remove("ofis-tam");
    if (k === "genel") this.odaKapat(); else if (this.acikOda !== k) this.odaAc(k);
    this.menuIsaret();
  },
  async odaAc(kod) {
    if (this.acikOda === kod) return this.odaKapat();
    this.acikOda = kod;
    $("#canli").hidden = true; $("#oda-sayfa").hidden = false; document.body.classList.remove("genel");
    $("#oda-ad").textContent = ODA_AD[kod] || kod.toUpperCase();
    $("#oda-icerik").innerHTML = '<div class="soluk">Yükleniyor…</div>';
    this.menuIsaret();
    await this.odaYenile();
  },
  async odaYenile() {
    const kod = this.acikOda; if (!kod) return;
    try {
      const v = await API.al(`/api/oda/${kod}`);
      const f = ODALAR[kod]; if (!f) return;
      const html = await f(v);
      if (this.acikOda === kod) {
        // 24 Eki: yenilemede iç listelerin (aday kadro vb.) kaydırması da korunur (sırayla aynı öğe yapısı)
        const ic = $("#oda-icerik"), sc = $("#sol").scrollTop;
        const once = [...ic.querySelectorAll("*")].map((el, i) => [i, el.scrollTop]).filter(([, s]) => s > 0);
        ic.innerHTML = html; $("#sol").scrollTop = sc;
        if (once.length) { const yeni = ic.querySelectorAll("*"); for (const [i, s] of once) if (yeni[i]) yeni[i].scrollTop = s; }
      }
    } catch (e) { $("#oda-icerik").innerHTML = `<div class="bos eksi">Oda yüklenemedi: ${E(e.message)}</div>`; }
  },
  odaKapat() { this.acikOda = null; $("#oda-sayfa").hidden = true; $("#canli").hidden = false; document.body.classList.add("genel"); this.menuIsaret(); },
  odaIpucu(o) {
    const c = Canli.son; let ek = "";
    if (c) {
      if (o.kod === "spot_oda") ek = ` · ${c.spot.oda.n}/${c.spot.oda.max} trader`;
      if (o.kod === "kaldirac_oda") ek = ` · ${c.kaldirac.oda.n}/${c.kaldirac.oda.max} trader`;
      if (o.kod === "spot_masa") ek = ` · ${c.spot.acik.length} açık işlem`;
      if (o.kod === "kaldirac_masa") ek = ` · ${c.kaldirac.acik.length} açık işlem`;
      if (o.kod === "finans") ek = ` · ${usd(c.spot.kasa.toplam_usd + c.kaldirac.kasa.toplam_usd)}`;
    }
    return o.ad + ek + " — tıkla";
  },
  modal(html) { $("#modal-icerik").innerHTML = html; $("#modal").hidden = false; },
  modalKapat() { $("#modal").hidden = true; },
  async canliYenile() {
    try { const v = await API.al("/api/durum" + Canli.seriSorgu()); Canli.ciz(v); $("#r-saglik").className = "nokta iyi"; }
    catch { $("#r-saglik").className = "nokta kotu"; }
  },
  async ofisYenile() { if (ofisKapali()) return; try { Ofis.veri(await API.al("/api/ofis")); } catch { /* */ } },
  async saglikYenile() {
    try {
      const s = await API.al("/api/saglik"); const t = $("#r-tg"); t.classList.toggle("acik", s.telegram.aktif); t.textContent = s.telegram.aktif ? "TELEGRAM · AÇIK" : "TELEGRAM · KAPALI";
      // G4: motor noktası ipucu — bekçi (olay döngüsü takılmaları) ve sinyal sayaçları
      const b = (s.motor || {}).bekci || {}, sg = (s.motor || {}).sinyal || {}, n = $("#r-saglik");
      n.title = `Motor: ${sure(Date.now() / 1000 - ((s.motor || {}).baslangic || Date.now() / 1000))} açık · döngü takılması ${b.takilma || 0}`
        + (b.en_uzun ? ` (en uzun ${sayi(b.en_uzun, 1)} sn)` : "") + ` · sinyal zincir ${sg.sinyal_zincir || 0} / akış ${sg.sinyal_akis || 0} / HL ${sg.sinyal_hl || 0}`;
      n.classList.toggle("uyari", (b.en_uzun || 0) > 3);
    } catch { /* */ }
  },
  saat() {
    const d = new Date(); $("#saat").textContent = d.toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" });
    const h = d.getHours(); $("#vardiya").textContent = h >= 8 && h < 18 ? "gündüz vardiyası" : (h >= 18 || h < 2 ? "akşam vardiyası" : "gece nöbeti");
  },
  async gercekSihirbaz() {
    const d = await API.gonder("/api/gercek/durum", {});
    const blok = (ad, t, x) => `<div class="kart"><h2>${ad} · şu an ${x.mod === "gercek" ? "GERÇEK" : "SİM"}</h2>
      <p>Cüzdan ${kopyalanir(x.cuzdan)}</p>
      ${x.kontroller.map((k) => `<div class="kontrol"><span class="i ${k.ok ? "arti" : "eksi"}">${k.ok ? "✓" : "✗"}</span>${E(k.ad)}
        ${k.deger != null && typeof k.deger !== "object" ? `<span class="soluk">(${E(typeof k.deger === "number" ? sayi(k.deger, 4) : k.deger)})</span>` : ""}</div>`).join("")}
      ${x.yatirma_notu ? `<p class="soluk">${E(x.yatirma_notu)}</p>` : ""}
      <div class="form"><button class="dugme" data-gadim="${t}_deneme">Deneme alım-satımı (gerçek, küçük)</button>
        <button class="dugme altin" data-gadim="${t}_gec" ${x.hazir ? "" : "disabled"}>Gerçeğe geç</button>
        ${x.mod === "gercek" ? `<button class="dugme kirmizi" data-gadim="sim_don" data-taraf="${t}">Simülasyona dön</button>` : ""}</div></div>`;
    this.modal(`<div class="oda-bas"><h1>GERÇEĞE GEÇİŞ</h1></div>
      <p class="soluk">Her taraf ayrı geçer. Önce cüzdana ${"2 SOL"} yatırın, deneme alım-satımı yapın; kontroller yeşilse "Gerçeğe geç".
      Gerçek para işlemleri için onay metni sorulur.</p>${blok("SPOT", "spot", d.spot)}${blok("KALDIRAÇ", "kaldirac", d.kaldirac)}
      <div class="form"><button class="dugme" onclick="Uygulama.modalKapat()">Kapat</button></div>`);
  },
  // program hep güncel: sunucudaki dosyalar ya da motor değişince pencere kendini yeniler (form doluyken bekler)
  imza: null, yenilenecek: false,
  async surumKontrol() {
    try {
      const s = await API.al("/api/surum");
      if (!s.hazir) return;
      if (this.imza === null) { this.imza = s.imza; return; }
      if (s.imza !== this.imza) this.yenilenecek = true;
    } catch { return; }
    const yaziyor = document.activeElement && ["INPUT", "SELECT", "TEXTAREA"].includes(document.activeElement.tagName);
    if (this.yenilenecek && !yaziyor && $("#modal").hidden) {
      try { sessionStorage.setItem("etre_oda", this.acikOda || ""); sessionStorage.setItem("etre_kaydir", String($("#sol").scrollTop)); } catch { /* */ }
      location.reload();
    }
  },
  // 23 Eki: döngü başına tek istek — önceki bitmeden yenisi atılmaz (yavaş yanıtta istekler üst üste binmesin)
  _dongu(fn, ms) {
    let mesgul = false;
    setInterval(async () => { if (mesgul) return; mesgul = true; try { await fn(); } finally { mesgul = false; } }, ms);
  },
  async baslat() {
    document.body.classList.add("genel"); this.menuCiz();
    this.surumKontrol(); this._dongu(() => this.surumKontrol(), 3000);
    this.saat(); setInterval(() => this.saat(), 15000);
    await this.canliYenile(); this._dongu(() => (this.acikOda || Gorunurluk.gizli() ? null : this.canliYenile()), 4000);
    this._dongu(() => (this.acikOda && !Gorunurluk.gizli() ? this.odaYenile() : null), 8000);
    this.saglikYenile(); this._dongu(() => this.saglikYenile(), 20000);
    const kapali = ofisKapali();
    document.body.classList.toggle("ofis-kapali", kapali);
    $("#b-ofis").textContent = kapali ? "Ofisi aç" : "Ofisi kapat";
    $("#b-ofis").onclick = () => this.ofisAyarla(!kapali);
    if (!kapali) { try { await Ofis.baslat((kod) => this.odaAc(kod)); } catch (e) { console.error(e); } }
    try {                                              // yenilemeden önce açık olan odaya ve kaydırma yerine dön
      const oda = sessionStorage.getItem("etre_oda"), k = +sessionStorage.getItem("etre_kaydir") || 0;
      sessionStorage.removeItem("etre_oda"); sessionStorage.removeItem("etre_kaydir");
      if (oda) await this.odaAc(oda);
      $("#sol").scrollTop = k;
    } catch { /* */ }
    if (!kapali) { this.ofisYenile(); this._dongu(() => (Gorunurluk.gizli() ? null : this.ofisYenile()), 5000); }
    $("#oda-kapat").onclick = () => this.odaKapat();
    $("#b-gercek").onclick = () => this.gercekSihirbaz();
    $("#modal").addEventListener("click", (e) => { if (e.target.id === "modal") this.modalKapat(); });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") { if (!$("#modal").hidden) this.modalKapat(); else { document.body.classList.remove("ofis-tam"); this.odaKapat(); } return; }
      const yaziyor = document.activeElement && ["INPUT", "SELECT", "TEXTAREA"].includes(document.activeElement.tagName);
      if (yaziyor || e.ctrlKey || e.altKey || e.metaKey || !$("#modal").hidden) return;
      if (e.key === "o" || e.key === "O") { e.preventDefault(); return this.ofisAyarla(!ofisKapali()); }
      const m = MENU.find(([t]) => t === e.key); if (m) { e.preventDefault(); this.bolum(m[1]); }
    });
    document.addEventListener("visibilitychange", () => { if (!document.hidden) this.canliYenile(); });
    document.addEventListener("etre-gorunur", () => { this.canliYenile(); this.ofisYenile(); if (this.acikOda) this.odaYenile(); });
    document.addEventListener("click", async (e) => {
      const t = e.target.closest("[data-trader]"); if (t) { e.preventDefault(); return traderKarne(t.dataset.trader); }
      const d = e.target.closest("[data-durdur]");
      if (d) { await API.gonder("/api/durdur", { taraf: d.dataset.durdur, durdur: d.dataset.deger === "1" }); tost("Kaydedildi"); return this.odaYenile(); }
      const g = e.target.closest("[data-gadim]");
      if (g) {
        const adim = g.dataset.gadim; let onay = "";
        if (adim !== "sim_don") { onay = prompt("Bu adım GERÇEK para kullanır. Devam için ONAYLIYORUM yazın:") || ""; if (!onay) return; }
        try { const r = await API.gonder(`/api/gercek/${adim}`, { onay, taraf: g.dataset.taraf }); tost(r.ok ? "Tamamlandı" : "Başarısız: " + JSON.stringify(r).slice(0, 160)); }
        catch (err) { tost("Hata: " + err.message); }
        return this.gercekSihirbaz();
      }
      if (e.target.id === "f-ana-kaydet") { try { await API.gonder("/api/ana_cuzdan", { adres: $("#f-ana").value }); tost("Ana cüzdan kaydedildi"); this.odaYenile(); } catch (err) { tost(err.message); } }
      if (e.target.id === "f-cek") { try { const r = await API.gonder("/api/cek", { taraf: $("#f-taraf").value, sol: $("#f-sol").value }); tost(`Çekim talebi #${r.id} alındı`); this.odaYenile(); } catch (err) { tost(err.message); } }
      if (e.target.id === "f-fazla") { try { const r = await API.gonder("/api/cek", { taraf: $("#f-taraf").value, fazla: true }); tost(`Fazla para talebi #${r.id}`); this.odaYenile(); } catch (err) { tost(err.message); } }
      if (e.target.id === "tg-ac") { await API.gonder("/api/telegram", { aktif: e.target.dataset.deger === "1" }); tost("Telegram ayarı kaydedildi"); this.odaYenile(); this.saglikYenile(); }
      const tt = e.target.closest("[data-tgtest]"); if (tt) { try { await API.gonder("/api/telegram/test", { tur: tt.dataset.tgtest }); tost("Gönderildi"); } catch (err) { tost(err.message); } }
    });
  },
};
window.addEventListener("DOMContentLoaded", () => Uygulama.baslat());
