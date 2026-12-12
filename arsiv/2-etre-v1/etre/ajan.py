"""AJAN ÇERÇEVESİ: her iş bir çalışanın (ajan) masasında. Kural defteri (ajanlar/<ad>.md), notlar, mesajlar, akşam toplantısı.

Kurallar (müdürün koyduğu, 15 Ekim 2026):
  1. Her ajanın bir odası, bir kural defteri (markdown, elle de düzenlenebilir) ve kendi notları vardır.
  2. Ajanlar birbirine mesaj atar (arsiv.ajan_mesaj); bir ajan başka ajanın işine yarayacak veriyi bulunca ona "geliştirici
     not" gönderir. Gelen kutusu her tick'te okunur.
  3. Akşam toplantısı (/toplanti ya da ayarlı saat): her ajan biriktirdiği notlardan RAPOR çıkarır, diğerlerinin raporlarını
     okuyup YORUM ekler, ÖNERİ üretir. Müdür (Etre) raporu derler; öneriler onay bekler. Onaylanan uygulanır (uygula sözlüğü),
     reddedilen kaydedilir. Hiçbir öneri kendiliğinden uygulanmaz; canlı sisteme dokunan öneriler ayrıca işaretlidir.
  4. Her ajanın tick'i hata verirse diğerleri etkilenmez; hata sayısı denetçiye görünür.
Uzatma noktaları: ajan.llm_api_key dolu olursa yorum/özet metinleri dil modeline yazdırılabilir (hook: Ajan.yorumla).
"""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path

from .ayar import AJANLAR_DIR

log = logging.getLogger("ajan")

UYGULA_TR = {"bilgi": "bilgi (uygulama yok)", "etre_ayar": "Etre ayarı", "lab2_kadro": "Lab 2 kadrosu",
             "canli_ayar": "CANLI SİSTEM ayarı", "canli_api": "CANLI SİSTEM işlemi"}


class Ajan:
    ad = "ajan"
    unvan = "Çalışan"
    oda = "koridor"
    aralik = 60.0            # tick aralığı (sn)
    ilk_bekleme = 5.0

    def __init__(self, core):
        self.core = core
        self.ar = core.ar
        self.cfg = core.cfg
        self.state = "idle"           # idle | work | train | away
        self.status = ""              # kısa durum metni (panelde)
        self.mood: str | None = None  # g | y | r
        self.monitor: str | None = None
        self.bubble: str | None = None
        self.last_tick = 0.0
        self.errors = 0
        self.last_error: str | None = None
        self.ticks = 0
        self._last_note: dict = {}

    # ---------------------------------------------------------------- kural defteri
    @property
    def kural_dosyasi(self) -> Path:
        return AJANLAR_DIR / f"{self.ad}.md"

    def kurallar(self) -> str:
        try:
            return self.kural_dosyasi.read_text(encoding="utf-8")
        except OSError:
            return f"# {self.unvan}\n(kural defteri yok)"

    def kural_ekle(self, satir: str):
        """Öğrenilen / müdürün koyduğu kural: defterin sonuna tarihli satır."""
        try:
            self.kural_dosyasi.parent.mkdir(parents=True, exist_ok=True)
            with open(self.kural_dosyasi, "a", encoding="utf-8") as f:
                f.write(f"\n- {time.strftime('%Y-%m-%d %H:%M')}: {satir}")
        except OSError:
            log.exception("kural yazılamadı")

    # ---------------------------------------------------------------- not / mesaj / öneri
    def not_yaz(self, tur: str, metin: str, veri=None, onem: int = 1, en_az_sn: float = 0.0):
        """Not; en_az_sn verilirse aynı tür için bu süre içinde tekrar yazılmaz (yağmur olmasın)."""
        if en_az_sn:
            last = self._last_note.get(tur)
            if last is None:
                r = self.ar.one("SELECT MAX(ts) t FROM ajan_not WHERE ajan=? AND tur=?", (self.ad, tur))
                last = float((r or {}).get("t") or 0)
            if time.time() - last < en_az_sn:
                return
        self._last_note[tur] = time.time()
        self.ar.not_yaz(self.ad, tur, metin, veri, onem)

    def mesaj(self, kime: str, konu: str, metin: str, veri=None):
        self.ar.mesaj_gonder(self.ad, kime, konu, metin, veri)

    def gelen(self) -> list[dict]:
        msgs = self.ar.gelen_kutusu(self.ad)
        if msgs:
            self.ar.mesaj_okundu([m["id"] for m in msgs])
        return msgs

    def oneri(self, baslik: str, metin: str, uygula: dict | None = None, toplanti_id: int | None = None) -> int:
        return self.ar.oneri_ekle(self.ad, baslik, metin, uygula or {"tur": "bilgi"}, toplanti_id)

    # ---------------------------------------------------------------- çalışma
    async def tick(self):
        """Alt sınıf doldurur."""

    async def calis(self):
        self.state = "work"
        try:
            await self.tick()
            self.ticks += 1
            self.last_tick = time.time()
        except Exception as e:  # noqa: BLE001
            self.errors += 1
            self.ticks += 1
            self.last_tick = time.time()          # hata = bu tur yapıldı sayılır; aralık korunur (2 sn'de bir tekrar yok)
            self.last_error = f"{type(e).__name__}: {str(e)[:160]}"
            log.exception("ajan %s tick hatası", self.ad)
        finally:
            if self.state == "work":
                self.state = "idle"

    def scene_state(self) -> dict:
        return {"state": self.state, "status": self.status, "mood": self.mood, "monitor": self.monitor, "bubble": self.bubble}

    def durum(self) -> dict:
        return {"ad": self.ad, "unvan": self.unvan, "oda": self.oda, "state": self.state, "status": self.status,
                "mood": self.mood, "last_tick": self.last_tick, "ticks": self.ticks, "errors": self.errors,
                "last_error": self.last_error, "aralik": self.aralik}

    # ---------------------------------------------------------------- toplantı
    def rapor(self, since: float) -> dict:
        """Varsayılan rapor: since'ten beri notların özeti (önemliler önce). Alt sınıf zenginleştirir."""
        notes = self.ar.notlar(self.ad, since, 400)
        by: dict = {}
        for n in notes:
            by.setdefault(n["tur"], []).append(n)
        ozet = [f"{len(notes)} not" + (": " + ", ".join(f"{k} {len(v)}" for k, v in sorted(by.items(), key=lambda kv: -len(kv[1]))[:6]) if by else "")]
        bulgular = [{"metin": n["metin"], "onem": n["onem"], "veri": n.get("veri")} for n in notes if n["onem"] >= 2][:12]
        return {"ad": self.ad, "unvan": self.unvan, "ozet": ozet, "bulgular": bulgular, "oneriler": []}

    def yorum(self, raporlar: dict) -> list[str]:
        """Diğer ajanların raporlarına yorum (varsayılan yok). Alt sınıf kural tabanlı yorum ekler."""
        return []


