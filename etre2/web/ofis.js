// İzometrik piksel ofis motoru (gorsel/izo.py üretir): zemin + arka duvarlar tek resim, mobilya/bölme/insan
// her karede derinlik sırasıyla (u+v) çizilir (24 fps). Binanın çevresinde bahçe/otopark (izo_dis.webp) ve 3B görünümlü ağaçlar
// + araba/lamba/bank/çeşme (izo_hd.png, HD× çözünürlük, yumuşatılarak küçültülür). Pencere gizliyken durur. Davranışlar yalnız görseldir.
"use strict";
const Ofis = (() => {
  let P = null, A = null, IMG = null, AGAC = null, cv = null, ctx = null, zemin = {}, sabit = [];
  let olcek = 1, dpr = 1, ofx = 0, ofy = 0, sonKare = 0, fps = 12, sonImza = "", hover = null, sonOlayId = 0, kadroHarita = {};
  const aktorler = new Map();
  // 24 Eki: sabit sahne (zemin + 479 mobilya/duvar) her karede baştan çiziliyordu (24 fps, tek çekirdeğin ~%45'i).
  // Artık ekran dışı tuvale bir kez çizilir; karede yalnız kişiler ve önlerine düşen parçalar çizilir. Anahtar: vakit ·
  // yanıp sönme · ölçek/konum · tuval boyu · vurgulu oda.
  const statikBellek = new Map();
  let AYAKTA = new Set();
  let SAHNE = { para: [], puro: [], sekreter: [], flort: [], kadin_soz: [], cikis: [], giris: [], ask: [] };   // /api/sahne
  const gunNo = () => Math.floor((Date.now() - new Date().getTimezoneOffset() * 60000) / 86400000);
  const ciftKod = (gun) => { const sr = (P && P.cift_sira) || []; return sr.length ? sr[((gun % sr.length) + sr.length) % sr.length] : null; };
  const kadinMi = (kod) => P.personel.some((p) => p.kod === kod && p.gorunum && p.gorunum.kadin);
  let tiklaCb = () => {};
  const ASK_ES = { mete: "cuneyt", cuneyt: "mete", cem: "mete" };          // Mete & Cüneyt çifti, Cem Mete'ye gönüllü
  const ASK_RENK = { mete: "#2E6BD6", cuneyt: "#8A3FB8", cem: "#C46A12" };
  // 24 Eki v3: kamera (tekerlek/sürükle/çift tık), dış yaşam (trafik, Lambo, bulut, lamba), işlem efektleri, HUD, kişi kartı
  let tabanO = 1, tabanX = 0, tabanY = 0, kapW = 0, kapH = 0, kam = null, kamHedef = null, sonKamera = 0, suruk = null, kisiHover = null;
  const arabalar = [], efektler = [], kadroBilgi = {};
  let lambo = { durum: "ilk", yol: [], u: 0, v: 0, sp: "a_lambo_ileri", ayna: false }, sonAraba = 0;
  const AMB = 125;                                        // ortam animasyonu kare süresi (ms): duman ile aynı ~8 kare/sn

  // ---------------------------------------------------------------- yardımcılar
  const CRC = (() => { const t = []; for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; } return t; })();
  function crc32(s) { let c = 0xFFFFFFFF; const b = new TextEncoder().encode(s); for (const x of b) c = CRC[(c ^ x) & 255] ^ (c >>> 8); return (c ^ 0xFFFFFFFF) >>> 0; }
  const rnd = (a, b) => a + Math.random() * (b - a);
  const sec = (l) => l[Math.floor(Math.random() * l.length)];
  function vardiya(h = new Date().getHours()) { return h >= 8 && h < 18 ? "gunduz" : (h >= 18 || h < 2 ? "aksam" : "gece"); }
  const VAKIT = { gunduz: "gun", aksam: "aksam", gece: "gece" };
  const ekX = (u, v) => P.ox + (u - v) * 16, ekY = (u, v, z = 0) => P.oy + (u + v) * 8 - z;
  // v6: iç mekân HD atlası (izo_atlas_hd.webp, P.ic_hd× ölçek) — varsa mobilya/bölme/insan oradan yumuşatılarak çizilir
  let AHD = null, IHD = null, hdSurum = 0;
  const zeminHd = {};
  function zeminAl(v) {                                // o anki vaktin HD zemini; yoksa yüklemeyi başlat, 1× ile idare et
    const ad = VAKIT[v];
    if (zeminHd[ad] && zeminHd[ad].complete && zeminHd[ad].naturalWidth) return zeminHd[ad];
    if (!zeminHd[ad] && P && P.ic_hd) {
      const i = new Image(); zeminHd[ad] = i;
      i.onload = () => { hdSurum++; for (const k of Object.keys(zeminHd)) if (k !== ad) delete zeminHd[k]; };
      i.onerror = () => { zeminHd[ad] = null; };
      i.src = `/web/izo_zemin_${ad}_hd.webp?v=${Date.now()}`;
    }
    return null;
  }
  function parca(ad, u, v, ayna = false) {
    const rh = IHD && AHD ? AHD[ad] : null;
    if (rh) {
      const k = P.ic_hd || 2, [x, y, w, h, ax, ay] = rh, sx = ekX(u, v), sy = ekY(u, v), eski = ctx.imageSmoothingEnabled;
      ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = "high";
      if (!ayna) ctx.drawImage(IHD, x, y, w, h, sx - ax / k, sy - ay / k, w / k, h / k);
      else { ctx.save(); ctx.translate(sx, sy); ctx.scale(-1, 1); ctx.drawImage(IHD, x, y, w, h, -ax / k, -ay / k, w / k, h / k); ctx.restore(); }
      ctx.imageSmoothingEnabled = eski;
      return;
    }
    const r = A[ad]; if (!r) return;
    const [x, y, w, h, ax, ay] = r, sx = Math.round(ekX(u, v)), sy = Math.round(ekY(u, v));
    if (!ayna) { ctx.drawImage(IMG, x, y, w, h, sx - ax, sy - ay, w, h); return; }
    ctx.save(); ctx.translate(sx, sy); ctx.scale(-1, 1); ctx.drawImage(IMG, x, y, w, h, -ax, -ay, w, h); ctx.restore();
  }
  const yuru = (x, y) => y >= 0 && y < P.h && x >= 0 && x < P.w && P.yurur[y][x];
  const ADIM = [[1, 0, 1], [-1, 0, 2], [0, 1, 4], [0, -1, 8]];      // bit: geçişi kapatan bölme

  function yolBul(sx, sy, hx, hy) {
    if (!yuru(hx, hy)) {                               // en yakın yürünebilir hedef
      let en = null, d = 1e9;
      for (let y = hy - 3; y <= hy + 3; y++) for (let x = hx - 3; x <= hx + 3; x++) if (yuru(x, y) && Math.abs(x - hx) + Math.abs(y - hy) < d) { d = Math.abs(x - hx) + Math.abs(y - hy); en = [x, y]; }
      if (!en) return null; [hx, hy] = en;
    }
    if (!yuru(sx, sy)) return null;
    const k = (x, y) => y * P.w + x, onceki = new Int32Array(P.w * P.h).fill(-1), q = [k(sx, sy)];
    onceki[k(sx, sy)] = k(sx, sy);
    for (let i = 0; i < q.length; i++) {
      const c = q[i], x = c % P.w, y = (c / P.w) | 0;
      if (x === hx && y === hy) break;
      for (const [dx, dy, bit] of ADIM) {
        const nx = x + dx, ny = y + dy, nk = k(nx, ny);
        if (!(P.gecis[y][x] & bit) && yuru(nx, ny) && onceki[nk] < 0) { onceki[nk] = c; q.push(nk); }
      }
    }
    if (onceki[k(hx, hy)] < 0) return null;
    const yol = []; let c = k(hx, hy);
    while (c !== k(sx, sy)) { yol.push([c % P.w, (c / P.w) | 0]); c = onceki[c]; }
    return yol.reverse();
  }

  // ---------------------------------------------------------------- sabit nesneler (sıralama anahtarı u+v)
  function sabitHazirla() {
    sabit = [];
    // ters koltuk (kişi sırtı bize dönük) kişinin ÖNÜNDE çizilir; diğer koltuklar kişinin arkasında
    for (const [ad, u0, v0, u1, v1] of P.nesne) sabit.push([(u0 + u1) / 2 + (v0 + v1) / 2 + (ad.startsWith("koltuk_t_") ? 0.3 : (ad.startsWith("koltuk") ? -0.05 : 0)), "m_" + ad, u0, v0, false, ad]);
    for (const [yon, k, i, tur] of P.kenar) {
      const on = tur === "duvar" ? "d" : "b";             // masif iç duvar | cam bölme
      sabit.push(yon === "y" ? [i + 0.5 + k + 0.01, on + "_y", i, k, false] : [k + i + 0.5 + 0.01, on + "_x", k, i, false]);
    }
    sabit.sort((a, b) => a[0] - b[0]);
    for (const o of sabit) o[7] = kutu(o[1], o[2], o[3], o[4]);     // önbellekli çizim için ekran kutusu
    statikBellek.clear();
  }
  // parçanın ekran kutusu (dünya birimi, dönüşüm öncesi): [x0, y0, x1, y1]; aynalıda iki yana genişletilir (kaba ama güvenli)
  // 24 Eki v7: HD atlas yüklüyse kutu HD ölçülerinden (1× kutu HD sprite'tan küçüktü -> önde kalması gereken parça atlanıyordu)
  function kutu(ad, u, v, ayna) {
    const rh = IHD && AHD ? AHD[ad] : null, k = rh ? (P.ic_hd || 2) : 1, r = rh || A[ad]; if (!r) return null;
    const w = r[2] / k, h = r[3] / k, ax = r[4] / k, ay = r[5] / k, sx = ekX(u, v), sy = ekY(u, v);
    return ayna ? [sx - w, sy - ay, sx + w, sy - ay + h] : [sx - ax, sy - ay, sx - ax + w, sy - ay + h];
  }
  const kesisir = (a, b) => a && b && a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3];

  // ---------------------------------------------------------------- aktörler
  function aktorEkle(kod, sprite, koltuk, rol, ad, yerinde = true) {
    const a = { kod, sprite, koltuk, rol, ad, x: koltuk[0] + 0.5, y: koltuk[1] + 0.5, durum: "oturuyor", yol: [], gor: "on", ayna: false,
      kare: 0, sonraki: performance.now() + rnd(30, 240) * 1000, balon: null, bekle: 0, tasi: false, oturYon: koltuk[2] || "on" };
    if (!yerinde) { const [ex, ey] = P.noktalar.cikis; a.x = ex + 0.5; a.y = ey + 0.5; a.durum = "yuruyor"; git(a, a.koltuk); a.donus = true; }
    aktorler.set(kod, a); return a;
  }
  const ayakKaro = (a) => [Math.floor(a.x), Math.floor(a.y)];
  function git(a, [hx, hy]) {
    const [sx, sy] = ayakKaro(a); const yol = yolBul(sx, sy, hx, hy);
    if (!yol) { a.durum = "oturuyor"; a.x = a.koltuk[0] + 0.5; a.y = a.koltuk[1] + 0.5; return false; }
    a.yol = yol; a.durum = "yuruyor"; return true;
  }
  function koltugaDon(a) { a.hedefKoltuk = true; git(a, a.koltuk); }
  // çıkışa yol yoksa oyuncu masada "ayrılacak" kalıp silinmiyordu (koltuğa yenisi üstüne çiziliyor, harita büyüyordu)
  function cik(a) { a.ayrilacak = true; if (!git(a, P.noktalar.cikis)) aktorler.delete(a.kod); }

  function personelGuncelle(ilk = false) {
    const v = vardiya(), h = new Date().getHours() + new Date().getMinutes() / 60;
    const patronBurada = h >= 8.75 && h < 18.5, gun = gunNo();
    const aksamCift = ciftKod(gun), sabahCift = ciftKod(gun - 1);
    const patronOnce = aktorler.get("patron");
    for (const p of P.personel) {
      let burada = p.vardiya === v;
      if (p.kod === "patron") burada = patronBurada;
      if (p.saat && !(h >= p.saat[0] && h < p.saat[1])) burada = false;             // Mete/Cüneyt/Cem: 10–16
      if (p.kod === aksamCift && h >= 18 && h < 18.5) burada = true;             // akşam çifti patronu bekler
      if (p.kod === sabahCift && p.vardiya === "gunduz" && h < 9) burada = patronBurada;   // sabah onunla gelir
      if (["finans", "lab_spot", "lab_kaldirac", "sekreter"].includes(p.kod) && v === "aksam" && h >= 18 && h < 18.75) burada = true;
      const a = aktorler.get(p.kod);
      if (burada && !a) aktorEkle(p.kod, "k_" + p.kod, [p.koltuk[0], p.koltuk[1], p.yon || "on"], p.oda, p.ad, ilk);
      else if (!burada && a && !a.ayrilacak) { if (ilk) aktorler.delete(p.kod); else cik(a); }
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
  }

  function kadroGuncelle(kadro) {
    for (const [oda, liste] of Object.entries(kadro || {})) {
      const harf = oda === "spot_oda" ? "s" : "k";
      const yeni = new Set(liste.map((t) => `t:${t.id}`));
      for (const [k, a] of aktorler) if (a.rol === oda && !yeni.has(k) && !a.ayrilacak) cik(a);
      const dolu = new Set([...aktorler.values()].filter((a) => a.rol === oda && !a.ayrilacak).map((a) => a.koltukNo));
      for (const t of liste) {
        const k = `t:${t.id}`;
        kadroBilgi[k] = { id: t.id, puan: t.puan, deneme: t.deneme, oda };
        if (aktorler.has(k)) { const a = aktorler.get(k); a.ad = t.ad; a.deneme = t.deneme; continue; }
        let no = kadroHarita[k]; if (no === undefined || dolu.has(no)) { no = 0; while (dolu.has(no)) no++; }
        if (no >= P.koltuk[oda].length) continue;
        dolu.add(no); kadroHarita[k] = no;
        const a = aktorEkle(k, `k_t${harf}${crc32(String(t.id)) % 24}`, P.koltuk[oda][no], oda, t.ad, sonOlayId === 0);
        a.koltukNo = no; a.deneme = t.deneme;
      }
    }
  }

  function balon(kod, metin, renk = "#2B2440", sn = 6) {
    const a = typeof kod === "string" ? aktorler.get(kod) : kod;
    if (a && metin) a.balon = { metin: metin.length > 70 ? metin.slice(0, 68) + "…" : metin, renk, bitis: performance.now() + sn * 1000 };
  }
  function masaSefi(taraf) {
    const v = vardiya(), k = taraf === "spot" ? { gunduz: "spot_masa", aksam: "spot_aksam", gece: "spot_gece" } : { gunduz: "kaldirac_masa", aksam: "kal_aksam", gece: "kal_gece" };
    return aktorler.get(k[v]) || aktorler.get(k.gunduz);
  }

  function olaylar(lst) {
    const yeni = (lst || []).filter((o) => o.id > sonOlayId).sort((a, b) => a.id - b.id);
    if (sonOlayId === 0) { sonOlayId = Math.max(0, ...(lst || []).map((o) => o.id)); return; }
    for (const o of yeni) {
      sonOlayId = Math.max(sonOlayId, o.id);
      let v = {}; try { v = JSON.parse(o.veri || "{}"); } catch { /* */ }
      if (o.tur === "acilis" || o.tur === "kapanis") efekt(o.taraf, o.tur, v);
      if (o.tur === "acilis") {
        balon(masaSefi(o.taraf), `${o.taraf === "spot" ? "ALIM" : "AÇILIŞ"} · ${v.sembol || ""}${v.yon ? " " + v.yon.toUpperCase() : ""}`, "#0B7A5F");
        const tr = [...aktorler.values()].find((a) => a.ad === v.trader); if (tr) balon(tr, "aldım!", "#0B7A5F", 4);
      } else if (o.tur === "kapanis") {
        const s = v.sonuc || 0; balon(masaSefi(o.taraf), `${v.sembol || ""} ${s >= 0 ? "+" : "−"}%${Math.abs(s * 100).toFixed(1)}`, s >= 0 ? "#0B7A5F" : "#B3261E");
        if (s > 0.5) balon("patron", "İşte budur!", "#8A5A00", 4);
      } else if (o.tur === "kadro") {
        balon("gozcu", o.metin.split("·")[0], "#6B2A6F", 7);
      } else if (o.tur === "uyari") {
        const d = aktorler.get("denetci") || aktorler.get("bilgi_islem"); if (d) balon(d, "Bir sorun var, bakıyorum!", "#B3261E");
      } else if (o.tur === "cekim") { balon("finans", "Para ana cüzdana gidiyor.", "#8A5A00"); }
    }
  }

  // ---------------------------------------------------------------- davranış
  const NOKTA = () => ["kahve", "su", "cay", "otomat", "wc", "bekleme"].map((k) => P.noktalar[k]);
  function davran(a, now) {
    if (a.durum !== "oturuyor" || now < a.sonraki || a.ayrilacak) return;
    a.sonraki = now + (AYAKTA.has(a.kod) ? rnd(20, 70) : rnd(90, 420)) * 1000;
    if (a.kod === "patron") {                          // patron anları: para sayma, puro molası, sekretere uğrama, ofis turu
      const r = Math.random();
      if (r < 0.32) { a.para = now + 45000; balon(a, sec(SAHNE.para) || "Bir, iki, üç...", "#2C6B35", 6); return; }
      if (r < 0.52) { a.puro = true; git(a, P.noktalar.pencere_makam); return; }
      if (r < 0.72) {                                 // flört: oturan bir kadının masasının yanına
        const hedef = sec([...aktorler.values()].filter((x) => x.durum === "oturuyor" && kadinMi(x.kod)));
        if (hedef) {
          const [kx, ky] = hedef.koltuk;
          for (const [dx, dy] of [[1, 0], [-1, 0], [0, -1], [1, -1], [-1, -1], [0, 1], [1, 1], [-1, 1]]) {
            const nx = kx + dx, ny = ky + dy;
            if (nx < 0 || ny < 0 || nx >= P.w || ny >= P.h || !P.yurur[ny][nx]) continue;
            if (git(a, [nx, ny])) { a.flortHedef = hedef; return; }
          }
        }
      }
      if (r < 0.9) { a.tur = sec(P.odalar.filter((o) => o.kod !== "makam").map((o) => P.noktalar[`oda_${o.kod}`])); git(a, a.tur); return; }
      return;
    }
    if (a.kod === "cayci") { const h = sec([...aktorler.values()].filter((x) => x.durum === "oturuyor" && x !== a)); if (h) { a.tasi = true; git(a, [h.koltuk[0] + 1, h.koltuk[1]]); a.servis = h; } return; }
    if (a.kod === "temizlik" || a.kod === "guvenlik") { git(a, sec(P.odalar.map((o) => P.noktalar[`oda_${o.kod}`]))); return; }
    if (ASK_ES[a.kod]) {                                // çift birbirinin yanına gider; Cem Mete'nin etrafında dolaşır
      const es = aktorler.get(ASK_ES[a.kod]);
      if (es && es.durum === "oturuyor" && Math.random() < 0.5) { git(a, [es.koltuk[0], es.koltuk[1] + 1]); return; }
      if (Math.random() < 0.4) git(a, sec(NOKTA().slice(0, 4)));
      return;
    }
    if (Math.random() < 0.18) {                         // bir arkadaşının masasına sohbete
      const ark = sec([...aktorler.values()].filter((x) => x.rol === a.rol && x !== a && x.durum === "oturuyor"));
      if (ark) { git(a, [ark.koltuk[0] + 1, ark.koltuk[1]]); a.sohbet = ark; return; }
    }
    if (Math.random() < 0.55) git(a, sec(NOKTA()));
  }
  function adim(a, dt, now) {
    if (a.durum === "yuruyor") {
      if (!a.yol.length) {
        if (a.ayrilacak) { aktorler.delete(a.kod); return; }
        if (a.hedefKoltuk || a.donus) { a.durum = "oturuyor"; a.hedefKoltuk = a.donus = false; a.x = a.koltuk[0] + 0.5; a.y = a.koltuk[1] + 0.5; a.gor = "on"; a.ayna = false; a.tasi = false; return; }
        a.durum = "bekliyor"; a.bekle = now + rnd(4, 14) * 1000;
        if (a.sohbet) { balon(a, sec(["Bak şu grafiğe!", "Bu token uçar mı?", "Kahve içtin mi?", "Stop yine çalıştı...", "Bugün hareketli!"]), "#2B2440", 4); a.sohbet = null; }
        if (a.servis) { balon(a.servis, "Sağ ol Hatice Abla!", "#2B2440", 3); a.servis = null; }
        if (a.puro) { balon(a, sec(SAHNE.puro) || "Puro molası.", "#5A3A1A", 7); a.puro = false; a.bekle = now + 16000; }
        if (a.flortHedef) {                             // flört: hedefe dön, iltifat et; o da cevap versin
          const h = a.flortHedef, dx = h.x - a.x, dy = h.y - a.y;
          if (Math.abs(dx) >= Math.abs(dy)) { a.gor = dx < 0 ? "arka" : "on"; a.ayna = dx > 0; } else { a.gor = dy > 0 ? "on" : "arka"; a.ayna = dy < 0; }
          const [p_, k_] = sec(SAHNE.flort) || ["Bugün çok şıksın.", "Teşekkürler Patron Bey."];
          balon(a, p_, "#B0306A", 6); setTimeout(() => balon(h, k_, "#B0306A", 6), 3200);
          a.flortHedef = null; a.bekle = now + 11000;
        }
        if (a.sekreterde) {
          const [p_, s_] = sec(SAHNE.sekreter) || ["Selin Hanım, raporlar?", "Masanızda Patron Bey."];
          a.gor = "arka"; a.ayna = false; balon(a, p_, "#B0306A", 6);    // sekretere (−gx) döner
          setTimeout(() => balon("sekreter", s_, "#2B2440", 6), 3500);
          a.sekreterde = false; a.bekle = now + 12000;
        }
        return;
      }
      const [tx, ty] = a.yol[0], hx = tx + 0.5, hy = ty + 0.5, hiz = (a.kod === "temizlik" ? 0.9 : a.kod === "guvenlik" ? 1.2 : 1.9) * dt;
      const dx = hx - a.x, dy = hy - a.y, d = Math.hypot(dx, dy);
      if (d <= hiz) { a.x = hx; a.y = hy; a.yol.shift(); } else { a.x += dx / d * hiz; a.y += dy / d * hiz; }
      // +gx: güneydoğu (ön, aynalı) · +gy: güneybatı (ön) · −gx: kuzeybatı (arka) · −gy: kuzeydoğu (arka, aynalı)
      if (Math.abs(dx) > Math.abs(dy)) { a.gor = dx > 0 ? "on" : "arka"; a.ayna = dx > 0; } else { a.gor = dy > 0 ? "on" : "arka"; a.ayna = dy < 0; }
      a.kare = Math.floor(now / 140) % 4;
    } else if (a.durum === "bekliyor" && now > a.bekle) {
      if (a.tur && Math.random() < 0.5 && a.kod === "patron") { a.tur = null; git(a, sec(P.odalar.map((o) => P.noktalar[`oda_${o.kod}`]))); }
      else koltugaDon(a);
    // 24 Eki: oturma kıpırtısı iki ortak fazda (her kişi kendi temposundaydı -> neredeyse her an bir kare değişiyor, boşta ~6 kare/sn)
    } else if (a.durum === "oturuyor") a.kare = Math.floor(now / 800 + (a.kod.length % 2) * 0.5) % 2;
  }
  function kareAd(a, now) {
    if (a.durum === "yuruyor") return `${a.sprite}_${a.gor}_${a.tasi ? "tasi" : "yuru" + a.kare}`;
    if (a.durum === "oturuyor") return AYAKTA.has(a.kod) ? `${a.sprite}_on_dur` : `${a.sprite}_${a.oturYon || "on"}_otur${a.balon ? 0 : a.kare}`;
    if (a.balon && Math.floor(now / 500) % 2) return `${a.sprite}_on_el`;
    return `${a.sprite}_${a.gor}_dur`;
  }

  // ---------------------------------------------------------------- v3: efekt, ışık, dış yaşam, kamera
  const odaMerkez = (kod) => { const o = P.odalar.find((x) => x.kod === kod); return o ? [(o.x0 + o.x1 + 1) / 2, (o.y0 + o.y1 + 1) / 2] : null; };
  function efekt(taraf, tur, v) {                       // işlem anında masadan yükselen yazı + tabanda yayılan halka
    const m = odaMerkez(`${taraf}_masa`); if (!m) return;
    const s = v.sonuc || 0, kap = tur === "kapanis";
    const metin = kap ? `${v.sembol || ""} ${s >= 0 ? "+" : "−"}%${Math.abs(s * 100).toFixed(1)}` : `${taraf === "spot" ? "ALIM" : "AÇILIŞ"} ${v.sembol || ""}`;
    efektler.push({ u: m[0], v: m[1], metin, renk: kap ? (s >= 0 ? "#1DB57F" : "#E04A3F") : "#3B8FE0", t0: performance.now() });
    if (efektler.length > 8) efektler.shift();
  }
  // saatin kesirli değerine göre kademesiz gün ışığı (şafak turuncu · öğle nötr · akşam mor · gece lacivert)
  const ISIK = [[0, [18, 22, 78, 0.30]], [5, [18, 22, 78, 0.28]], [6.5, [255, 150, 90, 0.10]], [8, [255, 200, 150, 0]], [16.5, [255, 180, 120, 0]],
    [18, [255, 140, 70, 0.10]], [19.5, [80, 45, 150, 0.15]], [22, [18, 22, 78, 0.27]], [24, [18, 22, 78, 0.30]]];
  const saatK = () => { const d = new Date(); return d.getHours() + d.getMinutes() / 60; };
  function isik(h) {
    for (let i = 1; i < ISIK.length; i++) if (h <= ISIK[i][0]) {
      const [h0, a] = ISIK[i - 1], [h1, b] = ISIK[i], f = (h - h0) / (h1 - h0);
      return a.map((x, j) => x + (b[j] - x) * f);
    }
    return ISIK[0][1];
  }
  const geceMi = (h) => h >= 18.25 || h < 6.75;
  const bulutVar = (h) => h >= 7 && h < 19;
  function ortam(now, dt) {
    const D = P.dis || {}; if (!D.serit) return;
    // cadde trafiği: iki şerit, rastgele aralıkla
    if (now - sonAraba > rnd(7000, 20000) && arabalar.length < 4) {
      sonAraba = now; const ileri = Math.random() < 0.5, i = Math.floor(Math.random() * 8);
      arabalar.push({ sp: `a_${i}_${ileri ? "ileri" : "geri"}`, u: ileri ? -45 : P.w + 55, v: D.serit[ileri ? 1 : 0], du: ileri ? 1 : -1, hiz: rnd(3.2, 5.2) });
    }
    for (let i = arabalar.length - 1; i >= 0; i--) {
      const a = arabalar[i]; a.u += a.du * a.hiz * dt;
      if (a.u < -50 || a.u > P.w + 60) arabalar.splice(i, 1);
    }
    // patronun Lambo'su: patron gelince caddeden otoparka girer, giderken çıkar
    const pt = aktorler.get("patron"), burada = !!(pt && !pt.ayrilacak);
    if (lambo.durum === "ilk") lambo.durum = burada ? "park" : "yok";
    const O = D.otopark || {}, [lu, lv] = O.lambo || [46, 44.2], serit = D.serit[1], seritOrt = (O.v1 || 44) + 4.1, cikisU = (O.pu1 || 64) + 1.5;
    if (burada && lambo.durum === "yok") {
      lambo.yol = [[-45, serit, cikisU, serit, "a_lambo_ileri", false, 6], [cikisU, serit, cikisU, seritOrt, "a_lambo_geri", true, 3.5],
        [cikisU, seritOrt, lu, seritOrt, "a_lambo_geri", false, 3.5], [lu, seritOrt, lu, lv, "a_lambo_ileri", true, 1.5]];
      lambo.durum = "geliyor"; lambo.t = 0;
    } else if (!burada && lambo.durum === "park") {
      lambo.yol = [[lu, lv, lu, seritOrt, "a_lambo_ileri", true, 1.8], [lu, seritOrt, cikisU, seritOrt, "a_lambo_ileri", false, 3.5],
        [cikisU, seritOrt, cikisU, serit, "a_lambo_ileri", true, 3.5], [cikisU, serit, P.w + 60, serit, "a_lambo_ileri", false, 6]];
      lambo.durum = "gidiyor"; lambo.t = 0;
    }
    if (lambo.yol.length) {
      const [u0, v0, u1, v1, sp, ay, hiz] = lambo.yol[0], L = Math.hypot(u1 - u0, v1 - v0) || 1;
      lambo.t += hiz * dt / L; const f = Math.min(1, lambo.t);
      lambo.u = u0 + (u1 - u0) * f; lambo.v = v0 + (v1 - v0) * f; lambo.sp = sp; lambo.ayna = ay;
      if (f >= 1) { lambo.yol.shift(); lambo.t = 0; if (!lambo.yol.length) lambo.durum = lambo.durum === "geliyor" ? "park" : "yok"; }
    } else if (lambo.durum === "park") { lambo.u = lu; lambo.v = lv; lambo.sp = "a_lambo_ileri"; lambo.ayna = true; }
    for (let i = efektler.length - 1; i >= 0; i--) if (now - efektler[i].t0 > 3200) efektler.splice(i, 1);
  }
  function disCiz(now, h) {                             // trafik + Lambo + bulut gölgeleri + gece lambaları (dünya dönüşümünde)
    for (const a of arabalar) if (!hdParca(ctx, a.sp, a.u, a.v, false)) parca(a.sp, a.u, a.v, false);
    if (lambo.durum !== "yok" && lambo.durum !== "ilk" && !hdParca(ctx, lambo.sp, lambo.u, lambo.v, lambo.ayna)) parca(lambo.sp, lambo.u, lambo.v, lambo.ayna);
    if (bulutVar(h)) {
      const g = P.gorus_tam || [0, 0, P.gen, P.yuk], span = g[2] - g[0] + 700;
      ctx.fillStyle = "rgba(20,30,70,.07)";
      for (let i = 0; i < 4; i++) {                    // bulut başına TEK yol (üst üste binen elipsler koyu leke yapmasın)
        const x = g[0] - 350 + ((i * 523 + now * 0.011) % span), y = g[1] + 80 + ((i * 271) % Math.max(1, g[3] - g[1] - 160));
        ctx.beginPath();
        for (const [dx, dy, rx, ry] of [[0, 0, 120, 46], [90, -14, 90, 40], [-80, 10, 80, 32], [40, 24, 100, 30]]) {
          ctx.moveTo(x + dx + rx, y + dy); ctx.ellipse(x + dx, y + dy, rx, ry, 0, 0, Math.PI * 2);
        }
        ctx.fill("nonzero");
      }
    }
  }
  function lambaCiz(h) {                               // gece: sokak lambaları + farlar (karartmadan SONRA, ışık olarak)
    if (geceMi(h)) {
      ctx.globalCompositeOperation = "lighter";
      for (const [u, v] of (P.dis && P.dis.lambalar) || []) {
        const x = ekX(u + 0.5, v + 0.5) + 6, y = ekY(u + 0.5, v + 0.5);
        ctx.fillStyle = "rgba(255,214,130,.13)"; ctx.beginPath(); ctx.ellipse(x, y + 2, 30, 15, 0, 0, 7); ctx.fill();
        const gr = ctx.createRadialGradient(x, y - 56, 0, x, y - 56, 13);
        gr.addColorStop(0, "rgba(255,236,170,.75)"); gr.addColorStop(1, "rgba(255,236,170,0)");
        ctx.fillStyle = gr; ctx.fillRect(x - 13, y - 69, 26, 26);
      }
      const far = (a, sp) => {                          // farlar: gidiş yönünde ışık konisi
        const ileri = sp.endsWith("ileri"), x = ekX(a.u + (ileri ? 2.2 : -0.2), a.v + 0.5), y = ekY(a.u + (ileri ? 2.2 : -0.2), a.v + 0.5);
        ctx.fillStyle = "rgba(255,240,190,.22)"; ctx.beginPath(); ctx.ellipse(x + (ileri ? 14 : -14), y + (ileri ? 7 : -7), 20, 8, ileri ? 0.46 : 0.46, 0, 7); ctx.fill();
      };
      for (const a of arabalar) far(a, a.sp);
      if (lambo.yol.length && !lambo.ayna) far(lambo, lambo.sp);
      ctx.globalCompositeOperation = "source-over";
    }
  }
  // kamera: kam = null (sığdır) | {k: yakınlık ≥1, cx, cy: ekran ortasındaki dünya noktası}
  // 24 Eki v7: en fazla HD atlasın keskin kaldığı ölçek (ekran pikseli başına ≥1 atlas pikseli) — ötesi bulanıklaşıyordu
  const kMax = () => Math.max(1.5, Math.min(6, (P.ic_hd || 2) / (tabanO * (dpr || 1))));
  function kamSimdi() { return kam || { k: 1, cx: (kapW / 2 - tabanX) / tabanO, cy: (kapH / 2 - tabanY) / tabanO }; }
  function kamSinir() {
    if (!kam) return; const g = P.gorus_tam || [0, 0, P.gen, P.yuk];
    kam.k = Math.max(1, Math.min(kMax(), kam.k)); kam.cx = Math.max(g[0], Math.min(g[2], kam.cx)); kam.cy = Math.max(g[1], Math.min(g[3], kam.cy));
  }
  function kameraUygula() {
    if (!kam) { olcek = tabanO; ofx = tabanX; ofy = tabanY; return; }
    olcek = tabanO * kam.k; ofx = Math.round(kapW / 2 - kam.cx * olcek); ofy = Math.round(kapH / 2 - kam.cy * olcek);
  }
  function yakinlas(kat, mx = kapW / 2, my = kapH / 2) {
    const k1 = Math.max(1, Math.min(kMax(), kamSimdi().k * kat)); kamHedef = null;
    kisiHover = null; hover = null; const ip = document.getElementById("ofis-ipucu"); if (ip) ip.hidden = true;   // kart eski yerde asılı kalmasın
    if (k1 <= 1.001) kam = null;
    else {
      const wx = (mx - ofx) / olcek, wy = (my - ofy) / olcek, o1 = tabanO * k1;
      kam = { k: k1, cx: (kapW / 2 - (mx - wx * o1)) / o1, cy: (kapH / 2 - (my - wy * o1)) / o1 }; kamSinir();
    }
    kameraUygula(); sonKamera = performance.now();
  }
  function odayaUc(o) {
    const pl = odaPoligon(o), xs = pl.map((p) => p[0]), ys = pl.map((p) => p[1]);
    const w = Math.max(...xs) - Math.min(...xs), hh = Math.max(...ys) - Math.min(...ys) + 60;
    const k = Math.max(1.4, Math.min(kMax(), Math.min(kapW / (w * 1.25), kapH / (hh * 1.25)) / tabanO));
    kamHedef = { k, cx: (Math.max(...xs) + Math.min(...xs)) / 2, cy: (Math.max(...ys) + Math.min(...ys)) / 2 - 20 };
  }
  function kisiBul(e) {
    const r = cv.getBoundingClientRect(), X = (e.clientX - r.left - ofx) / olcek, Y = (e.clientY - r.top - ofy) / olcek, now = performance.now();
    const l = [...aktorler.values()].sort((a, b) => (b.x + b.y) - (a.x + a.y));
    for (const a of l) {
      const sp = kareAd(a, now), k = kutu(sp, a.x, a.y, a.durum === "oturuyor" ? false : a.ayna);
      if (k && X >= k[0] + 4 && X <= k[2] - 4 && Y >= k[1] + 2 && Y <= k[3]) return a;
    }
    return null;
  }
  function kisiIpucu(a) {
    const b = kadroBilgi[a.kod];
    if (b) return `${a.ad} · ${b.oda === "spot_oda" ? "spot" : "kaldıraç"} ${b.deneme ? "denemede" : "odada"} · puan ${b.puan == null ? "—" : Math.round(b.puan)} — tıkla: karne`;
    const p = P.personel.find((x) => x.kod === a.kod);
    return p ? `${p.ad} · ${p.unvan}` : a.ad || a.kod;
  }
  function hud(c, now) {                                // sol üst durum şeridi (ekran katmanı)
    const C = typeof Canli !== "undefined" ? Canli.son : null, d = new Date();
    const pct = (x) => (x == null ? "—" : `${x >= 0 ? "+" : "−"}%${Math.abs(x * 100).toFixed(2)}`);
    const it = Math.floor((Date.now() - new Date(2026, 9, 24, 5, 30).getTime()) / 86400000) + 1;
    const satir = [[`${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")} · ${{ gunduz: "GÜNDÜZ", aksam: "AKŞAM", gece: "GECE" }[vardiya()]}`, "#E8E4FF"]];
    if (C) for (const [t, ad] of [["spot", "SPOT"], ["kaldirac", "KALDIRAÇ"]]) {
      const k = C[t].kasa.kar_zarar_pct;
      satir.push([`${ad} ${pct(k)} · ${C[t].acik.length} açık · oda ${C[t].oda.n}/${C[t].oda.max}`, k >= 0 ? "#7DE3B5" : "#FF9A8F"]);
    }
    if (it >= 1 && it <= 7) satir.push([`İLERİ TEST · GÜN ${it}/7`, "#FFD978"]);
    c.font = "16px VT323"; c.textAlign = "left";
    // sol ALT: sol üst köşe spot masası ve makamın üstüne düşüyordu; alt köşe çim/otopark
    const w = Math.max(...satir.map(([s]) => c.measureText(s).width)) + 18, hh = satir.length * 17 + 10, y0 = kapH - hh - 10;
    c.fillStyle = "rgba(24,22,44,.82)"; c.fillRect(10, y0, w, hh); c.fillStyle = "#4A4570"; c.fillRect(10, y0, 3, hh);
    satir.forEach(([s, r], i) => { c.fillStyle = r; c.fillText(s, 20, y0 + 16 + i * 17); });
    return `${d.getMinutes()}|${C ? C.ts : 0}`;
  }
  function odaCipi(o) {                                // oda etiketinin altında canlı veri
    const C = typeof Canli !== "undefined" ? Canli.son : null; if (!C) return null;
    const t = o.kod.startsWith("spot") ? "spot" : (o.kod.startsWith("kaldirac") ? "kaldirac" : null);
    if (o.kod.endsWith("_masa") && t) {
      const b = C[t].bugun || {}, p = b.pnl || 0, birim = t === "spot" ? " SOL" : "$";
      const ps = t === "spot" ? `${p >= 0 ? "+" : "−"}${Math.abs(p).toFixed(3)}${birim}` : `${p >= 0 ? "+" : "−"}${birim}${Math.abs(p).toFixed(2)}`;
      return [`${C[t].acik.length} açık · bugün ${ps}`, p >= 0 ? "#0B7A5F" : "#B3261E"];
    }
    if (o.kod.endsWith("_oda") && t) return [`${C[t].oda.n}/${C[t].oda.max} · ${C[t].oda.deneme} deneme`, "#3A3560"];
    if (o.kod === "finans") { const u = C.spot.kasa.toplam_usd + C.kaldirac.kasa.toplam_usd; return [`kasa $${u.toFixed(0)}`, "#8A5A00"]; }
    return null;
  }

  // ---------------------------------------------------------------- çizim
  function odaPoligon(o, z = 0) {
    return [[o.x0, o.y0], [o.x1 + 1, o.y0], [o.x1 + 1, o.y1 + 1], [o.x0, o.y1 + 1]].map(([u, v]) => [ekX(u, v), ekY(u, v, z)]);
  }
  // v4b: 3B görünümlü ağaçlar HD atlastan, yumuşatılarak (yakınlaşınca piksellenmez). arka: u<0 ya da v<0 (arka duvarların
  // ardında, binadan önce çizilir); diğerleri binanın önünde/yanında, ondan sonra.
  // v5: araba, lamba, bank, çeşme de aynı HD atlasta (izo_hd.png); hd_nesne: [çapa u, çapa v, ad, ayna] derinlik sıralı
  function hdParca(c, ad, u, v, ayna) {
    const D = P.dis, r = AGAC && D && D.hd_atlas ? D.hd_atlas[ad] : null;
    if (!r) return false;
    const k = D.hd || 3, [x, y, w, h, ax, ayy] = r, X = ekX(u, v), Y = ekY(u, v), eski = c.imageSmoothingEnabled;
    c.imageSmoothingEnabled = true; c.imageSmoothingQuality = "high";
    if (ayna) { c.save(); c.translate(X, Y); c.scale(-1, 1); c.drawImage(AGAC, x, y, w, h, -ax / k, -ayy / k, w / k, h / k); c.restore(); }
    else c.drawImage(AGAC, x, y, w, h, X - ax / k, Y - ayy / k, w / k, h / k);
    c.imageSmoothingEnabled = eski;
    return true;
  }
  function agacCiz(c, arka) {
    const D = P.dis; if (!AGAC || !D || !D.hd_nesne) return;
    for (const [u, v, ad, ay] of D.hd_nesne) if ((u < 0 || v < 0) === arka) hdParca(c, ad, u, v, ay);
  }
  // v3: önbellek anahtarında kamera YOK; kamera hareket ederken eski önbellek dönüştürülerek çizilir (kaydırma/yakınlaşma
  // sırasında her karede ~3 M piksel yeniden çizilmesin), kamera 180 ms durunca yeni konumda bir kez yeniden üretilir
  // v7: iki önbellek — tam (zemin + tüm sabit parçalar) ve yalnız zemin (bos=true; kirli bölgelerin altlığı)
  function statik(v, yanip, now, bos = false) {
    const taban = `${VAKIT[v]}|${cv.width}x${cv.height}|${dpr}|${hover ? hover.kod : ""}|hd${hdSurum}`;
    if (statikBellek.taban !== taban) { statikBellek.clear(); statikBellek.taban = taban; }
    const anahtar = (bos ? "z" : "t") + (bos ? 0 : yanip);
    let t = statikBellek.get(anahtar);
    if (t && (t.o === olcek && t.x === ofx && t.y === ofy || now - sonKamera < 180)) return t;
    t = document.createElement("canvas"); t.width = cv.width; t.height = cv.height; t.o = olcek; t.x = ofx; t.y = ofy;
    const c = t.getContext("2d"), asil = ctx;
    ctx = c;                                           // parca() global ctx'e çizer
    try {
      c.setTransform(olcek * dpr, 0, 0, olcek * dpr, ofx * dpr, ofy * dpr);
      c.imageSmoothingEnabled = olcek * dpr < 0.999;
      if (zemin.dis && P.dis) c.drawImage(zemin.dis, -P.dis.dx, -P.dis.dy);   // bahçe, otopark, gölgeler
      agacCiz(c, true);                                // binanın arkasındaki ağaçlar (duvarların altında kalır)
      const zh = zeminAl(v);
      if (zh) {                                        // HD zemin + duvarlar (P.ic_hd×), yumuşatılarak
        const k = P.ic_hd || 2, es = c.imageSmoothingEnabled;
        c.imageSmoothingEnabled = true; c.imageSmoothingQuality = "high";
        c.drawImage(zh, 0, 0, zh.width / k, zh.height / k); c.imageSmoothingEnabled = es;
      } else c.drawImage(zemin[VAKIT[v]], 0, 0);
      agacCiz(c, false);
      if (hover) {                                     // seçili odanın tabanı
        c.fillStyle = "rgba(255,214,90,.30)"; c.beginPath();
        odaPoligon(hover).forEach(([x, y], i) => (i ? c.lineTo(x, y) : c.moveTo(x, y))); c.closePath(); c.fill();
      }
      if (!bos) for (const [, s, u, vv, ayna, ad] of sabit) {
        let sp = s; if (ad && yanip && P.anim[ad]) sp = "m_" + P.anim[ad];
        parca(sp, u, vv, ayna);
      }
    } finally { ctx = asil; }
    statikBellek.set(anahtar, t);
    return t;
  }

  function ciz(now) {
    if (!cv.width || !cv.height) return;               // boyutsuz tuval (açılış/gizleme): boş önbellek drawImage hatası veriyordu
    const v = vardiya();
    const yanip = Math.floor(now / 900) % 2;
    const h = saatK();
    ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.clearRect(0, 0, cv.width, cv.height);
    const bas = (st) => {                              // önbelleği ekrana (kamera harekette: yeni dönüşüme taşıyarak)
      if (st.o === olcek && st.x === ofx && st.y === ofy) { ctx.drawImage(st, 0, 0); return; }
      const s = olcek / st.o; ctx.imageSmoothingEnabled = false;
      ctx.drawImage(st, (ofx - st.x * s) * dpr, (ofy - st.y * s) * dpr, st.width * s, st.height * s);
    };
    const dunya = () => ctx.setTransform(olcek * dpr, 0, 0, olcek * dpr, ofx * dpr, ofy * dpr);
    bas(statik(v, yanip, now));
    dunya();
    ctx.imageSmoothingEnabled = olcek * dpr < 0.999;
    // 24 Eki v7: KİRLİ BÖLGE yeniden birleştirme — kişilerin kutularına kırpılır; orada yalnız-zemin önbelleği basılır, üstüne
    // o bölgeye değen sabit parçalar + kişiler derinlik sırasıyla BİR kez çizilir. (Eski yol: tam önbelleğin üstüne "öndeki"
    // parçalar ikinci kez çiziliyordu -> yarı saydam cam/gölge kişi geçerken koyulaşıp geri dönüyordu; 1× kutularla da HD
    // parçalar kaçıyordu -> üst üste binme.)
    const kisiler = [], kirli = [];
    for (const a of aktorler.values()) {
      const sp = kareAd(a, now), ay = a.durum === "oturuyor" ? false : a.ayna, b = kutu(sp, a.x, a.y, ay);
      kisiler.push([a.x + a.y, sp, a.x, a.y, ay, null, a, b]);
      if (b) kirli.push([b[0] - 1, b[1] - 1, b[2] + 1, b[3] + 1]);
    }
    for (let i = 0; i < kirli.length; i++) for (let j = i + 1; j < kirli.length; j++) {   // çakışan bölgeleri birleştir
      if (kesisir(kirli[i], kirli[j])) {
        const a = kirli[i], b = kirli.splice(j, 1)[0];
        kirli[i] = [Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.max(a[2], b[2]), Math.max(a[3], b[3])]; j = i;
      }
    }
    if (kirli.length) {
      ctx.save(); ctx.beginPath();
      for (const r of kirli) ctx.rect(r[0], r[1], r[2] - r[0], r[3] - r[1]);
      ctx.clip();
      ctx.setTransform(1, 0, 0, 1, 0, 0); bas(statik(v, yanip, now, true)); dunya();
      ctx.imageSmoothingEnabled = olcek * dpr < 0.999;
      const liste = kisiler.slice();
      for (const o of sabit) if (o[7] && kirli.some((r) => kesisir(o[7], r))) liste.push(o);
      liste.sort((p, q) => p[0] - q[0]);
      for (const [, s, u, vv, ayna, ad] of liste) {
        let sp = s; if (ad && yanip && P.anim[ad]) sp = "m_" + P.anim[ad];
        parca(sp, u, vv, ayna);
      }
      ctx.restore();
    }
    const pt = aktorler.get("patron");                  // puro dumanı + masada para desteleri
    if (pt) {
      const px = ekX(pt.x, pt.y), py = ekY(pt.x, pt.y) - (pt.durum === "oturuyor" ? 20 : 25) + (pt.ayna ? 0 : 0);
      const yon = pt.ayna ? -1 : 1;
      for (let i = 0; i < 5; i++) {
        const f = ((now / 900) + i / 5) % 1;
        ctx.fillStyle = `rgba(236,236,242,${(0.75 * (1 - f)).toFixed(2)})`;
        const r = 1.5 + f * 3;
        ctx.beginPath(); ctx.arc(px + yon * (7 + Math.sin(f * 6 + i) * 2), py - 2 - f * 22, r, 0, 7); ctx.fill();
      }
      if (pt.para && now < pt.para) {
        const mx = ekX(5.0, 3.55), my = ekY(5.0, 3.55, 17);
        for (const [dx, dy, k] of [[-14, 2, 5], [-3, 4, 7], [8, 1, 4], [16, 5, 3]]) for (let i = 0; i < k; i++) {
          ctx.fillStyle = "#2C6B35"; ctx.fillRect(mx + dx, my + dy - i * 2, 9, 3);
          ctx.fillStyle = "#4FA35A"; ctx.fillRect(mx + dx + 1, my + dy - i * 2, 7, 2);
          ctx.fillStyle = "#E9E2B0"; ctx.fillRect(mx + dx + 3, my + dy - i * 2, 2, 2);
        }
        const f = (now / 700) % 1;                       // sayılan banknot havada
        ctx.fillStyle = "#5DBB68"; ctx.fillRect(px - 10 + f * 14, py - 18 - Math.sin(f * 3.14) * 10, 7, 3);
      } else if (pt.para) pt.para = 0;
    }
    disCiz(now, h);
    for (const e of efektler) {                        // işlem halkası: masa tabanında yayılan elips
      const f = Math.min(1, (now - e.t0) / 3000), x = ekX(e.u, e.v), y = ekY(e.u, e.v);
      ctx.strokeStyle = e.renk; ctx.globalAlpha = 1 - f; ctx.lineWidth = 3 - f * 2;
      ctx.beginPath(); ctx.ellipse(x, y, 24 + f * 90, 12 + f * 45, 0, 0, 7); ctx.stroke(); ctx.globalAlpha = 1;
    }
    const [ir, ig, ib, ia] = isik(h);                  // kademesiz gün ışığı + gece monitör parıltısı
    if (ia > 0.005) {
      ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0);    // ışık bütün bölmeye: harita çevresinde kutu kalmaz
      ctx.fillStyle = `rgba(${ir | 0},${ig | 0},${ib | 0},${ia.toFixed(3)})`; ctx.fillRect(0, 0, cv.width, cv.height); ctx.restore();
    }
    if (geceMi(h)) {
      ctx.globalCompositeOperation = "lighter"; ctx.fillStyle = "rgba(90,170,230,.10)";
      for (const a of aktorler.values()) if (a.durum === "oturuyor" && !AYAKTA.has(a.kod)) { const x = ekX(a.x, a.y), y = ekY(a.x, a.y); ctx.fillRect(x - 22, y - 26, 30, 22); }
      ctx.globalCompositeOperation = "source-over";
    }
    lambaCiz(h);
    if (hover) {
      ctx.strokeStyle = "#F2A81D"; ctx.lineWidth = 2 / olcek; ctx.beginPath();
      odaPoligon(hover).forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y))); ctx.closePath(); ctx.stroke();
    }
    // ---- ekran katmanı (keskin yazı): oda adları, isim etiketleri, balonlar
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const E2 = (u, vv, z = 0) => [Math.round(ofx + ekX(u, vv) * olcek), Math.round(ofy + ekY(u, vv, z) * olcek)];
    ctx.font = "15px VT323"; ctx.textAlign = "center"; ctx.textBaseline = "alphabetic";
    for (const o of P.odalar) {
      if (o.kod === "koridor" || (olcek < 0.6 && !(hover && hover.kod === o.kod))) continue;   // küçük ölçekte yalnız seçili oda
      const ad = o.ad.split(" · ")[0].toLocaleUpperCase("tr-TR"), [x, y] = E2((o.x0 + o.x1 + 1) / 2, o.y0, o.y0 === 0 ? P.duvar - 6 : 42);
      const w = Math.round(ctx.measureText(ad).width) + 12, sec_ = hover && hover.kod === o.kod;
      ctx.fillStyle = "#2A2745"; ctx.fillRect(x - w / 2 - 2, y - 2, w + 4, 21);
      ctx.fillStyle = sec_ ? "#FFC94A" : "#FFE9A8"; ctx.fillRect(x - w / 2, y, w, 17);
      ctx.fillStyle = "#2A2745"; ctx.fillText(ad, x, y + 13);
      const cip = olcek >= 0.75 || sec_ ? odaCipi(o) : null;
      if (cip) {
        ctx.font = "14px VT323"; const cw = Math.round(ctx.measureText(cip[0]).width) + 10;
        ctx.fillStyle = "#2A2745"; ctx.fillRect(x - cw / 2 - 1, y + 19, cw + 2, 16);
        ctx.fillStyle = "#FFFFFF"; ctx.fillRect(x - cw / 2, y + 20, cw, 14);
        ctx.fillStyle = cip[1]; ctx.fillText(cip[0], x, y + 31); ctx.font = "15px VT323";
      }
    }
    for (const a of aktorler.values()) {
      const [sx, sy] = E2(a.x, a.y);
      const bas = sy - Math.round((a.durum === "oturuyor" && !AYAKTA.has(a.kod) ? 30 : 36) * olcek);
      if (a.ad && ((hover && a.rol === hover.kod) || a === kisiHover)) {
        ctx.font = "15px VT323"; const w = Math.round(ctx.measureText(a.ad).width + 10), ey = sy + 4;
        ctx.fillStyle = "#2A2745"; ctx.fillRect(sx - w / 2 - 2, ey - 2, w + 4, 19);
        ctx.fillStyle = a.deneme ? "#FFE08A" : "#FFFFFF"; ctx.fillRect(sx - w / 2, ey, w, 15);
        ctx.fillStyle = "#2A2745"; ctx.textAlign = "center"; ctx.fillText(a.ad, sx, ey + 12);
      }
      if (a.balon) {
        if (now > a.balon.bitis) { a.balon = null; continue; }
        ctx.font = "16px VT323"; const w = Math.round(Math.min(300, ctx.measureText(a.balon.metin).width + 16));
        const bx = Math.round(Math.max(4, Math.min(cv.width / dpr - w - 4, sx - w / 2))), by = bas - 30;
        ctx.fillStyle = "#2A2745"; ctx.fillRect(bx - 3, by - 3, w + 6, 28); ctx.fillRect(sx - 5, by + 22, 10, 6);
        ctx.fillStyle = "#FFFFFF"; ctx.fillRect(bx, by, w, 22); ctx.fillRect(sx - 2, by + 22, 4, 4);
        ctx.fillStyle = a.balon.renk; ctx.textAlign = "left"; ctx.fillText(a.balon.metin, bx + 8, by + 16, w - 16);
        ctx.textAlign = "center";
      }
    }
    for (const e of efektler) {                        // masadan yükselen işlem yazısı
      const f = Math.min(1, (now - e.t0) / 3000), [x, y] = E2(e.u, e.v, 30 + f * 70);
      ctx.globalAlpha = f < 0.75 ? 1 : (1 - f) * 4; ctx.font = "22px VT323"; ctx.textAlign = "center";
      const w = Math.round(ctx.measureText(e.metin).width) + 14;
      ctx.fillStyle = "#1B1830"; ctx.fillRect(x - w / 2 - 2, y - 18, w + 4, 24);
      ctx.fillStyle = e.renk; ctx.fillRect(x - w / 2, y - 16, w, 20);
      ctx.fillStyle = "#FFFFFF"; ctx.fillText(e.metin, x, y); ctx.globalAlpha = 1;
    }
    hud(ctx, now);
  }

  function dongu(now) {
    // gizliyken kare istenmez (tepsideki pencerede tarayıcı sayfayı görünür sanıp 60 kare/sn üretmeye devam ediyordu);
    // saniyede bir bakılır, görünür olunca kare döngüsü sürer
    if (Gorunurluk.gizli()) { setTimeout(() => requestAnimationFrame(dongu), 1000); return; }
    requestAnimationFrame(dongu);
    if (!P) return;
    if (now - sonKare < 1000 / fps) return;
    const dt = Math.min(0.25, (now - sonKare) / 1000); sonKare = now;
    for (const a of [...aktorler.values()]) { davran(a, now); adim(a, dt, now); }
    ortam(now, dt);
    if (kamHedef) {                                    // odaya uçuş: hedefe yumuşak yaklaşma
      const k0 = kamSimdi(), f = 0.28;
      kam = { k: k0.k + (kamHedef.k - k0.k) * f, cx: k0.cx + (kamHedef.cx - k0.cx) * f, cy: k0.cy + (kamHedef.cy - k0.cy) * f };
      if (Math.abs(kam.k - kamHedef.k) < 0.01 && Math.hypot(kam.cx - kamHedef.cx, kam.cy - kamHedef.cy) < 1) { kam = kamHedef; kamHedef = null; }
      kamSinir(); kameraUygula(); sonKamera = now;
    }
    // 24 Eki: tarayıcının maliyeti JS değil, her karede 1500×1000 tuvalin GPU'ya yüklenmesi (görünürken tek çekirdeğin ~%45'i).
    // Görüntü değişmediyse kare basılmaz; üst sınır 12 kare/sn, puro dumanı 8 kare/sn.
    const imza = cizImzasi(now);
    if (imza === sonImza) return;
    sonImza = imza;
    ciz(now);
  }
  function cizImzasi(now) {
    const pt = aktorler.get("patron");
    const h = saatK(), C = typeof Canli !== "undefined" && Canli.son ? Canli.son.ts : 0;
    // ortam animasyonu (duman, trafik, Lambo yolda, bulut, efekt) aynı ~8 kare/sn saatine bağlı; hiçbiri yoksa kare basılmaz
    const ortamVar = pt || arabalar.length || lambo.yol.length || efektler.length || bulutVar(h);
    let s = `${cv.width}x${cv.height}|${olcek}|${ofx}|${ofy}|${hover ? hover.kod : ""}|${kisiHover ? kisiHover.kod : ""}|${vardiya()}|${Math.floor(now / 900) % 2}|hd${hdSurum}`
      + `|${Math.floor(h * 60)}|${C}|${now - sonKamera < 180 ? 0 : 1}` + (ortamVar ? `|d${Math.floor(now / AMB)}` : "");
    for (const a of aktorler.values()) {
      s += `|${a.kod}:${Math.round(a.x * 32)},${Math.round(a.y * 32)}:${kareAd(a, now)}`;
      if (a.balon) s += now > a.balon.bitis ? ":b-" : `:b${a.balon.metin.length}`;
    }
    return s;
  }

  function boyutla() {
    const kap = document.getElementById("sag"); if (!P) return;
    const W = kap.clientWidth, H = kap.clientHeight;
    dpr = window.devicePixelRatio || 1;
    // görüş kutusu: bina + giriş meydanı; 0 tuşu (tam ekran) otoparkı da gösterir
    const g = (document.body.classList.contains("ofis-tam") ? P.gorus_tam : P.gorus) || [0, 0, P.gen, P.yuk];
    const gw = g[2] - g[0], gh = g[3] - g[1];
    tabanO = Math.max(0.3, Math.min(W / gw, H / gh));
    if (tabanO * dpr >= 1) tabanO = Math.floor(tabanO * dpr + 0.02) / dpr;  // 1× ve üstü: tam katsayı (her piksel eşit, bulanıklık yok)
    tabanX = Math.round((W - gw * tabanO) / 2 - g[0] * tabanO); tabanY = Math.round((H - gh * tabanO) / 2 - g[1] * tabanO);
    kapW = W; kapH = H; kamSinir(); kameraUygula();
    cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); cv.style.width = W + "px"; cv.style.height = H + "px";
  }
  function odaBul(e) {
    const r = cv.getBoundingClientRect(), X = (e.clientX - r.left - ofx) / olcek, Y = (e.clientY - r.top - ofy) / olcek;
    const a = (X - P.ox) / 16, b = (Y - P.oy) / 8, u = (a + b) / 2, v = (b - a) / 2;
    const bul = (uu, vv) => P.odalar.find((o) => uu >= o.x0 && uu < o.x1 + 1 && vv >= o.y0 && vv < o.y1 + 1) || null;
    let o = bul(u, v);
    if (!o) {                                           // arka duvar üstüne tıklama: duvarın önündeki oda
      for (let z = 4; z <= P.duvar + 10 && !o; z += 4) { const b2 = (Y + z - P.oy) / 8; o = bul((a + b2) / 2, (b2 - a) / 2); }
    }
    return o;
  }

  async function sozDongu() {
    for (;;) {
      await new Promise((r) => setTimeout(r, rnd(18, 45) * 1000));
      if (Gorunurluk.gizli()) continue;
      const adaylar = [...aktorler.values()].filter((a) => !a.kod.startsWith("t:") && !a.balon && P.personel.some((p) => p.kod === a.kod));
      const a = sec(adaylar); if (!a) continue;
      if (ASK_ES[a.kod] && SAHNE.ask.length) {          // Mete & Cüneyt (ve Cem) senaryosu: replikler sırayla
        const s = sec(SAHNE.ask.filter((x) => x.every(([k]) => aktorler.has(k) && !aktorler.get(k).balon)));
        if (s) s.forEach(([k, m], i) => setTimeout(() => balon(k, m, ASK_RENK[k], 6), i * 3400));
        continue;
      }
      if (aktorler.has("patron") && kadinMi(a.kod) && Math.random() < 0.35 && SAHNE.kadin_soz.length) {
        balon(a, sec(SAHNE.kadin_soz), "#B0306A", 7); continue;
      }
      try { const j = await API.al(`/api/soz/${a.kod}`); if (j.metin) balon(a, j.metin, "#2B2440", 7); } catch { /* */ }
    }
  }

  const resim = (src) => new Promise((tamam, hata) => { const i = new Image(); i.onload = () => tamam(i); i.onerror = hata; i.src = src; });
  async function baslat(tikla) {
    tiklaCb = tikla || tiklaCb;
    cv = document.getElementById("ofis"); ctx = cv.getContext("2d");
    const s = "?v=" + Date.now();
    const [p, a] = await Promise.all([API.al("/web/izo.json"), API.al("/web/izo_atlas.json")]);
    P = p; A = a; AYAKTA = new Set(P.ayakta || []);
    [IMG, zemin.gun, zemin.aksam, zemin.gece] = await Promise.all([resim("/web/izo_atlas.png" + s), resim("/web/izo_zemin_gun.png" + s),
      resim("/web/izo_zemin_aksam.png" + s), resim("/web/izo_zemin_gece.png" + s)]);
    try { zemin.dis = await resim("/web/izo_dis.webp" + s); } catch { zemin.dis = null; }
    try { AGAC = await resim("/web/izo_hd.png" + s); } catch { AGAC = null; }
    if (P.ic_hd) {                                     // iç mekân HD atlası arka planda; gelince sahne HD'ye geçer
      Promise.all([API.al("/web/izo_atlas_hd.json"), resim("/web/izo_atlas_hd.webp" + s)])
        .then(([j, i]) => { AHD = j; IHD = i; hdSurum++; sabitHazirla(); }).catch(() => { AHD = IHD = null; });   // kutular HD ölçüsüyle
    }
    try { await document.fonts.load("18px VT323"); } catch { /* */ }
    try { SAHNE = await API.al("/api/sahne"); } catch { /* replik yoksa varsayılanlar */ }
    sabitHazirla(); boyutla(); personelGuncelle(true);
    window.addEventListener("resize", boyutla);
    new ResizeObserver(boyutla).observe(document.getElementById("sag"));
    cv.addEventListener("mousemove", (e) => {
      const ip = document.getElementById("ofis-ipucu");
      if (suruk && (e.buttons & 1)) {                  // sürükleyerek kaydırma
        const dx = e.clientX - suruk.x, dy = e.clientY - suruk.y;
        if (!suruk.tasindi && Math.hypot(dx, dy) > 4) { suruk.tasindi = true; cv.style.cursor = "grabbing"; ip.hidden = true; }
        if (suruk.tasindi) { kam = { k: suruk.k, cx: suruk.cx - dx / olcek, cy: suruk.cy - dy / olcek }; kamHedef = null; kamSinir(); kameraUygula(); sonKamera = performance.now(); }
        return;
      }
      const kisi = kisiBul(e), o = kisi ? null : odaBul(e); hover = o; kisiHover = kisi;
      const r = cv.getBoundingClientRect();
      if (kisi || o) { ip.hidden = false; ip.textContent = kisi ? kisiIpucu(kisi) : Uygulama.odaIpucu(o); ip.style.left = (e.clientX - r.left) + "px"; ip.style.top = (e.clientY - r.top) + "px"; }
      else ip.hidden = true;
      cv.style.cursor = kisi && kadroBilgi[kisi.kod] ? "help" : "pointer";
    });
    cv.addEventListener("mouseleave", () => { hover = null; kisiHover = null; suruk = null; cv.style.cursor = "pointer"; document.getElementById("ofis-ipucu").hidden = true; });
    cv.addEventListener("mousedown", (e) => { if (e.button === 0) { const k = kamSimdi(); suruk = { x: e.clientX, y: e.clientY, k: k.k, cx: k.cx, cy: k.cy, tasindi: false }; } });
    cv.addEventListener("mouseup", () => { cv.style.cursor = "pointer"; });
    cv.addEventListener("click", (e) => {
      const tasindi = suruk && suruk.tasindi; suruk = null; if (tasindi || e.detail > 1) return;   // çift tıkın 2. tıkı: yalnız uçuş
      const kisi = kisiBul(e);
      if (kisi && kadroBilgi[kisi.kod] && typeof traderKarne === "function") { traderKarne(kadroBilgi[kisi.kod].id); return; }
      const o = odaBul(e); if (o) tiklaCb(o.kod);
    });
    cv.addEventListener("dblclick", (e) => { const o = odaBul(e); if (o) odayaUc(o); });
    cv.addEventListener("wheel", (e) => {
      e.preventDefault(); const r = cv.getBoundingClientRect();
      yakinlas(e.deltaY < 0 ? 1.2 : 1 / 1.2, e.clientX - r.left, e.clientY - r.top);
    }, { passive: false });
    document.addEventListener("keydown", (e) => {
      const yaziyor = document.activeElement && ["INPUT", "SELECT", "TEXTAREA"].includes(document.activeElement.tagName);
      if (yaziyor || e.ctrlKey || e.altKey || e.metaKey) return;
      if (e.key === "+" || e.key === "=") yakinlas(1.25);
      else if (e.key === "-") yakinlas(1 / 1.25);
      else if (e.key === "r" || e.key === "R") { kam = null; kamHedef = null; kameraUygula(); sonKamera = performance.now(); }
    });
    setInterval(() => personelGuncelle(false), 60000);
    requestAnimationFrame(dongu); sozDongu();
  }
  function veri(v) { kadroGuncelle(v.kadro); olaylar(v.olay); }
  const ozet = () => [...aktorler.values()].map((a) => ({ kod: a.kod, durum: a.durum, x: +a.x.toFixed(2), y: +a.y.toFixed(2), balon: a.balon ? a.balon.metin : null }));
  const ortamOzet = () => ({ lambo: { durum: lambo.durum, u: +lambo.u.toFixed(2), v: +lambo.v.toFixed(2), kalan: lambo.yol.length },
    arabalar: arabalar.length, efekt: efektler.length, kam, dis: P && P.dis ? Object.keys(P.dis) : null });
  return { baslat, veri, balon, ozet, ortamOzet, odalar: () => (P ? P.odalar : []) };
})();
