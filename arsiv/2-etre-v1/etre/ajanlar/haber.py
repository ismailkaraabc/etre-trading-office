"""HABERLEŞME: haber şefi + 10 muhabir. Tüm odalardan gelen haberleri (haber tablosu) kaydeder, anlam çıkarır (toplantı
raporu), Telegram'ı tek elden yönetir: 5 dk'da bir DURUM kartı (kasa + açık işlemler, büyük yazı), saat başı ayrıntılı
rapor kartı, olaylar (alım / satış / kasa / uyarı) sesli, persona sözleri yalnız oda görseli ve sessiz.
Mesaj politikası (patron, 15 Ekim): ya gerçekten sistemde olan şey, ya az ve eğlenceli; gürültü yok."""
from __future__ import annotations

import asyncio
import html
import time

from ..ajan import Ajan, kural_defteri_olustur

KURAL = """
Haberleşme kuralları:
- Haber günlüğü: her ajan core.haber(kaynak, tür, metin, önem) ile haber bırakır; şef kaydeder (haber tablosu), 10 muhabir
  odalara göre dağılır (panelde muhabir etiketi = kaynak oda). Toplantıda haberlerden örüntü çıkarılır (yoğunluk, anomali).
- Telegram: 5 dk'da bir DURUM kartı (kasa nakit/açık/kapalı + açık işlemler, büyük yazı; sessiz; boşta saatte bir),
  saat başı AYRINTILI RAPOR kartı (kasa + grafik + 24 sa işlemler + lab adayları + lab2 sim + sistem + haber özeti; sessiz).
- Sesli yalnız gerçek olaylar: alım / satış / kısmi satış, para yatırma-çekme, kasa eşikleri, gerçek arızalar, toplantı.
- Persona sözleri (patron, teyze, finans, denetçi): oda görseli + söz, sessiz; saatte en çok bir (patron, teyze).
- Her görselin altında kısa teknik açıklama (eğlenceden bağımsız): ne oldu, kaç, ne zaman.
- Sessiz saatler (notify.quiet_hours): periyodik kartlar gitmez; olaylar gider.
"""


