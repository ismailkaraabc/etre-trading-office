"""Veri kalitesi bekçisi (25 Eki, öneri 1).

Motor kendi ölçümünü denetlemiyordu: 25 Eki'de yetim gölge / sahte kâr sorunu 10 saatten uzun süre fark edilmeden çalıştı.
5 dakikada bir şu değerler ölçülür, eşik aşılırsa tek satırlık UYARI olayı yazılır (Telegram bültenine girer; aynı uyarı
kalite.tekrar_dk içinde yinelenmez) ve /api/saglik 'kalite' altında gösterilir:
  yetim gölge payı (son 2 sa), lab giriş kayması ve gecikmesi, pump akışı ham gecikme / kopma / düşen, zincir izleyicileri,
  FOMO akışı sessizliği, HL WebSocket, saatlik hata, olay döngüsü takılması, yedek yaşı, disk boşluğu, Helius kotası.
Gün sonu özetine bir satır 'lab kalitesi' eklenir (gun_ozeti)."""
from __future__ import annotations

import asyncio
import json
import logging
import shutil
import statistics as st
import time
from collections import deque

from . import KOK

log = logging.getLogger("kalite")

UZUN = {"helius", "yedek", "disk"}   # kalıcı koşul: günde bir yinelenir
PANELDE = {"pump_kopma"}             # 12 Ara: yalnız panel / sağlık ucu; Telegram'a gitmez (tur() içindeki nota bakın)
IZLEYICI_KOPUK_SN = 600.0            # zincir izleyicisi bu kadar kesintisiz kopuksa 'bağlı değil' uyarısı (açılış aboneliği ~3–5 dk)
ESIK = {   # ayar kalite.* ile değişir
    "yetim_pct": 10.0,        # son 2 sa lab gölgelerinde kayıp (mutabakat) payı
    "yetim_min_n": 30,
    "kayma_pct": 5.0,         # lab giriş kayması medyanı (bizim fiyat / trader fiyatı − 1)
    "gecikme_sn": 20.0,       # pump akışı: tüm bacaklar bunun üstündeyse
    "gecikme_tek_sn": 60.0,   # pump akışı: tek bacak bunun üstündeyse
    "kopma_saat": 450,        # pump akışı saatlik beklenmedik kopma. 10 Kas: 60 -> 450 (herkese açık uçta olağan düzey 130–350/sa;
    #                           eşik her saat Telegram'a uyarı yolluyordu, gerçek sorun ham gecikme / sessizlik eşiklerinden görünür)
    "sessiz_dk": 15,          # FOMO akışı / pump akışı bu kadar süre mesajsız
    "hata_saat": 20,
    "takilma_sn": 5.0,
    "yedek_saat": 30.0,
    "disk_gb": 5.0,
    "tekrar_dk": 60,          # aynı uyarı bu süre içinde yinelenmez
}


