// ETRE Terminal grafikleri (9 Kas) — bağımlılıksız canvas: alan/çizgi (taban çizgisi, düşüş gölgesi, imleç), sıfır eksenli
// çubuk, mum + işaretler (sinyal / giriş / satış / çıkış) ve yatay seviye çizgileri. Hepsi kabın boyutuna göre yeniden çizilir.
"use strict";
const TG = (() => {
  const C = () => {
    const s = getComputedStyle(document.documentElement);
    const v = (k) => s.getPropertyValue(k).trim();
    return { ln: v("--t-ln"), ln2: v("--t-ln2"), tx: v("--t-tx"), tx2: v("--t-tx2"), tx3: v("--t-tx3"), pos: v("--t-pos"), neg: v("--t-neg"),
      amb: v("--t-amb"), bg: v("--t-p1"), num: v("--t-num") || "Consolas", ui: v("--t-ui") || "Segoe UI" };
  };
  const izleyici = new WeakMap();
  function tuval(kap) {
    let cv = kap.querySelector("canvas");
    if (!cv) { cv = document.createElement("canvas"); kap.appendChild(cv); }
    const r = kap.getBoundingClientRect(), dpr = window.devicePixelRatio || 1;
    cv.width = Math.max(1, Math.round(r.width * dpr)); cv.height = Math.max(1, Math.round(r.height * dpr));
    const g = cv.getContext("2d"); g.setTransform(dpr, 0, 0, dpr, 0, 0);
    return { cv, g, w: r.width, h: r.height };
  }
  function ipucu(kap) {
    let d = kap.querySelector(".ipucu");
    if (!d) { d = document.createElement("div"); d.className = "ipucu"; d.hidden = true; kap.appendChild(d); }
    return d;
  }
  function izle(kap, ciz) {
    const eski = izleyici.get(kap); if (eski) eski.disconnect();
    const ro = new ResizeObserver(() => ciz()); ro.observe(kap); izleyici.set(kap, ro);
  }
  function guzelAdim(aralik, n) {
    const ham = aralik / Math.max(1, n), us = Math.pow(10, Math.floor(Math.log10(ham))), k = ham / us;
    return (k < 1.5 ? 1 : k < 3 ? 2 : k < 7 ? 5 : 10) * us;
  }
  const trS = (x, d) => Number(x).toLocaleString("tr-TR", { minimumFractionDigits: d, maximumFractionDigits: d });
  function zamanEt(ts, aralik) {
    const d = new Date(ts * 1000);
    if (aralik <= 2 * 86400) return d.toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" });
    return d.toLocaleDateString("tr-TR", { day: "numeric", month: "short" });
  }
  function zamanTam(ts) { return new Date(ts * 1000).toLocaleString("tr-TR", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }); }
  function hex2rgba(h, a) {
    if (h.startsWith("rgb")) return h.replace(/rgba?\(([^)]+)\)/, (_, x) => `rgba(${x.split(",").slice(0, 3).join(",")},${a})`);
    const n = parseInt(h.replace("#", ""), 16); return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
  }

  // ------------------------------------------------------------ alan / çizgi
  // seriler: [{ad, renk, veri:[[ts, v], ...]}]; ayar: {ondalik, birim, taban, yuzde, dusus}
  function cizgi(kap, seriler, ayar = {}) {
    const ciz = () => {
      const { g, w, h } = tuval(kap), c = C(), tip = ipucu(kap);
      const tum = seriler.flatMap((s) => s.veri);
      g.clearRect(0, 0, w, h);
      if (tum.length < 2) { g.fillStyle = c.tx3; g.font = `12px ${c.ui}`; g.fillText("Yeterli veri yok", 12, 22); return; }
      const P = { l: 10, r: 64, t: 12, b: 24 };
      let t0 = Math.min(...tum.map((x) => x[0])), t1 = Math.max(...tum.map((x) => x[0]));
      if (t1 === t0) t1 = t0 + 1;
      let mn = Math.min(...tum.map((x) => x[1])), mx = Math.max(...tum.map((x) => x[1]));
      if (ayar.taban != null) { mn = Math.min(mn, ayar.taban); mx = Math.max(mx, ayar.taban); }
      const pay = (mx - mn) * 0.12 || Math.abs(mx) * 0.01 || 1; mn -= pay; mx += pay;
      const X = (t) => P.l + (t - t0) / (t1 - t0) * (w - P.l - P.r), Y = (v) => P.t + (mx - v) / (mx - mn) * (h - P.t - P.b);
      const od = ayar.ondalik ?? 2;
      // ızgara + y ekseni
      const adim = guzelAdim(mx - mn, 4);
      g.font = `11px ${c.num}`; g.textBaseline = "middle";
      for (let v = Math.ceil(mn / adim) * adim; v <= mx; v += adim) {
        const y = Math.round(Y(v)) + 0.5;
        g.strokeStyle = c.ln; g.lineWidth = 1; g.beginPath(); g.moveTo(P.l, y); g.lineTo(w - P.r, y); g.stroke();
        g.fillStyle = c.tx3; g.textAlign = "left";
        const et = ayar.yuzde && ayar.taban ? `${v >= ayar.taban ? "+" : ""}${trS((v / ayar.taban - 1) * 100, 1)}%` : trS(v, od);
        g.fillText(et, w - P.r + 8, y);
      }
      // x ekseni
      const xn = Math.max(2, Math.floor((w - P.l - P.r) / 110));
      g.textAlign = "center"; g.textBaseline = "top";
      for (let i = 0; i <= xn; i++) {
        const t = t0 + (t1 - t0) * i / xn, x = X(t);
        g.fillStyle = c.tx3; g.fillText(zamanEt(t, t1 - t0), Math.min(Math.max(x, P.l + 24), w - P.r - 24), h - P.b + 7);
      }
      // taban çizgisi
      if (ayar.taban != null) {
        const y = Math.round(Y(ayar.taban)) + 0.5;
        g.setLineDash([3, 4]); g.strokeStyle = c.tx3; g.beginPath(); g.moveTo(P.l, y); g.lineTo(w - P.r, y); g.stroke(); g.setLineDash([]);
      }
      for (const s of seriler) {
        const v = s.veri; if (v.length < 2) continue;
        // düşüş gölgesi: zirveden aşağı alan
        if (ayar.dusus) {
          let z = -Infinity; g.fillStyle = hex2rgba(c.neg, 0.035);
          for (let i = 1; i < v.length; i++) {
            z = Math.max(z, v[i - 1][1]);
            if (v[i][1] < z) { const x0 = X(v[i - 1][0]), x1 = X(v[i][0]); g.fillRect(x0, Y(z), Math.max(1, x1 - x0), Y(v[i][1]) - Y(z)); }
          }
        }
        // alan
        const gr = g.createLinearGradient(0, P.t, 0, h - P.b);
        gr.addColorStop(0, hex2rgba(s.renk, 0.045)); gr.addColorStop(1, hex2rgba(s.renk, 0.045));   // 11 Kas Bilanço: degrade yok, düz ve çok hafif
        g.beginPath(); v.forEach(([t, y], i) => (i ? g.lineTo(X(t), Y(y)) : g.moveTo(X(t), Y(y))));
        g.lineTo(X(v[v.length - 1][0]), h - P.b); g.lineTo(X(v[0][0]), h - P.b); g.closePath(); g.fillStyle = gr; g.fill();
        g.beginPath(); v.forEach(([t, y], i) => (i ? g.lineTo(X(t), Y(y)) : g.moveTo(X(t), Y(y))));
        g.strokeStyle = s.renk; g.lineWidth = 1.6; g.lineJoin = "round"; g.stroke();
        // son değer etiketi
        const son = v[v.length - 1], ys = Y(son[1]);
        g.fillStyle = s.renk; g.beginPath(); g.arc(X(son[0]), ys, 3, 0, 7); g.fill();
        g.fillStyle = s.renk; const et = trS(son[1], od); g.font = `600 11px ${c.num}`;
        const tw = g.measureText(et).width + 10;
        g.fillRect(w - P.r + 3, ys - 9, tw, 18); g.fillStyle = c.bg; g.textAlign = "left"; g.textBaseline = "middle"; g.fillText(et, w - P.r + 8, ys);
      }
      // imleç
      const cv = kap.querySelector("canvas");
      cv.onmousemove = (e) => {
        const r = cv.getBoundingClientRect(), mx_ = e.clientX - r.left;
        if (mx_ < P.l || mx_ > w - P.r) { tip.hidden = true; return; }
        const t = t0 + (mx_ - P.l) / (w - P.l - P.r) * (t1 - t0);
        const satirlar = seriler.map((s) => {
          let en = s.veri[0]; for (const p of s.veri) { if (Math.abs(p[0] - t) < Math.abs(en[0] - t)) en = p; }
          return [s, en];
        });
        ciz(); const g2 = cv.getContext("2d");
        const x = X(satirlar[0][1][0]);
        g2.strokeStyle = c.tx3; g2.setLineDash([2, 3]); g2.beginPath(); g2.moveTo(x, P.t); g2.lineTo(x, h - P.b); g2.stroke(); g2.setLineDash([]);
        for (const [s, p] of satirlar) { g2.fillStyle = s.renk; g2.beginPath(); g2.arc(X(p[0]), Y(p[1]), 3.5, 0, 7); g2.fill(); }
        tip.innerHTML = `<small>${zamanTam(satirlar[0][1][0])}</small>` + satirlar.map(([s, p]) => {
          const yz = ayar.taban ? ` <span style="color:${p[1] >= ayar.taban ? c.pos : c.neg}">${p[1] >= ayar.taban ? "+" : ""}${trS((p[1] / ayar.taban - 1) * 100, 2)}%</span>` : "";
          return `${s.ad ? `<span style="color:${s.renk}">${s.ad}</span> ` : ""}${trS(p[1], od)} ${ayar.birim || ""}${yz}`;
        }).join("<br>");
        tip.hidden = false;
        const tx = Math.min(x + 12, w - tip.offsetWidth - 4); tip.style.left = `${Math.max(4, tx)}px`; tip.style.top = `${P.t + 4}px`;
      };
      cv.onmouseleave = () => { tip.hidden = true; ciz(); };
    };
    ciz(); izle(kap, ciz);
  }

  // ------------------------------------------------------------ sıfır eksenli çubuk
  // veri: [{et, v, alt}] ; ayar: {ondalik, birim, etiketHer}
  function cubuk(kap, veri, ayar = {}) {
    const ciz = (vurgu = -1) => {
      const { g, w, h } = tuval(kap), c = C(), tip = ipucu(kap);
      g.clearRect(0, 0, w, h);
      if (!veri.length) return;
      const P = { l: 8, r: 56, t: 10, b: 22 };
      let mn = Math.min(0, ...veri.map((d) => d.v)), mx = Math.max(0, ...veri.map((d) => d.v));
      if (mn === mx) mx = 1;
      const pay = (mx - mn) * 0.08; mn -= mn < 0 ? pay : 0; mx += pay;
      const Y = (v) => P.t + (mx - v) / (mx - mn) * (h - P.t - P.b);
      const bw = (w - P.l - P.r) / veri.length, od = ayar.ondalik ?? 2;
      const adim = guzelAdim(mx - mn, 3);
      g.font = `11px ${c.num}`; g.textBaseline = "middle"; g.textAlign = "left";
      for (let v = Math.ceil(mn / adim) * adim; v <= mx; v += adim) {
        const y = Math.round(Y(v)) + 0.5; g.strokeStyle = Math.abs(v) < adim / 1e6 ? c.ln2 : c.ln; g.beginPath(); g.moveTo(P.l, y); g.lineTo(w - P.r, y); g.stroke();
        g.fillStyle = c.tx3; g.fillText(trS(v, Math.abs(adim) < 1 ? od : 0), w - P.r + 8, y);
      }
      const y0 = Y(0);
      veri.forEach((d, i) => {
        const x = P.l + i * bw + bw * 0.16, bwi = Math.max(1, bw * 0.68), y = Y(d.v);
        g.fillStyle = d.v >= 0 ? c.pos : c.neg; g.globalAlpha = vurgu === -1 || vurgu === i ? 0.9 : 0.4;
        g.fillRect(x, Math.min(y, y0), bwi, Math.max(1, Math.abs(y - y0)));
      });
      g.globalAlpha = 1; g.fillStyle = c.tx3; g.textAlign = "center"; g.textBaseline = "top";
      const her = ayar.etiketHer || Math.ceil(veri.length / Math.max(1, Math.floor((w - P.l - P.r) / 42)));
      veri.forEach((d, i) => { if (i % her === 0) g.fillText(d.et, P.l + i * bw + bw / 2, h - P.b + 6); });
      const cv = kap.querySelector("canvas");
      cv.onmousemove = (e) => {
        const r = cv.getBoundingClientRect(), i = Math.floor((e.clientX - r.left - P.l) / bw);
        if (i < 0 || i >= veri.length) { tip.hidden = true; return; }
        ciz(i); const d = veri[i];
        tip.innerHTML = `<small>${d.uzun || d.et}</small><span style="color:${d.v >= 0 ? c.pos : c.neg}">${d.v >= 0 ? "+" : ""}${trS(d.v, od)} ${ayar.birim || ""}</span>${d.alt ? `<br><span style="color:${c.tx3}">${d.alt}</span>` : ""}`;
        tip.hidden = false; tip.style.left = `${Math.min(P.l + i * bw + bw, w - tip.offsetWidth - 4)}px`; tip.style.top = "6px";
      };
      cv.onmouseleave = () => { tip.hidden = true; ciz(); };
    };
    ciz(); izle(kap, () => ciz());
  }

  // ------------------------------------------------------------ mum + işaretler + seviye çizgileri
  // mumlar: [{ts,o,h,l,c}] ; isaretler: [{ts, fiyat, tur, et}] ; seviyeler: [{fiyat, renk, et, kesik}]
  function mum(kap, mumlar, isaretler = [], seviyeler = [], ayar = {}) {
    const ciz = () => {
      const { g, w, h } = tuval(kap), c = C(), tip = ipucu(kap);
      g.clearRect(0, 0, w, h);
      if (!mumlar.length) { g.fillStyle = c.tx3; g.font = `12px ${c.ui}`; g.fillText("Bu işlem için fiyat geçmişi bulunamadı", 12, 22); return; }
      const P = { l: 8, r: 74, t: 14, b: 24 };
      const fiyatlar = mumlar.flatMap((m) => [m.h, m.l]).concat(isaretler.map((i) => i.fiyat).filter(Boolean))
        .concat(seviyeler.filter((s) => s.goster !== false).map((s) => s.fiyat));
      let mn = Math.min(...fiyatlar), mx = Math.max(...fiyatlar); const pay = (mx - mn) * 0.08 || mx * 0.01; mn -= pay; mx += pay;
      const t0 = mumlar[0].ts, t1 = Math.max(mumlar[mumlar.length - 1].ts, ...isaretler.map((i) => i.ts)) + 1;
      const X = (t) => P.l + (t - t0) / (t1 - t0) * (w - P.l - P.r), Y = (v) => P.t + (mx - v) / (mx - mn) * (h - P.t - P.b);
      const fmt = (v) => (v >= 100 ? trS(v, 2) : v >= 1 ? trS(v, 4) : Number(v).toPrecision(4));
      const adim = guzelAdim(mx - mn, 4);
      g.font = `11px ${c.num}`; g.textBaseline = "middle"; g.textAlign = "left";
      for (let v = Math.ceil(mn / adim) * adim; v <= mx; v += adim) {
        const y = Math.round(Y(v)) + 0.5; g.strokeStyle = c.ln; g.beginPath(); g.moveTo(P.l, y); g.lineTo(w - P.r, y); g.stroke();
        // 28 Kas: işlem grafiğinde sağ eksen girişe göre % (ham fiyat ipucunda); kaldıraç short'ta işaret ters
        const yz = ayar.yuzde && ayar.giris ? (v / ayar.giris - 1) * 100 * (ayar.yon || 1) : null;
        g.fillStyle = c.tx3; g.fillText(yz == null ? fmt(v) : `${yz > 0.005 ? "+" : yz < -0.005 ? "−" : ""}%${trS(Math.abs(yz), Math.abs(yz) < 10 ? 1 : 0)}`, w - P.r + 8, y);
      }
      const xn = Math.max(2, Math.floor((w - P.l - P.r) / 110)); g.textAlign = "center"; g.textBaseline = "top";
      for (let i = 0; i <= xn; i++) { const t = t0 + (t1 - t0) * i / xn; g.fillStyle = c.tx3; g.fillText(zamanEt(t, t1 - t0), Math.min(Math.max(X(t), 30), w - P.r - 24), h - P.b + 7); }
      // seviyeler
      for (const s of seviyeler) {
        const y = Math.round(Y(s.fiyat)) + 0.5; if (y < P.t || y > h - P.b) continue;
        g.strokeStyle = s.renk; g.globalAlpha = 0.75; g.setLineDash(s.kesik ? [4, 4] : []); g.beginPath(); g.moveTo(P.l, y); g.lineTo(w - P.r, y); g.stroke();
        g.setLineDash([]); g.globalAlpha = 1; g.fillStyle = s.renk; g.font = `600 10px ${c.ui}`; g.textAlign = "right"; g.textBaseline = "bottom";
        if (!(ayar.yuzde && s.fiyat === ayar.giris)) g.fillText(s.et, w - P.r - 4, y - 2);   // giriş zaten işaretle etiketli
      }
      // mumlar (çok sıksa çizgi)
      const bw = (w - P.l - P.r) / mumlar.length;
      if (ayar.cizgi || bw < 2.2) {
        // 9 Kas: spot dakika mumlarında açılış bayat okunabiliyor -> kapanış çizgisi + yüksek/düşük bandı
        g.beginPath(); mumlar.forEach((m, i) => (i ? g.lineTo(X(m.ts), Y(m.h)) : g.moveTo(X(m.ts), Y(m.h))));
        for (let i = mumlar.length - 1; i >= 0; i--) g.lineTo(X(mumlar[i].ts), Y(mumlar[i].l));
        g.closePath(); g.fillStyle = hex2rgba(c.tx2, ayar.giris ? 0.05 : 0.10); g.fill();
        const yol = () => { g.beginPath(); mumlar.forEach((m, i) => (i ? g.lineTo(X(m.ts), Y(m.c)) : g.moveTo(X(m.ts), Y(m.c)))); };
        if (ayar.giris && ayar.yuzde) {
          // girişin kârlı tarafı yeşil, zararlı tarafı kırmızı: çizgi ve girişe kadar hafif dolgu (short'ta yön ters)
          const gy = Math.min(Math.max(Y(ayar.giris), P.t), h - P.b), x0 = X(mumlar[0].ts), x1 = X(mumlar[mumlar.length - 1].ts);
          const ust = (ayar.yon || 1) > 0 ? c.pos : c.neg, alt = (ayar.yon || 1) > 0 ? c.neg : c.pos;
          for (const [y0, y1, renk] of [[P.t, gy, ust], [gy, h - P.b, alt]]) {
            g.save(); g.beginPath(); g.rect(P.l, y0, w - P.l - P.r, Math.max(0, y1 - y0)); g.clip();
            yol(); g.lineTo(x1, gy); g.lineTo(x0, gy); g.closePath(); g.fillStyle = hex2rgba(renk, 0.09); g.fill();
            yol(); g.strokeStyle = renk; g.lineWidth = 1.6; g.lineJoin = "round"; g.stroke(); g.restore();
          }
          const son = mumlar[mumlar.length - 1], sy = (son.c / ayar.giris - 1) * 100 * (ayar.yon || 1), rk2 = sy >= 0 ? c.pos : c.neg;
          g.fillStyle = rk2; g.beginPath(); g.arc(x1, Y(son.c), 3.5, 0, 7); g.fill();
          // güncel % sağ eksen boşluğunda, renkli kutu içinde (eksen yazılarının üstüne)
          const et2 = `${sy >= 0 ? "+" : "−"}%${trS(Math.abs(sy), Math.abs(sy) < 100 ? 1 : 0)}`;
          g.font = `600 11px ${c.num}`; g.textAlign = "left"; g.textBaseline = "middle";
          const ew = g.measureText(et2).width + 10, ey = Math.min(Math.max(Y(son.c), P.t + 8), h - P.b - 8);
          g.fillStyle = rk2; g.fillRect(w - P.r + 4, ey - 8, ew, 16); g.fillStyle = "#fff"; g.fillText(et2, w - P.r + 9, ey + 0.5);
        } else { yol(); g.strokeStyle = c.tx; g.lineWidth = 1.4; g.lineJoin = "round"; g.stroke(); }
      } else {
        for (const m of mumlar) {
          const x = X(m.ts), up = m.c >= m.o; g.strokeStyle = g.fillStyle = up ? c.pos : c.neg; g.globalAlpha = 0.85;
          g.beginPath(); g.moveTo(Math.round(x) + 0.5, Y(m.h)); g.lineTo(Math.round(x) + 0.5, Y(m.l)); g.lineWidth = 1; g.stroke();
          const bwi = Math.max(1, bw * 0.62); g.fillRect(x - bwi / 2, Math.min(Y(m.o), Y(m.c)), bwi, Math.max(1, Math.abs(Y(m.o) - Y(m.c))));
        }
        g.globalAlpha = 1;
      }
      // işaretler
      const stil = { sinyal: [c.tx2, "▼", "Trader"], giris: [c.amb, "▲", "Giriş"], satis: [c.pos, "●", "Satış"], cikis: [c.tx, "■", "Çıkış"] };
      for (const i of isaretler) {
        if (!i.fiyat) continue;
        const [rk, sembol] = stil[i.tur] || [c.tx, "●"]; const x = X(i.ts), y = Y(i.fiyat);
        g.strokeStyle = rk; g.globalAlpha = 0.35; g.setLineDash([2, 3]); g.beginPath(); g.moveTo(x, P.t); g.lineTo(x, h - P.b); g.stroke(); g.setLineDash([]); g.globalAlpha = 1;
        g.fillStyle = rk; g.beginPath(); g.arc(x, y, 4.5, 0, 7); g.fill(); g.strokeStyle = c.bg; g.lineWidth = 1.5; g.stroke();
        // 28 Kas: trader ve giriş işaretleri çoğu kez aynı noktada -> trader etiketi ALTA, diğerleri üste; kenarda taşmasın
        const altta = i.tur === "sinyal";
        g.font = `600 10px ${c.ui}`; g.textAlign = x < P.l + 24 ? "left" : "center"; g.textBaseline = altta ? "top" : "bottom";
        g.fillText(i.et || stil[i.tur]?.[2] || "", x < P.l + 24 ? x + 7 : x, altta ? y + 8 : y - 8);
      }
      const cv = kap.querySelector("canvas");
      cv.onmousemove = (e) => {
        const r = cv.getBoundingClientRect(), t = t0 + (e.clientX - r.left - P.l) / (w - P.l - P.r) * (t1 - t0);
        let en = mumlar[0]; for (const m of mumlar) if (Math.abs(m.ts - t) < Math.abs(en.ts - t)) en = m;
        tip.innerHTML = `<small>${zamanTam(en.ts)}</small>A ${fmt(en.o)} · Y ${fmt(en.h)}<br>D ${fmt(en.l)} · K ${fmt(en.c)}` +
          (ayar.giris ? `<br><span style="color:${en.c >= ayar.giris ? c.pos : c.neg}">girişe göre ${en.c >= ayar.giris ? "+" : ""}${trS((en.c / ayar.giris - 1) * 100, 2)}%</span>` : "");
        tip.hidden = false; tip.style.left = `${Math.min(X(en.ts) + 12, w - tip.offsetWidth - 4)}px`; tip.style.top = "8px";
      };
      cv.onmouseleave = () => { tip.hidden = true; };
    };
    ciz(); izle(kap, ciz);
  }
  return { cizgi, cubuk, mum, hex2rgba, C };
})();
window.TG = TG;
