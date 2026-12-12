"""24 Eki sistem taraması — 10 optimizasyon (tek seferlik yama; satır sonu korunur):
O1 indeks sinyal(alinan_ts)          — panel/analiz karar özeti 618 ms tarama
O2 indeks pozisyon(sinyal_id)        — analiz ve lab birleştirmeleri
O3 olay döngüsü bekçisi              — döngü > 1 sn kilitlenirse çalışan kodun yığını günlüğe (2–3 sn takılmaların kaynağı)
O4 kalıcı zamanlama                  — uzun aralıklı işler son çalışmayı meta'da tutar; 184 yeniden başlatmanın her birinde
                                       FOMO liderlik / HL liderlik alt süreci / Kolscan / Helius doğrulama baştan çalışıyordu
O5 mum temizliği                     — 14 günden eski dakika mumu silinir (lab boşluk oynatması en çok 14 gün geriye bakar)
O6 anlık görüntü temizliği           — 45 günden eski param_gecmis silinir (öğrenme son 28 anı ≈ 7 gün kullanır)
O7 PRAGMA optimize                   — günlük; yeni indeksler planlayıcıya
O8 oda sayfası önbelleği             — aynı oda 4 sn (keşif 60 sn: 1,4 sn sürüyor, 8 sn'de bir isteniyordu)
O9 lab fiyatı birleştirme            — 3 sn'den taze önbellek fiyatı yeniden istenmez (aynı saniyede 5 toplu alım = 5 istek)
O10 bellek budama                    — spot masa cikis_ts / son_alimlar sözlükleri saatte bir budanır (sınırsız büyüyordu)
"""
from pathlib import Path

K = Path(__file__).resolve().parents[1] / "etre2"


def yama(ad, degisim):
    p = K / ad
    b = p.read_bytes()
    crlf = b"\r\n" in b
    s = b.decode("utf-8").replace("\r\n", "\n")
    for a, y in degisim:
        assert a in s, (ad, a[:90])
        s = s.replace(a, y, 1)
    if crlf:
        s = s.replace("\n", "\r\n")
    p.write_bytes(s.encode("utf-8"))


# O1 + O2
yama("db.py", [(
    '''CREATE INDEX IF NOT EXISTS ix_pgecmis ON param_gecmis(taraf, ts);''',
    '''CREATE INDEX IF NOT EXISTS ix_pgecmis ON param_gecmis(taraf, ts);
CREATE INDEX IF NOT EXISTS ix_sinyal_alinan ON sinyal(alinan_ts);
CREATE INDEX IF NOT EXISTS ix_poz_sinyal ON pozisyon(sinyal_id);''')])

# O8
yama("sunucu.py", [(
    '''        kod = req.match_info["kod"]
        try:
            return _js(await asyncio.to_thread(oda_verisi, self.m, kod, dict(req.query)))''',
    '''        kod = req.match_info["kod"]
        try:
            # 24 Eki: kısa önbellek (uygulama + tarayıcı aynı odayı 8 sn'de bir ister; keşif hesabı 1,4 sn sürüyor)
            sorgu = dict(req.query)
            anahtar = f"oda:{kod}:{sorted(sorgu.items())}"
            v = self._onbellek.get(anahtar)
            if v and time.time() - v[0] < (60 if kod == "kesif" else 4):
                return _js(v[1])
            veri = await asyncio.to_thread(oda_verisi, self.m, kod, sorgu)
            self._onbellek[anahtar] = (time.time(), veri)
            return _js(veri)''')])

# O9
yama("spot/lab.py", [(
    '''        b = (await self.m.fiyat.dex([mint])).get(mint)
        if not b:''',
    '''        b = self.m.fiyat.bilgi.get(mint)                # 24 Eki: 3 sn'den taze ise yeniden isteme (toplu alımlar)
        if not b or time.time() - b.get("ts", 0) > 3:
            b = (await self.m.fiyat.dex([mint])).get(mint)
        if not b:''')])

# O10
yama("spot/masa.py", [(
    '''    def _ikna(self, usd: float) -> float:''',
    '''    def budama(self):
        """24 Eki: token başı çıkış zamanı ve trader başı son alımlar sözlükleri sınırsız büyüyordu (saatte bir budanır)."""
        now = time.time()
        sp = self.m.ayar["spot"]
        self.cikis_ts = {k: v for k, v in self.cikis_ts.items() if now - v < sp["tekrar_giris_dk"] * 60 * 2}
        self.son_alimlar = {k: [x for x in v if now - x < sp["patlama_dk"] * 60] for k, v in self.son_alimlar.items()}
        self.son_alimlar = {k: v for k, v in self.son_alimlar.items() if v}

    def _ikna(self, usd: float) -> float:''')])

