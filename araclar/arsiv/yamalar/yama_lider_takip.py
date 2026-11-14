"""24 Eki (kullanıcı: FOMO haftalık/aylık en iyileri de takip edilsin, havuz büyüsün, en iyiler sürekli yükselsin):
- kesif.lider (FOMO 7g/30g): liderlik bilgisi trader param'ına (lider.{7d,30d}: sıra, kâr, hacim, işlem, ts); listede olup
  kapasite yüzünden çıkarılmış trader yeniden izlemeye alınır (önceki hata: adla() çıkarılmışı da bulup 'continue' ediyordu —
  315 liderlik trader'ı kalıcı kaybolmuştu); tur başı yeni ekleme 25 -> 60.
- kesif.hl_lider: lider_sira kaydı; ilk 150'deki çıkarılmış trader yeniden izlemeye alınır.
- kadro._kapasite: son 3 günde FOMO liderliğinde (ya da HL ilk 150'de) görünen trader tahliye edilmez.
Satır sonu korunur."""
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


yama("kesif.py", [
    ('''        K = self.m.kayit
        eklenen = 0
        for r in rows:
            handle = r.get("handle") or r.get("username") or r.get("name")
            w = ((r.get("wallet") or {}).get("solana") if isinstance(r.get("wallet"), dict) else None) or \\
                ((r.get("wallets") or {}).get("solana") if isinstance(r.get("wallets"), dict) else None)
            if not handle:
                continue
            t = K.adla("spot", handle)
            if t:
                if w and not t.get("cuzdan"):
                    self._cuzdan_bagla(t, w)
                continue
            if eklenen >= 25:
                continue
            K.ekle("spot", w or f"fomo:{handle.lower()}", handle, w, f"fomo-lider-{pencere}",
                   takip="zincir" if w else "akis")
            eklenen += 1
        self.say["lider_ekle"] += eklenen
        if eklenen:
            log.info("FOMO liderlik (%s): %d yeni trader izlemeye alındı", pencere, eklenen)''',
     '''        K = self.m.kayit
        eklenen = geri = 0
        now = time.time()
        for i, r in enumerate(rows):
            handle = r.get("handle") or r.get("username") or r.get("name")
            w = ((r.get("wallet") or {}).get("solana") if isinstance(r.get("wallet"), dict) else None) or \\
                ((r.get("wallets") or {}).get("solana") if isinstance(r.get("wallets"), dict) else None)
            if not handle:
                continue
            # 24 Eki: liderlik bilgisi saklanır (sıra/kâr/hacim/işlem) — kapasite tahliyesinden korur, sonra analiz edilir
            bilgi = {"sira": r.get("rank") or i + 1, "pnl": r.get("pnlUsd"), "hacim": r.get("volumeUsd"),
                     "islem": r.get("trades"), "ts": now}
            t = K.adla("spot", handle)
            if t:
                if w and not t.get("cuzdan"):
                    self._cuzdan_bagla(t, w)
                    t = K.get(t["id"]) or t
                prm = json.loads(t.get("param") or "{}")
                prm.setdefault("lider", {})[pencere] = bilgi
                K.param_yaz(t["id"], t.get("puan"), prm)
                # 24 Eki hata: çıkarılmış trader burada bulunup atlanıyordu -> liderlikte kalsa da hiç geri gelmiyordu
                if t["durum"] == "cikarildi" and eklenen + geri < 60:
                    K.durum(t["id"], "izleniyor", f"FOMO liderliğinde ({pencere} #{bilgi['sira']}): yeniden izlemeye alındı")
                    geri += 1
                continue
            if eklenen + geri >= 60:
                continue
            t = K.ekle("spot", w or f"fomo:{handle.lower()}", handle, w, f"fomo-lider-{pencere}",
                       takip="zincir" if w else "akis")
            K.param_yaz(t["id"], None, {"lider": {pencere: bilgi}})
            eklenen += 1
        self.say["lider_ekle"] += eklenen
        if eklenen or geri:
            log.info("FOMO liderlik (%s): %d yeni, %d yeniden izlemeye alındı", pencere, eklenen, geri)'''),
    ('''        eklenen = 0
        for s in rows:
            t = K.adla("kaldirac", s["adres"]) or next((x for x in izl if x["kimlik"] == s["adres"]), None)
            prm_ek = {"ay_roi": (s.get("month") or {}).get("roi"), "hafta_roi": (s.get("week") or {}).get("roi"),
                      "hesap": s.get("hesap"), "devir": s.get("devir"), "lider_ts": time.time()}
            if t:
                prm = json.loads(t.get("param") or "{}")
                prm.update(prm_ek)
                K.param_yaz(t["id"], t.get("puan"), prm)
                continue''',
     '''        eklenen = geri = 0
        for sira, s in enumerate(rows):
            t = K.adla("kaldirac", s["adres"]) or next((x for x in izl if x["kimlik"] == s["adres"]), None)
            prm_ek = {"ay_roi": (s.get("month") or {}).get("roi"), "hafta_roi": (s.get("week") or {}).get("roi"),
                      "hesap": s.get("hesap"), "devir": s.get("devir"), "lider_ts": time.time(), "lider_sira": sira + 1}
            if t:
                prm = json.loads(t.get("param") or "{}")
                prm.update(prm_ek)
                K.param_yaz(t["id"], t.get("puan"), prm)
                # 24 Eki: ilk 150'deki çıkarılmış trader yeniden izlemeye (önceden liderlikte kalsa da geri gelmiyordu)
                if t["durum"] == "cikarildi" and sira < 150 and geri < 30:
                    K.durum(t["id"], "izleniyor", f"HL liderliğinde (#{sira + 1}): yeniden izlemeye alındı")
                    geri += 1
                continue'''),
    ('''        log.info("HL liderlik: %d satır, %d yeni izleme", len(rows), eklenen)''',
     '''        log.info("HL liderlik: %d satır, %d yeni izleme, %d yeniden", len(rows), eklenen, geri)'''),
])

yama("kadro.py", [
    ('''        aday_olmayan = [t for t in izl if t["durum"] in ("izleniyor", "elendi") and t["id"] not in acik
                        and now - (t.get("eklenme_ts") or now) > 2 * 86400''',
     '''        aday_olmayan = [t for t in izl if t["durum"] in ("izleniyor", "elendi") and t["id"] not in acik
                        and now - (t.get("eklenme_ts") or now) > 2 * 86400
                        and not self._liderde(t, now)'''),
    ('''    def _kapasite(self, puanlar: dict, ham: dict):''',
     '''    @staticmethod
    def _liderde(t: dict, now: float, gun: float = 3) -> bool:
        """Son `gun` günde FOMO 7g/30g liderliğinde ya da HL liderlik sırasında ilk 150'de görüldü mü (tahliyeden korunur;
        24 Eki: liderlik trader'ları gölgesi birikmeden 'zayıf' sayılıp atılıyordu)."""
        prm = json.loads(t.get("param") or "{}") if t.get("param") else {}
        if any(now - float((v or {}).get("ts") or 0) < gun * 86400 for v in (prm.get("lider") or {}).values()):
            return True
        return int(prm.get("lider_sira") or 10 ** 9) <= 150 and now - float(prm.get("lider_ts") or 0) < gun * 86400

    def _kapasite(self, puanlar: dict, ham: dict):'''),
])
print("ok")