def buyuk(s: str) -> str:
    """Türkçe büyük harf (i -> İ, ı -> I)."""
    return str(s).replace("i", "İ").replace("ı", "I").upper()


def kural_defteri_olustur(ad: str, baslik: str, govde: str):
    """Kural defteri yoksa ilk sürümünü yaz (elle düzenlenebilir)."""
    p = AJANLAR_DIR / f"{ad}.md"
    if p.exists():
        return
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(f"# {baslik}\n\n{govde.strip()}\n\n## Öğrenilenler\n", encoding="utf-8")


async def toplanti(core, tetik: str = "elle") -> dict:
    """AKŞAM TOPLANTISI: raporlar -> karşılıklı yorumlar -> müdür derlemesi -> öneriler (onay bekler) -> Telegram + panel."""
    ar = core.ar
    now = time.time()
    since = float(ar.get_meta("son_toplanti") or (now - 86400))
    tid = ar.rapor_yaz("toplanti", f"Akşam toplantısı · {time.strftime('%d.%m.%Y %H:%M')}", "(derleniyor)", {"tetik": tetik})
    raporlar: dict = {}
    for a in core.ajanlar.values():
        try:
            raporlar[a.ad] = await core.in_thread(a.rapor, since)
        except Exception as e:  # noqa: BLE001
            log.exception("rapor %s", a.ad)
            raporlar[a.ad] = {"ad": a.ad, "unvan": a.unvan, "ozet": [f"rapor hatası: {type(e).__name__}"], "bulgular": [], "oneriler": []}
    yorumlar: dict = {}
    for a in core.ajanlar.values():
        try:
            ys = a.yorum(raporlar)
        except Exception:  # noqa: BLE001
            ys = []
        if ys:
            yorumlar[a.ad] = ys
            for y in ys:
                ar.mesaj_gonder(a.ad, "*", "toplantı yorumu", y)
    oneri_ids = []
    # müdür kuralı: bekleyen ya da son 7 günde reddedilen aynı başlıklı öneri yeniden sunulmaz (yağmur olmasın)
    recent = {r["baslik"] for r in ar.q("SELECT baslik FROM oneri WHERE durum='bekliyor' OR (durum='reddedildi' AND ts>=?)",
                                        (now - 7 * 86400,))}
    for ad, r in raporlar.items():
        for o in r.get("oneriler") or []:
            if o["baslik"] in recent:
                continue
            recent.add(o["baslik"])
            oid = ar.oneri_ekle(ad, o["baslik"], o["metin"], o.get("uygula") or {"tur": "bilgi"}, tid)
            oneri_ids.append(oid)
    # müdür derlemesi (metin)
    L = [f"AKŞAM TOPLANTISI · {time.strftime('%d.%m.%Y %H:%M')} · {tetik}",
         f"Dönem: {time.strftime('%d.%m %H:%M', time.localtime(since))} → {time.strftime('%d.%m %H:%M')}", ""]
    for ad, r in raporlar.items():
        L.append(f"[{buyuk(r.get('unvan', ad))}]")
        L += [f"  {x}" for x in (r.get("ozet") or [])]
        for b in (r.get("bulgular") or [])[:8]:
            L.append(f"  • {b['metin']}")
        L.append("")
    if yorumlar:
        L.append("[KARŞILIKLI YORUMLAR]")
        for ad, ys in yorumlar.items():
            for y in ys:
                L.append(f"  {core.ajanlar[ad].unvan}: {y}")
        L.append("")
    bekleyen = ar.oneriler("bekliyor")
    L.append(f"[ÖNERİLER] {len(oneri_ids)} yeni · {len(bekleyen)} onay bekliyor")
    for o in bekleyen[:20]:
        tur = UYGULA_TR.get((o.get("uygula") or {}).get("tur"), "?")
        L.append(f"  #{o['id']} {o['baslik']} ({core.ajanlar.get(o['ajan']).unvan if o['ajan'] in core.ajanlar else o['ajan']} · {tur})")
        L.append(f"     {o['metin']}")
    metin = "\n".join(L)
    ar.x("UPDATE rapor SET metin=?, veri=? WHERE id=?", (metin, json.dumps({"tetik": tetik, "raporlar": raporlar, "yorumlar": yorumlar,
                                                                              "oneri_ids": oneri_ids}, ensure_ascii=False, default=str), tid))
    ar.set_meta("son_toplanti", now)
    core.son_toplanti = {"id": tid, "ts": now, "metin": metin, "raporlar": raporlar, "yorumlar": yorumlar, "oneri_ids": oneri_ids}
    return core.son_toplanti
