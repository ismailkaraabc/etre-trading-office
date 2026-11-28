// Ortak yardımcılar: API, Türkçe sayı biçimleri, küçük DOM araçları
"use strict";
const API = {
  // 23 Eki: zaman aşımı (motor bir an takılırsa istekler birikip 6 bağlantılık sınırı kilitlemesin)
  async al(yol, sn = 20) {
    const ac = new AbortController(), z = setTimeout(() => ac.abort(), sn * 1000);
    try { const r = await fetch(yol, { cache: "no-store", signal: ac.signal }); if (!r.ok) throw new Error(`${yol} ${r.status}`); return await r.json(); }
    finally { clearTimeout(z); }
  },
  async gonder(yol, veri) {
    const r = await fetch(yol, { method: "POST", headers: { "Content-Type": "application/json", "X-Etre-Panel": "1" }, body: JSON.stringify(veri || {}) });
    const j = await r.json().catch(() => ({})); if (!r.ok) throw new Error(j.hata || `${r.status}`); return j;
  },
};
// 23 Eki: görünürlük = tarayıcı (document.hidden) VEYA uygulama penceresi (EtreV2.pyw küçültme/tepsi bildirir;
// WebView2 küçültülünce document.hidden değişmiyordu, animasyon ve yenilemeler günlerce arka planda çalışıyordu)
window.Gorunurluk = {
  elle: false,
  gizli() { return document.hidden || this.elle; },
  ayarla(g) { const once = this.gizli(); this.elle = !!g; if (once && !this.gizli()) document.dispatchEvent(new Event("etre-gorunur")); },
};
// sigorta: pywebview bir geri açma yolunda olay göndermezse sayfa gizli kalmasın — etkileşim varsa kullanıcı bakıyordur
for (const olay of ["focus", "pointermove", "keydown"]) window.addEventListener(olay, () => { if (Gorunurluk.elle) Gorunurluk.ayarla(false); }, { passive: true });
const tr = new Intl.NumberFormat("tr-TR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
function sayi(x, d = 2) {
  if (x === null || x === undefined || Number.isNaN(x)) return "—";
  return new Intl.NumberFormat("tr-TR", { minimumFractionDigits: d, maximumFractionDigits: d }).format(x).replace("-", "−");
}
function usd(x, isaret = false) {
  if (x === null || x === undefined || Number.isNaN(x)) return "—";
  const d = Math.abs(x) >= 1000 ? 0 : 2;
  const s = "$" + sayi(Math.abs(x), d);
  return x < 0 ? "−" + s : (isaret && x > 0 ? "+" + s : s);
}
function yuzde(x, d = 1) {
  if (x === null || x === undefined || Number.isNaN(x)) return "—";
  const v = x * 100, s = "%" + sayi(Math.abs(v), d);
  return v < 0 ? "−" + s : (v > 0 ? "+" + s : s);
}
// fiyat: küçük coinler 4 anlamlı basamak, büyükler ondalıksız (kaldıraç giriş/son sütunu)
function fiyatK(x) {
  if (x === null || x === undefined || !isFinite(x) || x <= 0) return "—";
  if (x >= 1000) return sayi(x, 0);
  if (x >= 1) return sayi(x, x >= 100 ? 1 : 3);
  const d = Math.min(8, 3 - Math.floor(Math.log10(x)));
  return sayi(x, d);
}
function renk(x) { return x > 1e-9 ? "arti" : (x < -1e-9 ? "eksi" : "soluk"); }
function sure(sn) {
  if (sn === null || sn === undefined) return "—";
  sn = Math.max(0, Math.floor(sn));
  if (sn < 60) return `${sn} sn`;
  if (sn < 3600) return `${Math.floor(sn / 60)} dk`;
  if (sn < 86400) return `${Math.floor(sn / 3600)} sa ${String(Math.floor(sn % 3600 / 60)).padStart(2, "0")} dk`;
  return `${Math.floor(sn / 86400)} g ${Math.floor(sn % 86400 / 3600)} sa`;
}
function saat(ts) { const d = new Date(ts * 1000); return d.toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" }); }
function tarih(ts) { const d = new Date(ts * 1000); return d.toLocaleString("tr-TR", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }); }
function kisa(a, n = 4) { return !a ? "—" : (a.length > 2 * n + 1 ? `${a.slice(0, n)}…${a.slice(-n)}` : a); }
const E = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
function $(s, k = document) { return k.querySelector(s); }
function tost(metin) {
  const d = document.createElement("div"); d.className = "tost"; d.textContent = metin;
  $("#bildirim").appendChild(d); setTimeout(() => d.remove(), 6000);
}
function kopyalanir(adres, et) {
  return adres ? `<span class="kopya" data-kopya="${E(adres)}" title="Tıkla: kopyala">${E(et || adres)}</span>` : '<span class="soluk">tanımlı değil</span>';
}
function disLinkler(a, spot) {
  if (!a) return "";
  if (spot && a.mint) {
    return `<a href="https://dexscreener.com/solana/${a.mint}" target="_blank" rel="noopener" class="link-ikon" title="DexScreener grafiği">DEX</a>`
      + `<a href="https://solscan.io/token/${a.mint}" target="_blank" rel="noopener" class="link-ikon" title="Solscan token sayfası">SOL</a>`;
  }
  if (!spot && a.sembol) {
    const coin = a.sembol.replace(/^[kK]/, "");
    return `<a href="https://app.hyperliquid.xyz/trade/${coin}" target="_blank" rel="noopener" class="link-ikon" title="Hyperliquid işlemi">HL</a>`;
  }
  return "";
}
function pnlCubuk(a, spot) {
  const pnl = a.sonuc || 0;
  const zirve = spot ? (a.zirve ? a.zirve - 1 : pnl) : pnl;
  const minVal = Math.min(-0.25, pnl * 1.2);
  const maxVal = Math.max(0.35, zirve * 1.15, pnl * 1.15);
  const range = (maxVal - minVal) || 1;
  const sifirPct = Math.max(0, Math.min(100, ((-minVal) / range) * 100));
  const simdiPct = Math.max(0, Math.min(100, ((pnl - minVal) / range) * 100));
  const zirvePct = Math.max(0, Math.min(100, ((zirve - minVal) / range) * 100));

  const barLeft = pnl >= 0 ? sifirPct : simdiPct;
  const barWidth = Math.abs(simdiPct - sifirPct);
  const renkCls = pnl >= 0 ? "arti" : "eksi";
  const zirveEl = (spot && zirve > pnl + 0.03)
    ? `<span class="pnl-zirve-isaret" style="left:${zirvePct.toFixed(1)}%" title="Zirve: +%${Math.round(zirve * 100)}">▲</span>`
    : "";

  return `<div class="pnl-ray" title="Mevcut: ${yuzde(pnl, 1)}${spot && zirve > pnl ? ' · Zirve: +' + Math.round(zirve * 100) + '%' : ''}">
    <span class="pnl-sifir" style="left:${sifirPct.toFixed(1)}%"></span>
    <span class="pnl-dolgu ${renkCls}" style="left:${barLeft.toFixed(1)}%;width:${Math.max(2, barWidth).toFixed(1)}%"></span>
    <span class="pnl-nokta ${renkCls}" style="left:${simdiPct.toFixed(1)}%"></span>
    ${zirveEl}
  </div>`;
}
// 15 Kas: masaüstü penceresinde (pywebview) navigator.clipboard izin verilmeyince sessizce başarısız oluyordu (kullanıcı adresi
// kopyalayamadı). Sıra: motor panoya yazar (/api/pano, aynı Windows oturumu; tek tık) -> clipboard API -> gizli metin alanı +
// execCommand('copy') -> hiçbiri olmazsa adres seçili hâlde kutuda gösterilir.
function _kopyalaEski(metin) {
  const t = document.createElement("textarea");
  t.value = metin;
  t.setAttribute("readonly", "");
  t.style.cssText = "position:fixed;top:0;left:0;opacity:0;";
  document.body.appendChild(t);
  t.select();
  let ok = false;
  try { ok = document.execCommand("copy"); } catch (_) { ok = false; }
  t.remove();
  return ok;
}
function _kopyaKutusu(metin) {
  const eski = document.getElementById("kopya-kutu");
  if (eski) eski.remove();
  const d = document.createElement("div");
  d.id = "kopya-kutu";
  d.style.cssText = "position:fixed;left:50%;top:20%;transform:translateX(-50%);z-index:9999;background:#fff;border:1px solid #111;"
    + "padding:14px 16px;max-width:92vw;box-shadow:0 6px 24px rgba(0,0,0,.18);font:13px 'Geist Mono',monospace;";
  d.innerHTML = `<div style="margin-bottom:8px">Otomatik kopyalanamadı: Ctrl+C ile kopyalayın</div>`
    + `<input readonly style="width:min(560px,86vw);font:inherit;padding:6px" value="${E(metin)}">`
    + `<div style="margin-top:8px;text-align:right"><button type="button">Kapat</button></div>`;
  document.body.appendChild(d);
  const i = d.querySelector("input");
  i.focus();
  i.select();
  d.querySelector("button").onclick = () => d.remove();
}
function kopyala(metin) {
  const bitti = () => tost("Adres kopyalandı");
  const eski = () => { if (_kopyalaEski(metin)) bitti(); else _kopyaKutusu(metin); };
  const tarayici = () => {
    if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(metin).then(bitti, eski);
    else eski();
  };
  API.gonder("/api/pano", { metin }).then((j) => (j && j.ok ? bitti() : tarayici()), tarayici);
}
document.addEventListener("click", (e) => {
  const k = e.target.closest("[data-kopya]");
  if (k) kopyala(k.dataset.kopya);
});
// kasa grafiği (canvas): YÜZDE cinsinden, taban (yatırılan) = %0 · yumuşak çizgi + saydam dolgu, ızgara ve yüzde
// etiketleri, sıfır çizgisi kesikli, zaman işaretleri (saat → gün → ay); seri sütun başına toplanır (aylar sonra da okunur)
const AY_KISA = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"];
// 24 Eki yeniden tasarım (kullanıcı: çizgi grafikleri de sade/detaylı): başlangıç (taban = %0) üstü yeşil, altı kırmızı çizgi +
// solan dolgu, en yüksek / en düşük işaretli, sağda son değer etiketi, fareyle gezinince dikey çizgi + zaman · % · tutar.
// İmza aynı (renkHex artık kullanılmıyor): panel, finans, oda sayfaları hepsi bunu kullanır.
function grafik(cv, seri, renkHex, birim = "USD", taban = null, imlec = null) {
  const dpr = window.devicePixelRatio || 1, W = cv.clientWidth || 300, H = cv.clientHeight || 90;
  if (cv.width !== Math.round(W * dpr) || cv.height !== Math.round(H * dpr)) { cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); }
  const c = cv.getContext("2d"); c.setTransform(dpr, 0, 0, dpr, 0, 0); c.clearRect(0, 0, W, H);
  const YAZI = "'Geist', 'Segoe UI', system-ui, sans-serif", SOLUK = "#737373", ARTI = "#15803D", EKSI = "#B91C1C";
  const p = (seri || []).filter((x) => x[1]);
  const fmt = (v) => (birim === "SOL" ? sayi(v, 4) + " SOL" : usd(v));
  const kucuk = H < 80;
  c.font = `${kucuk ? 9.5 : 10.5}px ${YAZI}`; c.fillStyle = SOLUK;
  if (p.length < 2) { c.textAlign = "center"; c.textBaseline = "middle"; c.fillText("veri birikiyor", W / 2, H / 2); return; }
  taban = taban || p[0][1];
  cv._grafik = [seri, renkHex, birim, taban];
  if (!cv._dinle) {                                     // bir kez: fareyle inceleme (tuval yenilemede korunur)
    cv._dinle = true;
    cv.addEventListener("mousemove", (e) => { const r = cv.getBoundingClientRect(); grafik(cv, ...cv._grafik, e.clientX - r.left); });
    cv.addEventListener("mouseleave", () => grafik(cv, ...cv._grafik, null));
  }
  const t0 = p[0][0], t1 = p[p.length - 1][0];
  const yuzde = (v) => (v / taban - 1) * 100;
  let lo = Math.min(0, ...p.map((x) => yuzde(x[1]))), hi = Math.max(0, ...p.map((x) => yuzde(x[1])));
  const ham = ((hi - lo) || 1) / (kucuk ? 3 : 4), k10 = 10 ** Math.floor(Math.log10(ham));
  const adim = [1, 2, 2.5, 5, 10].map((m) => m * k10).find((x) => ham <= x);
  lo = Math.floor(lo / adim) * adim; hi = Math.ceil(hi / adim) * adim; if (hi - lo < 2 * adim) hi += adim;
  const ond = adim >= 1 ? 0 : adim >= 0.1 ? 1 : 2;
  const pc = (v, d = ond) => (v > 0 ? "+" : v < 0 ? "−" : "") + "%" + Math.abs(v).toFixed(d).replace(".", ",");
  c.font = `${kucuk ? 9 : 10}px ${YAZI}`;
  const solPay = Math.ceil(Math.max(c.measureText(pc(hi)).width, c.measureText(pc(lo)).width)) + 6;
  const gx0 = solPay, gx1 = W - 4, gy0 = 6, gy1 = H - (kucuk ? 12 : 15);
  const X = (t) => gx0 + (t - t0) / Math.max(1, t1 - t0) * (gx1 - gx0), Y = (v) => gy1 - (v - lo) / (hi - lo) * (gy1 - gy0);
  // sütun başına son değer (uzun seride sabit çözünürlük)
  const n = Math.max(2, Math.round((gx1 - gx0) * dpr)), kova = new Array(n).fill(null), kovaT = new Array(n).fill(null);
  for (const [t, v] of p) { const i = Math.min(n - 1, Math.floor((t - t0) / Math.max(1, t1 - t0) * (n - 1))); kova[i] = v; kovaT[i] = t; }
  const pts = [];
  for (let i = 0; i < n; i++) if (kova[i] !== null) pts.push([gx0 + i / (n - 1) * (gx1 - gx0), Y(yuzde(kova[i])), kovaT[i], kova[i]]);
  // ızgara
  c.textAlign = "right"; c.textBaseline = "middle"; c.lineWidth = 1;
  const yazilan = [];
  for (let v = lo; v <= hi + 1e-9; v += adim) {
    const y = Math.round(Y(v)) + 0.5, sifir = Math.abs(v) < 1e-9;
    c.strokeStyle = sifir ? "#A3A3A3" : "#F0F0F0"; c.setLineDash(sifir ? [3, 3] : []);
    c.beginPath(); c.moveTo(gx0, y); c.lineTo(gx1, y); c.stroke();
    if (sifir || yazilan.every((yy) => Math.abs(yy - y) >= 11)) { c.fillStyle = SOLUK; c.fillText(sifir ? "%0" : pc(v), gx0 - 4, y); yazilan.push(y); }
  }
  c.setLineDash([]);
  // zaman işaretleri
  const sure = t1 - t0, isaret = [];
  if (sure < 2 * 86400) { const a = [3600, 7200, 10800, 21600, 43200].find((x) => sure / x <= 6) || 43200; for (let t = (Math.floor(t0 / a) + 1) * a; t < t1; t += a) { const d = new Date(t * 1000); isaret.push([t, d.getHours() || d.getMinutes() ? `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}` : `${d.getDate()} ${AY_KISA[d.getMonth()]}`]); } }
  else if (sure < 60 * 86400) { const g = [1, 2, 3, 7, 14].find((x) => sure / (x * 86400) <= 6) || 14; const d = new Date(t0 * 1000); d.setHours(24, 0, 0, 0); let i = 0; for (let t = d / 1000; t < t1; t += 86400, i++) if (i % g === 0) { const dd = new Date(t * 1000); isaret.push([t, `${dd.getDate()} ${AY_KISA[dd.getMonth()]}`]); } }
  else { const d = new Date(t0 * 1000); d.setDate(1); d.setHours(0, 0, 0, 0); for (;;) { d.setMonth(d.getMonth() + 1); const t = d / 1000; if (t >= t1) break; isaret.push([t, `${AY_KISA[d.getMonth()]} ${String(d.getFullYear()).slice(2)}`]); } }
  c.textAlign = "center"; c.textBaseline = "top"; c.fillStyle = SOLUK;
  let sagKenar = -1e9;
  for (const [t, et] of isaret.slice(0, 8)) {
    const x = X(t), w = c.measureText(et).width;
    c.strokeStyle = "#F5F5F5"; c.beginPath(); c.moveTo(Math.round(x) + 0.5, gy0); c.lineTo(Math.round(x) + 0.5, gy1); c.stroke();
    if (x - w / 2 < sagKenar + 6 || x + w / 2 > W) continue;
    c.fillText(et, x, gy1 + 2); sagKenar = x + w / 2;
  }
  // dolgu + çizgi: taban üstü yeşil, altı kırmızı (sıfır çizgisinde kırpılır)
  const y0 = Y(0), yol = () => { c.beginPath(); pts.forEach(([x, y], i) => (i ? c.lineTo(x, y) : c.moveTo(x, y))); };
  for (const [ustte, renk] of [[true, ARTI], [false, EKSI]]) {
    c.save(); c.beginPath(); ustte ? c.rect(gx0, gy0 - 2, gx1 - gx0, y0 - gy0 + 2) : c.rect(gx0, y0, gx1 - gx0, gy1 - y0 + 2); c.clip();
    const g = c.createLinearGradient(0, ustte ? gy0 : gy1, 0, y0);
    g.addColorStop(0, renk + "40"); g.addColorStop(1, renk + "05");
    yol(); c.lineTo(pts[pts.length - 1][0], y0); c.lineTo(pts[0][0], y0); c.closePath(); c.fillStyle = g; c.fill();
    yol(); c.strokeStyle = renk; c.lineWidth = 1.5; c.lineJoin = "round"; c.lineCap = "round"; c.stroke();
    c.restore();
  }
  // en yüksek / en düşük (etiket yalnız büyük grafikte)
  let ust = pts[0], alt = pts[0];
  for (const q of pts) { if (q[1] < ust[1]) ust = q; if (q[1] > alt[1]) alt = q; }
  for (const [q, yuk] of [[ust, true], [alt, false]]) {
    if (q === pts[pts.length - 1]) continue;
    c.fillStyle = yuk ? ARTI : EKSI; c.beginPath(); c.arc(q[0], q[1], 2.2, 0, 7); c.fill();
    if (!kucuk) {
      c.font = `600 10px ${YAZI}`;
      if (yuk) { c.textBaseline = "bottom"; c.textAlign = q[0] < gx0 + 40 ? "left" : q[0] > gx1 - 40 ? "right" : "center"; c.fillText(pc(yuzde(q[3]), 1), q[0], q[1] - 4); }
      else { c.textBaseline = "middle"; const sol = q[0] > gx1 - 50; c.textAlign = sol ? "right" : "left"; c.fillText(pc(yuzde(q[3]), 1), q[0] + (sol ? -5 : 5), q[1]); }   // en düşük: yanında
    }
  }
  // son değer: nokta + etiket kutusu
  const [sx, sy, , svHam] = pts[pts.length - 1], sv = yuzde(svHam);
  c.fillStyle = "#fff"; c.strokeStyle = sv >= 0 ? ARTI : EKSI; c.lineWidth = 1.6; c.beginPath(); c.arc(sx, sy, 3, 0, 7); c.fill(); c.stroke();
  c.font = `700 ${kucuk ? 10 : 11}px ${YAZI}`;
  const et = pc(sv, 2), ew = c.measureText(et).width + 8, eh = kucuk ? 14 : 16;
  const ex = Math.max(gx0, Math.min(gx1 - ew, sx - ew - 7)), ey = Math.min(Math.max(gy0, sy - eh / 2), gy1 - eh);   // noktanın solunda
  c.fillStyle = sv >= 0 ? ARTI : EKSI; c.fillRect(ex, ey, ew, eh);
  c.fillStyle = "#fff"; c.textAlign = "center"; c.textBaseline = "middle"; c.fillText(et, ex + ew / 2, ey + eh / 2 + 0.5);
  // fareyle inceleme
  if (imlec !== null && imlec >= gx0 && imlec <= gx1) {
    let q = pts[0]; for (const r of pts) if (Math.abs(r[0] - imlec) < Math.abs(q[0] - imlec)) q = r;
    c.strokeStyle = "#0A0A0A"; c.lineWidth = 1; c.setLineDash([2, 2]);
    c.beginPath(); c.moveTo(Math.round(q[0]) + 0.5, gy0); c.lineTo(Math.round(q[0]) + 0.5, gy1); c.stroke(); c.setLineDash([]);
    c.fillStyle = "#0A0A0A"; c.beginPath(); c.arc(q[0], q[1], 3, 0, 7); c.fill();
    const d = new Date(q[2] * 1000), v = yuzde(q[3]);
    const s1 = `${d.getDate()} ${AY_KISA[d.getMonth()]} ${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
    const s2 = `${pc(v, 2)} · ${fmt(q[3])}`;
    c.font = `600 10px ${YAZI}`;
    const kw = Math.max(c.measureText(s1).width, c.measureText(s2).width) + 10, kh = 26;
    const kx = Math.min(Math.max(gx0, q[0] - kw / 2), gx1 - kw), ky = gy0;
    c.fillStyle = "#FFFFFF"; c.fillRect(kx, ky, kw, kh); c.strokeStyle = "#E5E5E5"; c.strokeRect(kx + 0.5, ky + 0.5, kw - 1, kh - 1);
    c.fillStyle = "#0A0A0A"; c.textAlign = "left"; c.textBaseline = "top"; c.fillText(s1, kx + 5, ky + 2);
    c.fillStyle = v >= 0 ? "#15803D" : "#B91C1C"; c.fillText(s2, kx + 5, ky + 13);
  }
}
// başlıklardaki rakamlar okunur yazı tipiyle (piksel başlık fontunda 5/S, 2/8 karışıyor)
const num = (s) => String(s).replace(/\d[\d.,:/ ]*\d|\d/g, (m) => `<span class="n">${m}</span>`);
// 29 Eki (Detay modu): çubuk grafik — günlük K/Z ve sonuç dağılımı. veri: [{et, v, alt}] · artı yeşil, eksi kırmızı
// (renkli=false: tek renk), sıfır çizgisi, değer etiketleri sığarsa, fareyle üstüne gelince etiket + alt bilgi.
function cubukGrafik(cv, veri, ayar = {}, imlec = null) {
  const dpr = window.devicePixelRatio || 1, W = cv.clientWidth || 300, H = cv.clientHeight || 120;
  if (cv.width !== Math.round(W * dpr) || cv.height !== Math.round(H * dpr)) { cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); }
  const c = cv.getContext("2d"); c.setTransform(dpr, 0, 0, dpr, 0, 0); c.clearRect(0, 0, W, H);
  const YAZI = "'Geist', 'Segoe UI', system-ui, sans-serif", SOLUK = "#737373", ARTI = "#15803D", EKSI = "#B91C1C";
  const fmt = ayar.fmt || ((v) => usd(v, true)), renkli = ayar.renkli !== false;
  cv._cubuk = [veri, ayar];
  if (!cv._dinle) {
    cv._dinle = true;
    cv.addEventListener("mousemove", (e) => { const r = cv.getBoundingClientRect(); cubukGrafik(cv, ...cv._cubuk, e.clientX - r.left); });
    cv.addEventListener("mouseleave", () => cubukGrafik(cv, ...cv._cubuk, null));
  }
  c.font = `10px ${YAZI}`;
  if (!veri.length || veri.every((d) => !d.v)) { c.fillStyle = SOLUK; c.textAlign = "center"; c.textBaseline = "middle"; c.fillText("veri yok", W / 2, H / 2); return; }
  const lo = Math.min(0, ...veri.map((d) => d.v)), hi = Math.max(0, ...veri.map((d) => d.v)), ar = (hi - lo) || 1;
  const gx0 = 4, gx1 = W - 4, gy0 = 14, gy1 = H - 15, bw = (gx1 - gx0) / veri.length;
  const Y = (v) => gy1 - (v - lo) / ar * (gy1 - gy0), y0 = Y(0);
  c.strokeStyle = "#A3A3A3"; c.setLineDash([3, 3]); c.beginPath(); c.moveTo(gx0, Math.round(y0) + 0.5); c.lineTo(gx1, Math.round(y0) + 0.5); c.stroke(); c.setLineDash([]);
  const etAdim = Math.max(1, Math.ceil(veri.length / Math.max(1, Math.floor((gx1 - gx0) / 34))));
  veri.forEach((d, i) => {
    const x = gx0 + i * bw + Math.max(1, bw * 0.14), w = Math.max(1, bw * 0.72), y = Y(d.v);
    c.fillStyle = d.renk || (renkli ? (d.v >= 0 ? ARTI : EKSI) : (ayar.renk || "#0A0A0A"));
    if (imlec !== null && imlec >= gx0 + i * bw && imlec < gx0 + (i + 1) * bw) c.globalAlpha = 0.65;
    if (d.v) c.fillRect(x, Math.min(y, y0), w, Math.max(1, Math.abs(y0 - y))); c.globalAlpha = 1;
    c.fillStyle = SOLUK; c.textAlign = "center"; c.textBaseline = "top";
    if (i % etAdim === 0) c.fillText(d.et, x + w / 2, gy1 + 3);
    if (d.v && bw >= 20 && ayar.degerYaz !== false) {
      c.font = `600 9.5px ${YAZI}`; c.fillStyle = d.v >= 0 || !renkli ? (renkli ? ARTI : "#0A0A0A") : EKSI;
      c.textBaseline = d.v >= 0 ? "bottom" : "top"; c.fillText(ayar.kisa ? ayar.kisa(d.v) : fmt(d.v), x + w / 2, d.v >= 0 ? y - 1 : y + 1);
      c.font = `10px ${YAZI}`;
    }
  });
  if (imlec !== null && imlec >= gx0 && imlec <= gx1) {
    const i = Math.min(veri.length - 1, Math.floor((imlec - gx0) / bw)), d = veri[i];
    const s1 = `${d.et} · ${fmt(d.v)}`, s2 = d.alt || "";
    c.font = `600 10px ${YAZI}`;
    const kw = Math.max(c.measureText(s1).width, c.measureText(s2).width) + 10, kh = s2 ? 26 : 15;
    const kx = Math.min(Math.max(gx0, gx0 + i * bw + bw / 2 - kw / 2), gx1 - kw);
    c.fillStyle = "#FFFFFF"; c.fillRect(kx, 0, kw, kh); c.strokeStyle = "#E5E5E5"; c.strokeRect(kx + 0.5, 0.5, kw - 1, kh - 1);
    c.fillStyle = "#0A0A0A"; c.textAlign = "left"; c.textBaseline = "top"; c.fillText(s1, kx + 5, 2);
    if (s2) { c.fillStyle = "#525252"; c.fillText(s2, kx + 5, 13); }
  }
}
