"""Yama: piksel grafik (birimli), /api/akis ucu, ofis ekranı doldurur + hafif gece katmanı, uygulama akış yenilemesi."""
from pathlib import Path

K = Path(__file__).resolve().parent.parent / "etre2"


def yama(dosya, eski, yeni):
    p = K / dosya
    s = p.read_text(encoding="utf-8")
    assert eski in s, (dosya, eski[:70])
    p.write_text(s.replace(eski, yeni), encoding="utf-8")


p = K / "web" / "ortak.js"
s = p.read_text(encoding="utf-8")
s = s[:s.index("function grafik(cv, seri, renkHex) {")] + '''function grafik(cv, seri, renkHex, birim = "USD") {
  // piksel grafik: 3 px adımlı basamak çizgi, düz dolgu; değişim yoksa düz çizgi (ölçek şişirilmez)
  const w = Math.max(60, Math.floor(cv.clientWidth / 3)), h = Math.max(20, Math.floor(cv.clientHeight / 3));
  cv.width = w; cv.height = h;
  const c = cv.getContext("2d"); c.imageSmoothingEnabled = false; c.clearRect(0, 0, w, h);
  const p = (seri || []).filter((x) => x[1]);
  const fmt = (v) => (birim === "SOL" ? sayi(v, 4) + " SOL" : usd(v));
  cv.title = p.length ? `en yüksek ${fmt(Math.max(...p.map((x) => x[1])))} · en düşük ${fmt(Math.min(...p.map((x) => x[1])))}` : "";
  if (p.length < 2) { c.fillStyle = "#B9AE95"; c.fillRect(2, Math.floor(h / 2), w - 4, 1); return; }
  const t0 = p[0][0], t1 = p[p.length - 1][0];
  let lo = Math.min(...p.map((x) => x[1])), hi = Math.max(...p.map((x) => x[1]));
  const pay = Math.max(Math.abs(hi) * 0.002, 1e-9);
  if (hi - lo < pay) { hi += pay; lo -= pay; }
  const Y = (v) => Math.round(2 + (1 - (v - lo) / (hi - lo)) * (h - 5));
  const sutun = new Array(w).fill(null);
  for (const [t, v] of p) sutun[Math.min(w - 1, Math.floor((t - t0) / Math.max(1, t1 - t0) * (w - 1)))] = Y(v);
  let son = sutun.find((x) => x !== null);
  for (let x = 0; x < w; x++) {
    const y = sutun[x] ?? son; son = y;
    c.fillStyle = renkHex + "40"; c.fillRect(x, y, 1, h - y);
    c.fillStyle = renkHex; c.fillRect(x, y, 1, 1);
  }
  c.fillStyle = "#E9A21B"; c.fillRect(w - 2, son - 1, 2, 2);
}
'''
p.write_text(s, encoding="utf-8")

# /api/akis
yama("sunucu.py", '''        r.add_get("/api/ofis", self.ofis)''', '''        r.add_get("/api/ofis", self.ofis)
        r.add_get("/api/akis", self.akis)''')
yama("sunucu.py", '''    async def oda(self, req):''', '''    async def akis(self, _):
        def yap():
            m = self.m
            t0 = time.time() - 3600
            olay = m.db.q("SELECT id, ts, tur, taraf, metin, veri FROM olay WHERE ts>=? AND (tur IN ('acilis','kapanis',"
                          "'kismi','atla','uyari','cekim','ara') OR (tur='kadro' AND onem>=3)) ORDER BY id DESC LIMIT 12",
                          (time.time() - 6 * 3600,))
            oda = m.db.val("SELECT COUNT(*) FROM sinyal s JOIN trader t ON t.id=s.trader_id WHERE s.alinan_ts>=? AND"
                           " t.durum IN ('oda','deneme')", (t0,), 0)
            say = {"oda_sinyal": oda,
                   "sinyal": m.db.val("SELECT COUNT(*) FROM sinyal WHERE alinan_ts>=?", (t0,), 0),
                   "golge": m.db.val("SELECT COUNT(*) FROM pozisyon WHERE defter='lab' AND acilis_ts>=?", (t0,), 0),
                   "ana": m.db.val("SELECT COUNT(*) FROM pozisyon WHERE defter='ana' AND acilis_ts>=?", (t0,), 0)}
            return {"olay": olay, "sayim": say}
        return _js(self._cache("akis", 3.0, yap))

    async def oda(self, req):''')
# uygulama: akış yenile
yama("web/uygulama.js", '''  async canliYenile() {
    try { const v = await API.al("/api/durum"); Canli.ciz(v); $("#r-saglik").className = "nokta iyi"; }''', '''  async canliYenile() {
    try { Canli.akis = await API.al("/api/akis"); } catch { /* */ }
    try { const v = await API.al("/api/durum"); Canli.ciz(v); $("#r-saglik").className = "nokta iyi"; }''')
# ofis: ekranı doldur, hafif gece
yama("web/ofis.js", '''    let s = Math.min(W / mw, H / mh); s = s >= 1 ? Math.floor(s * 4) / 4 : Math.max(0.5, Math.floor(s * 20) / 20);''',
     '''    const s = Math.max(0.4, Math.min(W / mw, H / mh));     // kat planı bölmeyi tam doldurur (oran korunur)''')
yama("web/ofis.js", '''      ctx.fillStyle = v === "aksam" ? "rgba(20,24,60,.28)" : "rgba(6,10,30,.48)"; ctx.fillRect(0, 0, P.w * T, P.h * T);''',
     '''      ctx.fillStyle = v === "aksam" ? "rgba(40,30,90,.12)" : "rgba(10,16,50,.30)"; ctx.fillRect(0, 0, P.w * T, P.h * T);''')
yama("web/ofis.js", '''    c.fillStyle = "#0E1420"; c.fillRect(0, 0, statik.width, statik.height);''',
     '''    c.fillStyle = "#213052"; c.fillRect(0, 0, statik.width, statik.height);''')
yama("web/ofis.js", '''      c.fillStyle = "#0E1420d8"; c.fillRect(px, py, w + 2, 11); c.fillStyle = "#F2B544"; c.fillRect(px, py + 10, w + 2, 1);
      yazi(c, px + 4, py + 2, ad, "#F2D59A", 1);''', '''      c.fillStyle = "#2B2440"; c.fillRect(px - 1, py - 1, w + 4, 13); c.fillStyle = "#FFE08A"; c.fillRect(px, py, w + 2, 11);
      yazi(c, px + 4, py + 2, ad, "#2B2440", 1);''')
print("tamam")
