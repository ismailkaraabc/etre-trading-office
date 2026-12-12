"""ARŞİVCİ: beyin ve veri merkezi. Anlık görüntüler, gece raf + budama, araştırma; toplantıya kadar evrak birikir (oda
dağılır), toplantı bitince düzenlenir ve "beyin" dosyası yazılır (data/beyin/<tarih>.md): kararlar, kurallar, sistem sağlığı,
lab değerlendirmesi. Kural defterleri ve yazılan her şey burada bulunur."""
from __future__ import annotations

import json
import time
from pathlib import Path

from ..ajan import Ajan, kural_defteri_olustur
from ..ayar import AJANLAR_DIR, DATA

KURAL = """
Arşiv kuralları:
- Her 10 dk canlı sistemden anlık görüntü (kayit canli/state). Gece 03:00 dünün kayıtları data/arsiv/YYYY-MM/ altına gz JSONL rafa.
- Dağınıklık: son toplantıdan beri biriken not + haber sayısı / 50 (0-3). Toplantı bitince temizlenir.
- Beyin: her toplantı sonrası data/beyin/<tarih-saat>.md: tutanak özeti, kararlar, değişen kurallar, veri sistemi değerlendirmesi,
  veri kaynakları, kasa. Arama: panel / Telegram /ara.
- Kural defterleri (ajanlar/*.md) burada listelenir; Claude toplantıda bunları okur ve günceller.
"""


