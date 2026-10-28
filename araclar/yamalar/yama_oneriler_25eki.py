"""25 Eki öneriler 1, 2, 4 (motor tarafı), 5: kalite bekçisi bağlanır, lab akış gecikme sınırı 15 sn, pump akışı belleği kalıcı,
motor süreç önceliği. Dosyaları yerinde değiştirir, her değişikliği doğrular."""
from __future__ import annotations

import re
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent


def degistir(yol: Path, eski: str, yeni: str):
    m = yol.read_text(encoding="utf-8")
    if m.count(eski) != 1:
        sys.exit(f"{yol.name}: beklenen metin 1 kez bulunmalıydı, {m.count(eski)} bulundu:\n{eski[:200]}")
    yol.write_text(m.replace(eski, yeni), encoding="utf-8")
    print("tamam:", yol.name)


# ---------------------------------------------------------------- 2: lab gecikme sınırı (akış kaynakları 15 sn)
degistir(KOK / "etre2/spot/lab.py",
         '        if time.time() - (s.get("ts") or time.time()) > float(self.m.ayar.get("lab_spot.maks_gecikme_sn")):\n'
         '            self.say["gec"] += 1                        # akışın eski alımı (ör. yeniden bağlanınca gelen birikim)\n'
         '            return\n',
         '        # 25 Eki: akış kaynakları (pump akışı, FOMO akışı) için ayrı, kısa sınır: scalper medyan 31 sn tutuyor, 60 sn sonra\n'
         '        # açılan gölge "kopyalanabilir" değil teorik sonuç ölçüyordu. Cüzdan başı zincir izleyicisi (zincir-ws) kesin ve hızlı.\n'
         '        akis = s.get("kaynak") in ("zincir-pump", "akis")\n'
         '        lim = float(self.m.ayar.get("lab_spot.akis_maks_gecikme_sn" if akis else "lab_spot.maks_gecikme_sn"))\n'
         '        if time.time() - (s.get("ts") or time.time()) > lim:\n'
         '            self.say["gec"] += 1                        # akışın eski alımı (ör. yeniden bağlanınca gelen birikim)\n'
         '            return\n')
A = KOK / "etre2/ayar.py"
degistir(A, '"scalper_dk": 2.0, "maks_gecikme_sn": 60,',
         '"scalper_dk": 2.0, "maks_gecikme_sn": 60, "akis_maks_gecikme_sn": 15,')
degistir(A,
         '    "lab_spot.maks_gecikme_sn": "Spot lab, alımdan {maks_gecikme_sn} sn sonra gelen sinyali gölgeye almaz (akışın eski alımları lab sonucunu bozmasın).",\n',
         '    "lab_spot.maks_gecikme_sn": "Spot lab, alımdan {maks_gecikme_sn} sn sonra gelen sinyali gölgeye almaz (akışın eski alımları lab sonucunu bozmasın).",\n'
         '    "lab_spot.akis_maks_gecikme_sn": "Akış kaynaklı (pump akışı, FOMO akışı) alım yalnız {akis_maks_gecikme_sn} sn içinde gölgeye alınır: scalper medyan 31 sn tutuyor, geç açılan gölge kopyalanabilir sonucu ölçmez (25 Eki).",\n')
# ---------------------------------------------------------------- 1: kalite eşikleri ayarda
degistir(A, '    "pump_akis": {   # 25 Eki: pump.fun + PumpSwap log akışı',
         '    "kalite": {   # 25 Eki: veri kalitesi bekçisi eşikleri (etre2/kalite.py); uyarı Telegram bültenine UYARI olarak girer\n'
         '        "yetim_pct": 10.0, "yetim_min_n": 30, "kayma_pct": 5.0, "gecikme_sn": 20.0, "gecikme_tek_sn": 60.0, "kopma_saat": 60,\n'
         '        "sessiz_dk": 15, "hata_saat": 20, "takilma_sn": 5.0, "yedek_saat": 30.0, "disk_gb": 5.0, "tekrar_dk": 60,\n'
         '    },\n'
         '    "pump_akis": {   # 25 Eki: pump.fun + PumpSwap log akışı')

