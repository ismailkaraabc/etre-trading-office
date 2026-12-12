// Piksel ofis motoru: statik katman bir kez çizilir, yalnız insanlar ve yanıp sönen eşyalar her karede (12 fps).
// Pencere gizliyken durur (RAM/CPU). Davranışlar yalnız görseldir; sistemin işleyişini etkilemez.
"use strict";
const Ofis = (() => {
  let P = null, A = null, IMG = null, GLIF = null, cv = null, ctx = null, statik = null, statikVardiya = null;
  let olcek = 1, ofx = 0, ofy = 0, sonKare = 0, fps = 12, hover = null, sonOlayId = 0, kadroHarita = {};
  const aktorler = new Map();
  const T = 16;
  const AYAKTA = new Set(["temizlik", "guvenlik", "cayci"]);      // masasız, gezen roller
  let tiklaCb = () => {};

  // ---------------------------------------------------------------- yardımcılar
  const CRC = (() => { const t = []; for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; } return t; })();
  function crc32(s) { let c = 0xFFFFFFFF; const b = new TextEncoder().encode(s); for (const x of b) c = CRC[(c ^ x) & 255] ^ (c >>> 8); return (c ^ 0xFFFFFFFF) >>> 0; }
  const rnd = (a, b) => a + Math.random() * (b - a);
  const sec = (l) => l[Math.floor(Math.random() * l.length)];
  function vardiya(h = new Date().getHours()) { return h >= 8 && h < 18 ? "gunduz" : (h >= 18 || h < 2 ? "aksam" : "gece"); }
  function parca(c, ad, x, y) { const r = A[ad]; if (r) c.drawImage(IMG, r[0], r[1], r[2], r[3], Math.round(x), Math.round(y), r[2], r[3]); }
  function yazi(c, x, y, metin, renk, o = 1) {          // piksel yazı (glif.json)
    const m = metin.toLocaleUpperCase("tr-TR"); let cx = x; c.fillStyle = renk;
    for (const ch of m) { const g = GLIF[ch] || GLIF["?"]; g.forEach((sat, sy) => { for (let sx = 0; sx < sat.length; sx++) if (sat[sx] === "#") c.fillRect(cx + sx * o, y + sy * o, o, o); }); cx += 6 * o; }
    return cx - x;
  }
  const yuru = (x, y) => y >= 0 && y < P.h && x >= 0 && x < P.w && P.yurur[y][x];

  function yolBul(sx, sy, hx, hy) {
    if (!yuru(hx, hy)) { // en yakın yürünebilir hedef
      let en = null, d = 1e9;
      for (let y = hy - 3; y <= hy + 3; y++) for (let x = hx - 3; x <= hx + 3; x++) if (yuru(x, y) && Math.abs(x - hx) + Math.abs(y - hy) < d) { d = Math.abs(x - hx) + Math.abs(y - hy); en = [x, y]; }
      if (!en) return null; [hx, hy] = en;
    }
    const k = (x, y) => y * P.w + x, onceki = new Int32Array(P.w * P.h).fill(-1), q = [k(sx, sy)];
    onceki[k(sx, sy)] = k(sx, sy);
    for (let i = 0; i < q.length; i++) {
      const c = q[i], x = c % P.w, y = (c / P.w) | 0;
      if (x === hx && y === hy) break;
      for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
        const nx = x + dx, ny = y + dy, nk = k(nx, ny);
        if (yuru(nx, ny) && onceki[nk] < 0) { onceki[nk] = c; q.push(nk); }
      }
    }
    if (onceki[k(hx, hy)] < 0) return null;
    const yol = []; let c = k(hx, hy);
    while (c !== k(sx, sy)) { yol.push([c % P.w, (c / P.w) | 0]); c = onceki[c]; }
    return yol.reverse();
  }

  // ---------------------------------------------------------------- statik katman
  function statikCiz() {
    const v = vardiya(); statikVardiya = v;
    const pen = { gunduz: "gun", aksam: "aksam", gece: "gece" }[v];
    statik = document.createElement("canvas"); statik.width = P.w * T; statik.height = P.h * T;
    const c = statik.getContext("2d"); c.imageSmoothingEnabled = false;
    c.fillStyle = "#213052"; c.fillRect(0, 0, statik.width, statik.height);
    for (let y = 0; y < P.h; y++) for (let x = 0; x < P.w; x++) {
      const z = P.zemin[y][x]; if (z) parca(c, "z_" + z, x * T, y * T);
      const d = P.duvar[y][x]; if (d) parca(c, d === "yuz_pencere" ? `d_yuz_pencere_${pen}` : "d_" + d, x * T, y * T);
    }
    for (const [ad, x, y, , ust] of P.mobilya) if (ust || ad.startsWith("hali")) parca(c, "m_" + ad, x, y);
    for (const o of P.odalar) {                       // oda plakaları
      if (o.kod === "koridor") continue;
      const ad = o.ad.split(" · ")[0], w = ad.length * 6 + 6, px = o.x0 * T + 4, py = o.y0 * T + 3;
      c.fillStyle = "#2B2440"; c.fillRect(px - 1, py - 1, w + 4, 13); c.fillStyle = "#FFE08A"; c.fillRect(px, py, w + 2, 11);
      yazi(c, px + 4, py + 2, ad, "#2B2440", 1);
    }
  }

  // ---------------------------------------------------------------- aktörler
  function aktorEkle(kod, sprite, koltuk, rol, ad, yerinde = true) {
    const a = { kod, sprite, koltuk, rol, ad, x: koltuk[0], y: koltuk[1] - 4, durum: "oturuyor", yol: [], yon: "a",
      kare: 0, sonraki: performance.now() + rnd(30, 240) * 1000, balon: null, gidiyor: false, bekle: 0, tasi: false };
    if (!yerinde) { const [ex, ey] = P.noktalar.cikis; a.x = ex * T; a.y = ey * T - 8; a.durum = "yuruyor"; git(a, koltukKaro(a)); a.donus = true; }
    aktorler.set(kod, a); return a;
  }
  const koltukKaro = (a) => [Math.floor((a.koltuk[0] + 8) / T), Math.floor((a.koltuk[1] + 16) / T)];
  const ayakKaro = (a) => [Math.floor((a.x + 8) / T), Math.floor((a.y + 20) / T)];
  function git(a, [hx, hy]) {
    const [sx, sy] = ayakKaro(a); const yol = yolBul(sx, sy, hx, hy);
    if (!yol) { a.durum = "oturuyor"; a.x = a.koltuk[0]; a.y = a.koltuk[1] - 4; return false; }
    a.yol = yol; a.durum = "yuruyor"; return true;
  }
  function koltugaDon(a) { a.hedefKoltuk = true; git(a, koltukKaro(a)); }
  function cik(a) { a.ayrilacak = true; git(a, P.noktalar.cikis); }

  function personelGuncelle(ilk = false) {
    const v = vardiya(), h = new Date().getHours() + new Date().getMinutes() / 60;
    for (const p of P.personel) {
      let burada = p.vardiya === v;
      if (p.kod === "patron") burada = h >= 8.75 && h < 18.5;
      if (["finans", "lab_spot", "lab_kaldirac", "sekreter"].includes(p.kod) && v === "aksam" && h >= 18 && h < 18.75) burada = true;
      const a = aktorler.get(p.kod);
      if (burada && !a) aktorEkle(p.kod, "k_" + p.kod, p.koltuk, p.oda, p.ad, ilk);
      else if (!burada && a && !a.ayrilacak) { if (ilk) aktorler.delete(p.kod); else cik(a); }
    }
  }

  function kadroGuncelle(kadro) {
    for (const [oda, liste] of Object.entries(kadro || {})) {
      const harf = oda === "spot_oda" ? "s" : "k";
      const yeni = new Set(liste.map((t) => `t:${t.id}`));
      for (const [k, a] of aktorler) if (a.rol === oda && !yeni.has(k) && !a.ayrilacak) cik(a);
      const dolu = new Set([...aktorler.values()].filter((a) => a.rol === oda && !a.ayrilacak).map((a) => a.koltukNo));
      for (const t of liste) {
        const k = `t:${t.id}`;
        if (aktorler.has(k)) { aktorler.get(k).ad = t.ad; continue; }
        let no = kadroHarita[k]; if (no === undefined || dolu.has(no)) { no = 0; while (dolu.has(no)) no++; }
        if (no >= 20) continue;
        dolu.add(no); kadroHarita[k] = no;
        const a = aktorEkle(k, `k_t${harf}${crc32(String(t.id)) % 24}`, P.koltuk[oda][no], oda, t.ad, sonOlayId === 0);
        a.koltukNo = no; a.deneme = t.deneme;
      }
    }
  }

  function balon(kod, metin, renk = "#0E1420", sn = 6) {
    const a = typeof kod === "string" ? aktorler.get(kod) : kod;
    if (a && metin) a.balon = { metin: metin.length > 70 ? metin.slice(0, 68) + "…" : metin, renk, bitis: performance.now() + sn * 1000 };
  }
  function masaSefi(taraf) {
    const v = vardiya(), k = taraf === "spot" ? { gunduz: "spot_masa", aksam: "spot_aksam", gece: "spot_gece" } : { gunduz: "kaldirac_masa", aksam: "kal_aksam", gece: "kal_gece" };
    return aktorler.get(k[v]) || aktorler.get(k.gunduz);
  }

  function olaylar(lst) {
    const yeni = (lst || []).filter((o) => o.id > sonOlayId).sort((a, b) => a.id - b.id);
    if (sonOlayId === 0) { sonOlayId = Math.max(0, ...lst.map((o) => o.id)); return; }
    for (const o of yeni) {
      sonOlayId = Math.max(sonOlayId, o.id);
      let v = {}; try { v = JSON.parse(o.veri || "{}"); } catch { /* */ }
      if (o.tur === "acilis") {
        balon(masaSefi(o.taraf), `${o.taraf === "spot" ? "ALIM" : "AÇILIŞ"} · ${v.sembol || ""}${v.yon ? " " + v.yon.toUpperCase() : ""}`, "#145a4c");
        const tr = [...aktorler.values()].find((a) => a.ad === v.trader); if (tr) balon(tr, "aldım!", "#145a4c", 4);
      } else if (o.tur === "kapanis") {
        const s = v.sonuc || 0; balon(masaSefi(o.taraf), `${v.sembol || ""} ${s >= 0 ? "+" : "−"}%${Math.abs(s * 100).toFixed(1)}`, s >= 0 ? "#145a4c" : "#7a1f1f");
        if (s > 0.5) balon("patron", "İşte budur!", "#6b4a12", 4);
      } else if (o.tur === "kadro") {
        balon("gozcu", o.metin.split("·")[0].replace("→", "→"), "#4a2a55", 7);
      } else if (o.tur === "uyari") {
        const d = aktorler.get("denetci") || aktorler.get("bilgi_islem"); if (d) { balon(d, "Bir sorun var, bakıyorum!", "#7a1f1f"); }
      } else if (o.tur === "cekim") { balon("finans", "Para ana cüzdana gidiyor.", "#6b4a12"); }
    }
  }

  // ---------------------------------------------------------------- davranış
  const NOKTA = () => ["kahve", "su", "cay", "otomat", "wc", "bekleme"].map((k) => P.noktalar[k]);
  function davran(a, now) {
    if (a.durum !== "oturuyor" || now < a.sonraki || a.ayrilacak) return;
    a.sonraki = now + (AYAKTA.has(a.kod) ? rnd(20, 70) : rnd(90, 420)) * 1000;
    if (a.kod === "patron" && Math.random() < 0.5) { a.tur = sec(P.odalar.filter((o) => o.kod !== "makam").map((o) => P.noktalar[`oda_${o.kod}`])); git(a, a.tur); return; }
    if (a.kod === "cayci") { const hedef = sec([...aktorler.values()].filter((x) => x.durum === "oturuyor" && x !== a)); if (hedef) { a.tasi = true; git(a, koltukKaro(hedef)); a.servis = hedef; } return; }
    if (a.kod === "temizlik" || a.kod === "guvenlik") { git(a, sec(P.odalar.map((o) => P.noktalar[`oda_${o.kod}`]))); return; }
    if (Math.random() < 0.18) {                         // bir arkadaşının masasına sohbete
      const ark = sec([...aktorler.values()].filter((x) => x.rol === a.rol && x !== a && x.durum === "oturuyor"));
      if (ark) { git(a, koltukKaro(ark).map((v, i) => v + (i === 1 ? 1 : 0))); a.sohbet = ark; return; }
    }
    if (Math.random() < 0.55) git(a, sec(NOKTA()));
  }
  function adim(a, dt, now) {
    if (a.durum === "yuruyor") {
      if (!a.yol.length) {
        if (a.ayrilacak) { aktorler.delete(a.kod); return; }
        if (a.hedefKoltuk || a.donus) { a.durum = "oturuyor"; a.hedefKoltuk = a.donus = false; a.x = a.koltuk[0]; a.y = a.koltuk[1] - 4; a.yon = "a"; a.tasi = false; return; }
        a.durum = "bekliyor"; a.bekle = now + rnd(4, 14) * 1000; a.yon = "a";
        if (a.sohbet) { balon(a, sec(["Bak şu grafiğe!", "Bu token uçar mı?", "Kahve içtin mi?", "Stop yine çalıştı...", "Bugün hareketli!"]), "#0E1420", 4); a.sohbet = null; }
        if (a.servis) { balon(a.servis, "Sağ ol Hasan Usta!", "#0E1420", 3); a.servis = null; }
        return;
      }
      const [tx, ty] = a.yol[0], hx = tx * T, hy = ty * T - 8, hiz = (a.kod === "temizlik" ? 14 : a.kod === "guvenlik" ? 18 : 30) * dt;
      const dx = hx - a.x, dy = hy - a.y, d = Math.hypot(dx, dy);
      if (d <= hiz) { a.x = hx; a.y = hy; a.yol.shift(); } else { a.x += dx / d * hiz; a.y += dy / d * hiz; }
      a.yon = Math.abs(dx) > Math.abs(dy) ? (dx > 0 ? "g" : "s") : (dy > 0 ? "a" : "u");
      a.kare = Math.floor(now / 140) % 4;
    } else if (a.durum === "bekliyor" && now > a.bekle) {
      if (a.tur && Math.random() < 0.5 && a.kod === "patron") { a.tur = null; git(a, sec(P.odalar.map((o) => P.noktalar[`oda_${o.kod}`]))); }
      else koltugaDon(a);
    } else if (a.durum === "oturuyor") a.kare = (Math.floor(now / (380 + (a.kod.length % 4) * 60)) % 2);
  }
  function kareAd(a, now) {
    if (a.durum === "yuruyor") return `${a.sprite}_${a.tasi ? "a_tasi" : `${a.yon}_y${a.kare}`}`;
    if (a.durum === "oturuyor") return AYAKTA.has(a.kod) ? `${a.sprite}_a_dur` : `${a.sprite}_a_otur${a.balon ? 0 : a.kare}`;
    if (a.balon && Math.floor(now / 500) % 2) return `${a.sprite}_a_el`;
    return `${a.sprite}_a_dur`;
  }

  // ---------------------------------------------------------------- çizim
  function ciz(now) {
    if (vardiya() !== statikVardiya) statikCiz();
    ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.clearRect(0, 0, cv.width, cv.height);
    ctx.setTransform(olcek, 0, 0, olcek, ofx, ofy); ctx.imageSmoothingEnabled = false;
    ctx.drawImage(statik, 0, 0);
    const liste = [];
    const yanip = Math.floor(now / 900) % 2;
    for (const [ad, x, y, , ust] of P.mobilya) {
      if (ust || ad.startsWith("hali")) continue;
      let s = "m_" + ad; if (ad.startsWith("sunucu") && yanip) s = ad === "sunucu" ? "m_sunucu_2" : "m_sunucu";
      liste.push([y + A[s][3], s, x, y]);
    }
    for (const a of aktorler.values()) liste.push([a.y + (a.durum === "oturuyor" ? 22 : 24), kareAd(a, now), a.x, a.y, a]);
    liste.sort((p, q) => p[0] - q[0]);
    for (const [, s, x, y] of liste) parca(ctx, s, x, y);
    const v = vardiya();
    if (v !== "gunduz") {                              // akşam/gece ışığı + monitör parıltısı
      ctx.fillStyle = v === "aksam" ? "rgba(40,30,90,.12)" : "rgba(10,16,50,.30)"; ctx.fillRect(0, 0, P.w * T, P.h * T);
      ctx.globalCompositeOperation = "lighter";
      for (const a of aktorler.values()) if (a.durum === "oturuyor") { ctx.fillStyle = "rgba(60,140,180,.10)"; ctx.fillRect(a.x - 6, a.y + 8, 28, 16); }
      ctx.globalCompositeOperation = "source-over";
    }
    if (hover) { const o = hover; ctx.strokeStyle = "#F2B544"; ctx.lineWidth = 1 / olcek * 2; ctx.strokeRect(o.x0 * T, o.y0 * T, (o.x1 - o.x0 + 1) * T, (o.y1 - o.y0 + 1) * T); }
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    for (const a of aktorler.values()) {                // isim etiketi (hover odasında) + balonlar (keskin yazı)
      const sx = ofx + (a.x + 8) * olcek, sy = ofy + a.y * olcek;
      if (hover && a.rol === hover.kod && a.ad) { ctx.font = "17px VT323"; const w = Math.round(ctx.measureText(a.ad).width + 10), ey = Math.round(sy + 25 * olcek); ctx.fillStyle = "#2B2440"; ctx.fillRect(Math.round(sx - w / 2) - 2, ey - 2, w + 4, 20); ctx.fillStyle = a.deneme ? "#FFE08A" : "#FFFBF1"; ctx.fillRect(Math.round(sx - w / 2), ey, w, 16); ctx.fillStyle = "#2B2440"; ctx.textAlign = "center"; ctx.fillText(a.ad, sx, ey + 13); }
      if (a.balon) {
        if (now > a.balon.bitis) { a.balon = null; continue; }
        ctx.font = "18px VT323"; const w = Math.round(Math.min(280, ctx.measureText(a.balon.metin).width + 16));
        const bx = Math.round(Math.max(4, Math.min(cv.width - w - 4, sx - w / 2))), by = Math.round(sy - 30), px = Math.round(sx);
        ctx.fillStyle = "#2B2440"; ctx.fillRect(bx - 3, by - 3, w + 6, 28); ctx.fillRect(px - 5, by + 22, 10, 6);   // piksel balon
        ctx.fillStyle = "#FFFBF1"; ctx.fillRect(bx, by, w, 22); ctx.fillRect(px - 2, by + 22, 4, 4);
        ctx.fillStyle = a.balon.renk === "#0E1420" ? "#2B2440" : a.balon.renk; ctx.textAlign = "left"; ctx.fillText(a.balon.metin, bx + 8, by + 16, w - 16);
      }
    }
  }

  function dongu(now) {
    requestAnimationFrame(dongu);
    if (document.hidden || !P) return;
    if (now - sonKare < 1000 / fps) return;
    const dt = Math.min(0.25, (now - sonKare) / 1000); sonKare = now;
    for (const a of [...aktorler.values()]) { davran(a, now); adim(a, dt, now); }
    ciz(now);
  }

  function boyutla() {
    const kap = document.getElementById("sag"); if (!P) return;
    const W = kap.clientWidth, H = kap.clientHeight, mw = P.w * T, mh = P.h * T;
    const s = Math.max(0.4, Math.min(W / mw, H / mh));     // kat planı bölmeyi tam doldurur (oran korunur)
    olcek = s; cv.width = W; cv.height = H; ofx = Math.floor((W - mw * s) / 2); ofy = Math.floor((H - mh * s) / 2);
    cv.style.width = W + "px"; cv.style.height = H + "px";
  }
  function odaBul(e) {
    const r = cv.getBoundingClientRect(), x = (e.clientX - r.left - ofx) / olcek / T, y = (e.clientY - r.top - ofy) / olcek / T;
    return P.odalar.find((o) => x >= o.x0 - 0.5 && x <= o.x1 + 1.5 && y >= o.y0 - 1 && y <= o.y1 + 1) || null;
  }

  async function sozDongu() {
    for (;;) {
      await new Promise((r) => setTimeout(r, rnd(18, 45) * 1000));
      if (document.hidden) continue;
      const adaylar = [...aktorler.values()].filter((a) => !a.kod.startsWith("t:") && !a.balon && P.personel.some((p) => p.kod === a.kod));
      const a = sec(adaylar); if (!a) continue;
      try { const j = await API.al(`/api/soz/${a.kod}`); if (j.metin) balon(a, j.metin, "#0E1420", 7); } catch { /* */ }
    }
  }

  async function baslat(tikla) {
    tiklaCb = tikla || tiklaCb;
    cv = document.getElementById("ofis"); ctx = cv.getContext("2d");
    const [p, a, g] = await Promise.all([API.al("/web/ofis.json"), API.al("/web/atlas.json"), API.al("/web/glif.json")]);
    P = p; A = a; GLIF = g;
    IMG = new Image();
    await new Promise((tamam, hata) => { IMG.onload = tamam; IMG.onerror = hata; IMG.src = "/web/atlas.png?v=" + Date.now(); });
    statikCiz(); boyutla(); personelGuncelle(true);
    window.addEventListener("resize", boyutla);
    cv.addEventListener("mousemove", (e) => {
      const o = odaBul(e); hover = o; const ip = document.getElementById("ofis-ipucu");
      if (o) { ip.hidden = false; ip.textContent = Uygulama.odaIpucu(o); ip.style.left = (e.clientX - cv.getBoundingClientRect().left) + "px"; ip.style.top = (e.clientY - cv.getBoundingClientRect().top) + "px"; }
      else ip.hidden = true;
    });
    cv.addEventListener("mouseleave", () => { hover = null; document.getElementById("ofis-ipucu").hidden = true; });
    cv.addEventListener("click", (e) => { const o = odaBul(e); if (o) tiklaCb(o.kod); });
    setInterval(() => personelGuncelle(false), 60000);
    requestAnimationFrame(dongu); sozDongu();
  }
  function veri(v) { kadroGuncelle(v.kadro); olaylar(v.olay); }
  const ozet = () => [...aktorler.values()].map((a) => ({ kod: a.kod, durum: a.durum, x: Math.round(a.x), y: Math.round(a.y), balon: a.balon ? a.balon.metin : null }));
  return { baslat, veri, balon, ozet, odalar: () => (P ? P.odalar : []) };
})();
