// ETRE TERMİNAL (9 Kas) — kurumsal panel. Veri: /api/durum (4 sn), /api/detay (20 sn), /api/islemler, /api/islem/{id}, /api/bekci,
// /api/akis, /api/olcum (15 Kas: Ölçüm sayfası); ek sayfalar /api/oda + odalar.js ile "klasik" kapta ("0 Diğer" listeler). 10 Kas: ofis kaldırıldı.
"use strict";
const f = {
  usd: (x, isr = false, d = 2) => (x == null || isNaN(x) ? "—" : (x < 0 ? "−" : isr && x > 0 ? "+" : "") + "$" + sayi(Math.abs(x), d)),
  sol: (x, isr = false, d = 4) => (x == null || isNaN(x) ? "—" : (x < 0 ? "−" : isr && x > 0 ? "+" : "") + sayi(Math.abs(x), d) + " SOL"),
  // hesap birimi tutarı (spot): birim veriden gelir (k.birim / h.birim); SOL'de 4 hane + " SOL", USDC'de $ ve 2 hane
  hb: (x, birim, isr = false, d = 4, du = 2) => ((birim || "SOL") === "SOL" ? f.sol(x, isr, d) : f.usd(x, isr, du)),
  pct: (x, d = 1) => (x == null || isNaN(x) ? "—" : (x < 0 ? "−" : x > 0 ? "+" : "") + "%" + sayi(Math.abs(x * 100), d)),   // Türkçe: %3,2
  fiyat: (x) => fiyatK(x),
  sure: (sn) => { if (sn == null) return "—"; sn = Math.max(0, sn); if (sn < 3600) return `${Math.round(sn / 60)} dk`; if (sn < 86400) return `${Math.floor(sn / 3600)} sa ${Math.round(sn % 3600 / 60)} dk`; return `${Math.floor(sn / 86400)} g ${Math.floor(sn % 86400 / 3600)} sa`; },
  zaman: (ts) => (ts ? new Date(ts * 1000).toLocaleString("tr-TR", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : "—"),
  saat: (ts) => (ts ? new Date(ts * 1000).toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" }) : "—"),
  rk: (x) => (x > 1e-9 ? "pos" : x < -1e-9 ? "neg" : "mut"),
};
const ST = { durum: null, detay: null, bekci: null, olcum: null, akis: null, islemler: null, islemGun: 14, sekme: "genel", aralik: { spot: "tum", kaldirac: "tum" },
  filtre: { taraf: "tum", durum: "tum", sonuc: "tum", ara: "" }, sirala: { k: "acilis", artan: false }, akisSuz: "tum" };
const MENU = [["1", "genel", "Genel"], ["2", "spot", "Spot"], ["3", "kaldirac", "Kaldıraç"], ["4", "islemler", "İşlemler"], ["5", "bekci", "Bekçi"], ["ö", "olcum", "Ölçüm"],
  ["6", "lab_spot", "Lab"], ["7", "kaldirac_oda", "Trader"], ["8", "finans", "Finans"], ["9", "sekreterlik", "Kurallar"], ["0", "diger", "Diğer"]];
const GIRIS_TUR = new Set(["alim", "acilis", "ekleme"]);   // 10 Kas: kaldıraç eklemesi satış gibi çiziliyordu
const KLASIK = new Set(["lab_spot", "lab_kaldirac", "kaldirac_oda", "finans", "sekreterlik", "spot_masa", "kaldirac_masa", "spot_oda", "kesif", "denetim", "haberlesme", "arsiv"]);
// 10 Kas: ofisteki odalara tıklanarak açılan sayfalar artık buradan
const DIGER = [["lab_kaldirac", "Kaldıraç Lab", "Hyperliquid trader havuzu, gölge sonuçlar, puan ağırlıkları"],
  ["spot_oda", "Spot traderlar", "Kopyalanan spot trader listesi ve adaylar"],
  ["kesif", "Keşif", "Kalıcı kazanan arayışı, kohortlar, liderlik takibi"],
  ["spot_masa", "Spot masası", "Son sinyaller ve kararlar, yürütme gecikmesi, kural kolları"],
  ["kaldirac_masa", "Kaldıraç masası", "Son sinyaller ve kararlar, kural kolları"],
  ["denetim", "Sistem sağlığı", "Bağlantılar, RPC/API kullanımı, son uyarı ve hata kayıtları"],
  ["haberlesme", "Telegram", "Aç/kapat, deneme gönderimi, son gönderilenler"],
  ["arsiv", "Arşiv", "Arşiv tabloları, günlükler, gece rafı"]];

// odalar.js için uyum katmanı
window.Detay = { aktif: () => false, veriAl: async () => {}, blok: () => "", yaz: (el, h) => { el.innerHTML = h; } };

// ------------------------------------------------------------------ ortak parçalar
const tKart = (baslik, ic, { ek = "", sinif = "", sifir = false } = {}) =>
  `<section class="t-kart ${sinif}"><header><h2>${baslik}</h2>${ek ? `<div class="ek">${ek}</div>` : ""}</header><div class="ic ${sifir ? "sifir" : ""}">${ic}</div></section>`;
const secici = (ad, secenekler, secili) => `<div class="secici" data-secici="${ad}">${secenekler.map(([k, e]) => `<button data-k="${k}" aria-pressed="${k === secili}">${e}</button>`).join("")}</div>`;
const cipTaraf = (t) => `<span class="cip ${t === "spot" ? "spot" : "kal"}">${t === "spot" ? "Spot" : "Kaldıraç"}</span>`;
const cipYon = (y) => (y ? `<span class="cip ${y}">${y === "long" ? "Long" : "Short"}</span>` : "");
function seriKes(seri, aralik) {
  if (!seri || !seri.length) return [];
  const son = seri[seri.length - 1][0], sinir = aralik === "24s" ? son - 86400 : aralik === "7g" ? son - 7 * 86400 : 0;
  const s = seri.filter((p) => p[0] >= sinir); return s.length > 1 ? s : seri.slice(-2);
}

// ------------------------------------------------------------------ GENEL · bilanço (11 Kas: solda spot, sağda kaldıraç)
const n2 = (x, d = 2) => (x == null || isNaN(x) ? "—" : sayi(x, d));
const ns = (x, d = 2) => (x == null || isNaN(x) ? "—" : (x > 1e-9 ? "+" : "") + sayi(x, d));
const rk = (x) => (x > 1e-9 ? "pos" : x < -1e-9 ? "neg" : "");
// 19 Kas: spot stop / ana para katsayıları canlı kuraldan ([1 − stop, ana_x]); veri yoksa yürürlükteki varsayılan
function spotOlcek() { const o = ST.durum?.spot?.kural?.olcek; return Array.isArray(o) && o.length === 2 ? o : [0.6, 1.5]; }
function egriSvg(seri, taban, kimlik = "e", canli = null) {
  // 11 Kas: yatırılanın üstü yeşil, altı kırmızı; uçta güncel kâr/zarar yüzdesi (yatırılana göre)
  if (!seri || seri.length < 2) return { svg: `<div class="grafik egri"></div>`, min: null, max: null, son: null };
  const adim = Math.max(1, Math.floor(seri.length / 200)), P = seri.filter((_, i) => i % adim === 0).concat([seri[seri.length - 1]]);
  const v = P.map((p) => p[1]), lo = Math.min(...v, taban ?? Infinity), hi = Math.max(...v, taban ?? -Infinity), ar = hi - lo || 1;
  const W = 560, H = 96, y = (x) => H - 6 - ((x - lo) / ar) * (H - 12);
  const pts = P.map((p, i) => `${(i / (P.length - 1) * W).toFixed(1)},${y(p[1]).toFixed(1)}`).join(" ");
  const ty = taban != null ? +y(taban).toFixed(1) : H, son = v[v.length - 1], sonY = y(son);
  const yz = (x) => (taban ? f.pct(x / taban - 1, 1) : "");
  // uçtaki yüzde ve renk canlı kasadan (son seri kaydı birkaç dakika geride kalabilir)
  const rkS = canli != null ? (canli < 0 ? "var(--t-neg)" : "var(--t-pos)") : (taban != null && son < taban ? "var(--t-neg)" : "var(--t-pos)");
  const etk = canli != null ? f.pct(canli, 2) : yz(son);
  const ust = Math.max(4, Math.min(80, sonY / H * 88 - 22));
  return { min: Math.min(...v), max: Math.max(...v), son, yzMin: yz(Math.min(...v)), yzMax: yz(Math.max(...v)),
    svg: `<div style="position:relative"><svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" style="width:100%;height:88px;display:block" role="img" aria-label="kasa eğrisi, yatırılana göre ${yz(son)}">
      <defs><clipPath id="u-${kimlik}"><rect x="0" y="0" width="${W}" height="${ty}"/></clipPath><clipPath id="a-${kimlik}"><rect x="0" y="${ty}" width="${W}" height="${H - ty}"/></clipPath></defs>
      <line x1="0" x2="${W}" y1="${ty}" y2="${ty}" stroke="#D4D4D4" stroke-width="1" stroke-dasharray="2 3" vector-effect="non-scaling-stroke"/>
      <polyline points="${pts}" fill="none" stroke="var(--t-pos)" stroke-width="1.6" stroke-linejoin="round" vector-effect="non-scaling-stroke" clip-path="url(#u-${kimlik})"/>
      <polyline points="${pts}" fill="none" stroke="var(--t-neg)" stroke-width="1.6" stroke-linejoin="round" vector-effect="non-scaling-stroke" clip-path="url(#a-${kimlik})"/></svg>
      <span style="position:absolute;right:-4px;top:${(sonY / H * 88 - 4).toFixed(0)}px;width:8px;height:8px;border-radius:4px;background:${rkS};box-shadow:0 0 0 3px #fff"></span>
      <span style="position:absolute;right:10px;top:${ust.toFixed(0)}px;font:500 12px var(--t-num);color:${rkS};background:rgba(255,255,255,.85);padding:1px 4px;border-radius:3px">${etk}</span></div>` };
}
function seviyeCubuk(dolu, zirve, renk, etiket) {
  const k = (x) => Math.max(0, Math.min(100, x)).toFixed(1);
  return `<div class="seviye" role="img" aria-label="${E(etiket)}" title="${E(etiket)}"><span class="ray"></span><span class="uc" style="left:0"></span><span class="uc" style="right:0"></span>
    <span class="dol" style="width:${k(dolu)}%"></span>${zirve != null ? `<span class="zir" style="left:${k(zirve)}%"></span>` : ""}<span class="nok" style="left:${k(dolu)}%;background:${renk}"></span></div>`;
}
function genelCiz() {
  const d = ST.durum; if (!d) return `<div class="yukleniyor">Veriler yükleniyor…</div>`;
  const S = d.spot, K = d.kaldirac, AS = S.ayrim || {}, AK = K.ayrim || {};
  // spot kasası SOL mu tutuluyor (birim veriden); su = spot tutarını $'a çeviren fiyat (USDC kasada 1; d.sol_usd hep gerçek SOL fiyatı)
  const solKasa = (S.kasa.birim || "SOL") === "SOL", su = solKasa ? (d.sol_usd || S.sol_usd || 0) : 1;
  const top = S.kasa.toplam_usd + K.kasa.toplam_usd, yat = (AS.net_yatirilan_usd || 0) + (AK.net_yatirilan_usd || 0);
  const islem = (AS.islem_kari_usd || 0) + (AK.islem_kari_usd || 0), solEt = AS.sol_etkisi_usd || 0;
  const bugun = (S.bugun?.pnl || 0) * su + (K.bugun?.pnl || 0), bn = (S.bugun?.n || 0) + (K.bugun?.n || 0), bw = (S.bugun?.kazanan || 0) + (K.bugun?.kazanan || 0);
  const G = d.genel;
  // 17 Kas (kullanıcı): yatırılan / mevcut, açık işlemler (spot içeride, kaldıraç K/Z), kapanan (spot / kaldıraç), SOL etkisi,
  // bugün, son 7 gün — Telegram kartıyla aynı rakamlar (durum.genel_ozet)
  const sat = (ad, orta, deger) => `<p class="oz-s"><em>${ad}</em><span>${orta}</span><b class="${rk(deger)}">${ns(deger)}</b></p>`;
  const don = (ad, D) => `<div><small>${ad} <u>${D.n} kapanış · ${D.kazanan} kârlı</u></small><b class="${rk(D.kz_usd)}">${ns(D.kz_usd)}<i>$</i></b>
      ${sat("Spot", "", D.spot)}${sat("Kaldıraç", "", D.kaldirac)}</div>`;
  const ozet = G ? `<section class="b-ozet b-ozet6" aria-label="Özet">
    <div><small>Toplam varlık</small><b>${n2(G.toplam_usd)}<i>$</i></b>
      <p class="oz-s"><em>Yatırılan</em><span>${S.mod === "gercek" || K.mod === "gercek" ? "gerçek" : "simülasyon"}</span><b>${n2(G.yatirilan_usd)}</b></p>
      <p class="oz-s"><em>Fark</em><span>${G.degisim_pct != null ? f.pct(G.degisim_pct, 2) : ""}</span><b class="${rk(G.degisim_usd)}">${ns(G.degisim_usd)}</b></p></div>
    <div><small>Açık işlemler · K/Z</small><b class="${rk(G.acik.kz_usd)}">${ns(G.acik.kz_usd)}<i>$</i></b>
      ${sat("Spot", `${G.acik.spot.n} · ${n2(G.acik.spot.deger_usd)} $ içeride`, G.acik.spot.kz_usd)}
      ${sat("Kaldıraç", `${G.acik.kaldirac.n} · ${n2(G.acik.kaldirac.teminat_usd)} $ teminat`, G.acik.kaldirac.kz_usd)}</div>
    <div><small>Kapanan işlemler · K/Z</small><b class="${rk(G.kapanan.kz_usd)}">${ns(G.kapanan.kz_usd)}<i>$</i></b>
      ${sat("Spot", `${G.kapanan.spot.n} · ${G.kapanan.spot.kazanan} kârlı`, G.kapanan.spot.kz_usd)}
      ${sat("Kaldıraç", `${G.kapanan.kaldirac.n} · ${G.kapanan.kaldirac.kazanan} kârlı`, G.kapanan.kaldirac.kz_usd)}</div>
    <div><small>SOL fiyat etkisi</small><b class="${rk(G.sol.etki_usd)}">${ns(G.sol.etki_usd)}<i>$</i></b>
      <p class="oz-s"><em>SOL</em><span></span><b>${n2(G.sol.bas)} → ${n2(G.sol.simdi)}</b></p>
      ${sat("Zincir farkı", "kira · gaz", G.sol.zincir_farki_usd || 0)}</div>
    ${don("Bugün", G.bugun)}${don("Son 7 gün", G.hafta)}</section>`
    : `<section class="b-ozet" aria-label="Özet">
    <div><small>Toplam varlık</small><b>${n2(top)}<i>$</i></b><span>yatırılan ${n2(yat)} · ${S.mod === "gercek" || K.mod === "gercek" ? "gerçek" : "simülasyon"}</span></div>
    <div><small>İşlem sonucu</small><b class="${rk(islem)}">${ns(islem)}<i>$</i></b><span>spot ${ns(AS.islem_kari_usd)} · kaldıraç ${ns(AK.islem_kari_usd)}</span></div>
    ${solKasa ? `<div><small>SOL fiyat etkisi</small><b class="${rk(solEt)}">${ns(solEt)}<i>$</i></b><span>SOL ${n2(AS.sol_usd_bas)} → ${n2(su)} · işlemden bağımsız</span></div>`
      : `<div><small>Nakit</small><b>${n2((S.kasa.nakit || 0) + (K.kasa.nakit || 0))}<i>$</i></b><span>spot ${n2(S.kasa.nakit)} · kaldıraç ${n2(K.kasa.nakit)} · işlemde değil</span></div>`}
    <div><small>Bugün</small><b class="${rk(bugun)}">${ns(bugun)}<i>$</i></b><span>${bn} kapanış · ${bw} kârlı · ${S.acik.length + K.acik.length} açık</span></div></section>`;
  // 20 Kas (kullanıcı): toplam kasa eğrisi — iki masanın $ toplamı, en başından (gerçeğe geçiş) bu yana; uç canlı toplamla biter
  let toplam = "";
  if (G && G.seri && G.seri.length > 1) {
    const ikisiGercek = S.mod === "gercek" && K.mod === "gercek";
    const eg = egriSvg(G.seri.concat([[Date.now() / 1000, G.toplam_usd]]), G.yatirilan_usd, "top", G.degisim_pct);
    toplam = `<section class="b-toplam" aria-label="Toplam kasa">
      <div class="bt-bas"><b>Toplam kasa</b><span>spot + kaldıraç · $ · ${ikisiGercek ? "gerçeğe geçişten beri" : "dönem başından beri"}</span>
        <em>${n2(G.toplam_usd)} $ <u class="${rk(G.degisim_usd)}">${ns(G.degisim_usd)} $</u></em></div>
      <div class="b-egri">${eg.svg}<div class="lej"><span>${f.zaman(G.seri[0][0]).split(" ").slice(0, 2).join(" ")}</span>
        <span>yatırılan ${n2(G.yatirilan_usd)} · en düşük ${n2(Math.min(...G.seri.map((p) => p[1])))} · en yüksek ${n2(Math.max(...G.seri.map((p) => p[1])))}</span><span>şimdi</span></div></div></section>`;
  }
  return `<div class="t-bolum">${ozet}${toplam}<div class="b-iki">${tarafBlok(d, "spot")}${tarafBlok(d, "kaldirac")}</div>
    <div class="b-dip"><span>${solKasa ? "Tutarlar $ · spot kasası SOL tutulur, yüzdesi SOL cinsindendir" : `Tutarlar $ · spot kasası ${E(S.kasa.birim)} tutulur, yüzdesi $ cinsindendir`}</span><span>K/Z = geri alınan + içeride − yatırılan − ücret${""} − kira</span>
      <span>${S.mod === "gercek" || K.mod === "gercek" ? "Gerçek para" : "Simülasyon · gerçek Jupiter / Hyperliquid fiyatları"}</span></div></div>`;
}
function tarafBlok(d, t) {
  const T = d[t], spot = t === "spot", A = T.ayrim || {}, Kr = T.kural || {}, k = T.kasa;
  // solKasa: spot kasası SOL tutuluyor (birim veriden). USDC kasada tutarlar zaten $: SOL etiketi, 4 hane ve SOL etkisi yok
  const solKasa = spot && (k.birim || "SOL") === "SOL", su = solKasa ? (d.sol_usd || 0) : 1;
  const renk = spot ? "var(--t-spot)" : "var(--t-kal)";
  const cips = `<div class="b-kural"><span class="et">giriş</span>${(Kr.giris || []).map((x) => `<span class="k">${E(x)}</span>`).join("")}
    <span class="ara"></span><span class="et">çıkış</span>${(Kr.cikis || []).map((x) => `<span class="k c">${E(x)}</span>`).join("")}</div>`;
  const bil = solKasa ? [["Yatırılan", `${n2(A.net_yatirilan_sol, 4)} SOL`, n2(A.net_yatirilan_usd)], ["İşlem sonucu", `${ns(A.islem_kari_sol, 4)} SOL`, ns(A.islem_kari_usd)],
    ["SOL fiyat etkisi", `${n2(A.sol_usd_bas)} → ${n2(A.sol_usd)}`, ns(A.sol_etkisi_usd)],
    // 17 Kas: zincir bakiyesi ↔ defter farkı (kira iadesi / gaz) SOL etkisinden ayrıldı; satır toplamı kasayı tutar
    ...(Math.abs(A.zincir_farki_usd || 0) >= 0.005 ? [["Zincir farkı", `${ns(A.zincir_farki_sol, 4)} SOL · kira / gaz`, ns(A.zincir_farki_usd)]] : [])]
    : [["Yatırılan", "USDC", n2(A.net_yatirilan_usd)], ["İşlem sonucu", spot ? "ağ ücreti dahil" : "ücret + fonlama dahil", ns(A.islem_kari_usd)]];
  const bilanco = `<dl class="b-bilanco">${bil.map(([a, b, c]) => `<div><dt>${a}</dt><dd class="a">${b}</dd><dd class="d ${rk(parseFloat(String(c).replace(/\./g, "").replace(",", ".").replace("−", "-")))}">${c}</dd></div>`).join("")}
    <div class="top"><dt>Kasa</dt><dd class="a"></dd><dd class="d">${n2(k.toplam_usd)}</dd></div></dl>`;
  const taban = spot ? (A.net_yatirilan_sol || k.yatirilan || (solKasa ? 2 : 200)) : (A.net_yatirilan_usd || 200);
  // 15 Kas: son seri kaydı 5 dk'da bir yazılır; çizginin ucu canlı kasayla aynı olsun (etiket +%0,03 derken çizgi eski düşük
  // kayıtta bitiyordu). Seri birimi: spot hesap birimi (k.toplam), kaldıraç USD (k.toplam_usd).
  const canliV = spot ? k.toplam : k.toplam_usd;
  const seri = T.seri_tum?.length && canliV > 0 ? T.seri_tum.concat([[Date.now() / 1000, canliV]]) : T.seri_tum;
  const eg = egriSvg(seri, taban, t, k.kar_zarar_pct), bir = solKasa ? " SOL" : " $", od = solKasa ? 4 : 2;
  const egri = `<div class="b-egri">${eg.svg}<div class="lej"><span>${T.seri_tum?.length ? f.zaman(T.seri_tum[0][0]).split(" ").slice(0, 2).join(" ") : ""}</span>
    <span>en düşük ${n2(eg.min, od)} (${eg.yzMin || "—"}) · en yüksek ${n2(eg.max, od)}${bir} (${eg.yzMax || "—"}) · kesikli: yatırılan</span><span>şimdi</span></div></div>`;
  const B = T.bugun || {}, uz = T.acik.filter((a) => a.yon === "long").length, kis = T.acik.filter((a) => a.yon === "short").length;
  const olcu = solKasa ? [["Nakit", n2(k.nakit, 4), `SOL · ${f.usd(k.nakit * su)}`], ["İçeride", n2(k.acik_deger, 4), `SOL · ${f.usd(k.acik_deger * su)}`],
    ["Bugün", ns(B.pnl || 0, 4), `SOL · ${f.usd((B.pnl || 0) * su, true)}`, rk(B.pnl)], ["Bugün kapanan", String(B.n || 0), `${B.kazanan || 0} kârlı · ${B.acilan || 0} açıldı`]]
    : spot ? [["Nakit", n2(k.nakit), "işlemde değil"], ["İçeride", n2(k.acik_deger), `${T.acik.length} açık`],
      ["Bugün", ns(B.pnl || 0), `${B.n || 0} kapanış · ${B.kazanan || 0} kârlı`, rk(B.pnl)], ["Bugün açılan", String(B.acilan || 0), "yeni işlem"]]
    : [["Serbest", n2(k.nakit), "teminat dışı"], ["Pozisyonlarda", n2(k.acik_deger), `${T.acik.length} açık`],
      ["Bugün", ns(B.pnl || 0), `${B.n || 0} kapanış · ${B.kazanan || 0} kârlı`, rk(B.pnl)], ["Yön dengesi", `${uz}L · ${kis}S`, `net ${ns(uz - kis, 0)} · sınır ${T.kopya?.net ?? "—"}`]];
  const olcuH = `<dl class="b-olcu">${olcu.map(([a, b, c, r]) => `<div><dt>${a}</dt><dd class="${r || ""}">${b}</dd><dd>${c}</dd></div>`).join("")}</dl>`;
  // açık işlemler: yatırılan · geri alınan · içeride · K/Z · seviye · süre
  const [sAlt, sUst] = Kr.olcek || [0.7, 1.5];
  const L = [...T.acik].sort((a, b) => (b.pnl_usd || 0) - (a.pnl_usd || 0));
  const acik = L.map((a) => {
    const h = a.h || {}, geri = h.geri_usd || 0;
    let sev, alt;
    if (spot) {
      const sx = (x) => ((x - sAlt) / (sUst - sAlt)) * 100;
      sev = seviyeCubuk(sx(a.x ?? 1), a.zirve != null ? sx(a.zirve) : null, a.pnl_usd >= 0 ? "var(--t-pos)" : "var(--t-neg)", `${n2(a.x, 2)}x · zirve ${n2(a.zirve, 2)}x`);
      alt = `${n2(a.x, 2)}x${h.ic_pay != null && h.ic_pay < 0.999 ? ` · %${n2(h.ic_pay * 100, 0)}` : ""}`;
    } else {
      const l = (a.liq_uzak ?? 0) * 100;
      sev = seviyeCubuk(l * 2, null, a.pnl_usd >= 0 ? "var(--t-pos)" : "var(--t-neg)", `likidasyona %${n2(l, 0)}`);
      alt = `${f.fiyat(a.giris)} → ${f.fiyat(a.son)}`;
    }
    return `<div class="b-sat acik k-${spot ? "spot" : "kal"}" data-poz="${a.id}" tabindex="0">
      <div class="ad"><b>${E(a.sembol)}</b>${spot ? "" : `<em class="${a.yon === "short" ? "neg" : "pos"}">${a.yon === "short" ? "SHORT" : "LONG"}</em>`}<small>${E(a.trader || "")}${spot ? "" : ` · ${n2(a.kaldirac || 1, 0)}x · ${f.usd(a.notional, false, 0)}`}</small>${(a.etiket || []).length ? `<span class="b-et">${a.etiket.map((e) => `<i>${E(e)}</i>`).join("")}</span>` : ""}</div>
      <span class="n r">${n2(h.yatirilan_usd)}</span><span class="n r ${geri ? "" : "sil"}">${n2(geri)}</span>
      <span class="n r">${n2(h.ic_usd)}<small>${alt}</small></span><span class="n r ${rk(a.pnl_usd)}">${ns(a.pnl_usd)}<small class="${rk(a.pnl_usd)}">${f.pct(a.sonuc)}</small></span>
      ${sev}<span class="n r mut2">${f.sure(a.yas)}</span></div>`;
  }).join("");
  const sm = (k2) => L.reduce((s, a) => s + ((a.h || {})[k2] || 0), 0), kz = L.reduce((s, a) => s + (a.pnl_usd || 0), 0);
  const yakin = !spot && L.length ? L.reduce((m, a) => ((a.liq_uzak ?? 9) < (m.liq_uzak ?? 9) ? a : m), L[0]) : null;
  const topNot = spot ? (L.length ? `ücret + kira ${n2(L.reduce((s, a) => s + ((a.h || {}).ucret_sol || 0) + ((a.h || {}).kira_sol || 0), 0), solKasa ? 4 : 2)}${solKasa ? " SOL" : " $"}` : "")
    : (yakin ? `en yakın likidasyon %${n2((yakin.liq_uzak || 0) * 100, 0)} (${E(yakin.sembol)})` : "");
  const kol = `k-${spot ? "spot" : "kal"}`;
  const acikTab = `<div class="b-h3"><h3>Açık işlemler</h3><span>${L.length}${spot ? "" : ` / ${T.kopya?.maks ?? 10}`}</span>
      <span class="sag">${spot ? `seviye: stop ${n2(sAlt, 2)}x ├─●─┤ ${n2(sUst, 2)}x ana para · │ zirve` : "likidasyon uzaklığı: ├─●─┤ %50+"}</span></div>
    <div class="b-sat bas ${kol}"><span>Token · trader</span><span class="r">Yatırılan</span><span class="r">Geri alınan</span><span class="r">İçeride</span><span class="r">K/Z</span><span>${spot ? "Seviye" : "Lik. uzaklığı"}</span><span class="r">Süre</span></div>
    ${acik || `<div class="bos-satir">Açık işlem yok</div>`}
    ${L.length ? `<div class="b-sat top ${kol}"><span style="font-family:var(--t-ui);font-size:13px">Toplam</span><span class="r">${n2(sm("yatirilan_usd"))}</span><span class="r">${n2(sm("geri_usd"))}</span>
      <span class="r">${n2(sm("ic_usd"))}</span><span class="r ${rk(kz)}">${ns(kz)}</span><span style="font-size:11px;color:var(--t-tx3);font-weight:400">${topNot}</span><span></span></div>` : ""}`;
  // kapananlar: kapanış · yatırılan · geri alınan · K/Z · neden
  const C = (T.kapali || []).slice(0, 10), bugunBas = (d.bas || 0);   // 17 Kas (kullanıcı): panelde son 10 kapanan
  const cnet = C.reduce((s, a) => s + (a.pnl_usd || 0), 0), cw = C.filter((a) => (a.pnl_usd || 0) > 0).length;
  const kap = C.map((a) => {
    const h = a.h || {};
    return `<div class="b-sat kapali k-kap" data-poz="${a.id}" tabindex="0">
      <div class="ad"><b>${E(a.sembol)}</b>${spot ? "" : `<em class="${a.yon === "short" ? "neg" : "pos"}">${a.yon === "short" ? "SHORT" : "LONG"}</em>`}<small>${E(a.trader || "")}</small></div>
      <span class="n r mut2">${a.ts >= bugunBas ? f.saat(a.ts) : a.ts >= bugunBas - 86400 ? "dün" : new Date(a.ts * 1000).toLocaleDateString("tr-TR", { day: "numeric", month: "short" })}</span><span class="n r">${n2(h.yatirilan_usd ?? a.maliyet_usd)}</span><span class="n r">${n2(h.geri_usd)}</span>
      <span class="n r ${rk(a.pnl_usd)}">${ns(a.pnl_usd)}<small class="${rk(a.pnl_usd)}">${f.pct(a.sonuc)}</small></span>
      <span class="neden">${E(a.neden || "")}<small>${f.sure(a.sure)}</small></span></div>`;
  }).join("");
  const kapTab = `<div class="b-h3"><h3>Kapananlar</h3><span>son ${C.length} · ${cw}/${C.length} kârlı · net <span class="${rk(cnet)}">${ns(cnet)}</span></span>
      <span class="sag"><button class="t-btn kucuk" data-git="islemler">Tüm işlemler</button></span></div>
    <div class="b-sat bas k-kap"><span>Token · trader</span><span class="r">Kapanış</span><span class="r">${spot ? "Yatırılan" : "Teminat"}</span><span class="r">Geri alınan</span><span class="r">K/Z</span><span>Çıkış · süre</span></div>
    ${kap || `<div class="bos-satir">Henüz kapanan işlem yok</div>`}`;
  return `<section class="b-taraf" aria-label="${spot ? "Spot" : "Kaldıraç"}">
    <div class="b-bas"><span class="kare" style="background:${renk}"></span><h2>${spot ? "Spot" : "Kaldıraç"}</h2><span class="alt">${spot ? "Solana · büyük alım kopyası" : "Hyperliquid · seçimli kopya"}</span>
      ${T.mod === "gercek" ? `<span class="cip amb">GERÇEK</span>` : ""}${T.durdur ? `<span class="cip kotu">girişler durdu</span>` : ""}
      <button class="t-btn kucuk" data-durdur="${t}" data-deger="${T.durdur ? 0 : 1}" title="Yalnız yeni girişleri keser; açık işlemler kurallarla kapanır">${T.durdur ? "Girişleri aç" : "Yeni girişleri durdur"}</button></div>
    <div class="b-kasa"><div><small>Kasa</small><div class="buyuk">${n2(k.toplam_usd)}<i>$</i></div>
      <div class="alti">${solKasa ? `${n2(k.toplam, 4)} SOL · <span class="${rk(k.kar_zarar_pct)}">${f.pct(k.kar_zarar_pct, 2)} SOL</span>` : `USDC · <span class="${rk(k.kar_zarar_pct)}">${f.pct(k.kar_zarar_pct, 2)}</span>`}</div></div>${bilanco}</div>
    ${egri}${olcuH}${acikTab}${kapTab}
    ${cips.replace('class="b-kural"', 'class="b-kural alt"')}</section>`;   // 28 Kas (kullanıcı): kurallar bölümün ALTINDA; önce grafik ve işlemler
}
function genelSonra() { /* 11 Kas: eğri artık satır içi SVG; ek çizim yok */ }
function istSatiri(t) {
  const x = ST.detay?.[t]; if (!x) return `<div class="ist"><div><small>İşlem</small><b>—</b></div></div>`;
  const kazanma = x.n ? x.kazanan / x.n : null;
  return `<div class="ist">
    <div><small>İşlem</small><b>${x.n}</b></div>
    <div><small>Kazanma</small><b>${f.pct(kazanma, 0).replace("+", "")}</b></div>
    <div><small>Kâr faktörü</small><b class="${x.pf >= 1 ? "pos" : "neg"}">${x.pf != null ? sayi(x.pf, 2) : "—"}</b></div>
    <div><small>Ort. kazanç / kayıp</small><b><span class="pos">${f.pct(x.ort_kazanc)}</span> / <span class="neg">${f.pct(x.ort_kayip)}</span></b></div>
    <div><small>Maks. düşüş</small><b class="neg">${f.pct(x.maks_dusus)}</b></div>
    <div><small>Ort. süre</small><b>${f.sure(x.ort_sure)}</b></div></div>`;
}
function acikTablo(L) {
  if (!L.length) return `<div class="bos-satir">Açık pozisyon yok</div>`;
  const satir = (a) => {
    const spot = a.taraf === "spot", yat = spot ? a.maliyet_usd : a.teminat, yas = a.yas || 0, sinir = 48 * 3600;
    const risk = spot ? (a.x != null ? `stopa ${sayi(Math.max(0, (a.x - spotOlcek()[0]) / (a.x || 1)) * 100, 0)}%` : "—") : (a.liq_uzak != null ? `lik. ${sayi(a.liq_uzak * 100, 0)}%` : "—");
    const oran = Math.min(1, yas / sinir);
    return `<tr tabindex="0" data-poz="${a.id}"><td class="s">${cipTaraf(a.taraf)}</td>
      <td class="s sembol"><b>${E(a.sembol)}</b><small>${E(a.trader || "")}</small></td><td class="s">${spot ? "" : cipYon(a.yon)}</td>
      <td>${f.sure(yas)}</td><td>${f.fiyat(a.giris)}</td><td>${f.fiyat(a.son)}</td><td class="${f.rk(a.yon === "short" ? -a.fiyat_deg : a.fiyat_deg)}">${f.pct(a.fiyat_deg, 2)}</td>
      <td>${f.usd(yat)}</td><td class="${f.rk(a.pnl_usd)}">${f.usd(a.pnl_usd, true)}</td><td class="${f.rk(a.sonuc)}">${f.pct(a.sonuc)}</td>
      <td class="mut2">${risk}</td><td><span class="ilerleme ${oran > 0.85 ? "kotu" : oran > 0.6 ? "uyari" : ""}" title="48 saat süre sınırına ${f.sure(sinir - yas)}"><i style="width:${oran * 100}%"></i></span></td></tr>`;
  };
  const top = L.reduce((s, a) => s + (a.pnl_usd || 0), 0);
  return `<div class="tablo-kap"><table class="t"><thead><tr><th class="s">Taraf</th><th class="s">Varlık · trader</th><th class="s">Yön</th><th>Yaş</th><th>Giriş</th><th>Son</th>
    <th>Fiyat Δ</th><th>Yatırılan</th><th>K/Z</th><th>K/Z %</th><th>Risk</th><th>48 sa</th></tr></thead>
    <tbody>${L.sort((a, b) => (b.pnl_usd || 0) - (a.pnl_usd || 0)).map(satir).join("")}</tbody>
    <tfoot><tr><td class="s" colspan="8">Toplam</td><td class="${f.rk(top)}">${f.usd(top, true)}</td><td colspan="3"></td></tr></tfoot></table></div>`;
}
function kapaliTablo(L) {
  if (!L.length) return `<div class="bos-satir">Henüz kapanan işlem yok</div>`;
  return `<div class="tablo-kap"><table class="t"><thead><tr><th class="s">Kapanış</th><th class="s">Taraf</th><th class="s">Varlık · trader</th><th class="s">Yön</th>
    <th>Süre</th><th>Yatırılan</th><th>K/Z</th><th>K/Z %</th><th class="s">Çıkış nedeni</th></tr></thead><tbody>${L.map((a) => `<tr tabindex="0" data-poz="${a.id}">
    <td class="s">${f.zaman(a.ts)}</td><td class="s">${cipTaraf(a.taraf)}</td><td class="s sembol"><b>${E(a.sembol)}</b><small>${E(a.trader || "")}</small></td>
    <td class="s">${a.taraf === "spot" ? "" : cipYon(a.yon)}</td><td>${f.sure(a.sure)}</td><td>${f.usd(a.maliyet_usd)}</td>
    <td class="${f.rk(a.pnl_usd)}">${f.usd(a.pnl_usd, true)}</td><td class="${f.rk(a.sonuc)}">${f.pct(a.sonuc)}</td><td class="s mut2">${E(a.neden || "")}</td></tr>`).join("")}</tbody></table></div>`;
}
// ------------------------------------------------------------------ SPOT / KALDIRAÇ
function tarafCiz(t) {
  const d = ST.durum, x = ST.detay?.[t]; if (!d) return `<div class="yukleniyor">Veriler yükleniyor…</div>`;
  const T = d[t], spot = t === "spot", A = T.ayrim || {};
  const solKasa = spot && (T.kasa.birim || "SOL") === "SOL";   // spot kasası SOL tutuluyor (birim veriden); USDC'de tutarlar $
  const kural = spot && T.kopya ? `Kural: trader'ın 24 saatteki ilk alımı ≥ ${sayi(T.kopya.min_usd, 0)} $, likidite ≥ ${sayi(T.kopya.min_lik / 1000, 0)} bin $${T.kopya.min_puan ? ` · trader puanı ≥ ${sayi(T.kopya.min_puan, 0)}` : ""}${T.kopya.trend ? ` · token ${sayi(T.kopya.trend_saat || 12, 0)} saattir düşmüyor` : ""} · işlem başı kasanın %${sayi(T.kopya.kasa_pct, 0)}'i`
    : "Kural: son 14 günde kopya getirisi > %1 olan trader'ların altcoin açılışları · 2x · fiyat stopu · trader kapatınca ya da süre dolunca çıkış";
  const kpi = `<div class="kpi">
    <div><small>Kasa</small><b class="amb">${solKasa ? f.sol(T.kasa.toplam) : f.usd(T.kasa.toplam_usd)}</b><span>${solKasa ? f.usd(T.kasa.toplam_usd) : `nakit ${f.usd(T.kasa.nakit)}`}</span></div>
    <div><small>Başlangıçtan</small><b class="${f.rk(T.kasa.kar_zarar_pct)}">${f.pct(T.kasa.kar_zarar_pct, 2)}</b><span>${solKasa ? f.sol(T.kasa.kar_zarar, true) : f.usd(T.kasa.kar_zarar, true)}</span></div>
    ${solKasa ? `<div><small>İşlem kârı / SOL etkisi</small><b class="${f.rk(A.islem_kari_usd)}">${f.usd(A.islem_kari_usd, true)}</b><span>SOL fiyatı: <span class="${f.rk(A.sol_etkisi_usd)}">${f.usd(A.sol_etkisi_usd, true)}</span></span></div>`
      : spot ? `<div><small>Açık işlemlerde</small><b>${f.usd(T.acik_ozet?.deger_usd)}</b><span>açık K/Z <span class="${f.rk(T.acik_ozet?.pnl_usd)}">${f.usd(T.acik_ozet?.pnl_usd, true)}</span></span></div>`
      : `<div><small>Açık teminat</small><b>${f.usd(T.acik_ozet?.ana_usd)}</b><span>açık K/Z <span class="${f.rk(T.acik_ozet?.pnl_usd)}">${f.usd(T.acik_ozet?.pnl_usd, true)}</span></span></div>`}
    <div><small>Kazanma</small><b>${x && x.n ? "%" + sayi(x.kazanan / x.n * 100, 0) : "—"}</b><span>${x ? `${x.kazanan}/${x.n} işlem` : ""}</span></div>
    <div><small>Kâr faktörü</small><b class="${x && x.pf >= 1 ? "pos" : "neg"}">${x && x.pf != null ? sayi(x.pf, 2) : "—"}</b><span>kazanç ${f.usd(x?.kazanc_usd, false, 0)} · kayıp ${f.usd(x?.kayip_usd, false, 0)}</span></div>
    <div><small>Bugün</small><b class="${f.rk(T.bugun?.pnl)}">${solKasa ? f.sol(T.bugun?.pnl || 0, true, 3) : f.usd(T.bugun?.pnl || 0, true)}</b><span>${T.bugun?.n || 0} kapanış · ${T.bugun?.acilan || 0} açılış</span></div></div>`;
  return `<div class="t-bolum">
    <div class="t-baslik"><h1>${spot ? "Spot · Solana" : "Kaldıraç · Hyperliquid"}</h1>${cipTaraf(t)}<span class="cip">${T.mod === "gercek" ? "GERÇEK" : "SİM"}</span>${T.durdur ? `<span class="cip kotu">Yeni girişler durdu</span>` : ""}<button class="t-btn kucuk" data-durdur="${t}" data-deger="${T.durdur ? 0 : 1}" title="Yalnız yeni girişleri keser; açık işlemler kurallarla kapanır">${T.durdur ? "Girişleri aç" : "Yeni girişleri durdur"}</button><p>${kural}</p></div>
    ${kpi}
    <div class="izgara iz-21">
      ${tKart(spot ? `Kasa (${E(T.kasa.birim || "SOL")})` : "Kasa (USD)", `<div class="grafik uzun" data-grafik="${t}"></div>${istSatiri(t)}`, { sinif: spot ? "seri-spot" : "seri-kal", sifir: true,
        ek: secici(`aralik-${t}`, [["24s", "24S"], ["7g", "7G"], ["tum", "Tümü"]], ST.aralik[t]) })}
      <div class="izgara">
        ${tKart("Sonuç dağılımı", `<div class="grafik kisa" data-kova="${t}"></div>`, { sifir: true, ek: "<span>işlem sayısı</span>" })}
        ${tKart("Saate göre K/Z", saatIsi(x?.saatlik || []), { ek: "<span>yerel saat · $</span>" })}
      </div>
    </div>
    <div class="izgara iz-2">
      ${tKart("Günlük K/Z", `<div class="grafik kisa" data-gunluk="${t}"></div>`, { sifir: true, ek: "<span>$</span>" })}
      ${tKart("Çıkış nedenleri", nedenTablo(x?.neden || []), { sifir: true })}
    </div>
    ${tKart(`Açık pozisyonlar · ${T.acik.length}`, acikTablo(T.acik.map((a) => ({ ...a, taraf: t }))), { sifir: true })}
    <div class="izgara iz-2">
      ${tKart("Son işlemler", kapaliTablo((x?.son || T.kapali).map((a) => ({ ...a, taraf: t })).slice(0, 15)), { sifir: true })}
      ${tKart("Trader katkısı", traderTablo(x?.trader || []), { sifir: true, ek: "<span>kasa dönemi</span>" })}
    </div></div>`;
}
function saatIsi(S) {
  if (!S.length) return `<div class="mut">Veri yok</div>`;
  const mx = Math.max(0.01, ...S.map((s) => Math.abs(s.pnl)));
  return `<div style="display:grid;grid-template-columns:repeat(12,1fr);gap:3px">${S.map((s) => {
    const a = Math.min(1, Math.abs(s.pnl) / mx), rk = s.pnl >= 0 ? "60,201,142" : "240,98,94";
    return `<div title="${s.saat}:00 · ${s.n} işlem · ${f.usd(s.pnl, true)}" style="height:34px;border-radius:3px;background:${s.n ? `rgba(${rk},${0.12 + a * 0.6})` : "var(--t-p2)"};display:grid;place-items:center;font:10.5px var(--t-num);color:${s.n ? "var(--t-tx)" : "var(--t-tx3)"}">${s.saat}</div>`;
  }).join("")}</div><div class="lejant" style="margin-top:8px"><span><i style="background:var(--t-pos)"></i>kâr</span><span><i style="background:var(--t-neg)"></i>zarar</span><span>koyuluk = büyüklük</span></div>`;
}
function nedenTablo(L) {
  if (!L.length) return `<div class="bos-satir">Veri yok</div>`;
  return `<div class="tablo-kap"><table class="t"><thead><tr><th class="s">Neden</th><th>İşlem</th><th>Kârlı</th><th>Ort. %</th><th>Toplam</th></tr></thead><tbody>${L.map((n) => `<tr>
    <td class="s">${E(n.ad)}</td><td>${n.n}</td><td>${n.w}</td><td class="${f.rk(n.ort)}">${f.pct(n.ort)}</td><td class="${f.rk(n.pnl)}">${f.usd(n.pnl, true)}</td></tr>`).join("")}</tbody></table></div>`;
}
function traderTablo(L) {
  if (!L.length) return `<div class="bos-satir">Veri yok</div>`;
  const mx = Math.max(0.01, ...L.map((t) => Math.abs(t.pnl)));
  return `<div class="tablo-kap"><table class="t"><thead><tr><th class="s">Trader</th><th>İşlem</th><th>Kârlı</th><th>Ort. %</th><th>Toplam</th></tr></thead><tbody>${L.slice(0, 14).map((t) => `<tr${t.id ? ` data-trader="${t.id}"` : ""}>
    <td class="s">${E(t.ad || "—")}</td><td>${t.n}</td><td>${t.w}</td><td class="${f.rk(t.ort)}">${f.pct(t.ort)}</td>
    <td class="${f.rk(t.pnl)}">${f.usd(t.pnl, true)}<span class="kz-bar" style="width:${Math.abs(t.pnl) / mx * 50}px;background:${t.pnl >= 0 ? "var(--t-pos)" : "var(--t-neg)"}"></span></td></tr>`).join("")}</tbody></table></div>`;
}
function tarafSonra(t) {
  const d = ST.durum, x = ST.detay?.[t]; if (!d) return;
  const T = d[t], spot = t === "spot", css = getComputedStyle(document.documentElement);
  const solKasa = spot && (T.kasa.birim || "SOL") === "SOL";
  const g = document.querySelector(`[data-grafik="${t}"]`);
  if (g) TG.cizgi(g, [{ renk: css.getPropertyValue(spot ? "--t-spot" : "--t-kal").trim(), veri: seriKes(T.seri_tum, ST.aralik[t]) }],
    { ondalik: solKasa ? 3 : 2, birim: solKasa ? "SOL" : "$", taban: T.kasa.yatirilan || (solKasa ? 2 : 200), dusus: true });
  if (!x) return;
  const k = document.querySelector(`[data-kova="${t}"]`);
  if (k && x.kova) {
    const s = x.kova.sinir, et = (i) => (i === 0 ? `<${Math.round(s[0] * 100)}` : i === s.length ? `>${Math.round(s[s.length - 1] * 100)}` : `${Math.round(s[i - 1] * 100)}…${Math.round(s[i] * 100)}`);
    TG.cubuk(k, x.kova.n.map((n, i) => ({ et: et(i), uzun: `sonuç ${et(i)}%`, v: (i <= s.indexOf(0) ? -1 : 1) * n, alt: `${n} işlem` })), { ondalik: 0, birim: "işlem", etiketHer: 1 });
  }
  const gu = document.querySelector(`[data-gunluk="${t}"]`);
  if (gu && x.gunluk) TG.cubuk(gu, x.gunluk.slice(-21).map((g) => ({ et: g.gun.slice(8), uzun: new Date(g.gun).toLocaleDateString("tr-TR", { day: "numeric", month: "long", weekday: "short" }), v: g.pnl, alt: `${g.n} işlem · ${g.w} kârlı` })), { ondalik: 2, birim: "$" });
}

// ------------------------------------------------------------------ İŞLEMLER (defter)
function islemlerCiz() {
  const L = ST.islemler; const F = ST.filtre;
  const ust = `<div class="t-baslik"><h1>İşlem defteri</h1><p>Ana defterdeki bütün işlemler · satıra tıklayınca tam ayrıntı</p><div class="sag">
    ${secici("f-taraf", [["tum", "Tümü"], ["spot", "Spot"], ["kaldirac", "Kaldıraç"]], F.taraf)}
    ${secici("f-durum", [["tum", "Tümü"], ["acik", "Açık"], ["kapali", "Kapalı"]], F.durum)}
    ${secici("f-sonuc", [["tum", "Tümü"], ["kar", "Kârlı"], ["zarar", "Zararlı"]], F.sonuc)}
    ${secici("f-gun", [["7", "7G"], ["14", "14G"], ["30", "30G"]], String(ST.islemGun))}
    <input id="f-ara" type="search" placeholder="Varlık ya da trader ara" value="${E(F.ara)}" style="background:var(--t-p2);border:1px solid var(--t-ln2);border-radius:4px;color:var(--t-tx);padding:5px 9px;font:12.5px var(--t-ui);width:200px"></div></div>`;
  if (!L) return `<div class="t-bolum">${ust}<div class="yukleniyor">İşlemler yükleniyor…</div></div>`;
  let R = L.filter((a) => (F.taraf === "tum" || a.taraf === F.taraf) && (F.durum === "tum" || a.durum === F.durum)
    && (F.sonuc === "tum" || (F.sonuc === "kar" ? (a.pnl_usd || 0) > 0 : (a.pnl_usd || 0) < 0))
    && (!F.ara || `${a.sembol} ${a.trader}`.toLowerCase().includes(F.ara.toLowerCase())));
  const k = ST.sirala.k, yon = ST.sirala.artan ? 1 : -1;
  R = R.sort((a, b) => ((a[k] ?? -Infinity) > (b[k] ?? -Infinity) ? 1 : (a[k] ?? -Infinity) < (b[k] ?? -Infinity) ? -1 : 0) * yon);
  const kap = R.filter((a) => a.durum === "kapali"), w = kap.filter((a) => a.pnl_usd > 0).length, top = R.reduce((s, a) => s + (a.pnl_usd || 0), 0);
  const th = (key, et, s = "") => `<th class="${s} ${k === key ? "sirali" + (ST.sirala.artan ? " artan" : "") : ""}" data-sirala="${key}">${et}</th>`;
  const tablo = !R.length ? `<div class="bos-satir">Bu süzgeçle işlem yok</div>` : `<div class="tablo-kap"><table class="t"><thead><tr>
    ${th("acilis", "Açılış", "s")}${th("taraf", "Taraf", "s")}${th("sembol", "Varlık · trader", "s")}<th class="s">Yön</th>${th("tur", "Tür", "s")}
    <th>Gecikme</th><th>Kayma</th>${th("maliyet_usd", "Yatırılan")}${th("pnl_usd", "K/Z")}${th("sonuc", "K/Z %")}<th>Süre</th><th class="s">Durum / neden</th></tr></thead>
    <tbody>${R.map((a) => `<tr tabindex="0" data-poz="${a.id}"><td class="s">${f.zaman(a.acilis)}</td><td class="s">${cipTaraf(a.taraf)}</td>
      <td class="s sembol"><b>${E(a.sembol)}</b><small>${E(a.trader || "")}</small></td><td class="s">${a.taraf === "spot" ? "" : cipYon(a.yon)}</td>
      <td class="s mut2">${E(a.tur)}</td><td>${a.gecikme != null ? sayi(a.gecikme, 1) + " sn" : "—"}</td><td class="${a.kayma > 0.01 ? "neg" : "mut2"}">${a.kayma != null ? f.pct(a.kayma, 2) : "—"}</td>
      <td>${f.usd(a.maliyet_usd)}</td><td class="${f.rk(a.pnl_usd)}">${f.usd(a.pnl_usd, true)}</td><td class="${f.rk(a.sonuc)}">${f.pct(a.sonuc)}</td>
      <td>${f.sure((a.kapanis || Date.now() / 1000) - a.acilis)}</td><td class="s">${a.durum === "acik" ? '<span class="cip amb">Açık</span>' : `<span class="mut2">${E(a.neden)}</span>`}</td></tr>`).join("")}</tbody>
    <tfoot><tr><td class="s" colspan="8">${R.length} işlem · ${kap.length} kapalı · kazanma ${kap.length ? sayi(w / kap.length * 100, 0) : "—"}%</td>
      <td class="${f.rk(top)}">${f.usd(top, true)}</td><td colspan="3"></td></tr></tfoot></table></div>`;
  return `<div class="t-bolum">${ust}${tKart("İşlemler", tablo, { sifir: true })}</div>`;
}

// ------------------------------------------------------------------ BEKÇİ
function bekciCiz() {
  const B = ST.bekci; const K = B?.kural, S = B?.secim;
  const ust = `<div class="t-baslik"><h1>Bekçi</h1><p>Sistemin kendini denetlemesi: aktif kural hâlâ kârlı mı, kâr nerede kaybediliyor, kaldıraç piyasadan bağımsız mı.
    Para açmaz, kural değiştirmez; bozulunca Telegram'a yazar.</p><div class="sag"><button class="t-btn" id="bekci-yenile">Şimdi hesapla</button></div></div>`;
  if (!K) return `<div class="t-bolum">${ust}<div class="yukleniyor">Henüz karne yok. "Şimdi hesapla" ile oluşturabilirsin (yaklaşık 10 sn).</div></div>`;
  const durumRk = K.durum === "bozuk" ? "neg" : K.durum === "saglam" ? "pos" : "mut";
  const satir = (ad, o, ac = "") => {
    if (!o) return `<div class="olcu-satir"><span>${ad}</span><span class="mut">veri yok</span><span></span><span></span></div>`;
    const v = Math.max(-0.1, Math.min(0.1, o.ort)), sol = v >= 0 ? 50 : 50 + v / 0.1 * 50, gen = Math.abs(v) / 0.1 * 50;
    return `<div class="olcu-satir"><span>${ad}<br><small class="mut">${ac}</small></span><div class="cubuk2"><i style="left:${sol}%;width:${gen}%;background:${o.ort >= 0 ? "var(--t-pos)" : "var(--t-neg)"}"></i></div>
      <b class="num ${f.rk(o.ort)}">${f.pct(o.ort)}</b><span class="num mut2">n${o.n}</span></div>`;
  };
  const kol = K.kol || {}, ky = K.kayip || {};
  return `<div class="t-bolum">${ust}
    <div class="izgara iz-21">
      ${tKart(`Spot kuralı · son ${K.gun} gün`, `<div class="bekci-durum"><span class="buyuk ${durumRk}">${({ saglam: "SAĞLAM", bozuk: "BOZUK", az_veri: "AZ VERİ" })[K.durum]}</span>
        <span class="mut2">${K.sorun?.length ? E(K.sorun.join("; ")) : (K.durum === "az_veri" ? "Karar için yeterli gölge yok." : "Gerçek teklif kolu artıda, son yarı −%3'ün üstünde.")}<br>
        <small class="mut">Hesaplandı ${f.zaman(K.ts)}</small></span></div>
        <div style="margin-top:12px">${satir("Lab (orta fiyat)", kol.ana, "kuralın gölgeleri (süzgeçsiz)")}${satir("Gerçek teklif", kol.kopya, "kendi tutarımızla Jupiter teklifi (süzgeçsiz)")}
        ${satir("Süzgeçten geçen (teklif)", kol.kopya_gecen, `puan ≥ ${K.suzgec?.min_puan ?? 45} · ${K.suzgec?.trend_saat ?? 12} sa trend artı · ${K.suzgec?.acik ? "YÜRÜRLÜKTE" : "yalnız ölçüm"}`)}${satir("Süzgecin elediği (teklif)", kol.kopya_elenen, "masa bunlara girmez")}
        ${satir("Masa gibi · süzgeçli (teklif)", kol.kopya_gecen_masa, "token başına tek açık işlem: masanın görebileceği")}${satir("Masa gibi · süzgeçsiz (teklif)", kol.kopya_masa)}
        ${satir("Süzgeçten geçen (lab)", kol.ana_gecen, "lab girilemeyen koşucuları da sayar: iyimser")}${satir("Süzgecin elediği (lab)", kol.ana_elenen)}
        ${satir("Teklifle girilebilen", kol.ana_kopyali, "lab sonucu")}${satir("Teklifle girilemeyen", kol.ana_kopyasiz, "bant dışı / geç")}
        ${satir("Çoklu balina (lab)", kol.ana_balina2, "30 dk içinde 2. büyük alıcı")}${satir("Çoklu balina (teklif)", kol.kopya_balina2)}
        ${satir("Tek alıcı (teklif)", kol.kopya_tek)}${satir("Dip girişi (−%3 / 5 dk)", kol.dip3, `${K.dip?.girdi || 0} girdi · ${K.dip?.girmedi || 0} gelmedi`)}</div>`)}
      <div class="izgara" style="grid-template-columns:minmax(0,1fr)">
        ${tKart("Kaldıraç seçimli kopya", S && (S.n || S.acik?.n) ? `<div class="bekci-durum"><span class="buyuk ${f.rk(S.ham_ort)}">${f.pct(S.ham_ort, 2)}</span>
          <span class="mut2">işlem başı net (kendi dolumlarımız, ücret ve fonlama dahil; büyüklüğe göre)<br><small class="mut">BTC hareketinden arındırılmış ${f.pct(S.arin_ort, 2)}${S.arin_se ? ` (± ${sayi(S.arin_se * 100, 2)})` : ""} · medyan ${f.pct(S.ham_med, 2)}</small></span></div>
          <div class="ist" style="margin-top:12px;grid-template-columns:repeat(3,1fr);border:1px solid var(--t-ln);border-radius:4px">
            <div><small>Kapanan · ${S.n}</small><b class="${f.rk(S.pnl_usd)}">${f.usd(S.pnl_usd, true)}</b></div>
            <div><small>Açık · ${S.acik?.n ?? 0}</small><b class="${f.rk(S.acik?.pnl_usd)}">${f.usd(S.acik?.pnl_usd ?? 0, true)}</b></div>
            <div><small>Toplam</small><b class="${f.rk(S.toplam_usd ?? S.pnl_usd)}">${f.usd(S.toplam_usd ?? S.pnl_usd, true)}</b></div></div>
          <div style="margin-top:10px">${satir("Long", S.yon?.long?.n ? S.yon.long : null, S.yon?.long?.n ? f.usd(S.yon.long.pnl_usd, true) : "")}${satir("Short", S.yon?.short?.n ? S.yon.short : null, S.yon?.short?.n ? f.usd(S.yon.short.pnl_usd, true) : "")}</div>
          ${S.piyasasiz ? `<p class="mut2" style="margin:10px 0 0">Piyasasız: yön dengeli <b class="num ${f.rk(S.piyasasiz.denge)}">${f.pct(S.piyasasiz.denge, 2)}</b> · BTC'den arındırılmış − 1 std. hata <b class="num ${f.rk(S.piyasasiz.btc_alt)}">${f.pct(S.piyasasiz.btc_alt, 2)}</b> —
            ${S.piyasasiz.gecti ? "<b>geçti</b> (yalnız ölçüm; gerçeğe geçişi engellemez)" : "geçmedi (yalnız ölçüm; gerçeğe geçişi engellemez): " + (S.piyasasiz.sorun || []).join("; ")}</p>` : ""}
          <p class="mut" style="margin:10px 0 0;font-size:12px">Bitiş ölçütü: 7 gün ya da 60 kapanış dolduktan sonra toplam (kapanan + açık) ≤ 0 ise bekçi yeni girişi kendiliğinden kapatır.
            Şu an ${sayi(S.bitis?.gun ?? 0, 1)} gün · ${S.n} kapanış${S.bitis?.dolu ? " · ölçüt doldu" : ""}.</p>` : `<div class="mut">Veri yok</div>`)}
        ${tKart("Giriş kaybı · teklif − lab", ky.n ? `<p class="mut2" style="margin:0 0 8px">Aynı gölgede teklif fiyatı ile lab fiyatı farkı: <b class="num ${f.rk(ky.kural_fiyat)}">${f.pct(ky.kural_fiyat, 2)}</b> (kural işlemleri).
          Asıl fark teklifle girilemeyen işlemlerden geliyor.</p>
          ${Object.entries(ky.gecikme || {}).sort().map(([a, v]) => satir(`Gecikme ${a}`, v)).join("")}
          ${Object.entries(ky.kaynak || {}).sort((a, b) => b[1].n - a[1].n).slice(0, 3).map(([a, v]) => satir(`Kaynak: ${a}`, v)).join("")}` : `<div class="mut">Veri yok</div>`)}
      </div></div></div>`;
}

// ------------------------------------------------------------------ İŞLEM AYRINTISI
async function islemAc(id) {
  const ck = $("#t-cekmece"), ic = ck.querySelector(".ic");
  ck.hidden = false; ic.innerHTML = `<div class="yukleniyor">İşlem #${id} yükleniyor…</div>`;
  let v; try { v = await API.al(`/api/islem/${id}`); } catch (e) { ic.innerHTML = `<div class="yukleniyor neg">Yüklenemedi: ${E(e.message)}</div>`; return; }
  const spot = v.taraf === "spot", o = v.ozet || {}, h = o.h || {}, kapali = v.durum === "kapali";
  const hb = spot ? (h.birim || v.birim || "SOL") : "USD", solB = hb === "SOL";   // spot hesap birimi: işlemin kendi kaydından
  const olcek = Array.isArray(v.olcek) && v.olcek.length === 2 ? v.olcek : spotOlcek();   // 28 Kas: işlemin kendi seviyeleri (cep)
  const pnl = o.pnl_usd, son = kapali ? (v.islemler.filter((i) => i.fiyat).slice(-1)[0]?.fiyat || v.son) : v.son;
  const cells = spot ? [
    ["Giriş fiyatı", f.fiyat(v.giris)], ["Trader fiyatı", f.fiyat(v.trader_fiyat)], [kapali ? "Son satış" : "Şu an", f.fiyat(son)], ["Zirve / dip", `x${sayi(v.zirve || 1, 2)} / x${sayi(v.dip || 1, 2)}`],
    ["Yatırılan", f.hb(h.yatirilan_sol, hb, false, 4)], ["Geri alınan", f.hb(h.geri_sol, hb, false, 4)], ["Ücret + kira", f.hb((h.ucret_sol || 0) + (h.kira_sol || 0), hb, false, 5, 3)], ["Gecikme / kayma", `${sayi(v.gecikme_sn || 0, 1)} sn / ${f.pct(v.kayma_pct, 2)}`],
  ] : [
    ["Giriş fiyatı", f.fiyat(v.giris)], ["Trader fiyatı", f.fiyat(v.trader_fiyat)], [kapali ? "Çıkış" : "Şu an", f.fiyat(son)], ["Kaldıraç", `${sayi(v.kaldirac || 1, 0)}x`],
    ["Teminat", f.usd(h.yatirilan_usd ?? o.teminat)], ["Likidasyon", v.likidasyon ? f.fiyat(v.likidasyon) : "—"], ["Ücret + fonlama", f.usd((v.ucret || 0) + (v.funding || 0), false, 3)], ["Zirve getirisi", f.pct(v.durum_json?.z, 1)],
  ];
  const zc = [];
  if (v.sinyal) zc.push(["sinyal", v.sinyal.ts, `${E(v.trader.ad)} ${spot ? "aldı" : `${v.yon} açtı`}`, `${v.sinyal.kaynak || ""}${v.kural_tr ? " · " + E(v.kural_tr) : ""}`, f.usd(v.sinyal.usd, false, 0)]);
  for (const i of v.islemler) zc.push([GIRIS_TUR.has(i.tur) ? "giris" : "satis", i.ts, `${i.tur_tr[0].toUpperCase() + i.tur_tr.slice(1)}${i.neden_tr ? " · " + E(i.neden_tr) : ""}`,
    i.trader_satis ? `trader pozisyonunun %${sayi((i.trader_satis.oran || 0) * 100, 0)}'ını sattı (${f.usd(i.trader_satis.usd, false, 0)})` : (i.x ? `x${sayi(i.x, 3)}` : ""), i.fiyat ? f.fiyat(i.fiyat) : ""]);
  if (kapali) zc.push(["kapanis", v.kapanis_ts, `Kapandı · ${E(v.neden || "")}`, f.sure(v.kapanis_ts - v.acilis_ts), `<span class="${f.rk(pnl)}">${f.usd(pnl, true)}</span>`]);
  const muh = Object.entries(h).filter(([, x]) => typeof x === "number").map(([k2, x]) => `<div><small>${E((solB || !spot ? k2 : k2.replace(/_sol$/, `_${hb.toLowerCase()}`)).replaceAll("_", " "))}</small><b>${sayi(x, k2.endsWith("sol") ? (solB ? 5 : 3) : k2.includes("pct") || k2.includes("pay") ? 4 : 2)}</b></div>`).join("");
  const bag = spot ? `<a href="https://dexscreener.com/solana/${v.varlik}" target="_blank" rel="noopener">DexScreener</a><a href="https://solscan.io/token/${v.varlik}" target="_blank" rel="noopener">Solscan</a>${v.trader.kimlik ? `<a href="https://solscan.io/account/${v.trader.kimlik}" target="_blank" rel="noopener">Trader cüzdanı</a>` : ""}`
    : `<a href="https://app.hyperliquid.xyz/trade/${v.varlik}" target="_blank" rel="noopener">Hyperliquid</a>${v.trader.kimlik ? `<a href="https://hypurrscan.io/address/${v.trader.kimlik}" target="_blank" rel="noopener">Trader hesabı</a>` : ""}`;
  ic.innerHTML = `<div class="ck-bas"><div><h1>${E(v.sembol)} ${cipTaraf(v.taraf)} ${spot ? "" : cipYon(v.yon)} <span class="cip ${kapali ? "" : "amb"}">${kapali ? "Kapalı" : "Açık"}</span></h1>
      <div class="alt">#${v.id} · ${E(v.trader.ad)} · açılış ${f.zaman(v.acilis_ts)} · ${f.sure((v.kapanis_ts || Date.now() / 1000) - v.acilis_ts)}</div></div>
      <div class="sonuc"><b class="${f.rk(pnl)}">${f.usd(pnl, true)}</b><span class="${f.rk(o.sonuc)}">${f.pct(o.sonuc, 2)}</span> <button class="t-btn kucuk" id="ck-kapat" style="margin-left:8px">Kapat · Esc</button></div></div>
    <div class="ck-govde">
      <div class="ck-ozet">${cells.map(([a, b]) => `<div><small>${a}</small><b>${b}</b></div>`).join("")}</div>
      ${tKart("Fiyat yolu", `<div class="grafik ck-g" id="ck-grafik"></div><div class="lejant">
        <span><i style="background:var(--t-tx2)"></i>trader</span><span><i style="background:var(--t-amb)"></i>giriş</span><span><i style="background:var(--t-pos)"></i>satış</span>
        ${spot ? `<span><i style="background:var(--t-neg)"></i>stop −%${sayi(100 * (1 - olcek[0]), 0)}</span><span><i style="background:var(--t-pos)"></i>ana para ${sayi(olcek[1], 1)}x</span>` : `<span><i style="background:var(--t-neg)"></i>likidasyon</span>`}
        <span class="sag">sağ eksen: girişe göre %</span></div>`, { sifir: true })}
      <div class="izgara iz-2">
        ${tKart("Hikâye", `<div class="zaman-cizgi">${zc.map(([s, ts, m, alt, d2]) => `<div class="z ${s}"><time>${f.zaman(ts)}</time><span class="nok"></span><div class="metin">${m}<small>${alt || ""}</small></div><div class="deger">${d2 || ""}</div></div>`).join("")}</div>`)}
        ${tKart("Açıklama", `<div class="ck-aciklama">${v.aciklama.map((p) => `<p>${E(p)}</p>`).join("")}</div>`)}
      </div>
      ${tKart("Muhasebe", `<div class="ck-ozet" style="border:0">${muh}</div>`, { sifir: true })}
      <div class="baglantilar">${bag}${v.trader.id ? `<a href="#" data-trader="${v.trader.id}">Trader karnesi</a>` : ""}</div>
    </div>`;
  $("#ck-kapat").onclick = () => islemKapat();
  const css = getComputedStyle(document.documentElement), c = (k2) => css.getPropertyValue(k2).trim();
  const isaret = [];
  if (v.sinyal && v.sinyal.fiyat_usd) isaret.push({ ts: v.sinyal.ts, fiyat: v.sinyal.fiyat_usd, tur: "sinyal", et: "Trader" });
  isaret.push({ ts: v.acilis_ts, fiyat: v.giris, tur: "giris", et: "Giriş" });
  for (const i of v.islemler) if (i.fiyat && !GIRIS_TUR.has(i.tur)) isaret.push({ ts: i.ts, fiyat: i.fiyat, tur: "satis", et: "Satış" });
  // 19 Kas (dış inceleme): stop 0,7 / 1,5x sabit kodluydu (canlı kural −%40); canlı kuraldan (durum.kural_ozet olcek)
  const [stopX, anaX] = olcek;
  const sev = spot ? [{ fiyat: v.giris, renk: c("--t-amb"), et: "giriş", kesik: true }, { fiyat: v.giris * stopX, renk: c("--t-neg"), et: "stop", kesik: true, goster: false },
    { fiyat: v.giris * anaX, renk: c("--t-pos"), et: `${sayi(anaX, 1)}x`, kesik: true, goster: false }]
    : [{ fiyat: v.giris, renk: c("--t-amb"), et: "giriş", kesik: true }].concat(v.likidasyon ? [{ fiyat: v.likidasyon, renk: c("--t-neg"), et: "likidasyon", kesik: true, goster: false }] : []);
  TG.mum($("#ck-grafik"), v.mum || [], isaret, sev, { giris: v.giris, cizgi: true, yuzde: true, yon: spot || v.yon !== "short" ? 1 : -1 });   // 19 Kas (kullanıcı): iki masa da çizgi
}
function islemKapat() { $("#t-cekmece").hidden = true; $("#t-cekmece .ic").innerHTML = ""; }

// ------------------------------------------------------------------ sağ ray: akış + kadro
const AKIS_TUR = { acilis: "Alım", kapanis: "Kapanış", kismi: "Kısmi satış", uyari: "Uyarı", atla: "Atlandı", kadro: "Kadro", karar: "Karar", sistem: "Sistem", cekim: "Çekim" };
function akisCiz() {
  const L = (ST.akis?.olay || []).filter((o) => ST.akisSuz === "tum" || (ST.akisSuz === "islem" ? ["acilis", "kapanis", "kismi"].includes(o.tur) : ["uyari", "sistem"].includes(o.tur)));
  $("#t-akis").innerHTML = L.length ? L.slice(0, 80).map((o) => {
    let poz = null; try { poz = JSON.parse(o.veri || "{}").pozisyon; } catch { /* */ }
    return `<div class="akis-o ${o.tur}" ${poz ? `data-poz="${poz}" tabindex="0"` : ""}><time>${f.saat(o.ts)}</time><div class="m">${E(o.metin)}</div>
      <span class="tur">${AKIS_TUR[o.tur] || o.tur}${o.taraf ? " · " + (o.taraf === "spot" ? "spot" : "kaldıraç") : ""}</span></div>`;
  }).join("") : `<div class="bos-satir">Akış boş</div>`;
}
// ------------------------------------------------------------------ ölçüm sayfası (15 Kas): süren ölçümler tek yerde, /api/olcum
const OLC_RK = { arti: "iyi", eksi: "kotu", kirilgan: "uyari", belirsiz: "amb", az: "amb", hazir: "iyi" };
const olcCip = (h) => (h ? `<span class="cip ${OLC_RK[h.kod] || "amb"}">${E(h.metin)}</span>` : "");
const olcAralik = (ga) => (ga ? `${f.pct(ga[0])} … ${f.pct(ga[1])}` : "—");
function olcTablo(S, puan = false) {
  // puan: eşli fark satırları (yüzde değil puan farkı; kazanma oranı anlamsız)
  const satir = (o) => `<tr style="cursor:default"><td class="s">${E(o.ad)}${o.acik ? `<br><small class="mut2">${E(o.acik)}</small>` : ""}</td>` + (!o.n
    ? `<td>0</td><td class="mut" colspan="${puan ? 4 : 6}" style="text-align:left">henüz veri yok</td>`
    : `<td>${o.n}</td><td class="${f.rk(o.ort)}"><b>${f.pct(o.ort)}</b></td><td>${olcAralik(o.ga)}</td>` + (puan ? "" : `<td class="${f.rk(o.med)}">${f.pct(o.med)}</td><td>%${Math.round(o.w * 100)}</td>`)
      + `<td><span class="${f.rk(o.y1)}">${f.pct(o.y1)}</span> / <span class="${f.rk(o.y2)}">${f.pct(o.y2)}</span></td><td class="${f.rk(o.h3)}">${f.pct(o.h3)}</td>`) + "</tr>";
  return `<div class="tablo-kap"><table class="t"><thead><tr><th class="s">${puan ? "Eşli fark (aynı gölgede)" : "Kol"}</th><th>n</th><th>${puan ? "Fark" : "Ort."}</th><th>%95 aralık</th>${puan ? "" : "<th>Medyan</th><th>Kârlı</th>"}
    <th>1. / 2. yarı</th><th>En iyi 3 hariç</th></tr></thead><tbody>${S.map(satir).join("")}</tbody></table></div>`;
}
function olcumCiz() {
  const O = ST.olcum;
  const ust = `<div class="t-baslik"><h1>Ölçüm</h1><p>Süren ölçümlerin son hâli. Yalnız ölçer: kural değiştirmez, para açmaz. Kural büyüklüğündeki lab gölgeleri (alım ≥ 3.000 $, likidite ≥ 30 bin $);
    aralıklar token kümelidir. Bir farkın kurala dönüşmesi için en az 60 eşli gölge, sıfırı dışlayan aralık, iki yarıda ve en iyi 3 hariç aynı yön gerekir.</p>
    <div class="sag">${O ? `<span class="mut2">${f.zaman(O.ts)} · ${sayi(O.sure, 0)} sn</span>` : ""}<button class="t-btn" id="olcum-yenile">Yeniden hesapla</button></div></div>`;
  if (!O) return `<div class="t-bolum">${ust}<div class="yukleniyor">Hesaplanıyor (yaklaşık 30 sn)…</div></div>`;
  const hata = (b) => `<div class="bos-satir">Bu bölüm hesaplanamadı: ${E(b.hata)}</div>`;
  const not = (m) => `<p class="mut2" style="margin:12px 0 0;max-width:110ch">${m}</p>`;
  // kanıt kapısı
  const R = O.risk || {}, DZ = { pilot: "Pilot", zayif: "Zayıf", aday: "Aday", kanit: "Kanıtlı", kanitli: "Kanıtlı" };
  const kanit = ["spot", "kaldirac"].map((t) => { const d = R[t]; if (!d) return "";
    return `<div class="olcu-satir"><span>${t === "spot" ? "Spot" : "Kaldıraç"}<br><small class="mut">${d.n} kapanan kopya işlem</small></span>
      <span><span class="cip ${(d.duzey === "kanit" || d.duzey === "kanitli") ? "iyi" : d.duzey === "zayif" ? "kotu" : "amb"}">${DZ[d.duzey] || E(d.duzey)}</span> <span class="mut2">aralık ${olcAralik(d.ga)}${d.dusus_etkin ? " · düşüş freni devrede" : ""}</span></span>
      <b class="num ${f.rk(d.ort)}">${f.pct(d.ort)}</b><span class="num">boy ×${sayi(d.carpan, 2)}</span></div>`; }).join("");
  // dip
  const D = O.dip || {}, K = O.kontrol || {}, Q = O.kadro || {}, S = O.stop || {};
  const dipIc = D.hata ? hata(D) : olcTablo(D.esli, true) + `<div style="height:20px"></div>` + olcTablo(D.kollar)
    + not(`${D.golge} gölge, ${D.token} token (${f.zaman(D.bas)} – ${f.zaman(D.son)}): ${D.cekilen} tanesi 5 dk içinde %3 geri çekildi, ${D.cekilmeyen} tanesi çekilmedi.`
      + (D.dqf ? ` Dipte alınan gerçek teklif, okunan dip fiyatından medyan <b class="${D.dqf.med > 0.02 ? "neg" : "pos"}">${f.pct(D.dqf.med)}</b> pahalı (n${D.dqf.n}); ölçüt: %2'yi aşarsa okunan fiyatlı dip3 sonucu satın alınamaz sayılır.` : " Henüz dipte gerçek teklif yok.")
      + (Object.keys(D.karar || {}).length ? ` dipq kararları: ${Object.entries(D.karar).map(([k, v]) => `${E(k)} ${v}`).join(", ")}.` : ""));
  // kontrol
  const hucre = (o) => (o && o.n ? `<td class="${f.rk(o.ort)}"><b>${f.pct(o.ort)}</b> <span class="mut2">n${o.n}</span></td><td>${olcAralik(o.ga)}</td>` : `<td class="mut">—</td><td></td>`);
  const kontrolIc = K.hata ? hata(K) : `<div class="tablo-kap"><table class="t"><thead><tr><th class="s">Girişten sonra</th><th>İzlenen trader</th><th>%95 aralık</th><th>Listede olmayan</th><th>%95 aralık</th><th>Fark</th></tr></thead><tbody>
    ${(K.ufuk || []).map((u) => `<tr style="cursor:default"><td class="s">${E(u.ad)}</td>${hucre(u.izlenen)}${hucre(u.kontrol)}<td>${u.fark ? `<b class="${f.rk(u.fark.ort)}">${f.pct(u.fark.ort)}</b> <span class="mut2">${olcAralik(u.fark.ga)}</span>` : `<span class="mut">veri az</span>`}</td></tr>`).join("")}</tbody></table></div>`
    + not(`İzlenen ${K.izlenen} gölge / ${K.izlenen_token} token, listede olmayan ${K.kontrol} gölge / ${K.kontrol_token} token${K.bas ? ` (${f.zaman(K.bas)} tarihinden beri)` : ""}. Getiri giriş fiyatına göre, maliyetsiz ve çıkış kuralından bağımsızdır.
      Fark sıfırdan ayrılmazsa trader seçimi bir üstünlük getirmiyor demektir.`);
  const kadroIc = Q.hata ? hata(Q) : olcTablo(Q.satir || [])
    + not(`Trader'ın sinyal anındaki durumu geçiş kayıtlarından kurulur (gelecekten bilgi yok). Şu an: oda ${Q.simdi?.oda ?? 0}, deneme ${Q.simdi?.deneme ?? 0}, aday ${Q.simdi?.aday ?? 0}.
      Okunan fiyat satırı satın alınamayan fiyattır; karar için gerçek teklif satırlarına bakılır.`);
  const stopIc = S.hata ? hata(S) : olcTablo(S.esli || [], true)
    + not(`Ana kural ${f.zaman(S.degisim_ts)} tarihinde stop −%30'dan −%40'a geçti; eski −%30 lab'da ölçülmeye devam ediyor. Artı fark = geniş stop daha iyi. ${S.golge} gölge, ${S.masa} tanesi masanın girdiği kümede.`);
  return `<div class="t-bolum">${ust}
    ${tKart("Kanıt kapısı", kanit || `<div class="bos-satir">Kanıt kapısı kapalı</div>`, { ek: `<span class="mut2">işlem boyunu belirler</span>` })}
    ${tKart("Dip girişi: sinyal anında girmek mi, geri çekilmeyi beklemek mi", dipIc, { ek: olcCip(D.hukum) })}
    ${tKart("Kontrol grubu: izlediğimiz trader'lar listede olmayanlardan iyi mi", kontrolIc, { ek: olcCip(K.hukum) })}
    ${tKart("Kadro: oda ve deneme trader'ları ötekilerden iyi mi", kadroIc)}
    ${tKart("Stop: −%40 mı, −%30 mu", stopIc, { ek: olcCip(S.hukum) })}
  </div>`;
}
async function olcumYukle(yenile = false) {
  try { ST.olcum = await API.al(`/api/olcum${yenile ? "?yenile=1" : ""}`, 120); if (ST.sekme === "olcum") ciz(true); } catch { /* */ }
}

function digerCiz() {
  return `<div class="t-bolum"><div class="t-baslik"><h1>Diğer sayfalar</h1></div>${tKart("Sayfalar", DIGER.map(([k, ad, acik]) =>
    `<div style="display:flex;gap:12px;align-items:baseline;padding:8px 0;border-bottom:1px solid var(--t-ln)"><button class="t-btn" data-git="${k}" style="min-width:150px">${E(ad)}</button><span class="mut2">${E(acik)}</span></div>`).join(""))}</div>`;
}

// ------------------------------------------------------------------ klasik oda sayfaları
async function klasikCiz(kod) {
  const ana = $("#t-ana");
  // 19 Kas (dış inceleme): 10 sn'lik yenileme yazılan cüzdan adresini siliyordu -> sayfada bir girdi odaktayken yenilenmez
  const odak = document.activeElement;
  if (odak && ana.contains(odak) && ["INPUT", "TEXTAREA", "SELECT"].includes(odak.tagName)) return;
  try {
    const v = await API.al(`/api/oda/${kod}`); const fn = ODALAR[kod];
    const html = fn ? await fn(v) : `<div class="mut">Bu sayfa yok</div>`;
    if (ST.sekme !== kod) return;
    const sc = ana.scrollTop;
    ana.innerHTML = `<div class="t-bolum"><div class="t-baslik"><h1>${E(ODA_AD[kod] || kod)}</h1></div><div class="klasik">${html}</div></div>`;
    ana.scrollTop = sc;
  } catch (e) { ana.innerHTML = `<div class="yukleniyor neg">Sayfa yüklenemedi: ${E(e.message)}</div>`; }
}

// ------------------------------------------------------------------ yönlendirme ve döngüler
const Uygulama = {
  modal(html) { $("#modal-icerik").innerHTML = html; $("#modal").hidden = false; },
  modalKapat() { $("#modal").hidden = true; },
};
window.Uygulama = Uygulama;
function navCiz() {
  $("#t-nav").innerHTML = MENU.map(([t, k, ad]) => `<button data-sekme="${k}" ${ST.sekme === k || (k === "diger" && DIGER.some(([d]) => d === ST.sekme)) ? 'aria-current="page"' : ""}><kbd>${t}</kbd>${ad}</button>`).join("");
}
function git(k) {
  ST.sekme = k; try { sessionStorage.setItem("etre_sekme", k); } catch { /* */ }
  navCiz(); $("#t-ana").scrollTop = 0; ciz(true);
  if (k === "islemler") islemlerYukle();
  if (k === "bekci" && !ST.bekci) bekciYukle();
  if (k === "olcum") olcumYukle();
}
function ciz(zorla = false) {
  const ana = $("#t-ana"), k = ST.sekme;
  if (KLASIK.has(k)) return klasikCiz(k);
  const aktif = document.activeElement, odak = aktif && aktif.id;
  const sc = ana.scrollTop;
  const html = k === "genel" ? genelCiz() : k === "spot" ? tarafCiz("spot") : k === "kaldirac" ? tarafCiz("kaldirac") : k === "islemler" ? islemlerCiz() : k === "bekci" ? bekciCiz() : k === "olcum" ? olcumCiz() : k === "diger" ? digerCiz() : genelCiz();
  if (!zorla && ana.dataset.son === html) return;
  ana.dataset.son = html; ana.innerHTML = html; ana.scrollTop = sc;
  if (odak === "f-ara") { const i = $("#f-ara"); if (i) { i.focus(); i.setSelectionRange(i.value.length, i.value.length); } }
  if (k === "genel") genelSonra(); else if (k === "spot" || k === "kaldirac") tarafSonra(k);
}
async function durumYukle() {
  const t0 = performance.now();
  try {
    // 19 Kas (dış inceleme): sunucunun desteklediği seri deltası kullanılmıyordu (4 sn'de bir ~70 KB tam seri). Eldeki serinin
    // son damgası gönderilir; sunucu aynıysa seriyi göndermez, eldeki korunur.
    const ss = (t) => { const s = ST.durum?.[t]?.seri_tum; return s?.length ? s[s.length - 1][0] : 0; };
    const gs = ST.durum?.genel?.seri, gts = gs?.length ? gs[gs.length - 1][0] : 0;
    const v = await API.al(`/api/durum?seri=${ss("spot")},${ss("kaldirac")},${gts}`);
    for (const t of ["spot", "kaldirac"]) if (v[t] && !v[t].seri_tum && ST.durum?.[t]?.seri_tum) v[t].seri_tum = ST.durum[t].seri_tum;
    if (v.genel && !v.genel.seri && gs) v.genel.seri = gs;          // 20 Kas: toplam kasa serisi değişmediyse eldeki
    ST.durum = v; Canli.son = v;
    modDugmesi(v);
    const ms = Math.round(performance.now() - t0), su = v.sol_usd || 0;
    $("#g-sol").textContent = su ? `${sayi(su, 2)} $` : "—";
    // spot bugün K/Z hesap birimindedir: SOL kasada SOL fiyatıyla, USDC kasada 1 ile $'a çevrilir (birim veriden)
    const bugun = (v.spot.bugun?.pnl || 0) * ((v.spot.kasa?.birim || "SOL") === "SOL" ? su : 1) + (v.kaldirac.bugun?.pnl || 0);
    $("#g-bugun").textContent = f.usd(bugun, true); $("#g-bugun").className = f.rk(bugun);
    $("#g-motor").innerHTML = `<span class="t-isik iyi"></span>${ms} ms`;
    $("#g-mod").textContent = `${v.spot.mod === "gercek" ? "GERÇEK" : "SİM"} · ${v.kaldirac.mod === "gercek" ? "GERÇEK" : "SİM"}`;
    document.title = `etre · S ${f.pct(v.spot.kasa.kar_zarar_pct)} · K ${f.pct(v.kaldirac.kasa.kar_zarar_pct)}`;
    if (!["islemler", "bekci"].includes(ST.sekme) && !KLASIK.has(ST.sekme)) ciz();
  } catch { $("#g-motor").innerHTML = `<span class="t-isik kotu"></span>bağlantı yok`; }
}
async function detayYukle() { try { ST.detay = await API.al("/api/detay"); if (["genel", "spot", "kaldirac"].includes(ST.sekme)) ciz(); } catch { /* */ } }
async function islemlerYukle() { try { ST.islemler = await API.al(`/api/islemler?gun=${ST.islemGun}`); if (ST.sekme === "islemler") ciz(true); } catch { /* */ } }
async function bekciYukle(yenile = false) {
  try {
    ST.bekci = await API.al(`/api/bekci${yenile ? "?yenile=1" : ""}`, yenile ? 90 : 20);
    const K = ST.bekci?.kural, el = $("#g-bekci");
    el.innerHTML = K ? `<span class="t-isik ${K.durum === "bozuk" ? "kotu" : K.durum === "saglam" ? "iyi" : "uyari"}"></span>${({ saglam: "Sağlam", bozuk: "Bozuk", az_veri: "Az veri" })[K.durum]}` : "—";
    if (ST.sekme === "bekci" || ST.sekme === "genel") ciz(true);
  } catch { /* */ }
}
async function akisYukle() { try { ST.akis = await API.al("/api/akis"); akisCiz(); } catch { /* */ } }
function saatCiz() { $("#g-saat").textContent = new Date().toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" }); }
function dongu(fn, ms) { let m = false; setInterval(async () => { if (m || Gorunurluk.gizli()) return; m = true; try { await fn(); } finally { m = false; } }, ms); }
let imza = null;
async function surumKontrol() {
  try { const s = await API.al("/api/surum"); if (!s.hazir) return; if (imza === null) { imza = s.imza; return; }
    if (s.imza !== imza && $("#modal").hidden && $("#t-cekmece").hidden && !["INPUT", "SELECT"].includes(document.activeElement?.tagName)) location.reload(); } catch { /* */ }
}
// 11 Kas: anahtar yedeği — anahtar numaralı 4'lü parçalarla bir kez gösterilir, sonra rastgele 3 parça sorulur
let YEDEK = null;
async function yedekBaslat(taraf) {
  const onay = prompt(`${taraf === "spot" ? "Spot" : "Kaldıraç"} cüzdanının ÖZEL ANAHTARI ekranda gösterilecek. Bu anahtar cüzdandaki bütün paraya erişim verir.\nYanında kimse yokken devam et. Göstermek için ONAYLIYORUM yaz:`) || "";
  if (!onay) return;
  let v; try { v = await API.gonder("/api/yedek/goster", { taraf, onay }); } catch (err) { return tost("Gösterilemedi: " + err.message); }
  // 19 Kas: Telegram açıksa anahtar yalnız Telegram'a gelen 6 haneli kodla gösterilir
  if (v && v.kod_gerekli) {
    const kod = (prompt("Telegram'a gönderilen 6 haneli kodu girin (5 dk geçerli):") || "").trim();
    if (!kod) return;
    try { v = await API.gonder("/api/yedek/goster", { taraf, onay, kod }); } catch (err) { return tost("Gösterilemedi: " + err.message); }
  }
  if (!v || !v.ok) return tost((v && v.hata) || "Gösterilemedi");
  YEDEK = { taraf, jeton: v.jeton, sorular: v.sorular };
  Uygulama.modal(`<h2 style="margin:0 0 4px;font:600 20px var(--t-ui);letter-spacing:-.02em">Anahtar yedeği · ${taraf === "spot" ? "Spot" : "Kaldıraç"}</h2>
    <p class="mut2" style="margin:0 0 4px">${E(v.bicim)}</p>
    <p class="mut2" style="margin:0 0 16px">Cüzdan <span class="num">${E(v.adres)}</span></p>
    <p style="margin:0 0 12px;font-size:13.5px"><b>Kâğıda yaz.</b> Fotoğraf ya da ekran görüntüsü alma, kimseyle paylaşma, internete yükleme.
      Parçaları sırasıyla, boşluksuz birleştir${v.on_ek ? ` (başına <span class="num">${v.on_ek}</span> ekle)` : ""}.</p>
    <div style="display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;margin-bottom:18px">${v.parcalar.map((x, i) => `<div style="border:1px solid var(--t-ln2);border-radius:6px;padding:8px 10px">
      <small style="display:block;font:11px var(--t-num);color:var(--t-tx3)">${i + 1}</small><b style="font:500 16px var(--t-num);letter-spacing:.04em">${E(x)}</b></div>`).join("")}</div>
    <div style="display:flex;gap:8px"><button class="t-btn ana" data-yedek-dogrula="${taraf}">Yazdım, doğrula</button><button class="t-btn" onclick="Uygulama.modalKapat()">Vazgeç</button></div>`);
}
function yedekDogrula(taraf) {
  if (!YEDEK || YEDEK.taraf !== taraf) return tost("Önce anahtarı göster");
  Uygulama.modal(`<h2 style="margin:0 0 6px;font:600 20px var(--t-ui);letter-spacing:-.02em">Yedeği doğrula</h2>
    <p class="mut2" style="margin:0 0 16px">Kâğıda yazdığın anahtardan istenen 3 parçayı gir (her biri 4 karakter, büyük/küçük harf önemli).</p>
    <form id="yedek-form" style="display:grid;gap:12px;margin-bottom:18px">${YEDEK.sorular.map((n, i) => `<label style="display:grid;gap:4px;font-size:13px">${n}. parça
      <input name="p${i}" autocomplete="off" spellcheck="false" maxlength="4" required style="font:500 16px var(--t-num);letter-spacing:.06em;border:1px solid #D4D4D4;border-radius:6px;padding:8px 10px;width:160px"></label>`).join("")}
      <div style="display:flex;gap:8px"><button class="t-btn ana" type="submit">Doğrula</button><button class="t-btn" type="button" onclick="Uygulama.modalKapat()">Vazgeç</button></div></form>`);
  $("#yedek-form").onsubmit = async (ev) => {
    ev.preventDefault();
    const fd = new FormData(ev.target), cevaplar = YEDEK.sorular.map((_, i) => String(fd.get(`p${i}`) || "").trim());
    let r; try { r = await API.gonder("/api/yedek/dogrula", { taraf, jeton: YEDEK.jeton, cevaplar }); } catch (err) { r = { ok: false, hata: err.message }; }
    YEDEK = null;
    if (r && r.ok) { tost("Yedek doğrulandı"); return gercekSihirbaz(); }
    tost((r && r.hata) || "Doğrulanamadı"); Uygulama.modalKapat();
  };
}
// 19 Kas (kullanıcı): gerçek moddayken üst çubukta hâlâ "Gerçeğe geç" yazıyordu -> canlı moda göre metin
function modDugmesi(d) {
  const b = $("#b-gercek"); if (!b || !d) return;
  const sg = d.spot?.mod === "gercek", kg = d.kaldirac?.mod === "gercek";
  const metin = sg && kg ? "● Gerçek para" : sg ? "● Spot gerçek · kaldıraç sim" : kg ? "● Kaldıraç gerçek · spot sim" : "Gerçeğe geç";
  if (b.textContent !== metin) b.textContent = metin;
  b.classList.toggle("ana", !(sg || kg));
  b.title = sg || kg ? "Mod yönetimi: anahtar yedeği, simülasyona dönüş" : "Gerçeğe geçiş sihirbazı";
}
async function gercekSihirbaz() {
  const d = await API.gonder("/api/gercek/durum", {});
  const blok = (ad, t, x) => `<section class="t-kart" style="margin-bottom:12px"><header><h2>${ad} · şu an ${x.mod === "gercek" ? "GERÇEK" : "SİM"}</h2></header><div class="ic">
    <p class="mut2">Cüzdan <span class="num">${E(x.cuzdan || "—")}</span></p>
    ${x.kontroller.map((k) => `<div><span class="${k.ok ? "pos" : "neg"}">${k.ok ? "✓" : "✗"}</span> ${E(k.ad)} ${k.deger != null && typeof k.deger !== "object" ? `<span class="mut">(${E(typeof k.deger === "number" ? sayi(k.deger, 4) : k.deger)})</span>` : ""}</div>`).join("")}
    ${x.yatirma_notu ? `<p class="mut">${E(x.yatirma_notu)}</p>` : ""}
    <div style="display:flex;gap:6px;margin-top:10px;flex-wrap:wrap"><button class="t-btn" data-yedek="${t}">Anahtarı yedekle</button>${t === "kaldirac" && (x.spot_usdc || 0) >= 0.01 ? `<button class="t-btn" data-gadim="kaldirac_aktar">Spot USDC'yi vadeliye aktar (${sayi(x.spot_usdc, 2)} USDC)</button>` : ""}<button class="t-btn" data-gadim="${t}_deneme">Deneme alım-satımı (gerçek, küçük)</button>
      ${x.mod === "gercek" ? `<span class="cip amb" style="align-self:center">✓ Gerçek parada</span>`
        : `<button class="t-btn ana" data-gadim="${t}_gec" ${x.hazir ? "" : "disabled"}>Gerçeğe geç</button>`}
      ${x.mod === "gercek" ? `<button class="t-btn" data-gadim="sim_don" data-taraf="${t}">Simülasyona dön</button>` : ""}</div></div></section>`;
  const ikisi = d.spot.mod === "gercek" && d.kaldirac.mod === "gercek";
  Uygulama.modal(`<h2 style="margin:0 0 6px;font:600 18px var(--t-ui)">${ikisi ? "Mod yönetimi · iki masa gerçek parada" : "Gerçeğe geçiş"}</h2><p class="mut2">${ikisi
    ? "İki masa da gerçek parayla çalışıyor. Buradan anahtar yedeği alabilir ya da bir masayı simülasyona döndürebilirsin."
    : 'Her taraf ayrı geçer. Önce cüzdana para yatır, küçük deneme alım-satımı yap; kontroller yeşilse "Gerçeğe geç".'}
    Gerçek para adımlarında onay sorulur.</p>${blok("Spot", "spot", d.spot)}${blok("Kaldıraç", "kaldirac", d.kaldirac)}<button class="t-btn" onclick="Uygulama.modalKapat()">Kapat</button>`);
}

async function baslat() {
  try { ST.sekme = sessionStorage.getItem("etre_sekme") || "genel"; } catch { /* */ }
  // 12 Kas: dar ekranda olay akışı içeriğin üstüne açılan çekmece; varsayılan kapalı
  if (matchMedia("(max-width: 900px)").matches) { document.body.classList.add("ray-kapali"); $("#b-ray").setAttribute("aria-pressed", "false"); }
  $("#b-ray").onclick = () => { document.body.classList.toggle("ray-kapali"); $("#b-ray").setAttribute("aria-pressed", String(!document.body.classList.contains("ray-kapali"))); ciz(true); };
  $("#b-gercek").onclick = () => gercekSihirbaz();
  navCiz(); saatCiz(); setInterval(saatCiz, 15000);
  await durumYukle(); ciz(true);
  detayYukle(); bekciYukle(); akisYukle();
  if (ST.sekme === "islemler") islemlerYukle();
  if (ST.sekme === "olcum") olcumYukle();
  dongu(durumYukle, 4000); dongu(detayYukle, 20000); dongu(akisYukle, 6000); dongu(surumKontrol, 3000);
  dongu(() => (KLASIK.has(ST.sekme) ? klasikCiz(ST.sekme) : ST.sekme === "islemler" ? islemlerYukle() : null), 10000);
  dongu(bekciYukle, 300000);
  document.addEventListener("click", async (e) => {
    const sk = e.target.closest("[data-sekme]"); if (sk) return git(sk.dataset.sekme);
    const gt = e.target.closest("[data-git]"); if (gt) return git(gt.dataset.git);
    const tr2 = e.target.closest("[data-trader]"); if (tr2) { e.preventDefault(); islemKapat(); return traderKarne(tr2.dataset.trader); }
    const pz = e.target.closest("[data-poz]"); if (pz) return islemAc(pz.dataset.poz);
    const sc = e.target.closest("[data-secici] button");
    if (sc) {
      const ad = sc.parentElement.dataset.secici, k = sc.dataset.k;
      if (ad.startsWith("aralik-")) ST.aralik[ad.slice(7)] = k;
      else if (ad === "f-gun") { ST.islemGun = +k; ST.islemler = null; islemlerYukle(); }
      else if (ad === "akis") { ST.akisSuz = k; sc.parentElement.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b === sc))); return akisCiz(); }
      else if (ad.startsWith("f-")) ST.filtre[ad.slice(2)] = k;
      return ciz(true);
    }
    const so = e.target.closest("th[data-sirala]");
    if (so) { const k = so.dataset.sirala; ST.sirala = { k, artan: ST.sirala.k === k ? !ST.sirala.artan : false }; return ciz(true); }
    if (e.target.id === "olcum-yenile") { e.target.textContent = "Hesaplanıyor…"; await olcumYukle(true); return; }
    if (e.target.id === "bekci-yenile") { e.target.textContent = "Hesaplanıyor…"; await bekciYukle(true); return; }
    if (e.target.closest("#t-cekmece .perde")) return islemKapat();
    // klasik sayfaların form düğmeleri (eski panelden)
    const d = e.target.closest("[data-durdur]");
    if (d) { await API.gonder("/api/durdur", { taraf: d.dataset.durdur, durdur: d.dataset.deger === "1" }); tost("Kaydedildi"); return ciz(true); }
    const yd = e.target.closest("[data-yedek]");
    if (yd) return yedekBaslat(yd.dataset.yedek);
    const ydg = e.target.closest("[data-yedek-dogrula]");
    if (ydg) return yedekDogrula(ydg.dataset.yedekDogrula);
    const g = e.target.closest("[data-gadim]");
    if (g) {
      const adim = g.dataset.gadim; let onay = "";
      if (adim !== "sim_don") { onay = prompt("Bu adım GERÇEK para kullanır. Devam için ONAYLIYORUM yazın:") || ""; if (!onay) return; }
      try { const r = await API.gonder(`/api/gercek/${adim}`, { onay, taraf: g.dataset.taraf }); tost(r.ok ? "Tamamlandı" : "Başarısız: " + JSON.stringify(r).slice(0, 160)); } catch (err) { tost("Hata: " + err.message); }
      return gercekSihirbaz();
    }
    if (e.target.id === "f-ana-kaydet") { try { const r = await API.gonder("/api/ana_cuzdan", { adres: $("#f-ana").value }); tost(r.bekleme_saat ? `Ana cüzdan değişti · gerçek çekimler ${r.bekleme_saat} saat bekletilecek` : "Ana cüzdan kaydedildi"); ciz(true); } catch (err) { tost(err.message); } }
    if (e.target.id === "f-evm-kaydet") { try { const r = await API.gonder("/api/ana_cuzdan_evm", { adres: $("#f-evm").value }); tost(r.bekleme_saat ? `Kaldıraç çekim adresi değişti · gerçek çekimler ${r.bekleme_saat} saat bekletilecek` : "Kaldıraç çekim adresi kaydedildi"); ciz(true); } catch (err) { tost(err.message); } }
    if (e.target.id === "f-cek") { try { const r = await API.gonder("/api/cek", { taraf: $("#f-taraf").value, sol: $("#f-sol").value }); tost(`Çekim talebi #${r.id} alındı`); ciz(true); } catch (err) { tost(err.message); } }
    if (e.target.id === "f-fazla") { try { const r = await API.gonder("/api/cek", { taraf: $("#f-taraf").value, fazla: true }); tost(`Fazla para talebi #${r.id}`); ciz(true); } catch (err) { tost(err.message); } }
    if (e.target.id === "rpc3-gir") {
      const url = prompt("Alchemy Solana mainnet HTTPS adresi (https://solana-mainnet.g.alchemy.com/v2/...). Kaldırmak için boş bırak:");
      if (url !== null) { try { const r = await API.gonder("/api/anahtar/rpc3", { url: url.trim() }); tost(r.tanimli ? "Yan RPC kaydedildi" : "Yan RPC kaldırıldı"); ciz(true); } catch (err) { tost(err.message); } }
    }
    if (e.target.id === "tg-ac") { await API.gonder("/api/telegram", { aktif: e.target.dataset.deger === "1" }); tost("Telegram ayarı kaydedildi"); ciz(true); }
    const tt = e.target.closest("[data-tgtest]"); if (tt) { try { const r = await API.gonder("/api/telegram/test", { tur: tt.dataset.tgtest }); tost(r && r.ok === false ? "Gönderilemedi" : "Gönderildi"); } catch (err) { tost(err.message); } }
  });
  document.addEventListener("input", (e) => { if (e.target.id === "f-ara") { ST.filtre.ara = e.target.value; ciz(true); } });
  $("#modal").addEventListener("click", (e) => { if (e.target.id === "modal") Uygulama.modalKapat(); });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") { if (!$("#modal").hidden) return Uygulama.modalKapat(); if (!$("#t-cekmece").hidden) return islemKapat(); return; }
    if (e.key === "Enter" && e.target.closest && e.target.closest("[data-poz]")) return islemAc(e.target.closest("[data-poz]").dataset.poz);
    const yaziyor = ["INPUT", "SELECT", "TEXTAREA"].includes(document.activeElement?.tagName);
    if (yaziyor || e.ctrlKey || e.altKey || e.metaKey || !$("#modal").hidden) return;
    const m = MENU.find(([t]) => t === e.key); if (m) { e.preventDefault(); git(m[1]); }
  });
  document.addEventListener("etre-gorunur", () => { durumYukle(); akisYukle(); });
}
window.addEventListener("DOMContentLoaded", baslat);
