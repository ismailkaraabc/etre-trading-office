"""24 Eki: panel çizgi grafiği yeniden tasarım (ortak.js grafik). Taban üstü yeşil / altı kırmızı, solan dolgu, en yüksek/en düşük,
son değer etiketi, fareyle inceleme. Tek seferlik yama; satır sonu korunur."""
from pathlib import Path

P = Path(__file__).resolve().parents[1] / "etre2" / "web" / "ortak.js"
b = P.read_bytes()
crlf = b"\r\n" in b
s = b.decode("utf-8").replace("\r\n", "\n")
a = s.index('function grafik(cv, seri, renkHex, birim = "USD", taban = null) {')
z = s.index("// başlıklardaki rakamlar okunur yazı tipiyle")
YENI = r'''// 24 Eki yeniden tasarım (kullanıcı: çizgi grafikleri de sade/detaylı): başlangıç (taban = %0) üstü yeşil, altı kırmızı çizgi +
// solan dolgu, en yüksek / en düşük işaretli, sağda son değer etiketi, fareyle gezinince dikey çizgi + zaman · % · tutar.
// İmza aynı (renkHex artık kullanılmıyor): panel, finans, oda sayfaları hepsi bunu kullanır.
function grafik(cv, seri, renkHex, birim = "USD", taban = null, imlec = null) {
  const dpr = window.devicePixelRatio || 1, W = cv.clientWidth || 300, H = cv.clientHeight || 90;
  if (cv.width !== Math.round(W * dpr) || cv.height !== Math.round(H * dpr)) { cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); }
  const c = cv.getContext("2d"); c.setTransform(dpr, 0, 0, dpr, 0, 0); c.clearRect(0, 0, W, H);
  const YAZI = "'Segoe UI', system-ui, sans-serif", SOLUK = "#7A7486", ARTI = "#12803F", EKSI = "#C8321F";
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
    c.strokeStyle = sifir ? "#A39C8E" : "#EEE9DF"; c.setLineDash(sifir ? [3, 3] : []);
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
    c.strokeStyle = "#F3EFE7"; c.beginPath(); c.moveTo(Math.round(x) + 0.5, gy0); c.lineTo(Math.round(x) + 0.5, gy1); c.stroke();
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
      c.font = `600 10px ${YAZI}`; c.textBaseline = yuk ? "bottom" : "top";
      c.textAlign = q[0] < gx0 + 40 ? "left" : q[0] > gx1 - 40 ? "right" : "center";
      c.fillText(pc(yuzde(q[3]), 1), q[0], q[1] + (yuk ? -4 : 4));
    }
  }
  // son değer: nokta + etiket kutusu
  const [sx, sy, , svHam] = pts[pts.length - 1], sv = yuzde(svHam);
  c.fillStyle = "#fff"; c.strokeStyle = sv >= 0 ? ARTI : EKSI; c.lineWidth = 1.6; c.beginPath(); c.arc(sx, sy, 3, 0, 7); c.fill(); c.stroke();
  c.font = `700 ${kucuk ? 10 : 11}px ${YAZI}`;
  const et = pc(sv, 2), ew = c.measureText(et).width + 8, eh = kucuk ? 14 : 16;
  const ex = gx1 - ew, ey = Math.min(Math.max(gy0, sy - eh - 5), gy1 - eh);
  c.fillStyle = sv >= 0 ? ARTI : EKSI; c.fillRect(ex, ey, ew, eh);
  c.fillStyle = "#fff"; c.textAlign = "center"; c.textBaseline = "middle"; c.fillText(et, ex + ew / 2, ey + eh / 2 + 0.5);
  // fareyle inceleme
  if (imlec !== null && imlec >= gx0 && imlec <= gx1) {
    let q = pts[0]; for (const r of pts) if (Math.abs(r[0] - imlec) < Math.abs(q[0] - imlec)) q = r;
    c.strokeStyle = "#1E1A2B"; c.lineWidth = 1; c.setLineDash([2, 2]);
    c.beginPath(); c.moveTo(Math.round(q[0]) + 0.5, gy0); c.lineTo(Math.round(q[0]) + 0.5, gy1); c.stroke(); c.setLineDash([]);
    c.fillStyle = "#1E1A2B"; c.beginPath(); c.arc(q[0], q[1], 3, 0, 7); c.fill();
    const d = new Date(q[2] * 1000), v = yuzde(q[3]);
    const s1 = `${d.getDate()} ${AY_KISA[d.getMonth()]} ${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
    const s2 = `${pc(v, 2)} · ${fmt(q[3])}`;
    c.font = `600 10px ${YAZI}`;
    const kw = Math.max(c.measureText(s1).width, c.measureText(s2).width) + 10, kh = 26;
    const kx = Math.min(Math.max(gx0, q[0] - kw / 2), gx1 - kw), ky = gy0;
    c.fillStyle = "rgba(30,26,43,.92)"; c.fillRect(kx, ky, kw, kh);
    c.fillStyle = "#fff"; c.textAlign = "left"; c.textBaseline = "top"; c.fillText(s1, kx + 5, ky + 2);
    c.fillStyle = v >= 0 ? "#7FE0A6" : "#FF9A8C"; c.fillText(s2, kx + 5, ky + 13);
  }
}
'''
s = s[:a] + YENI + s[z:]
if crlf:
    s = s.replace("\n", "\r\n")
P.write_bytes(s.encode("utf-8"))
print("ok")