class HaberSefi(Ajan):
    ad, unvan, oda, aralik = "haber_sef", "Haber Şefi", "haber", 15.0

    def __init__(self, core):
        super().__init__(core)
        kural_defteri_olustur(self.ad, "Haberleşme", KURAL)
        self.ar.x("CREATE TABLE IF NOT EXISTS haber (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL NOT NULL, kaynak TEXT NOT NULL, tur TEXT NOT NULL, "
                  "metin TEXT NOT NULL, onem INTEGER DEFAULT 1)")
        self.ar.x("CREATE INDEX IF NOT EXISTS ix_haber_ts ON haber(ts)")
        self.kuyruk: list[tuple] = []
        self.sent = 0
        self.failed = 0
        self.last_durum = float(self.ar.get_meta("haberci_last_periodic") or 0)
        self.last_saatlik = float(self.ar.get_meta("haber_last_saatlik") or 0)
        self.last_render = 0.0
        self._last_aksam_day = self.ar.get_meta("haberci_last_aksam") or ""
        self.last_oda = 0.0
        self._oda_buf: list = []
        self.son: list[dict] = []
        self.muhabir_oda: dict = {i: None for i in range(10)}
        try:
            self.son = self.haberler(time.time() - 86400, 40)
        except Exception:  # noqa: BLE001
            self.son = []

    # ---------------------------------------------------------------- haber günlüğü
    def haber(self, kaynak: str, tur: str, metin: str, onem: int = 1):
        ts = time.time()
        self.ar.x("INSERT INTO haber(ts, kaynak, tur, metin, onem) VALUES (?,?,?,?,?)", (ts, kaynak, tur, metin[:400], int(onem)))
        self.son = ([{"ts": ts, "kaynak": kaynak, "tur": tur, "metin": metin[:200], "onem": onem}] + self.son)[:40]
        # muhabir dağılımı: kaynak odaya en yakın boş muhabir (görsel; panelde etiket)
        i = hash(kaynak) % 10
        self.muhabir_oda[i] = kaynak

    def haberler(self, since: float, limit: int = 200) -> list[dict]:
        return [dict(r) for r in self.ar.q("SELECT ts, kaynak, tur, metin, onem FROM haber WHERE ts>=? ORDER BY ts DESC LIMIT ?", (since, limit))]

    def anlam(self, since: float) -> dict:
        """Haberlerden örüntü: kaynak/tür yoğunluğu, saat dağılımı, anomali (bir türde saatte ≥ 5)."""
        rows = self.haberler(since, 2000)
        by_k: dict = {}
        by_t: dict = {}
        by_h: dict = {}
        for r in rows:
            by_k[r["kaynak"]] = by_k.get(r["kaynak"], 0) + 1
            by_t[r["tur"]] = by_t.get(r["tur"], 0) + 1
            h = time.strftime("%H", time.localtime(r["ts"]))
            by_h.setdefault(r["tur"], {}).setdefault(h, 0)
            by_h[r["tur"]][h] += 1
        anomali = [f"{t}: {h}:00'da {n} haber" for t, hs in by_h.items() for h, n in hs.items() if n >= 5]
        return {"n": len(rows), "kaynak": sorted(by_k.items(), key=lambda kv: -kv[1])[:6], "tur": sorted(by_t.items(), key=lambda kv: -kv[1])[:8],
                "anomali": anomali[:6], "onemli": [r for r in rows if r["onem"] >= 2][:10]}

    # ---------------------------------------------------------------- Telegram
    def quiet(self) -> bool:
        q = self.cfg.notify.quiet_hours or []
        if len(q) != 2:
            return False
        h = time.localtime().tm_hour
        a, b = int(q[0]), int(q[1])
        return a <= h < b if a < b else (h >= a or h < b)

    def ekle(self, kind: str, veri):
        self.kuyruk.append((time.time(), kind, veri))

    async def tick(self):
        now = time.time()
        tg = self.core.tg
        if now - self.last_render >= 60:
            self.last_render = now
            await self.core.render_cache()
        mins = float(self.cfg.notify.ofis_minutes or 0)
        if mins > 0 and now - self.last_durum >= mins * 60 and not self.quiet() and tg.enabled:
            busy = bool(self.core.panel.open_positions()) or bool(self.core.db.closed_real(self.last_durum, None))
            if busy or now - self.last_durum >= 3600:
                png = self.core.cache.get("durum")
                if png and await tg.send_photo(png, "", silent=True):
                    self.sent += 1
                    self.last_durum = now
                    self.ar.set_meta("haberci_last_periodic", now)
        # saat başı ayrıntılı rapor
        if tg.enabled and not self.quiet() and int(now // 3600) > int(self.last_saatlik // 3600) and time.localtime(now).tm_min >= 1:
            self.last_saatlik = now
            self.ar.set_meta("haber_last_saatlik", now)
            try:
                png = await self.core.in_thread(self.core.saatlik_png)
                k = self.core.kasa_ozet()
                cap = (f"<b>Saat raporu</b> · {time.strftime('%H:00')}\nkasa {k['nav_txt']} · 24 sa {k['closed24_txt']} ({k['closed24_n']} işlem) · "
                       f"açık {k['open_n']} ({k['open_pnl_txt']}) · zirveden −%{k['dd_pct']:.1f}")
                if await tg.send_photo(png, cap, silent=True):
                    self.sent += 1
            except Exception as e:  # noqa: BLE001
                self.not_yaz("hata", f"saat raporu: {type(e).__name__}", onem=2, en_az_sn=3600)
        hhmm = str(self.cfg.notify.aksam_saat or "")
        day = time.strftime("%Y-%m-%d")
        if hhmm and self._last_aksam_day != day and time.strftime("%H:%M") >= hhmm:
            self._last_aksam_day = day
            self.ar.set_meta("haberci_last_aksam", day)
            await self.core.toplanti_yap("akşam")
        while self.kuyruk:
            ts, kind, veri = self.kuyruk.pop(0)
            try:
                await self._gonder(kind, veri)
            except Exception as e:  # noqa: BLE001
                self.failed += 1
                self.not_yaz("hata", f"gönderilemedi ({kind}): {type(e).__name__}: {str(e)[:80]}", onem=2, en_az_sn=600)
        self.status = f"{self.sent} gönderildi · kuyruk {len(self.kuyruk)} · {len(self.son)} haber" + ("" if tg.enabled else " · Telegram kapalı")
        self.mood = "g" if tg.enabled and tg.ok is not False else "y"
        self.monitor = "on"

    async def _gonder(self, kind: str, veri):
        tg = self.core.tg
        if kind == "oda":                                   # trader odası giriş / çıkış (birleştirilir)
            self._oda_buf += list(veri)
            if time.time() - self.last_oda < 45:
                return
            events, self._oda_buf = self._oda_buf, []
            self.last_oda = time.time()
            await asyncio.sleep(2)
            await self.core.render_cache(force=True)
            rid = "lev" if any(e.get("oda") == "lev" for e in events) else "spot"
            bubbles = {e["aid"]: e["soz"] for e in events if e.get("aid") and e.get("soz")}
            png = await self.core.in_thread(self.core.oda_png, rid, bubbles)
            cap = "\n".join(("+ " if e["kind"] == "girdi" else "− ") + f"{html.escape(str(e['handle']))} odaya {e['kind']}"
                            + (f" · {html.escape(str(e.get('reason') or ''))}" if e.get("reason") else "") for e in events[:8])
            if await tg.send_photo(png, cap, silent=True):
                self.sent += 1
        elif kind == "oda_foto":                            # persona: (oda, caption, silent, bubbles)
            rid, cap, silent, bubbles = veri
            png = await self.core.in_thread(self.core.oda_png, rid, bubbles)
            if await tg.send_photo(png, cap, silent=silent):
                self.sent += 1
        elif kind == "uyari":
            if await tg.send(str(veri), silent=False):
                self.sent += 1
        elif kind == "metin":
            if await tg.send(str(veri), silent=True):
                self.sent += 1
        elif kind == "metin_sesli":
            if await tg.send(str(veri), silent=False):
                self.sent += 1
        elif kind == "toplanti":
            t = veri
            png = await self.core.in_thread(self.core.toplanti_png, t)
            bekleyen = self.ar.oneriler("bekliyor")
            cap = (f"<b>Toplantı</b> · {len(t.get('oneri_ids') or [])} yeni öneri · {len(bekleyen)} onay bekliyor\n"
                   "Düğmeler ya da /onayla N · /reddet N · tutanak Sekreterlik'te")
            buttons = [[(f"Onayla #{o['id']}", f"onay:{o['id']}"), (f"Reddet #{o['id']}", f"red:{o['id']}")] for o in bekleyen[:8]]
            if await tg.send_photo(png, cap, silent=False, buttons=buttons):
                self.sent += 1
        elif kind == "foto":
            png, cap, silent = veri
            if await tg.send_photo(png, cap, silent=silent):
                self.sent += 1

    def rapor(self, since: float) -> dict:
        r = super().rapor(since)
        st = self.core.tg.stats()
        a = self.anlam(since)
        r["ozet"] = [f"Telegram {'açık' if self.core.tg.enabled else 'KAPALI'} · gönderilen {self.sent} · başarısız {self.failed} · komut "
                     f"{st.get('commands', 0)} · ort cevap {st.get('avg_reply_ms', 0):.0f} ms",
                     f"Haber günlüğü: {a['n']} haber · kaynaklar " + ", ".join(f"{k} {n}" for k, n in a["kaynak"]) +
                     " · türler " + ", ".join(f"{k} {n}" for k, n in a["tur"])]
        for x in a["anomali"]:
            r["bulgular"].append({"metin": "Yoğunluk: " + x, "onem": 2})
        for x in a["onemli"][:5]:
            r["bulgular"].append({"metin": f"{time.strftime('%H:%M', time.localtime(x['ts']))} {x['kaynak']}: {x['metin']}", "onem": x["onem"]})
        return r
