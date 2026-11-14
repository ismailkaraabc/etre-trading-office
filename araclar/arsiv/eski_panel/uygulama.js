// Uygulama: başlık, yenileme döngüleri, oda aç/kapat, gerçeğe geçiş sihirbazı
"use strict";
// Üst menü: 1–9 tuşları bölüm açar, 0 ofisi tam ekran yapar (yazı yazarken tuşlar çalışmaz). Odalara ofisten tıklayarak da girilir.
const MENU = [
  // 2 Kas: spot artık işlem merkezli (oda yok) -> "Spot trader" ve "Keşif" menüden çıktı (sayfalar adresle hâlâ açılır)
  ["1", "genel", "Genel"], ["2", "spot_masa", "Spot"], ["3", "kaldirac_masa", "Kaldıraç"], ["4", "kaldirac_oda", "Kaldıraç trader"],
  ["5", "lab_spot", "Spot ölçüm"], ["6", "lab_kaldirac", "Kaldıraç ölçüm"], ["7", "finans", "Finans"], ["8", "sekreterlik", "Kurallar"],
  ["0", "ofis", "Ofis tam ekran"],
];
// 24 Eki (kullanıcı): ofis görseli kapatılabilir. Tercih bu pencerede saklanır (localStorage). Kapalıyken ofis kodu hiç
// başlamaz: görseller yüklenmez, kare döngüsü ve ofis istekleri yok. Aç/kapat sayfayı yeniler (bellek tümüyle bırakılır).
function ofisKapali() { try { return localStorage.getItem("etre_ofis") === "kapali"; } catch { return false; } }

const Ses = {
  ctx: null,
  acik: false,
  init() {
    try { this.acik = localStorage.getItem("etre_ses") === "1"; } catch { this.acik = false; }
    this.guncelleDugme();
  },
  toggle() {
    this.acik = !this.acik;
    try { localStorage.setItem("etre_ses", this.acik ? "1" : "0"); } catch { /* */ }
    this.guncelleDugme();
    if (this.acik) this.para();
  },
  guncelleDugme() {
    const b = $("#b-ses");
    if (b) {
      b.textContent = this.acik ? "🔊" : "🔇";
      b.title = `Sesli bildirimler: ${this.acik ? "Açık" : "Kapalı"} (S tuşu)`;
      b.classList.toggle("altin", this.acik);
    }
  },
  _getCtx() {
    if (!this.ctx) {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (AudioCtx) this.ctx = new AudioCtx();
    }
    if (this.ctx && this.ctx.state === "suspended") {
      this.ctx.resume().catch(() => {});
    }
    return this.ctx;
  },
  para() {
    if (!this.acik) return;
    const ctx = this._getCtx(); if (!ctx) return;
    const t = ctx.currentTime;
    const osc = ctx.createOscillator(), g = ctx.createGain();
    osc.type = "sine";
    osc.frequency.setValueAtTime(987.77, t);
    osc.frequency.setValueAtTime(1318.51, t + 0.08);
    g.gain.setValueAtTime(0.12, t);
    g.gain.exponentialRampToValueAtTime(0.001, t + 0.35);
    osc.connect(g); g.connect(ctx.destination);
    osc.start(t); osc.stop(t + 0.35);
  },
  stop() {
    if (!this.acik) return;
    const ctx = this._getCtx(); if (!ctx) return;
    const t = ctx.currentTime;
    const osc = ctx.createOscillator(), g = ctx.createGain();
    osc.type = "triangle";
    osc.frequency.setValueAtTime(220, t);
    osc.frequency.setValueAtTime(164, t + 0.12);
    g.gain.setValueAtTime(0.15, t);
    g.gain.exponentialRampToValueAtTime(0.001, t + 0.4);
    osc.connect(g); g.connect(ctx.destination);
    osc.start(t); osc.stop(t + 0.4);
  },
  giris() {
    if (!this.acik) return;
    const ctx = this._getCtx(); if (!ctx) return;
    const t = ctx.currentTime;
    const osc = ctx.createOscillator(), g = ctx.createGain();
    osc.type = "sine";
    osc.frequency.setValueAtTime(523.25, t);
    osc.frequency.setValueAtTime(659.25, t + 0.05);
    g.gain.setValueAtTime(0.08, t);
    g.gain.exponentialRampToValueAtTime(0.001, t + 0.18);
    osc.connect(g); g.connect(ctx.destination);
    osc.start(t); osc.stop(t + 0.18);
  },
};
window.Ses = Ses;

