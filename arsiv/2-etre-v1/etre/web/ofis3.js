/* Etre Trading-Bot Office v3.1 - canvas çizici.
   Atlas (sprites3.png + atlas3.json) + statik plan (/api/tiles) + dinamik sahne (/api/state .scene).
   Davranış: ızgara yol bulma (BFS); çalışanlar masalarında OTURUR (sit / sit_work), arada kalkıp odalarındaki noktalara
   yürür; çaycı ve temizlikçi rotalarını dolaşır; patron mesaiye girişten gelir / çıkar; trader'lar kapıdan girer / çıkar
   (balonla); toplantıda yöneticiler makamdaki masaya yürür. Etiketler 2x piksel yazı; analist / muhabir etiketleri küçük ve
   yalnız oda seçili / üzerindeyken. Gece (23-06) hafif loşluk; patron yokken makam loş. */
(function () {
  const O = {};
  let atlas = null, sheet = null, st = null, staticCv = null, staticScale = 0;
  let scene = null, actors = new Map(), selectedRoom = null, hoverRoom = null;
  let scale = 1, cssScale = 1, canvas = null, ctx = null, lastT = 0, onSelect = null;
  const glyphCache = new Map();
  const SPEED = 60;
  const T = 32;

  O.load = async function (cv, selectCb) {
    canvas = cv; ctx = canvas.getContext("2d"); onSelect = selectCb;
    atlas = await (await fetch("/static/atlas3.json?v=" + Date.now())).json();
    sheet = await new Promise((res, rej) => { const im = new Image(); im.onload = () => res(im); im.onerror = rej; im.src = "/static/sprites3.png?v=" + Date.now(); });
    st = await (await fetch("/api/tiles")).json();
    O.w = st.w; O.h = st.h;
    st.walkRows = st.walk.map(r => r.split("").map(c => c === "1"));
    canvas.addEventListener("mousemove", onMove);
    canvas.addEventListener("mouseleave", () => { hoverRoom = null; });
    canvas.addEventListener("click", onClick);
    requestAnimationFrame(loop);
  };

  function walkable(x, y) { return y >= 0 && y < st.th && x >= 0 && x < st.tw && st.walkRows[y][x]; }
  function nearest(t) {
    let best = t, bd = 1e9;
    for (let y = 0; y < st.th; y++) for (let x = 0; x < st.tw; x++) if (st.walkRows[y][x]) { const d = Math.abs(x - t[0]) + Math.abs(y - t[1]); if (d < bd) { bd = d; best = [x, y]; } }
    return best;
  }
  function bfs(from, to) {
    if (!walkable(to[0], to[1])) to = nearest(to);
    if (!walkable(from[0], from[1])) from = nearest(from);
    const key = (x, y) => y * st.tw + x;
    const prev = new Map(); const q = [from]; prev.set(key(from[0], from[1]), null);
    const tk = key(to[0], to[1]);
    while (q.length) {
      const [x, y] = q.shift();
      if (key(x, y) === tk) break;
      for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
        const nx = x + dx, ny = y + dy, k = key(nx, ny);
        if (!walkable(nx, ny) || prev.has(k)) continue;
        prev.set(k, [x, y]); q.push([nx, ny]);
      }
    }
    if (!prev.has(tk)) return [to];
    const path = []; let cur = to;
    while (cur) { path.push(cur); cur = prev.get(key(cur[0], cur[1])); }
    path.reverse(); path.shift();
    return path;
  }
  const feet = (tx, ty) => [tx * T, ty * T - 16];
  const tileOf = (o) => [Math.round(o.x / T), Math.round((o.y + 16) / T)];
  function goTo(o, tile, after) { o.path = bfs(tileOf(o), tile); o.after = after || null; o.dest = tile; }

  O.setScene = function (sc) {
    const first = !scene; scene = sc; const now = performance.now();
    const seen = new Set();
    for (const a of sc.actors) {
      seen.add(a.id);
      let o = actors.get(a.id);
      const isTr = a.id.startsWith("tr_") || a.id.startsWith("lv_");
      if (!o) {
        o = { id: a.id, kadro: a.kadro, x: a.x, y: a.y, path: [], state: a.state, label: a.label, sub: a.sub, dot: a.dot, room: a.room,
              spots: a.spots || [], rota: a.rota || null, rotaI: 0, home: a.home, nextWander: now + 20000 + Math.random() * 60000,
              wander: null, dwellUntil: 0, blink: 0, away: a.state === "away", leaving: false, bubble: null, bubbleUntil: 0, kucuk: !!a.kucuk };
        if (isTr && !first) { const d = st.doors[a.room]; if (d) { const f = feet(d[0][0], d[0][1]); o.x = f[0]; o.y = f[1]; goTo(o, a.home); } }
        if (a.id === "patron" && !first && !o.away) { const f = feet(st.giris[0], st.giris[1]); o.x = f[0]; o.y = f[1]; goTo(o, a.home); }
        actors.set(a.id, o);
      }
      o.kadro = a.kadro; o.label = a.label; o.sub = a.sub; o.dot = a.dot; o.room = a.room; o.spots = a.spots || []; o.srvState = a.state; o.kucuk = !!a.kucuk;
      if (a.bubble && a.bubble !== o.srvBubble) { o.bubble = a.bubble; o.bubbleUntil = now + 20000; }
      o.srvBubble = a.bubble || null;
      if (!o.home || o.home[0] !== a.home[0] || o.home[1] !== a.home[1]) { o.home = a.home; o.wander = null; o.dwellUntil = 0; if (!o.away) goTo(o, a.home); }
      if (a.id === "patron") {
        if (a.state === "away" && !o.away && !o.leaving) { o.leaving = true; goTo(o, st.giris, () => { o.away = true; o.leaving = false; }); }
        if (a.state !== "away" && o.away) { o.away = false; const f = feet(st.giris[0], st.giris[1]); o.x = f[0]; o.y = f[1]; goTo(o, a.home); }
      }
    }
    for (const [id, o] of actors) {
      if (!seen.has(id) && !o.leaving) {
        o.leaving = true; o.wander = null;
        const d = st.doors[o.room];
        const ex = (sc.cikanlar || {})[id];
        if (ex) { o.bubble = ex; o.bubbleUntil = now + 12000; }
        goTo(o, d ? d[0] : st.giris, () => actors.delete(id));
      }
    }
  };

  O.resize = function (cw, ch) {
    const fit = Math.min(cw / O.w, ch / O.h);
    const s = fit >= 2 ? 2 : 1;
    cssScale = fit / s;
    if (s !== scale || canvas.width !== O.w * s) { scale = s; canvas.width = O.w * s; canvas.height = O.h * s; staticCv = null; glyphCache.clear(); }
    canvas.style.width = Math.floor(O.w * s * cssScale) + "px";
    canvas.style.height = Math.floor(O.h * s * cssScale) + "px";
  };

  function blit(c, name, x, y) { const f = atlas.frames[name]; if (!f) return; c.drawImage(sheet, f[0], f[1], f[2], f[3], x * scale, y * scale, f[2] * scale, f[3] * scale); }
  function fontText(s) { return String(s).replace(/i/g, "İ").replace(/ı/g, "I").toUpperCase(); }
  function textWidth(s, fs) { const n = fontText(s).length; return n ? (n * atlas.font_size[2] - 1) * fs : 0; }
  function glyph(ch, color, fs) {
    const key = ch + "|" + color + "|" + scale + "|" + fs;
    let g = glyphCache.get(key); if (g) return g;
    const rows = atlas.font[ch] || atlas.font["?"];
    g = document.createElement("canvas"); g.width = 5 * scale * fs; g.height = 7 * scale * fs;
    const gc = g.getContext("2d"); gc.fillStyle = color;
    rows.forEach((row, y) => { for (let x = 0; x < 5; x++) if (row[x] === "1") gc.fillRect(x * scale * fs, y * scale * fs, scale * fs, scale * fs); });
    glyphCache.set(key, g); return g;
  }
  function text(c, x, y, s, color, fs) {
    const t = fontText(s); let cx = x;
    for (const ch of t) { c.drawImage(glyph(ch in atlas.font ? ch : "?", color, fs), cx * scale, y * scale); cx += atlas.font_size[2] * fs; }
  }
  function label(c, cx, y, s, fg, bg, pad, center, fs) {
    const w = textWidth(s, fs) + 2 * pad, h = 7 * fs + 2 * pad, x0 = center ? cx - Math.floor(w / 2) : cx;
    c.fillStyle = bg; c.fillRect(x0 * scale, y * scale, w * scale, h * scale);
    text(c, x0 + pad, y + pad, s, fg, fs);
    return [x0, y, w, h];
  }
  function bubble(c, cx, yb, txt) {
    const words = String(txt).split(" "); const lines = []; let cur = "";
    for (const w of words) { const t = (cur + " " + w).trim(); if (textWidth(t, 2) > 240 && cur) { lines.push(cur); cur = w; } else cur = t; }
    if (cur) lines.push(cur);
    const ls = lines.slice(0, 4);
    const w = Math.max(...ls.map(l => textWidth(l, 2))) + 10, h = ls.length * 17 + 7;
    const x0 = Math.max(2, Math.min(O.w - w - 2, cx - Math.floor(w / 2))), y0 = Math.max(2, yb - h - 4);
    c.fillStyle = "#1b1a1f"; c.fillRect((x0 - 1) * scale, (y0 - 1) * scale, (w + 2) * scale, (h + 2) * scale);
    c.fillStyle = "#fff9e8"; c.fillRect(x0 * scale, y0 * scale, w * scale, h * scale);
    ls.forEach((l, i) => text(c, x0 + 5, y0 + 4 + i * 17, l, "#1b1a1f", 2));
    c.fillStyle = "#1b1a1f"; c.fillRect((cx - 2) * scale, (y0 + h) * scale, 4 * scale, 3 * scale);
    c.fillStyle = "#fff9e8"; c.fillRect((cx - 1) * scale, (y0 + h - 1) * scale, 2 * scale, 3 * scale);
  }

  function drawStatic() {
    if (staticCv && staticScale === scale) return;
    staticCv = document.createElement("canvas"); staticCv.width = O.w * scale; staticCv.height = O.h * scale;
    const c = staticCv.getContext("2d"); c.imageSmoothingEnabled = false;
    c.fillStyle = "#1a1c22"; c.fillRect(0, 0, staticCv.width, staticCv.height);
    for (const [sp, x, y] of st.tiles) blit(c, sp, x, y);
    for (const [sp, x, y] of st.back) blit(c, sp, x, y);
    staticScale = scale;
  }

  function step(dt, now) {
    const meeting = scene && scene.meeting;
    for (const [id, o] of actors) {
      if (o.away) continue;
      const isTr = id.startsWith("tr_") || id.startsWith("lv_");
      if (!o.leaving && !meeting) {
        if (o.rota) {
          if (!o.path.length && !o.dwellUntil) o.dwellUntil = now + (id === "cayci" ? 3500 : 6000) + Math.random() * 2000;
          else if (!o.path.length && now >= o.dwellUntil) { o.rotaI = (o.rotaI + 1) % o.rota.length; o.dwellUntil = 0; goTo(o, o.rota[o.rotaI]); if (o.rotaI === 0) o.dwellUntil = now + 40000; }
        } else if (!isTr && o.spots.length) {
          if (!o.wander && now >= o.nextWander && !o.path.length && (o.srvState === "work" || o.srvState === "idle")) {
            o.wander = o.spots[Math.floor(Math.random() * o.spots.length)]; o.dwellUntil = 0; goTo(o, o.wander);
          } else if (o.wander && !o.path.length && !o.dwellUntil) o.dwellUntil = now + 3000 + Math.random() * 6000;
          else if (o.wander && o.dwellUntil && now >= o.dwellUntil) {
            if (id === "gozcu") { o.wander = o.spots[Math.floor(Math.random() * o.spots.length)]; o.dwellUntil = 0; goTo(o, o.wander); }
            else { o.wander = null; o.nextWander = now + 30000 + Math.random() * 90000; goTo(o, o.home); }
          }
        }
      }
      if (o.path.length) {
        const [tx, ty] = feet(o.path[0][0], o.path[0][1]);
        const dx = tx - o.x, dy = ty - o.y, d = Math.hypot(dx, dy);
        const v = SPEED * dt;
        if (d <= v) { o.x = tx; o.y = ty; o.path.shift(); if (!o.path.length && o.after) { const f = o.after; o.after = null; f(); } }
        else { o.x += dx / d * v; o.y += dy / d * v; }
        o.moving = true;
      } else o.moving = false;
      if (!o.moving && Math.random() < dt * 0.2) o.blink = now + 150;
      if (o.bubble && now > o.bubbleUntil) o.bubble = null;
    }
  }

  function loop(t) {
    const dt = Math.min(0.1, (t - lastT) / 1000 || 0); lastT = t;
    if (scene && sheet && st) { step(dt, t); draw(t); }
    requestAnimationFrame(loop);
  }

  function atHome(o) { return !o.moving && !o.wander && !o.leaving && !(scene && scene.meeting && !o.rota); }
  function frameFor(o, t) {
    if (o.moving) return Math.floor(t / 180) % 2 ? "walk2" : "walk1";
    if (o.rota) return o.id === "cayci" ? "tray" : "mop";
    if (o.blink > t && !atHome(o)) return "blink";
    const s = o.srvState;
    if (atHome(o)) {
      if (s === "count" || s === "smoke" || s === "talk" || s === "wave") return s;
      if (o.blink > t) return "sit";
      return (s === "idle" || s === "in") && Math.floor(t / 2500) % 5 === 0 ? "sit" : "sit_work";
    }
    if (s === "talk" || s === "wave") return s;
    return "idle";
  }
  function spriteName(o, fr) {
    const base = "ch_" + o.kadro + "_";
    if (atlas.frames[base + fr]) return base + fr;
    if (fr === "sit_work") return atlas.frames[base + "work"] ? base + "work" : base + "idle";
    if (fr === "sit") return base + "idle";
    return base + "idle";
  }

  function draw(t) {
    drawStatic();
    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(staticCv, 0, 0);
    for (const [sp, x, y] of (scene.dyn || [])) blit(ctx, sp, x, y);
    const list = [...actors.values()].filter(o => !o.away).sort((a, b) => a.y - b.y);
    for (const o of list) {
      const fr = frameFor(o, t); const nm = spriteName(o, fr);
      if (nm) blit(ctx, nm, Math.round(o.x), Math.round(o.y));
      if (fr === "smoke") blit(ctx, "smoke_" + (Math.floor(t / 400) % 2), Math.round(o.x) + 24, Math.round(o.y) - 6);
    }
    const srv = Math.floor(t / 600) % 3;
    for (const [sp, x, y] of st.front) {
      let name = sp;
      if (sp.startsWith("server_")) name = "server_" + ((parseInt(sp.slice(-1)) + srv) % 3);
      else if (sp.endsWith("_on") && Math.floor((t + x) / 1700) % 9 === 0) name = sp.replace("_on", "_chart");
      blit(ctx, name, x, y);
    }
    const focus = selectedRoom || hoverRoom;
    for (const o of list) {
      const cx = Math.round(o.x) + 16;
      if (o.kucuk && o.room !== focus) continue;             // analist / muhabir etiketi yalnız oda seçiliyken
      const fs = o.kucuk ? 1 : 2;
      const [x0, y0, w] = label(ctx, cx, Math.round(o.y) - (o.kucuk ? 12 : 18), o.label, "#f6f3ea", "#1b1a1f", 2, true, fs);
      if (o.dot) blit(ctx, "icon_dot_" + o.dot, x0 + w, y0 - 2);
      if (o.sub) { const col = String(o.sub).startsWith("+") ? "#5ad08a" : String(o.sub).startsWith("-") ? "#ff7b6e" : "#f6f3ea"; label(ctx, cx, Math.round(o.y) - 36, o.sub, col, "#1b1a1f", 2, true, 2); }
    }
    for (const o of list) {
      if (o.bubble && !o.moving) bubble(ctx, Math.round(o.x) + 16, Math.round(o.y) - (o.sub ? 40 : 24), o.bubble);
      else if (o.moving && o.wander && o.id !== "gozcu") label(ctx, Math.round(o.x) + 16, Math.round(o.y) - 24, "…", "#1b1a1f", "#fff9e8", 2, true, 2);
    }
    for (const lb of scene.labels) label(ctx, lb.x, lb.y, lb.text, lb.fg, lb.bg || "#1b1a1f", 3, false, 2);
    const h = new Date().getHours();
    if (h >= 23 || h < 6 || scene.lights === false) { ctx.fillStyle = "rgba(20,24,60,0.14)"; ctx.fillRect(0, 0, canvas.width, canvas.height); }
    if (!scene.patron) { const r = st.rooms.find(r => r.id === "makam"); if (r) { ctx.fillStyle = "rgba(10,8,16,0.32)"; ctx.fillRect(r.x0 * scale, (r.y0 - T) * scale, (r.x1 - r.x0) * scale, (r.y1 - r.y0 + T) * scale); } }
    if (scene.meeting) label(ctx, Math.round(O.w / 2), 10 * T + 8, "TOPLANTI SÜRÜYOR", "#1b1a1f", "#f2c14e", 3, true, 2);
    for (const r of st.rooms) {
      if (r.id === selectedRoom || r.id === hoverRoom) {
        ctx.strokeStyle = r.id === selectedRoom ? "#e30613" : "rgba(227,6,19,0.5)"; ctx.lineWidth = 3 * scale;
        ctx.strokeRect(r.x0 * scale + scale, r.y0 * scale + scale, (r.x1 - r.x0) * scale - 2 * scale, (r.y1 - r.y0) * scale - 2 * scale);
      }
    }
  }

  function roomAt(ev) {
    if (!st) return null;
    const rect = canvas.getBoundingClientRect();
    const x = (ev.clientX - rect.left) / (scale * cssScale), y = (ev.clientY - rect.top) / (scale * cssScale);
    for (const r of st.rooms) if (x >= r.x0 && x < r.x1 && y >= r.y0 - T && y < r.y1) return r.id;
    return null;
  }
  function onMove(ev) { hoverRoom = roomAt(ev); canvas.style.cursor = hoverRoom ? "pointer" : "default"; }
  function onClick(ev) { const r = roomAt(ev); if (r && onSelect) onSelect(r); }
  O.select = function (r) { selectedRoom = r; };
  O.rooms = function () { return st ? st.rooms : []; };
  window.Ofis = O;
})();
