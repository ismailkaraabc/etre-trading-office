"""22 Eki: FOMO API çoklu anahtar. anahtar.fomo_api_ek = virgülle ayrılmış ek anahtarlar. Her REST isteği bilinen
kredisi en yüksek anahtarla gider (bilinmeyen anahtar önce denenir, kredisi öğrenilir); 401/402/403/429'da sıradakine
geçer. FomoApi.kredi = anahtarların en yüksek kalan kredisi (kesif eşikleri buna bakar). Akış (WebSocket) ana
anahtarla kalır."""
from pathlib import Path

KOK = Path(__file__).resolve().parents[1] / "etre2"


def yama(yol, ciftler):
    p = KOK / yol
    s = p.read_text(encoding="utf-8")
    for eski, yeni in ciftler:
        assert s.count(eski) == 1, f"{yol}: {s.count(eski)} eşleşme: {eski[:70]}"
        s = s.replace(eski, yeni, 1)
    p.write_text(s, encoding="utf-8")


yama("ayar.py", [('"fomo_api_key": "", "jupiter_api_key": "",', '"fomo_api_key": "", "fomo_api_ek": "", "jupiter_api_key": "",')])
yama("fomo.py", [
    ('''        self.c = httpx.AsyncClient(timeout=45)
        self.kredi: int | None = None

    async def get(self, yol: str, **p):
        k = self.ayar.get("anahtar.fomo_api_key")
        if not k:
            raise RuntimeError("fomoapi anahtarı yok")
        for i in range(3):
            r = await self.c.get(f"{API}{yol}", params=p or None, headers={"Authorization": f"Bearer {k}"})
            kalan = r.headers.get("x-credits-remaining")
            if kalan and kalan.isdigit():
                self.kredi = int(kalan)
            if r.status_code == 503 and i < 2:
                await asyncio.sleep(3 * (i + 1))
                continue
            r.raise_for_status()
            return r.json()''', '''        self.c = httpx.AsyncClient(timeout=45)
        self._kredi: dict[str, int] = {}          # anahtar -> son bilinen kalan kredi

    def anahtarlar(self) -> list[str]:
        ana = self.ayar.get("anahtar.fomo_api_key") or ""
        ek = [x.strip() for x in str(self.ayar.get("anahtar.fomo_api_ek") or "").split(",") if x.strip()]
        return list(dict.fromkeys(k for k in [ana, *ek] if k))

    @property
    def kredi(self) -> int | None:
        """Anahtarların en yüksek kalan kredisi (keşif eşikleri buna bakar)."""
        v = [self._kredi[k] for k in self.anahtarlar() if k in self._kredi]
        return max(v) if v else None

    @kredi.setter
    def kredi(self, v):
        pass

    def toplam_kredi(self) -> int:
        return sum(self._kredi.get(k, 0) for k in self.anahtarlar())

    async def get(self, yol: str, **p):
        ks = self.anahtarlar()
        if not ks:
            raise RuntimeError("fomoapi anahtarı yok")
        ks.sort(key=lambda k: -self._kredi.get(k, 10 ** 9))     # bilinmeyen önce (kredisi öğrenilsin), sonra en çok kalan
        son = None
        for k in ks:
            for i in range(3):
                r = await self.c.get(f"{API}{yol}", params=p or None, headers={"Authorization": f"Bearer {k}"})
                kalan = r.headers.get("x-credits-remaining")
                if kalan and kalan.isdigit():
                    self._kredi[k] = int(kalan)
                if r.status_code == 503 and i < 2:
                    await asyncio.sleep(3 * (i + 1))
                    continue
                break
            if r.status_code in (401, 402, 403, 429):
                if r.status_code in (401, 402):
                    self._kredi[k] = 0
                son = r
                continue                                   # bu anahtar tükendi/geçersiz: sıradakine
            r.raise_for_status()
            return r.json()
        son.raise_for_status()'''),
])
print("fomo çoklu anahtar yaması tamam")