# O3 + O4 + O5 + O6 + O7 + O10 zamanlama
yama("motor.py", [
    ('''import asyncio
import logging
import os
import signal
import time''',
     '''import asyncio
import logging
import os
import signal
import sys
import threading
import time
import traceback'''),
    ('''    async def calis(self):
        A = self.ayar''',
     '''    # ------------------------------------------------------------------ 24 Eki: bekçi, kalıcı zamanlama, bakım
    def _bekci_baslat(self):
        """Olay döngüsü bekçisi: döngü 250 ms'de bir kalp atar; ayrı iş parçacığı 1 sn'den uzun susmayı görürse ana iş
        parçacığının o anki yığınını günlüğe yazar (30 sn'de en çok bir kez). 2–3 sn takılmaların kaynağını bulmak için."""
        durum = {"ts": time.monotonic(), "son_log": 0.0}
        ana = threading.main_thread().ident
        self.say_bekci = {"takilma": 0, "en_uzun": 0.0}

        async def kalp():
            while True:
                durum["ts"] = time.monotonic()
                await asyncio.sleep(0.25)

        def izle():
            yazildi = False
            while True:
                time.sleep(0.5)
                gec = time.monotonic() - durum["ts"]
                if gec > 1.0 and not yazildi:
                    yazildi = True
                    self.say_bekci["takilma"] += 1
                    if time.monotonic() - durum["son_log"] > 30:
                        durum["son_log"] = time.monotonic()
                        cer = sys._current_frames().get(ana)
                        yigin = "".join(traceback.format_stack(cer)[-6:]) if cer else "?"
                        log.warning("olay döngüsü %.1f sn kilitli; şu an çalışan:\\n%s", gec, yigin)
                elif gec <= 1.0 and yazildi:
                    yazildi = False
                if gec > self.say_bekci["en_uzun"] and gec > 1.0:
                    self.say_bekci["en_uzun"] = round(gec, 1)
        self.gorev.baslat(kalp(), "bekci_kalp")
        threading.Thread(target=izle, name="bekci", daemon=True).start()

    def _kalici(self, ad: str, fn, aralik, ilk: float):
        """Uzun aralıklı iş: son çalışma meta'da (dongu_son:ad) — yeniden başlatmada aralık dolmadıysa beklenir."""
        a = aralik() if callable(aralik) else aralik
        son = float(self.db.meta(f"dongu_son:{ad}") or 0)
        bekle = max(ilk, a - (time.time() - son)) if son else ilk

        async def sar():
            r = fn()
            if asyncio.iscoroutine(r):
                await r
            self.db.meta_yaz(f"dongu_son:{ad}", time.time())
        return dongu(ad, sar, aralik, ilk=bekle)

    def bakim(self):
        """Günlük: eski mumlar (14 g) ve puan anlık görüntüleri (45 g) silinir, PRAGMA optimize (iş parçacığında çalışır)."""
        now = time.time()
        n1 = n2 = 0
        while True:                                     # küçük parçalarla: yazma kilidi uzun tutulmasın
            k = self.db.x("DELETE FROM mum WHERE rowid IN (SELECT rowid FROM mum WHERE ts < ? LIMIT 5000)", (now - 14 * 86400,))
            n1 += k or 0
            if not k:
                break
        n2 = self.db.x("DELETE FROM param_gecmis WHERE ts < ?", (now - 45 * 86400,)) or 0
        self.db.x("PRAGMA optimize")
        log.info("bakım: %d eski mum, %d eski puan anlık görüntüsü silindi; PRAGMA optimize", n1, n2)

    async def calis(self):
        A = self.ayar'''),
    ('''        g(dongu("kesif_spot", self.kesif.lider, lambda: A.get("lab_spot.kesif_saat") * 3600, ilk=120), "kesif_spot")''',
     '''        g(self._kalici("kesif_spot", self.kesif.lider, lambda: A.get("lab_spot.kesif_saat") * 3600, ilk=120), "kesif_spot")'''),
    ('''        g(dongu("hl_lider", self.kesif.hl_lider, lambda: A.get("lab_kaldirac.kesif_saat") * 3600, ilk=180), "hl_lider")''',
     '''        g(self._kalici("hl_lider", self.kesif.hl_lider, lambda: A.get("lab_kaldirac.kesif_saat") * 3600, ilk=180), "hl_lider")'''),
    ('''        g(dongu("cuzdan_coz", self.kesif.cuzdan_coz, 7200, ilk=900), "cuzdan_coz")
        g(dongu("eslesme_geriye", self.eslesme.geriye, 7200, ilk=240), "eslesme_geriye")
        g(dongu("cuzdan_dogrula", self.eslesme.toplu_dogrula, 6 * 3600, ilk=90), "cuzdan_dogrula")''',
     '''        g(self._kalici("cuzdan_coz", self.kesif.cuzdan_coz, 7200, ilk=900), "cuzdan_coz")
        g(self._kalici("eslesme_geriye", self.eslesme.geriye, 7200, ilk=240), "eslesme_geriye")
        g(self._kalici("cuzdan_dogrula", self.eslesme.toplu_dogrula, 6 * 3600, ilk=90), "cuzdan_dogrula")'''),
    ('''        g(dongu("uzun_gt", self.uzun.gt_tur, lambda: A.get("uzun.gt_saat") * 3600, ilk=420), "uzun_gt")''',
     '''        g(self._kalici("uzun_gt", self.uzun.gt_tur, lambda: A.get("uzun.gt_saat") * 3600, ilk=420), "uzun_gt")'''),
    ('''        g(dongu("kolscan", self.kolscan_tur, lambda: A.get("kolscan.saat") * 3600, ilk=200), "kolscan")''',
     '''        g(self._kalici("kolscan", self.kolscan_tur, lambda: A.get("kolscan.saat") * 3600, ilk=200), "kolscan")
        g(self._kalici("bakim", lambda: asyncio.to_thread(self.bakim), 86400, ilk=900), "bakim")
        g(dongu("budama", self.spot_masa.budama, 3600, ilk=600), "budama")
        self._bekci_baslat()'''),
])
print("ok")
