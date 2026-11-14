"""Yama: program hep güncel sürümde — önbelleksiz sunum, sürüm parmak izi (/api/surum), panelin kendini yenilemesi,
çizim kodu değişince ofis görsellerinin motor açılışında yeniden üretilmesi."""
from pathlib import Path

K = Path(__file__).resolve().parent.parent / "etre2"


def yama(dosya, eski, yeni):
    p = K / dosya
    s = p.read_text(encoding="utf-8")
    assert eski in s, (dosya, eski[:70])
    p.write_text(s.replace(eski, yeni, 1), encoding="utf-8")


# ---------------------------------------------------------------- sunucu
yama("sunucu.py", '''WEB = __import__("pathlib").Path(__file__).resolve().parent / "web"
''', '''WEB = __import__("pathlib").Path(__file__).resolve().parent / "web"
GORSEL = WEB.parent / "gorsel"
BASLAMA = time.time()


@web.middleware
async def _onbelleksiz(req, handler):
    """Panel dosyaları hiç önbelleğe alınmaz: pencere her yenilemede diskteki son sürümü alır."""
    yan = await handler(req)
    if req.path == "/" or req.path.startswith("/web/"):
        yan.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        yan.headers["Pragma"] = "no-cache"
    return yan


def web_imzasi() -> str:
    """web/ altındaki her dosyanın (ad, boyut, değişme zamanı) özeti + motor açılış anı."""
    import zlib
    h = 0
    for p in sorted(WEB.rglob("*")):
        if p.is_file():
            st = p.stat()
            h = zlib.crc32(f"{p.name}:{st.st_size}:{st.st_mtime_ns}".encode(), h)
    return f"{h:08x}-{int(BASLAMA)}"


def gorsel_eski_mi() -> bool:
    """Ofis çizim kodu, üretilmiş görsellerden yeniyse True."""
    hedef = [WEB / n for n in ("izo_atlas.png", "izo.json", "izo_zemin_gun.png")]
    if not all(p.exists() for p in hedef):
        return True
    kaynak = max(p.stat().st_mtime for p in GORSEL.glob("*.py"))
    return kaynak > min(p.stat().st_mtime for p in hedef)
''')
yama("sunucu.py", '''        self.app = web.Application(client_max_size=1 << 20)''',
     '''        self.app = web.Application(client_max_size=1 << 20, middlewares=[_onbelleksiz])
        self.uretiliyor = False''')
yama("sunucu.py", '''        r.add_get("/api/ping", lambda _: _js({"ok": True, "surum": SURUM}))''',
     '''        r.add_get("/api/ping", lambda _: _js({"ok": True, "surum": SURUM}))
        r.add_get("/api/surum", self.surum)''')
yama("sunucu.py", '''        log.info("panel http://127.0.0.1:%d", port)
''', '''        log.info("panel http://127.0.0.1:%d", port)
        if gorsel_eski_mi():
            asyncio.get_running_loop().create_task(self._gorsel_uret())

    async def _gorsel_uret(self):
        """Çizim kodu değişmişse ofis görsellerini yeniden üret; bitene kadar panel eski sürümde kalır."""
        self.uretiliyor = True
        try:
            from .gorsel.ofis import uret
            t0 = time.time()
            sonuc = await asyncio.to_thread(uret)
            log.info("ofis görselleri yeniden üretildi (%.1f sn): %s", time.time() - t0, sonuc)
        except Exception:  # noqa: BLE001
            log.exception("ofis görselleri üretilemedi")
        finally:
            self.uretiliyor = False
            self._onbellek.pop("surum", None)

    async def surum(self, _):
        """Panel 3 sn'de bir sorar; değer değişince kendini yeniler (görsel üretimi sürerken 'hazir' false)."""
        if self.uretiliyor:
            return _js({"hazir": False})
        return _js({"hazir": True, "imza": self._cache("surum", 1.5, web_imzasi), "surum": SURUM})
''')
# ---------------------------------------------------------------- panel: kendini yenile
yama("web/uygulama.js", '''  async baslat() {
    this.saat(); setInterval(() => this.saat(), 15000);''', '''  // program hep güncel: sunucudaki dosyalar ya da motor değişince pencere kendini yeniler (form doluyken bekler)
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
  async baslat() {
    this.surumKontrol(); setInterval(() => this.surumKontrol(), 3000);
    this.saat(); setInterval(() => this.saat(), 15000);''')
yama("web/uygulama.js", '''    try { await Ofis.baslat((kod) => this.odaAc(kod)); } catch (e) { console.error(e); }''',
     '''    try { await Ofis.baslat((kod) => this.odaAc(kod)); } catch (e) { console.error(e); }
    try {                                              // yenilemeden önce açık olan odaya ve kaydırma yerine dön
      const oda = sessionStorage.getItem("etre_oda"), k = +sessionStorage.getItem("etre_kaydir") || 0;
      sessionStorage.removeItem("etre_oda"); sessionStorage.removeItem("etre_kaydir");
      if (oda) await this.odaAc(oda);
      $("#sol").scrollTop = k;
    } catch { /* */ }''')
print("tamam")