# ---------------------------------------------------------------- 1 + 4 + 5: motor
M = KOK / "etre2/motor.py"
degistir(M, 'from .zincir.pumpakis import PumpAkis\n', 'from .zincir.pumpakis import PumpAkis\nfrom .kalite import Kalite\n')
degistir(M,
         '        self.pump_akis = PumpAkis(self)               # 25 Eki: pump.fun + PumpSwap tek abonelik (ücretsiz, sınırsız cüzdan)\n',
         '        self.pump_akis = PumpAkis(self)               # 25 Eki: pump.fun + PumpSwap tek abonelik (ücretsiz, sınırsız cüzdan)\n'
         '        self.kalite = Kalite(self)                    # 25 Eki: veri kalitesi bekçisi (5 dk; uyarı -> olay/Telegram, /api/saglik)\n')
degistir(M,
         '        g(dongu("hesap_mutabakat", self.hesap_mutabakat, 600, ilk=300), "hesap_mutabakat")\n',
         '        g(dongu("hesap_mutabakat", self.hesap_mutabakat, 600, ilk=300), "hesap_mutabakat")\n'
         '        g(dongu("kalite", self.kalite.tur, 300, ilk=120), "kalite")\n')
degistir(M,
         '    async def kapat(self):\n'
         '        for t in list(self.gorev.set):\n'
         '            t.cancel()\n',
         '    async def kapat(self):\n'
         '        for t in list(self.gorev.set):\n'
         '            t.cancel()\n'
         '        try:\n'
         '            self.pump_akis.bellek_kaydet()            # 25 Eki: akış belleği (eldeki miktar, gürültü) yeniden başlatmada kaybolmasın\n'
         '        except Exception:  # noqa: BLE001\n'
         '            log.exception("kapanışta pump akış belleği yazılamadı")\n')
degistir(M,
         'def uyanik_tut():\n',
         'def oncelik_ver():\n'
         '    """25 Eki (öneri 5): bot video render/yükleme yapan iş istasyonunda çalışıyor; akış soketini zamanında okumak için\n'
         '    süreç önceliği NORMAL ÜSTÜ (ABOVE_NORMAL_PRIORITY_CLASS). Yüksek değil: makinenin kalanını boğmasın."""\n'
         '    try:\n'
         '        import ctypes\n'
         '        k = ctypes.windll.kernel32\n'
         '        if k.SetPriorityClass(k.GetCurrentProcess(), 0x00008000):\n'
         '            log.info("süreç önceliği: normal üstü")\n'
         '    except Exception:  # noqa: BLE001\n'
         '        pass\n'
         '\n'
         '\n'
         'def uyanik_tut():\n')
m = M.read_text(encoding="utf-8")
sat = [s for s in m.splitlines() if "ETRE v2 motoru çalışıyor" in s and "log.info" in s]
if len(sat) != 1:
    sys.exit(f"motor çalışıyor satırı bulunamadı: {sat}")
gir = re.match(r"\s*", sat[0]).group(0)
m = m.replace(sat[0] + "\n", f"{gir}oncelik_ver()\n{sat[0]}\n", 1)
M.write_text(m, encoding="utf-8")
print("tamam: motor.py (öncelik çağrısı)")

# ---------------------------------------------------------------- 1: sağlık sayfası + gün sonu satırı
degistir(KOK / "etre2/sunucu.py",
         '        d.update(izleyici=[m.izleyici_oda.durum(), m.izleyici_aday.durum(), m.pump_akis.durum()], hl=m.kal_izle.durum_ozet(),\n',
         '        d.update(kalite=getattr(getattr(m, "kalite", None), "durum", {}),\n'
         '                 izleyici=[m.izleyici_oda.durum(), m.izleyici_aday.durum(), m.pump_akis.durum()], hl=m.kal_izle.durum_ozet(),\n')