const Kutlama = {
  parcaciklar: [],
  aktif: false,
  cv: null,
  patlat() {
    this.cv = $("#kutlama-tuval");
    if (!this.cv) return;
    this.cv.width = window.innerWidth;
    this.cv.height = window.innerHeight;
    this.cv.hidden = false;
    const renkler = ["#F59E0B", "#10B981", "#8B5CF6", "#3B82F6", "#EF4444", "#EC4899", "#FCD34D"];
    this.parcaciklar = [];
    for (let i = 0; i < 90; i++) {
      this.parcaciklar.push({
        x: window.innerWidth * (0.2 + Math.random() * 0.6),
        y: window.innerHeight * (0.2 + Math.random() * 0.3),
        vx: (Math.random() - 0.5) * 12,
        vy: -Math.random() * 10 - 4,
        size: Math.random() * 8 + 5,
        color: renkler[Math.floor(Math.random() * renkler.length)],
        rot: Math.random() * 360,
        vrot: (Math.random() - 0.5) * 15,
        alpha: 1,
      });
    }
    if (!this.aktif) {
      this.aktif = true;
      this._dongu();
    }
  },
  _dongu() {
    if (!this.cv) return;
    const ctx = this.cv.getContext("2d");
    ctx.clearRect(0, 0, this.cv.width, this.cv.height);
    let canli = 0;
    for (const p of this.parcaciklar) {
      p.x += p.vx;
      p.y += p.vy;
      p.vy += 0.35;
      p.vx *= 0.98;
      p.rot += p.vrot;
      p.alpha -= 0.012;
      if (p.alpha > 0) {
        canli++;
        ctx.save();
        ctx.globalAlpha = Math.max(0, p.alpha);
        ctx.translate(p.x, p.y);
        ctx.rotate((p.rot * Math.PI) / 180);
        ctx.fillStyle = p.color;
        ctx.fillRect(-p.size / 2, -p.size / 2, p.size, p.size * 0.6);
        ctx.restore();
      }
    }
    if (canli > 0) {
      requestAnimationFrame(() => this._dongu());
    } else {
      this.aktif = false;
      this.cv.hidden = true;
      ctx.clearRect(0, 0, this.cv.width, this.cv.height);
    }
  },
};
window.Kutlama = Kutlama;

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
  // 29 Eki: Detay modu. Ofis kapalıysa 'ofis-kapali' sınıfı geçici kalkar: masaüstü uygulaması (pencere_duzeni) pencereyi
  // tam ekrana büyütür; Detay kapanınca sınıf geri gelir ve pencere yeniden ince uzun olur. Tercih localStorage'da.
  detayAyarla(acik) {
    try { localStorage.setItem("etre_detay", acik ? "1" : "0"); } catch { /* */ }
    document.body.classList.toggle("detay", acik);
    document.body.classList.toggle("ofis-kapali", ofisKapali() && !acik);
    $("#b-detay").textContent = acik ? "Detaydan çık" : "Detay ekranı";
    $("#b-detay").classList.toggle("altin", acik);
    if (acik) Detay.veriAl(true).then(() => (this.acikOda ? this.odaYenile() : Canli.ciz()));
    else if (this.acikOda) this.odaYenile(); else Canli.ciz();
  },
  temaAyarla(koyu) {
    try { localStorage.setItem("etre_tema", koyu ? "koyu" : "acik"); } catch { /* */ }
    document.body.classList.toggle("koyu", koyu);
    const b = $("#b-tema");
    if (b) {
      b.textContent = koyu ? "☀️" : "🌙";
      b.title = `Tema: ${koyu ? 'Koyu' : 'Açık'} (T tuşu)`;
      b.classList.toggle("altin", koyu);
    }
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
      if (Detay.aktif()) { this.detayAyarla(false); if (!ofisKapali()) { document.body.classList.add("ofis-tam"); this.menuIsaret(); } return; }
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
      let html = await f(v);
      // Detay modunda Spot (2) / Kaldıraç (3) masası: o tarafın tam detayı + oda kartları
      const dt = Detay.aktif() && { spot_masa: ["spot", "SPOT", "büyük alım kopyası · Solana", "#0E9F7E"], kaldirac_masa: ["kaldirac", "KALDIRAÇ", "Hyperliquid · USDC", "#6C47DA"] }[kod];
      if (dt) {
        const [cv] = await Promise.all([API.al("/api/durum" + Canli.seriSorgu()), Detay.veriAl()]);
        Canli.ciz(cv);
        html = Detay.blok(Canli.son[dt[0]], (Detay.veri || {})[dt[0]], dt[1], dt[2], dt[3], true) + `<div class="dt-odalar">${html}</div>`;
      }
      if (this.acikOda === kod) {
        // 24 Eki: yenilemede iç listelerin (aday kadro vb.) kaydırması da korunur (sırayla aynı öğe yapısı)
        const ic = $("#oda-icerik"), sc = $("#sol").scrollTop;
        const once = [...ic.querySelectorAll("*")].map((el, i) => [i, el.scrollTop]).filter(([, s]) => s > 0);
        if (Detay.aktif()) Detay.yaz(ic, html); else ic.innerHTML = html;
        $("#sol").scrollTop = sc;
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
    const t0 = performance.now();
    try {
      if (Detay.aktif()) await Detay.veriAl();
      const v = await API.al("/api/durum" + Canli.seriSorgu());
      const gecikme = Math.round(performance.now() - t0);
      Canli.ciz(v);
      $("#r-saglik").className = "nokta iyi";

      const tg = $("#tick-gecikme-val"); if (tg) tg.textContent = `${gecikme} ms`;
      const ts = $("#tick-sol");
      if (ts && v.spot && v.spot.sol_usd) {
        ts.innerHTML = `SOL <b>$${sayi(v.spot.sol_usd, 2)}</b>`;
      }
      const tb = $("#tick-bugun-val");
      if (tb && v.spot && v.kaldirac) {
        const su = v.spot.sol_usd || 0;
        const spotPnl = (v.spot.bugun?.pnl || 0) * su;
        const kalPnl = (v.kaldirac.bugun?.pnl || 0);
        const topBugun = spotPnl + kalPnl;
        tb.textContent = usd(topBugun, true);
        tb.className = renk(topBugun);
      }
    } catch {
      $("#r-saglik").className = "nokta kotu";
      const tg = $("#tick-gecikme-val"); if (tg) tg.textContent = "— ms";
    }
  },
  async ofisYenile() { if (ofisKapali() || Detay.aktif()) return; try { Ofis.veri(await API.al("/api/ofis")); } catch { /* */ } },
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
    const temaKoyu = (localStorage.getItem("etre_tema") || "koyu") === "koyu";
    this.temaAyarla(temaKoyu);
    $("#b-tema").onclick = () => this.temaAyarla(!document.body.classList.contains("koyu"));
    Ses.init();
    $("#b-ses").onclick = () => Ses.toggle();
    $("#b-detay").onclick = () => this.detayAyarla(!Detay.aktif());
    if (detayAcik()) this.detayAyarla(true);
    await this.canliYenile(); this._dongu(() => (this.acikOda || Gorunurluk.gizli() ? null : this.canliYenile()), 4000);
    this._dongu(() => (this.acikOda && !Gorunurluk.gizli() ? this.odaYenile() : null), 8000);
    this.saglikYenile(); this._dongu(() => this.saglikYenile(), 20000);
    const kapali = ofisKapali();
    document.body.classList.toggle("ofis-kapali", kapali && !Detay.aktif());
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
      if (e.key === "d" || e.key === "D") { e.preventDefault(); return this.detayAyarla(!Detay.aktif()); }
      if (e.key === "o" || e.key === "O") { e.preventDefault(); return this.ofisAyarla(!ofisKapali()); }
      if (e.key === "t" || e.key === "T") { e.preventDefault(); return this.temaAyarla(!document.body.classList.contains("koyu")); }
      if (e.key === "s" || e.key === "S") { e.preventDefault(); return Ses.toggle(); }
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