def kontrol(d: dict, esik: dict | None = None) -> list[tuple[str, str]]:
    """Ölçümden uyarı listesi (ad, metin). Saf: test edilebilir."""
    E = {**ESIK, **(esik or {})}
    u: list[tuple[str, str]] = []
    y = d.get("yetim") or {}
    if (y.get("n") or 0) >= E["yetim_min_n"] and (y.get("pct") or 0) > E["yetim_pct"]:
        u.append(("yetim", f"yetim gölge payı %{y['pct']:.0f} (son 2 sa, {y['n']} gölge; eşik %{E['yetim_pct']:.0f})"))
    k = d.get("kayma_pct")
    if k is not None and k > E["kayma_pct"]:
        u.append(("kayma", f"lab giriş kayması medyan +%{k:.1f} (eşik %{E['kayma_pct']:.0f}): akış geç ya da fiyat kaynağı bayat"))
    p = d.get("pump") or {}
    ham_tum = p.get("ham_akis") or {}
    # 12 Kas: FOMO aktarıcı bacağı küçük ve hızlı; pump bacaklarının gecikme uyarısını gizlemesin, ayrı denetlenir
    ham = {a: v for a, v in ham_tum.items() if not a.startswith("fomo")}
    fomo = {a: v for a, v in ham_tum.items() if a.startswith("fomo")}
    if fomo and max(fomo.values()) > E["gecikme_sn"]:
        u.append(("fomo_zincir_gecikme", f"FOMO zincir bacağı geride ({', '.join(f'{a} {v:.0f} sn' for a, v in fomo.items())})"))
    if ham:
        if min(ham.values()) > E["gecikme_sn"]:
            u.append(("pump_gecikme", f"pump akışı tüm bacaklarda geride (ham gecikme {', '.join(f'{a} {v:.0f} sn' for a, v in ham.items())})"))
        elif max(ham.values()) > E["gecikme_tek_sn"]:
            a, v = max(ham.items(), key=lambda x: x[1])
            u.append(("pump_bacak", f"pump akışı bacağı {a} {v:.0f} sn geride (yenileme çalışmıyor olabilir)"))
    if (p.get("kopma_saat") or 0) > E["kopma_saat"]:
        u.append(("pump_kopma", f"pump akışı saatte {p['kopma_saat']} beklenmedik kopma (eşik {E['kopma_saat']})"))
    if (p.get("dusen") or 0) > 0:
        u.append(("pump_dusen", f"pump akışı kuyruğu doldu, {p['dusen']} mesaj düştü (işçi yetişmiyor)"))
    if p.get("sessiz_dk") is not None and p["sessiz_dk"] > E["sessiz_dk"]:
        u.append(("pump_sessiz", f"pump akışı {p['sessiz_dk']:.0f} dk'dır mesaj almıyor"))
    for ad, b in (d.get("izleyici") or {}).items():
        if b is False:
            u.append((f"izleyici_{ad}", f"{ad} zincir izleyicisi bağlı değil"))
    f = d.get("fomo") or {}
    if f.get("bagli") is False:
        u.append(("fomo", "FOMO akışı bağlı değil"))
    elif f.get("sessiz_dk") is not None and f["sessiz_dk"] > E["sessiz_dk"]:
        u.append(("fomo_sessiz", f"FOMO akışı {f['sessiz_dk']:.0f} dk'dır alarm göndermiyor"))
    if d.get("hl_ws") is False:
        u.append(("hl", "Hyperliquid WebSocket bağlı değil"))
    if (d.get("hata_saat") or 0) > E["hata_saat"]:
        u.append(("hata", f"son saatte {d['hata_saat']} hata kaydı (eşik {E['hata_saat']})"))
    if (d.get("takilma_sn") or 0) > E["takilma_sn"]:
        u.append(("takilma", f"olay döngüsü {d['takilma_sn']:.1f} sn takıldı"))
    if d.get("yedek_saat") is not None and d["yedek_saat"] > E["yedek_saat"]:
        u.append(("yedek", f"son veritabanı yedeği {d['yedek_saat']:.0f} saat önce"))
    if d.get("disk_gb") is not None and d["disk_gb"] < E["disk_gb"]:
        u.append(("disk", f"diskte {d['disk_gb']:.1f} GB kaldı"))
    if d.get("helius_kota"):
        u.append(("helius", "Helius kotası dolu: ana oda izleme ve RPC yedek sağlayıcıda"))
    # 10 Kas: çöken uzun ömürlü görev (akış, izleyici, Telegram) yalnız günlüğe yazılıyordu; motor "çalışıyor" görünürken sinyal dururdu
    # 12 Ara: hep hata veren ama ölmeyen döngü (yardim.dongu) — en az 3 ardışık hata ve son başarı aralığın 3 katından (en az 10 dk) eski
    for ad, n, dk in d.get("dongu_hata") or []:
        u.append((f"dongu_{ad}", f"'{ad}' döngüsü {n} turdur hata veriyor (son başarı {dk:.0f} dk önce)"))
    for ad in d.get("coken") or []:
        u.append((f"gorev_{ad}", f"'{ad}' görevi çöktü ve çalışmıyor (motor yeniden başlatılmalı)"))
    if d.get("hl_poll_durdu"):
        u.append(("hl_poll", "Hyperliquid yoklaması 10 dakikadır ilerlemiyor (kaldıraç sinyali gelmiyor)"))
    return u