class Arsivci(Ajan):
    ad, unvan, oda, aralik = "arsivci", "Arşivci", "arsiv", 600.0

    def __init__(self, core):
        super().__init__(core)
        kural_defteri_olustur(self.ad, "Arşivci", KURAL)
        self._last_raf_day = self.ar.get_meta("arsiv_last_raf_day") or ""
        self.envanter: dict = {}
        self.arastirmalar: list[dict] = []
        self.dagiliklik = 0
        self.son_temizlik = float(self.ar.get_meta("arsiv_son_temizlik") or 0)

    def _dagiliklik(self) -> int:
        since = max(self.son_temizlik, float(self.ar.get_meta("son_toplanti") or 0))
        n = int((self.ar.one("SELECT COUNT(*) n FROM ajan_not WHERE ts>=?", (since,)) or {}).get("n") or 0)
        try:
            n += int((self.ar.one("SELECT COUNT(*) n FROM haber WHERE ts>=?", (since,)) or {}).get("n") or 0)
        except Exception:  # noqa: BLE001
            pass
        return min(3, n // 50)

    async def tick(self):
        now = time.time()
        st = self.core.panel.state or {}
        if st:
            snap = {"summary": {k: v for k, v in (st.get("summary") or {}).items() if k != "health"},
                    "health": (st.get("summary") or {}).get("health"), "kasa": st.get("kasa"), "wallet": {k: v for k, v in (st.get("wallet") or {}).items() if k != "test"},
                    "roster": [{k: r.get(k) for k in ("id", "handle", "state", "n", "roi", "ex_best")} for r in ((st.get("kopya") or {}).get("roster") or []) if r.get("state") == "onayli"],
                    "book": (st.get("kopya") or {}).get("book"), "open": st.get("live_open"), "jup": st.get("jup"),
                    "exec": {k: v for k, v in (st.get("exec_stats") or {}).items() if not isinstance(v, dict)},
                    "scout": {k: v for k, v in (st.get("scout") or {}).items() if k != "log"},
                    "settings": {"mode": (st.get("settings") or {}).get("mode"), "paused": (st.get("settings") or {}).get("paused"),
                                 "copy": (st.get("settings") or {}).get("copy"), "risk": (st.get("settings") or {}).get("risk")}}
            self.ar.kaydet("canli", "state", snap, "snapshot", now)
        lt = time.localtime(now)
        day = time.strftime("%Y-%m-%d", lt)
        if lt.tm_hour >= int(self.cfg.arsiv.export_hour) and self._last_raf_day != day:
            self.state, self.status = "train", "rafa kaldırılıyor"
            out = await self.core.in_thread(self.ar.rafa_kaldir)
            n = await self.core.in_thread(self.ar.buda, int(self.cfg.arsiv.keep_days_db))
            self._last_raf_day = day
            self.ar.set_meta("arsiv_last_raf_day", day)
            self.not_yaz("raf", f"Rafa kaldırıldı: {sum(out.values())} satır ({', '.join(f'{k} {v}' for k, v in out.items())}) · budanan {n}",
                         out, onem=1)
        self.envanter = await self.core.in_thread(self.ar.envanter)
        self.envanter["kurallar"] = sorted(p.stem for p in AJANLAR_DIR.glob("*.md")) if AJANLAR_DIR.exists() else []
        self.dagiliklik = self._dagiliklik()
        self.envanter["dagiliklik"] = self.dagiliklik
        self.status = f"{self.envanter.get('boyut_mb') or 0} MB · {len(self.envanter.get('seriler') or [])} seri · dağınıklık {self.dagiliklik}"
        self.mood = "g" if self.dagiliklik < 3 else "y"
        self.monitor = "on"
        self.ar.olc_coklu([("arsiv.mb", float(self.envanter.get("boyut_mb") or 0), None),
                           ("arsiv.kayit", float((self.envanter.get("tablolar") or {}).get("kayit") or 0), None),
                           ("arsiv.olcum", float((self.envanter.get("tablolar") or {}).get("olcum") or 0), None),
                           ("arsiv.dagiliklik", float(self.dagiliklik), None)], now)

    async def arastir(self, soru: str) -> dict:
        self.state, self.status = "train", f"araştırma: {soru[:24]}"
        res = await self.core.in_thread(self.ar.ara, soru)
        seriler = [s for s in (self.envanter.get("seriler") or []) if soru.lower() in s["seri"].lower()]
        out = {"soru": soru, "ts": time.time(), "seriler": seriler[:30],
               "sayilar": {k: len(v) for k, v in res.items()}, "ornek": {k: v[:5] for k, v in res.items()}}
        self.arastirmalar = ([out] + self.arastirmalar)[:20]
        self.ar.kaydet("arsivci", "arastirma", out, soru[:60])
        self.not_yaz("arastirma", f"Araştırma: '{soru}' → " + ", ".join(f"{k} {v}" for k, v in out["sayilar"].items()) + f", {len(seriler)} seri")
        self.state, self.status = "idle", "araştırma tamam"
        return out

    def temizle_ve_beyin(self, toplanti: dict) -> Path | None:
        """Toplantı sonrası: oda temizlenir (dağınıklık sıfır), beyin dosyası yazılır."""
        now = time.time()
        self.son_temizlik = now
        self.ar.set_meta("arsiv_son_temizlik", now)
        self.dagiliklik = 0
        try:
            d = DATA / "beyin"
            d.mkdir(parents=True, exist_ok=True)
            p = d / (time.strftime("%Y-%m-%d_%H%M", time.localtime(now)) + ".md")
            L = [f"# Beyin · {time.strftime('%d.%m.%Y %H:%M')}", "", "## Tutanak", "", toplanti.get("metin") or "", "", "## Kararlar (son 30)", ""]
            for k in self.ar.kararlar(30):
                L.append(f"- {time.strftime('%d.%m %H:%M', time.localtime(k['ts']))} {k['karar']} #{k['oneri_id']} {k.get('baslik') or ''} · {k.get('sonuc') or ''}")
            L += ["", "## Kural defterleri", ""] + [f"- ajanlar/{n}.md" for n in (self.envanter.get("kurallar") or [])]
            L += ["", "## Veri sistemi değerlendirmesi", ""]
            for ad in ("lab1_mudur", "lab2_mudur"):
                r = (toplanti.get("raporlar") or {}).get(ad) or {}
                for b in r.get("bulgular") or []:
                    L.append(f"- {ad}: {b.get('metin')}")
            L += ["", "## Kaynak sağlığı", ""]
            r = (toplanti.get("raporlar") or {}).get("denetci") or {}
            L += [f"- {x}" for x in r.get("ozet") or []]
            p.write_text("\n".join(L), encoding="utf-8")
            self.not_yaz("beyin", f"Beyin dosyası yazıldı: {p.name}", onem=1)
            return p
        except Exception as e:  # noqa: BLE001
            self.not_yaz("hata", f"beyin yazılamadı: {type(e).__name__}", onem=2)
            return None

    def rapor(self, since: float) -> dict:
        r = super().rapor(since)
        e = self.envanter or {}
        t = e.get("tablolar") or {}
        r["ozet"] = [f"Arşiv {e.get('boyut_mb') or 0} MB · kayıt {t.get('kayit', 0)} · ölçüm {t.get('olcum', 0)} · not {t.get('ajan_not', 0)} "
                     f"· mesaj {t.get('ajan_mesaj', 0)} · HL dolum {t.get('hl_fills', 0)} · seri {len(e.get('seriler') or [])} · dağınıklık {self.dagiliklik}",
                     f"Raf: {len(e.get('raf') or [])} gün · dönemde {len(self.arastirmalar)} araştırma · {len(e.get('kurallar') or [])} kural defteri"]
        return r

    def yorum(self, raporlar: dict) -> list[str]:
        out = []
        l1 = raporlar.get("lab1_mudur") or {}
        if any("doğrulama: henüz" in x for x in l1.get("ozet") or []):
            out.append("Lab 1 doğrulaması için karne geçmişi birikiyor (lab1_karne tablosu); 7 gün sonra ilk ölçüm.")
        return out


def toplanti_dosyasi(toplanti: dict) -> Path:
    """Tutanak dosyası (Claude'un okuması için): data/toplanti/<tarih>.md + .json"""
    d = DATA / "toplanti"
    d.mkdir(parents=True, exist_ok=True)
    stem = time.strftime("%Y-%m-%d_%H%M", time.localtime(toplanti.get("ts") or time.time()))
    (d / f"{stem}.md").write_text(toplanti.get("metin") or "", encoding="utf-8")
    (d / f"{stem}.json").write_text(json.dumps({k: v for k, v in toplanti.items() if k != "metin"}, ensure_ascii=False, default=str, indent=1),
                                    encoding="utf-8")
    return d / f"{stem}.md"
