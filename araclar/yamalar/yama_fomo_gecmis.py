"""22 Eki: FOMO /v2/users/{handle}/positions (250 kredi) ile yeni adayları hızlı değerlendirme. Yalnız PUANA girer;
oda testi canlı gölgeyle kalır.
- kesif.fomo_gecmis (20 dk'da bir, turda fomo_gecmis.tur kişi; 7 günde bir tazelenir): aday > oda/deneme > izleniyor
  (puana göre). Kapanmış Solana token işlemleri (SOL/stabil hariç, gerçek alım olan) -> fg_n, fg_roi, fg_roi_kirpik (en
  iyi işlem hariç: tek uç kazanç taşımasın), fg_kazanma, fg_tutma_dk, fg_medyan.
- kadro._spot_ham: gecmis = Helius gecmis_roi, yoksa fg_roi_kirpik; kazanma lab n<3 iken fg_kazanma; tutma sinyalden
  hesaplanamıyorsa fg_tutma_dk. Kredi tabanı: en çok kredili anahtar < fomo_gecmis.min_kredi ise durur."""
from pathlib import Path

KOK = Path(__file__).resolve().parents[1] / "etre2"


def yama(yol, ciftler):
    p = KOK / yol
    s = p.read_text(encoding="utf-8")
    for eski, yeni in ciftler:
        assert s.count(eski) == 1, f"{yol}: {s.count(eski)} eşleşme: {eski[:70]}"
        s = s.replace(eski, yeni, 1)
    p.write_text(s, encoding="utf-8")


yama("ayar.py", [('''    "kolscan": {   # kolscan.io KOL dizini + liderlik (etre2/kesif.py kolscan)''',
                  '''    "fomo_gecmis": {   # FOMO /positions geçmişiyle hızlı puan (etre2/kesif.py fomo_gecmis); oda testi canlı kalır
        "acik": True, "tur": 6, "tazele_gun": 7, "min_kredi": 60000,
    },
    "kolscan": {   # kolscan.io KOL dizini + liderlik (etre2/kesif.py kolscan)''')])

yama("kesif.py", [
    ('''def kolscan_ayristir(html: str) -> list[dict]:''', '''FG_HARIC = {"So11111111111111111111111111111111111111112", "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
            "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"}


def fomo_gecmis_ozet(islemler: list[dict]) -> dict:
    """FOMO /positions 'trades' -> geçmiş özeti (kapanmış, Solana, gerçek alımlı token işlemleri)."""
    from datetime import datetime
    import statistics as st

    def zaman(s):
        try:
            return datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
        except (TypeError, ValueError):
            return None
    sonuc, tutma, kar, maliyet = [], [], [], []
    for p in islemler or []:
        tok = p.get("token") or {}
        if p.get("status") != "closed" or str(p.get("chain") or "").lower() != "solana" or tok.get("address") in FG_HARIC:
            continue
        m, k = float(p.get("costBasisUsd") or 0), p.get("realizedPnlUsd")
        if m < 20 or k is None or not float(p.get("boughtAmount") or 0) or p.get("avgEntryPrice") is None:
            continue
        sonuc.append(float(k) / m)
        kar.append(float(k))
        maliyet.append(m)
        a, b = zaman(p.get("createdAt")), zaman(p.get("closedAt"))
        if a and b and b >= a:
            tutma.append((b - a) / 60)
    n = len(sonuc)
    if n < 3:
        return {"fg_n": n}
    eniyi = max(range(n), key=lambda i: kar[i])
    kirpik_m = sum(maliyet) - maliyet[eniyi]
    return {"fg_n": n, "fg_roi": sum(kar) / sum(maliyet),
            "fg_roi_kirpik": (sum(kar) - kar[eniyi]) / kirpik_m if kirpik_m > 0 else None,
            "fg_kazanma": sum(1 for x in sonuc if x > 0) / n, "fg_medyan": st.median(sonuc),
            "fg_tutma_dk": st.median(tutma) if len(tutma) >= 3 else None}


def kolscan_ayristir(html: str) -> list[dict]:'''),
    ('''    async def cuzdan_coz(self, n: int = 2):''', '''    async def fomo_gecmis(self):
        """FOMO handle'ı olan spot trader'ların kapanmış işlem geçmişi (250 kredi) -> puan bileşenleri (yalnız puan)."""
        A, api, K = self.m.ayar, self.m.fomo_api, self.m.kayit
        if not A.get("fomo_gecmis.acik") or not api.anahtarlar():
            return
        if api.kredi is not None and api.kredi < float(A.get("fomo_gecmis.min_kredi")):
            return
        now, taze = time.time(), float(A.get("fomo_gecmis.tazele_gun")) * 86400
        lst = []
        for t in K.liste("spot", ("aday", "oda", "deneme", "izleniyor")):
            ad = t.get("ad") or ""
            if not ad or ad.endswith("·ks") or not (str(t.get("kaynak") or "").startswith(("fomo", "v1"))
                                                     or str(t.get("kimlik") or "").startswith("fomo:")):
                continue
            prm = json.loads(t.get("param") or "{}")
            if now - float(prm.get("fg_ts") or 0) < taze:
                continue
            lst.append(t)
        lst.sort(key=lambda t: ({"aday": 0, "oda": 1, "deneme": 1}.get(t["durum"], 2), -(t.get("puan") or 0)))
        for t in lst[: int(A.get("fomo_gecmis.tur"))]:
            try:
                j = await api.get(f"/v2/users/{t['ad']}/positions")
            except Exception as e:  # noqa: BLE001
                log.info("FOMO geçmiş %s: %s", t["ad"], str(e)[:80])
                if "404" in str(e):
                    prm = json.loads(t.get("param") or "{}")
                    prm["fg_ts"] = now
                    K.param_yaz(t["id"], t.get("puan"), prm)
                continue
            oz = fomo_gecmis_ozet((j or {}).get("trades") or [])
            t = K.get(t["id"]) or t
            prm = json.loads(t.get("param") or "{}")
            prm.update(oz, fg_ts=now)
            K.param_yaz(t["id"], t.get("puan"), prm)
            self.say["fomo_gecmis"] = self.say.get("fomo_gecmis", 0) + 1
            await asyncio.sleep(3.5)                       # ücretsiz anahtar: dakikada 20 istek

    async def cuzdan_coz(self, n: int = 2):'''),
])

yama("kadro.py", [
    ('''                "gecmis": prm.get("gecmis_roi"),
                "kazanma": g.get("kazanma") if g.get("n", 0) >= 3 else None,''',
     '''                "gecmis": prm.get("gecmis_roi") if prm.get("gecmis_roi") is not None else prm.get("fg_roi_kirpik"),
                "kazanma": g.get("kazanma") if g.get("n", 0) >= 3 else prm.get("fg_kazanma"),'''),
    ('''                "tutma": P.tutma_puan(med_tut),''',
     '''                "tutma": P.tutma_puan(med_tut if med_tut is not None else prm.get("fg_tutma_dk")),'''),
])

yama("motor.py", [('''        g(dongu("kolscan", self.kolscan_tur, lambda: A.get("kolscan.saat") * 3600, ilk=200), "kolscan")''',
                   '''        g(dongu("kolscan", self.kolscan_tur, lambda: A.get("kolscan.saat") * 3600, ilk=200), "kolscan")
        g(dongu("fomo_gecmis", self.kesif.fomo_gecmis, 1200, ilk=500), "fomo_gecmis")''')])
print("fomo geçmiş yaması tamam")