degistir(KOK / "etre2/telegram/bot.py",
         '        alt = (f"<b>Gün sonu</b> · spot {usd(s[\'pnl_usd\'], True)} ({s[\'n\']} kapanış) · kaldıraç "\n'
         '               f"{usd(k[\'pnl_usd\'], True)} ({k[\'n\']} kapanış)")\n'
         '        return await self.api.foto(png, alt, sohbet=sohbet)\n',
         '        alt = (f"<b>Gün sonu</b> · spot {usd(s[\'pnl_usd\'], True)} ({s[\'n\']} kapanış) · kaldıraç "\n'
         '               f"{usd(k[\'pnl_usd\'], True)} ({k[\'n\']} kapanış)")\n'
         '        kal = self.m.kalite.gun_ozeti() if getattr(self.m, "kalite", None) else ""   # 25 Eki: lab kalitesi satırı\n'
         '        if kal:\n'
         '            alt += "\\n" + kal\n'
         '        return await self.api.foto(png, alt, sohbet=sohbet)\n')

# ---------------------------------------------------------------- 4: pump akışı belleği kalıcı
P = KOK / "etre2/zincir/pumpakis.py"
degistir(P,
         '        self._kuyruk = asyncio.Queue(maxsize=self.KUYRUK_MAKS)\n'
         '        isci = asyncio.ensure_future(self._isci())\n'
         '        try:\n',
         '        self._kuyruk = asyncio.Queue(maxsize=self.KUYRUK_MAKS)\n'
         '        self.bellek_yukle()\n'
         '        isci = asyncio.ensure_future(self._isci())\n'
         '        bellek = asyncio.ensure_future(self._bellek_dongu())\n'
         '        try:\n')
degistir(P,
         '        finally:\n'
         '            isci.cancel()\n',
         '        finally:\n'
         '            isci.cancel()\n'
         '            bellek.cancel()\n'
         '            self.bellek_kaydet()\n'
         '\n'
         '    # ------------------------------------------------------------------ bellek (25 Eki, öneri 4)\n'
         '    BELLEK_K = "pump_akis_bellek"\n'
         '\n'
         '    def bellek_kaydet(self):\n'
         '        """Yeniden başlatmada kaybolan sıcak durum meta\'ya: akıştan görülen alım miktarları (satış oranı için) ve bot\n'
         '        gürültü işaretleri. 25 Eki\'de 5 yeniden başlatma her seferinde bunları sıfırladı."""\n'
         '        now = time.time()\n'
         '        try:\n'
         '            eldeki = [[w, mint, round(v, 6)] for (w, mint), v in list(self._eldeki.items())[-5000:] if v > 0]\n'
         '            gurultu = {w: t for w, t in self.gurultu.items() if now - t < self.GURULTU_SN}\n'
         '            self.m.db.meta_yaz(self.BELLEK_K, {"ts": now, "eldeki": eldeki, "gurultu": gurultu})\n'
         '        except Exception as e:  # noqa: BLE001\n'
         '            log.warning("pump akış belleği yazılamadı: %s", str(e)[:80])\n'
         '\n'
         '    def bellek_yukle(self):\n'
         '        try:\n'
         '            b = self.m.db.meta(self.BELLEK_K) or {}\n'
         '        except Exception:  # noqa: BLE001\n'
         '            return\n'
         '        if not b or time.time() - float(b.get("ts") or 0) > 24 * 3600:\n'
         '            return\n'
         '        now = time.time()\n'
         '        for w, mint, v in b.get("eldeki") or []:\n'
         '            self._eldeki[(w, mint)] = float(v)\n'
         '        for w, t in (b.get("gurultu") or {}).items():\n'
         '            if now - float(t) < self.GURULTU_SN:\n'
         '                self.gurultu[w] = float(t)\n'
         '        log.info("pump akış belleği yüklendi: %d alım, %d gürültü işareti (%.0f dk önce yazılmış)",\n'
         '                 len(self._eldeki), len(self.gurultu), (now - float(b.get("ts") or now)) / 60)\n'
         '\n'
         '    async def _bellek_dongu(self):\n'
         '        while True:\n'
         '            await asyncio.sleep(60)\n'
         '            self.bellek_kaydet()\n')
print("öneriler yaması bitti")
