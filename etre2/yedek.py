"""Anahtar yedeği (11 Kas, kullanıcı): cüzdan anahtarları yalnız bu Windows kullanıcısının çözebildiği DPAPI ile şifreli; profil
ya da disk kaybında para gider. Panelde "Anahtarı yedekle": anahtar 4 karakterlik numaralı parçalarla bir kez gösterilir,
kullanıcı kâğıda yazar, sonra rastgele seçilen 3 parçayı yeniden girer; doğruysa yedek o cüzdan adresi için doğrulanmış sayılır
(meta yedek_<taraf>). Gerçeğe geçiş sihirbazı bu doğrulamayı şart koşar.

Güvenlik: anahtar yalnız yerel panelin POST isteğine (X-Etre-Panel + yerel köken, sunucu._guvenlik) ve onay metniyle döner;
hiçbir yere (günlük, veritabanı, olay, Telegram) yazılmaz. Soru jetonu bellekte, 10 dk geçerli, tek kullanımlık.
"""
from __future__ import annotations

import secrets
import time

PARCA = 4
SURE_SN = 600


def parcala(anahtar: str) -> list[str]:
    s = anahtar[2:] if anahtar.startswith("0x") else anahtar
    return [s[i:i + PARCA] for i in range(0, len(s), PARCA)]


class Yedek:
    def __init__(self, m):
        self.m = m
        self._soru: dict[str, tuple[str, list[int], float, str]] = {}   # taraf -> (jeton, sıra numaraları, ts, adres)

    def _cuzdan(self, taraf: str):
        return self.m.spot_cuzdan if taraf == "spot" else self.m.kal_cuzdan

    def durum(self) -> dict:
        out = {}
        for t in ("spot", "kaldirac"):
            c = self._cuzdan(t)
            k = self.m.db.meta(f"yedek_{t}") or {}
            adres = c.adres if c.var() else None
            out[t] = {"adres": adres, "ok": bool(k.get("ok") and adres and k.get("adres") == adres), "ts": k.get("ts")}
        return out

    def goster(self, taraf: str) -> dict:
        c = self._cuzdan(taraf)
        if not c.var():
            raise ValueError("Bu taraf için cüzdan yok")
        # 12 Kas güvenlik: anahtar her gösterildiğinde Telegram'a giden uyarı (anahtarın kendisi değil); 10 dk içinde
        # yinelenen gösterimde uyarı tekrarlanmaz. Yerel bir süreç / tarayıcı eklentisi bu ucu sessizce çağırabiliyordu.
        son = float(self.m.db.meta(f"yedek_goster_{taraf}") or 0)
        self.m.db.meta_yaz(f"yedek_goster_{taraf}", time.time())
        if time.time() - son >= 600:
            self.m.db.olay("uyari", f"{'Spot' if taraf == 'spot' else 'Kaldıraç'} cüzdanının özel anahtarı panelde gösterildi. "
                                "Bunu siz yapmadıysanız bilgisayarınızı kontrol edin ve fonları yeni cüzdana taşıyın.", onem=3)
        parcalar = parcala(c.disa_aktar())
        sira = sorted(secrets.SystemRandom().sample(range(len(parcalar)), 3))
        jeton = secrets.token_urlsafe(16)
        self._soru[taraf] = (jeton, sira, time.time(), c.adres)
        return {"ok": True, "taraf": taraf, "adres": c.adres, "on_ek": "0x" if taraf == "kaldirac" else "",
                "bicim": "Solana gizli anahtarı (base58, Phantom/Solflare 'özel anahtar içe aktar')" if taraf == "spot"
                else "EVM özel anahtarı (hex, MetaMask/Rabby 'özel anahtar içe aktar')",
                "parcalar": parcalar, "sorular": [i + 1 for i in sira], "jeton": jeton}

    def dogrula(self, taraf: str, jeton: str, cevaplar: list) -> dict:
        s = self._soru.pop(taraf, None)
        if not s or not secrets.compare_digest(str(jeton or ""), s[0]) or time.time() - s[2] > SURE_SN:
            raise ValueError("Doğrulama süresi doldu ya da geçersiz; anahtarı yeniden göster")
        c = self._cuzdan(taraf)
        parcalar = parcala(c.disa_aktar())
        dogru = len(cevaplar or []) == 3 and all(
            secrets.compare_digest(str(cv or "").strip(), parcalar[i]) for cv, i in zip(cevaplar, s[1]))
        if not dogru or c.adres != s[3]:
            self.m.db.olay("uyari", f"{'Spot' if taraf == 'spot' else 'Kaldıraç'} anahtar yedeği doğrulanamadı (parçalar uyuşmadı)",
                           taraf=taraf, onem=2)
            return {"ok": False, "hata": "Parçalar uyuşmadı. Yazdığın anahtarı kontrol edip yeniden dene."}
        self.m.db.meta_yaz(f"yedek_{taraf}", {"ok": True, "ts": time.time(), "adres": c.adres})
        self.m.db.olay("sistem", f"{'Spot' if taraf == 'spot' else 'Kaldıraç'} anahtar yedeği doğrulandı ({c.adres[:4]}…{c.adres[-4:]})",
                       taraf=taraf, onem=2)
        return {"ok": True}