class Kalite:
    def __init__(self, m):
        self.m = m
        self.durum: dict = {}
        self.uyarilar: list = []
        self._kopma = deque(maxlen=20)          # (ts, kopma+yenileme toplamı) -> saatlik fark
        self._son: dict[str, float] = {}
        try:
            self._son = {k: float(v) for k, v in (m.db.meta("kalite_uyari") or {}).items()}
        except Exception:  # noqa: BLE001
            self._son = {}

    def ayar(self, k: str):
        v = self.m.ayar.get(f"kalite.{k}")
        return ESIK[k] if v is None else v

    # ------------------------------------------------------------------ ölçüm
    def olc(self) -> dict:
        m, db, now = self.m, self.m.db, time.time()
        d: dict = {"ts": now}

        def dene(ad, fn):
            try:
                d[ad] = fn()
            except Exception as e:  # noqa: BLE001
                d[ad] = None
                log.debug("kalite %s: %s", ad, e)

        def yetim():
            r = db.one("SELECT SUM(kol='ana') n, SUM(kol='ana:kayip:gec') k FROM lab_sonuc WHERE taraf='spot'"
                       " AND cikis_ts>? AND kol IN ('ana','ana:kayip:gec')", (now - 7200,)) or {}
            n, k = int(r.get("n") or 0), int(r.get("k") or 0)
            return {"n": n + k, "kayip": k, "pct": 100.0 * k / (n + k) if n + k else 0.0}
        dene("yetim", yetim)

        def lab_giris():
            rows = db.q("SELECT kayma_pct, gecikme_sn FROM pozisyon WHERE taraf='spot' AND defter='lab' AND acilis_ts>?",
                        (now - 7200,))
            ka = [100 * r["kayma_pct"] for r in rows if r["kayma_pct"] is not None]
            ge = [r["gecikme_sn"] for r in rows if r["gecikme_sn"] is not None]
            return {"n": len(rows), "kayma_pct": st.median(ka) if ka else None, "gecikme_sn": st.median(ge) if ge else None}
        dene("lab_giris", lab_giris)
        lg = d.get("lab_giris") or {}
        d["kayma_pct"] = lg.get("kayma_pct")
        d["lab_gecikme_sn"] = lg.get("gecikme_sn")

        def pump():
            p = m.pump_akis.durum()
            # 28 Eki: yalnız beklenmedik kopmalar — bilinçli yenileme döngüden çıkınca 'kopma' da sayılıyordu (kopma +
            # yenileme iki kez sayıyordu; saatte ~226 yenileme 940 görünüyordu)
            top = (p.get("kopma") or 0) - sum(v for k, v in p.items() if k.startswith("yenileme_") and isinstance(v, int))
            self._kopma.append((now, top))
            eski = next((x for x in self._kopma if now - x[0] >= 3600), self._kopma[0])
            kopma_saat = top - eski[1] if now - eski[0] >= 1800 else None
            son = p.get("son_mesaj") or 0
            return {"ham_akis": p.get("ham_akis") or {}, "baglanti": p.get("baglanti"), "kopma_saat": kopma_saat,
                    "dusen": p.get("dusen") or 0, "sessiz_dk": (now - son) / 60 if son else None,
                    "gecikme_medyan": p.get("gecikme_medyan"), "cift": p.get("cift")}
        dene("pump", pump)
        # 12 Kas: 'bağlı değil' ancak IZLEYICI_KOPUK_SN'dir kesintisiz kopuksa uyarıdır. Aday izleyici her açılışta ~345 cüzdana
        # tek tek abone olur (~3–5 dk) ve o sürede bağlı görünmez; her yeniden başlatma yanlış alarm üretiyordu.
        def izleyici():
            out = {}
            for ad, iz in (("oda", m.izleyici_oda), ("aday", m.izleyici_aday)):
                d_ = iz.durum()
                out[ad] = bool(d_.get("bagli")) or (d_.get("kopuk_sn") or 0) < IZLEYICI_KOPUK_SN
            return out
        dene("izleyici", izleyici)

        def fomo():
            f = m.fomo.durum()
            son = f.get("son") or 0
            return {"bagli": f.get("bagli"), "sessiz_dk": (now - son) / 60 if son else None, "alarm": f.get("alarm")}
        dene("fomo", fomo)
        dene("hl_ws", lambda: m.kal_izle.durum_ozet().get("ws_bagli"))
        dene("hata_saat", lambda: m.saglik().get("hata_saat"))
        # 28 Eki: yalnız son 10 dk'nın en uzun takılması (en_uzun motor açılışından beri birikiyordu: aynı eski değer
        # her turda yeniden uyarı olarak gidiyordu)
        dene("takilma_sn", lambda: max([g for ts, g in list((getattr(m, "say_bekci", None) or {}).get("son") or ())
                                        if now - ts < 600], default=0.0))
        dene("yedek_saat", lambda: (now - float(db.meta("dongu_son:yedek") or 0)) / 3600 if db.meta("dongu_son:yedek") else None)
        dene("disk_gb", lambda: shutil.disk_usage(str(KOK)).free / 1e9)
        dene("helius_kota", lambda: now - float(db.meta("helius_kota_ts") or 0) < 3600)
        dene("helius_bugun", lambda: db.meta("helius_say:" + time.strftime("%Y-%m-%d")) or {})   # 28 Eki: modül başı çağrı
        dene("ram_bos_mb", _ram_bos_mb)
        dene("coken", lambda: sorted(getattr(m.gorev, "coken", {}) or {}))

        def dongu_hata():
            from .yardim import DONGU_DURUM
            return [(ad, int(v.get("hata") or 0), (now - float(v.get("ok") or now)) / 60) for ad, v in sorted(DONGU_DURUM.items())
                    if int(v.get("hata") or 0) >= 3 and now - float(v.get("ok") or now) > max(3 * float(v.get("aralik") or 60), 600)]
        dene("dongu_hata", dongu_hata)

        def hl_poll():
            say = m.kal_izle.say.get("poll", 0)
            onceki = getattr(self, "_hl_poll", None)
            self._hl_poll = (now, say) if not onceki or say != onceki[1] else onceki
            return bool(m.kal_izle.katman) and now - self._hl_poll[0] > 600
        dene("hl_poll_durdu", hl_poll)
        return d

    async def tur(self):
        # 2 Kas: ölçüm ayrı iş parçacığında (DB iş parçacığı başına bağlantı); ana döngüde 10–18 sn sürüp motoru donduruyordu
        d = await asyncio.to_thread(self.olc)
        uy = kontrol(d, {k: self.ayar(k) for k in ESIK})
        d["uyari"] = [a for a, _ in uy]
        self.durum, self.uyarilar = d, uy
        now = time.time()
        tekrar = float(self.ayar("tekrar_dk")) * 60
        # kalıcı koşullar (kota, yedek, disk) saatte bir değil günde bir hatırlatılır
        yeni = [(a, t) for a, t in uy if now - self._son.get(a, 0) > (tekrar * 24 if a in UZUN else tekrar)]
        duzelen = [a for a in list(self._son) if a not in {x for x, _ in uy} and now - self._son[a] <= tekrar * 24]
        for a in duzelen:
            log.info("kalite düzeldi: %s", a)
            self._son.pop(a, None)
        if yeni:
            for a, t in yeni:
                self._son[a] = now
                log.warning("kalite uyarısı [%s]: %s", a, t)
            # 12 Ara: pump_kopma tek başına iş görmüyor — 5–12 Ara her gece 450–910/sa, 7 günde ~65 Telegram uyarısı; aynı
            # saatlerde ham gecikme / sessizlik / düşen mesaj uyarısı hiç yok (gerçek bozulma o eşiklerden görünür). Panelde kalır.
            tg_li = [t for a, t in yeni if a not in PANELDE]
            panel = [t for a, t in yeni if a in PANELDE]
            if tg_li:
                self.m.db.olay("uyari", ("Veri kalitesi · " + " · ".join(tg_li))[:900], onem=2)
            if panel:
                self.m.db.ekle("olay", dict(ts=now, tur="uyari", metin=("Veri kalitesi · " + " · ".join(panel))[:900], onem=1, tg=1))
        if yeni or duzelen:
            self.m.db.meta_yaz("kalite_uyari", self._son)

    # ------------------------------------------------------------------ gün sonu satırı
    def gun_ozeti(self) -> str:
        """Gün sonu kartı altına tek satır: son 24 sa lab kapanış nedenleri, yetim payı, giriş kayması, gecikme."""
        try:
            now = time.time()
            rows = self.m.db.q("SELECT kol, neden, COUNT(*) n FROM lab_sonuc WHERE taraf='spot' AND cikis_ts>?"
                               " AND kol IN ('ana','ana:kayip:gec') GROUP BY 1,2", (now - 86400,))
            top = sum(r["n"] for r in rows)
            kayip = sum(r["n"] for r in rows if r["kol"] != "ana")
            ned: dict[str, int] = {}
            for r in rows:
                if r["kol"] == "ana":
                    ned[r["neden"] or "?"] = ned.get(r["neden"] or "?", 0) + r["n"]
            p = self.m.db.q("SELECT kayma_pct, gecikme_sn FROM pozisyon WHERE taraf='spot' AND defter='lab' AND acilis_ts>?",
                            (now - 86400,))
            ka = [100 * r["kayma_pct"] for r in p if r["kayma_pct"] is not None]
            ge = [r["gecikme_sn"] for r in p if r["gecikme_sn"] is not None]
            par = ", ".join(f"{k} {v}" for k, v in sorted(ned.items(), key=lambda x: -x[1])[:4])
            s = (f"<b>Lab kalitesi</b> · gölge {top} (yetim %{100 * kayip / top if top else 0:.0f}) · {par}"
                 f" · kayma +%{st.median(ka) if ka else 0:.1f} · gecikme {st.median(ge) if ge else 0:.0f} sn")
            if self.uyarilar:
                s += f" · açık uyarı: {', '.join(a for a, _ in self.uyarilar)}"
            return s
        except Exception as e:  # noqa: BLE001
            log.debug("gün özeti: %s", e)
            return ""


def _ram_bos_mb():
    import ctypes

    class MS(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong), ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong), ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong), ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong), ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
    s = MS()
    s.dwLength = ctypes.sizeof(MS)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
    return s.ullAvailPhys // (1024 * 1024)
