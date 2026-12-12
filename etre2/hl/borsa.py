"""Hyperliquid GERÇEK emir katmanı (yalnız kaldıraç 'gercek' modunda; simülasyonda çağrılmaz).

İmza: L1 eylemi msgpack + nonce -> keccak -> "phantom agent" EIP-712 (domain Exchange, chainId 1337) — resmi
Python SDK ile aynı şema. Piyasa emri = IOC limit (orta fiyat ± kayma). Fiyat 5 anlamlı basamak ve
(6 − szDecimals) ondalık; boy szDecimals'e yuvarlanır. Gerçek para ilk kez 'Gerçeğe geç' deneme emriyle doğrulanır.
"""
from __future__ import annotations

import asyncio
import json
import logging
import secrets
import time
from decimal import Decimal

import httpx

from . import BORSA

log = logging.getLogger("hl.borsa")
SIFIR = "0x0000000000000000000000000000000000000000"
# 2 Ara (GitHub incelemesi / hummingbot): her emre istemci kimliği (cloid, 16 bayt hex). Önek botun emrini tanıtır: sahipsiz emir
# taraması YALNIZ bu önekli emirleri iptal eder (kullanıcının elle verdiği emre dokunmaz).
CLOID_ONEK = "0xe7e20000"


def yeni_cloid() -> str:
    return CLOID_ONEK + secrets.token_hex(12)


def tel(x: float) -> str:
    """SDK float_to_wire: 8 ondalık, sondaki sıfırlar atılır (değer önceden borsa kuralına yuvarlanmış olmalı)."""
    r = f"{x:.8f}"
    if r == "-0.00000000":
        r = "0.00000000"
    n = Decimal(r).normalize()
    return f"{n:f}"


def fiyat_yuvarla(px: float, sz_ondalik: int) -> float:
    return round(float(f"{px:.5g}"), max(0, 6 - sz_ondalik))


def boy_yuvarla(sz: float, sz_ondalik: int, yukari: bool = False) -> float:
    """yukari=True (11 Kas, giriş): adım büyüklüğüne yukarı yuvarlanır. round() 11 $ hedefi 10,4–10,5 $'a indirip fiyat
    biraz düşünce HL'nin 10 $ en küçük emir değerinin altına düşürebiliyordu."""
    if yukari:
        import math
        k = 10 ** sz_ondalik
        return math.ceil(sz * k - 1e-9) / k
    return round(sz, sz_ondalik)


def eylem_hash(eylem: dict, nonce: int) -> bytes:
    import msgpack
    from eth_utils import keccak
    veri = msgpack.packb(eylem) + nonce.to_bytes(8, "big") + b"\x00"
    return keccak(veri)


def l1_imza(hesap, eylem: dict, nonce: int) -> dict:
    from eth_account.messages import encode_typed_data
    from eth_utils import to_hex
    ajan = {"source": "a", "connectionId": eylem_hash(eylem, nonce)}
    veri = {"domain": {"chainId": 1337, "name": "Exchange", "verifyingContract": SIFIR, "version": "1"},
            "types": {"Agent": [{"name": "source", "type": "string"}, {"name": "connectionId", "type": "bytes32"}],
                      "EIP712Domain": [{"name": "name", "type": "string"}, {"name": "version", "type": "string"},
                                       {"name": "chainId", "type": "uint256"},
                                       {"name": "verifyingContract", "type": "address"}]},
            "primaryType": "Agent", "message": ajan}
    s = hesap.sign_message(encode_typed_data(full_message=veri))
    return {"r": to_hex(s.r), "s": to_hex(s.s), "v": s.v}


def kullanici_imza(hesap, eylem: dict, tipler: list[dict], ana_tip: str) -> dict:
    from eth_account.messages import encode_typed_data
    from eth_utils import to_hex
    eylem = {**eylem, "signatureChainId": "0xa4b1", "hyperliquidChain": "Mainnet"}
    veri = {"domain": {"name": "HyperliquidSignTransaction", "version": "1", "chainId": 42161,
                       "verifyingContract": SIFIR},
            "types": {ana_tip: tipler, "EIP712Domain": [
                {"name": "name", "type": "string"}, {"name": "version", "type": "string"},
                {"name": "chainId", "type": "uint256"}, {"name": "verifyingContract", "type": "address"}]},
            "primaryType": ana_tip, "message": eylem}
    s = hesap.sign_message(encode_typed_data(full_message=veri))
    return eylem, {"r": to_hex(s.r), "s": to_hex(s.s), "v": s.v}


def derinlik_fiyat(seviyeler, boy: float) -> float | None:
    """Defterin bir tarafında `boy` kadar miktarı süpürmenin miktar ağırlıklı ortalama fiyatı. Görünen derinlik yetmiyorsa
    kalan miktar son görülen seviyenin fiyatından sayılır (alt sınır tahmini). Seviye yok / bozuksa None."""
    try:
        kalan, tutar, son = float(boy), 0.0, None
        for s in seviyeler or []:
            px, sz = float(s["px"]), float(s["sz"])
            if px <= 0 or sz <= 0:
                continue
            al = min(kalan, sz)
            tutar += al * px
            kalan -= al
            son = px
            if kalan <= 1e-12:
                break
        if son is None or boy <= 0:
            return None
        if kalan > 1e-12:
            tutar += kalan * son
        return tutar / float(boy)
    except (KeyError, TypeError, ValueError):
        return None


class BelirsizYanit(httpx.HTTPError):
    """Borsa yanıtı emrin kabul edilip edilmediğini söylemiyor (5xx, bozuk gövde): sonuç hesaptan okunmalı."""


class Borsa:
    def __init__(self, cuzdan, hl):
        self.cuzdan, self.hl = cuzdan, hl
        self.c = httpx.AsyncClient(timeout=20, headers={"Content-Type": "application/json"})
        self.evren: dict[str, tuple[int, int, int]] = {}     # coin -> (index, szDecimals, maxLeverage)
        self._son_nonce = 0
        self.cloid_acik = True             # borsa cloid'i reddederse kapanır (emir kimliksiz yeniden gönderilir)

    def _nonce(self) -> int:
        """11 Kas: artan nonce (aynı milisaniyede iki eylem ya da saat geri adımı HL'de nonce reddine yol açıyordu)."""
        self._son_nonce = max(self._son_nonce + 1, int(time.time() * 1000))
        return self._son_nonce

    async def _bilgi(self, coin: str) -> tuple[int, int, int]:
        """Coin (index, szDecimals, maxLeverage). 11 Kas: liste bir kez yükleniyordu; motor çalışırken listelenen coin
        KeyError ile girişi iptal ettiriyordu -> bilinmeyen coinde liste yenilenir."""
        if coin not in self.evren:
            await self.evren_yukle()
        if coin not in self.evren:
            raise RuntimeError(f"{coin} Hyperliquid listesinde yok")
        return self.evren[coin]

    async def evren_yukle(self):
        uni, _ = await self.hl.meta()
        self.evren = {u["name"]: (i, int(u.get("szDecimals") or 0), int(u.get("maxLeverage") or 1))
                      for i, u in enumerate(uni) if not u.get("isDelisted")}

    async def _gonder(self, eylem: dict, imza: dict, nonce: int) -> dict:
        # 24 Kas (Neon denetimi): uçuştaki borsa isteği sayacı — motor kapanırken bitmesi beklenir (motor.kapat_izle)
        self.ucusta = getattr(self, "ucusta", 0) + 1
        try:
            r = await self.c.post(BORSA, content=json.dumps({"action": eylem, "nonce": nonce, "signature": imza,
                                                             "vaultAddress": None}))
        finally:
            self.ucusta -= 1
        # 10 Kas: ağ geçidi hatası (5xx) ya da JSON olmayan yanıt KESİN ret değildir — emir borsaya ulaşmış olabilir. Önceden
        # RuntimeError'a dönüyor, masa pozisyonu 'iptal' yazıyordu: HL'de açık ama defterde olmayan (kimsenin kapatmadığı)
        # pozisyon kalabilirdi. Artık httpx.HTTPError: masa 'belirsiz' yazar, belirsiz_coz hesapla eşleştirir.
        # Yalnız ayrıştırılmış {"status": "err"} kesin rettir.
        if r.status_code >= 500:
            raise BelirsizYanit(f"HL borsa HTTP {r.status_code}")
        try:
            j = r.json()
        except ValueError:
            raise BelirsizYanit(f"HL borsa: JSON olmayan yanıt (HTTP {r.status_code}): {r.text[:120]}") from None
        if not isinstance(j, dict):
            raise BelirsizYanit(f"HL borsa: beklenmeyen yanıt: {str(j)[:120]}")
        if j.get("status") != "ok":
            raise RuntimeError(f"HL borsa: {str(j.get('response'))[:200]}")
        return j

    async def _emir_gonder(self, emir: dict) -> tuple[dict, str | None]:
        """Tek emir gönderir; cloid eklenir. Borsa cloid'i reddederse (biçim hatası) bir kez kimliksiz gönderilir ve cloid bu
        oturumda kapanır. Döner (yanıt, cloid). Taşıma hataları çağırana yükselir (eski davranış)."""
        c = yeni_cloid() if getattr(self, "cloid_acik", True) else None
        e = {**emir, "c": c} if c else emir
        eylem = {"type": "order", "orders": [e], "grouping": "na"}
        n = self._nonce()
        try:
            return await self._gonder(eylem, l1_imza(self.cuzdan.hesap, eylem, n), n), c
        except RuntimeError as ex:
            if not c or "cloid" not in str(ex).lower():
                raise
            log.warning("HL cloid reddetti (%s) -> kimliksiz emir, cloid kapatıldı", str(ex)[:120])
            self.cloid_acik = False
            eylem = {"type": "order", "orders": [emir], "grouping": "na"}
            n = self._nonce()
            return await self._gonder(eylem, l1_imza(self.cuzdan.hesap, eylem, n), n), None

    async def basibos_emir_temizle(self, maks_yas_sn: float = 60.0, haric: set | None = None) -> tuple[int, int]:
        """2 Ara: botun (cloid önekli) maks_yas_sn'den uzun süredir bekleyen emirlerini iptal eder. Bot bilerek bekleyen emir
        tutmaz (maker girişi en çok ~8 sn). haric: uçuşta emri olan coinler. Döner (iptal, önekli olmayan bekleyen emir)."""
        j = await self.hl.info({"type": "frontendOpenOrders", "user": self.cuzdan.adres})
        if not isinstance(j, list):
            raise RuntimeError(f"açık emirler okunamadı: {str(j)[:80]}")
        now_ms = time.time() * 1000
        iptal, yabanci = 0, 0
        for o in j:
            if not isinstance(o, dict) or o.get("oid") is None:
                continue
            c = str(o.get("cloid") or "")
            if not c.lower().startswith(CLOID_ONEK):
                yabanci += 1
                continue
            if o.get("isTrigger"):
                continue                                     # 5 Ara: yedek stop emirleri bilerek bekler (masa._borsa_stop_bak yönetir)
            if (haric and o.get("coin") in haric) or now_ms - float(o.get("timestamp") or now_ms) < maks_yas_sn * 1000:
                continue
            try:
                idx, _, _ = await self._bilgi(o["coin"])
                await self._iptal(idx, int(o["oid"]))
                iptal += 1
                log.warning("başıboş bot emri iptal edildi: %s oid %s (%s)", o.get("coin"), o.get("oid"), c)
            except RuntimeError as ex:
                log.info("başıboş emir iptali %s: %s", o.get("oid"), ex)
        return iptal, yabanci

    async def kaldirac_ayarla(self, coin: str, kaldirac: int, capraz: bool = False):
        idx, _, mx = await self._bilgi(coin)
        eylem = {"type": "updateLeverage", "asset": idx, "isCross": capraz, "leverage": int(max(1, min(kaldirac, mx)))}
        # 25 Kas: girişin İLK borsa isteği bu; bağlantı hatası (ConnectError / ReadError) bütün girişi 'iptal' ettiriyordu
        # (25 Kas'ta 19 girişin 5'i; ikizleri +%16, +%8,8, +%3,6 kapandı). Kaldıraç ayarı yinelenebilir bir istektir (aynı
        # değeri iki kez yazmak zararsız) -> taşıma hatasında yeni nonce ile en çok 2 kez yeniden denenir.
        for dene in range(3):
            n = self._nonce()
            try:
                return await self._gonder(eylem, l1_imza(self.cuzdan.hesap, eylem, n), n)
            except httpx.TransportError:
                if dene == 2:
                    raise
                await asyncio.sleep(0.4 * (dene + 1))

    async def piyasa(self, coin: str, alis: bool, boy: float, kayma: float = 0.01, azalt: bool = False) -> dict:
        """IOC piyasa emri. Döner: {dolan_boy, ort_fiyat, durum, ham}."""
        idx, szd, _ = await self._bilgi(coin)
        mid = await self.hl.mid(coin)
        if not mid:
            raise RuntimeError(f"{coin} fiyatı yok")
        px = fiyat_yuvarla(mid * (1 + kayma if alis else 1 - kayma), szd)
        sz = boy_yuvarla(boy, szd, yukari=not azalt)
        if sz <= 0:
            raise RuntimeError("boy sıfır")
        emir = {"a": idx, "b": alis, "p": tel(px), "s": tel(sz), "r": azalt, "t": {"limit": {"tif": "Ioc"}}}
        try:
            j, c = await self._emir_gonder(emir)
        except (httpx.ConnectError, httpx.ConnectTimeout):
            # 25 Kas: bağlantı HİÇ kurulamadı -> istek borsaya gitmedi; emir bir kez yeniden denenir. Bağlantı kurulduktan
            # sonraki hatalar (ReadError, zaman aşımı, 5xx) yeniden DENENMEZ: emir ulaşmış olabilir (masa 'belirsiz' yazar).
            await asyncio.sleep(0.3)
            j, c = await self._emir_gonder(emir)
        st = (((j.get("response") or {}).get("data") or {}).get("statuses") or [{}])[0]
        if "filled" in st:
            f = st["filled"]
            return {"durum": "tamam", "dolan_boy": float(f.get("totalSz") or 0), "ort_fiyat": float(f.get("avgPx") or 0),
                    "ham": st, "cloid": c}
        return {"durum": "dolmadi", "ham": st, "cloid": c}

    async def stop_emri(self, coin: str, alis: bool, boy: float, tetik_px: float, kayma: float = 0.10) -> dict:
        """5 Ara: borsada DURAN yedek stop — reduce-only tetikli piyasa emri (tpsl 'sl'). Motor turu yavaşlasa / dursa da borsa
        kapatır. alis: kapatma yönü (long pozisyon için False). Döner {oid, tetik, boy, cloid}; kabul edilmezse RuntimeError."""
        idx, szd, _ = await self._bilgi(coin)
        tp = fiyat_yuvarla(tetik_px, szd)
        px = fiyat_yuvarla(tp * (1 + kayma if alis else 1 - kayma), szd)
        sz = boy_yuvarla(boy, szd, yukari=True)          # reduce-only: fazlası pozisyon boyuna kırpılır
        if sz <= 0 or tp <= 0 or px <= 0:
            raise RuntimeError("stop emri: boy / fiyat sıfır")
        emir = {"a": idx, "b": alis, "p": tel(px), "s": tel(sz), "r": True,
                "t": {"trigger": {"isMarket": True, "triggerPx": tel(tp), "tpsl": "sl"}}}
        j, c = await self._emir_gonder(emir)
        st = (((j.get("response") or {}).get("data") or {}).get("statuses") or [{}])[0]
        oid = ((st.get("resting") or {}) if isinstance(st, dict) else {}).get("oid")
        if oid is None:
            raise RuntimeError(f"stop emri kabul edilmedi: {str(st)[:120]}")
        return {"oid": int(oid), "tetik": tp, "boy": sz, "cloid": c}

    async def acik_emirler(self) -> list[dict]:
        """frontendOpenOrders (tetik alanlarıyla). Okunamazsa RuntimeError (boş liste 'emir yok' sayılmasın)."""
        j = await self.hl.info({"type": "frontendOpenOrders", "user": self.cuzdan.adres})
        if not isinstance(j, list):
            raise RuntimeError(f"açık emirler okunamadı: {str(j)[:80]}")
        return [o for o in j if isinstance(o, dict) and o.get("oid") is not None]

    async def emir_iptal(self, coin: str, oid: int):
        idx, _, _ = await self._bilgi(coin)
        return await self._iptal(idx, int(oid))

    async def _emir_durum(self, oid: int) -> dict | None:
        """orderStatus: {'status': 'open'|'filled'|'canceled'|..., 'kalan': kalan boy, 'ilk': ilk boy} ya da None (okunamadı)."""
        try:
            j = await self.hl.info({"type": "orderStatus", "user": self.cuzdan.adres, "oid": int(oid)})
        except Exception as ex:  # noqa: BLE001
            log.info("HL emir durumu okunamadı (%s): %s", oid, ex)
            return None
        o = (j or {}).get("order") if isinstance(j, dict) else None
        if not o:
            return None
        e = o.get("order") or {}
        try:
            return {"status": str(o.get("status") or ""), "kalan": float(e.get("sz") or 0), "ilk": float(e.get("origSz") or 0)}
        except (TypeError, ValueError):
            return None

    async def acik_emir_iptal(self, coin: str, haric_oid: set | None = None) -> int:
        """1 Ara (dış göz / Neon, doğrulandı; STRK 1 Ara 13:26): bu coindeki BEKLEYEN emirlerimizi iptal eder. Botun bilerek
        bekleyen emri yoktur (stoplar motorda, girişler IOC / 8 sn'lik ALO): açık emir ancak sonucu belirsiz kalmış bir maker
        girişinden ya da yeniden başlatmada yarım kalan beklemeden kalır. belirsiz_coz hesabı okumadan önce çağırır; aksi halde
        satır 'iptal' yazıldıktan sonra emir dolarsa pozisyon defterde olmadan açılırdı. Döner: iptal edilen emir sayısı."""
        j = await self.hl.info({"type": "openOrders", "user": self.cuzdan.adres})
        if not isinstance(j, list):
            raise RuntimeError(f"açık emirler okunamadı: {str(j)[:80]}")
        # 6 Ara (Neon): haric_oid = açık pozisyonların borsadaki yedek stop emirleri (masa verir) — bunlar iptal edilmez
        L = [o for o in j if isinstance(o, dict) and o.get("coin") == coin and o.get("oid") is not None
             and int(o["oid"]) not in (haric_oid or ())]
        if not L:
            return 0
        idx, _, _ = await self._bilgi(coin)
        n = 0
        for o in L:
            try:
                await self._iptal(idx, int(o["oid"]))
                n += 1
            except RuntimeError as ex:                   # zaten doldu / iptal edildi
                log.info("açık emir iptali %s oid %s: %s", coin, o.get("oid"), ex)
        return n

    async def _iptal(self, idx: int, oid: int):
        eylem = {"type": "cancel", "cancels": [{"a": idx, "o": int(oid)}]}
        n = self._nonce()
        return await self._gonder(eylem, l1_imza(self.cuzdan.hesap, eylem, n), n)

    async def maker_giris(self, coin: str, alis: bool, boy: float, bekle_sn: float = 8.0, aralik: float = 1.0,
                          min_notional: float = 10.5) -> dict:
        """30 Kas (kullanıcı: "Evet, kur"; DURUM 30 Kas 22:10): GİRİŞ önce yalnız-bekleyen (ALO, maker %0,015) emirle defterin
        kendi tarafındaki en iyi fiyatına bırakılır; bekle_sn içinde dolmayan kısım iptal edilip IOC (taker %0,045) ile
        tamamlanır. Gerçek 203 kapanışta ücret 2,84 $ (notional'in %0,090'ı) net sonuç −0,94 $'dan büyüktü.
        Hiçbir giriş kaçmaz (yedek IOC); en çok bekle_sn gecikme. Döner piyasa() biçimi + maker_boy/maker_px/taker_boy/taker_px.
        GÜVENLİK: emir borsaya ulaşmış olabilecekken sonucu bilinmeyen her durum BelirsizYanit yükseltir (masa 'belirsiz' yazar,
        belirsiz_coz hesapla eşleştirir) -> aynı giriş iki kez açılamaz. Yalnız emrin borsaya hiç gitmediği kesin durumlarda
        (kitap okunamadı, bağlantı kurulamadı, post-only reddi) doğrudan IOC'ye düşülür."""
        idx, szd, _ = await self._bilgi(coin)
        sz = boy_yuvarla(boy, szd, yukari=True)
        if sz <= 0:
            raise RuntimeError("boy sıfır")
        try:
            kitap = await self.hl.l2(coin)
            sev = (kitap or {}).get("levels") or [[], []]
            px = float((sev[0] if alis else sev[1])[0]["px"])
            # 2 Ara: o an IOC'nin ödeyeceği fiyat (ölçüm). 3 Ara (dış inceleme madde 15): yalnız ilk seviye değil, BİZİM boyumuzu
            # karşılayan seviyelerin miktar ağırlıklı ortalaması (ilk seviye boyu karşılamıyorsa IOC daha kötü dolardı).
            ioc_px0 = derinlik_fiyat(sev[1] if alis else sev[0], sz)
        except Exception as ex:  # noqa: BLE001
            log.info("maker giriş: %s kitabı okunamadı (%s) -> IOC", coin, ex)
            r = await self.piyasa(coin, alis, sz)
            return {**r, "maker_boy": 0.0, "taker_boy": r.get("dolan_boy") or 0.0, "taker_px": r.get("ort_fiyat"), "maker_not": "kitap_yok"}
        px = fiyat_yuvarla(px, szd)
        t0 = time.monotonic()
        olcum = {"ioc_px0": ioc_px0}                     # 2 Ara: maker kazancı/kaybı ölçümü (karşı-olgusal IOC fiyatı + süre)
        emir = {"a": idx, "b": alis, "p": tel(px), "s": tel(sz), "r": False, "t": {"limit": {"tif": "Alo"}}}
        try:
            j, _c = await self._emir_gonder(emir)
        except (httpx.ConnectError, httpx.ConnectTimeout):
            r = await self.piyasa(coin, alis, sz)        # istek borsaya hiç gitmedi
            return {**r, "maker_boy": 0.0, "taker_boy": r.get("dolan_boy") or 0.0, "taker_px": r.get("ort_fiyat"), "maker_not": "baglanti"}
        st = (((j.get("response") or {}).get("data") or {}).get("statuses") or [{}])[0]
        if not isinstance(st, dict):
            st = {}
        dolan = 0.0
        if "filled" in st:                               # ALO'da beklenmez; olursa maker dolum sayılır
            dolan = float(st["filled"].get("totalSz") or 0)
        elif "resting" in st:
            oid = st["resting"].get("oid")
            bitis = time.monotonic() + max(0.0, bekle_sn)
            o = None
            while time.monotonic() < bitis:
                await asyncio.sleep(aralik)
                o = await self._emir_durum(oid)
                if o and o["status"] == "filled":
                    break
            if not (o and o["status"] == "filled"):
                try:
                    await self._iptal(idx, oid)
                except RuntimeError as ex:               # "zaten doldu / iptal" -> son durum aşağıda okunur
                    log.info("maker giriş: %s iptal yanıtı: %s", coin, ex)
                except httpx.HTTPError as ex:
                    raise BelirsizYanit(f"maker emir iptali belirsiz ({coin}, oid {oid}): {ex}") from ex
                o = None
                for _ in range(3):
                    o = await self._emir_durum(oid)
                    if o and o["status"] != "open":
                        break
                    await asyncio.sleep(0.5)
                if not o or o["status"] == "open":
                    raise BelirsizYanit(f"maker emir son durumu bilinmiyor ({coin}, oid {oid}, {o})")
            dolan = max(0.0, (o["ilk"] or sz) - o["kalan"]) if o["status"] != "filled" else (o["ilk"] or sz)
        elif "error" not in st:
            # 3 Ara (dış inceleme, doğrulandı): boş / tanınmayan durum KESİN ret değildir (emir defterde bekliyor olabilir);
            # önceden post-only reddi sayılıp tam boy IOC gönderiliyordu -> çift giriş. Artık belirsiz: masa hesapla eşleştirir.
            raise BelirsizYanit(f"maker emir yanıtı tanınmadı ({coin}): {str(j.get('response'))[:120]}")
        else:
            log.info("maker giriş: %s post-only reddi (%s) -> IOC", coin, str(st)[:120])
            r = await self.piyasa(coin, alis, sz)
            return {**r, "maker_boy": 0.0, "taker_boy": r.get("dolan_boy") or 0.0, "taker_px": r.get("ort_fiyat"), "maker_not": "red",
                    **olcum, "maker_sn": round(time.monotonic() - t0, 2)}
        olcum["maker_sn"] = round(time.monotonic() - t0, 2)
        kalan = boy_yuvarla(max(0.0, sz - dolan), szd)
        t_boy, t_px, ham_t = 0.0, None, None
        # 1 Ara (kPEPE 01:07): hiç dolmadıysa yedek IOC HER ZAMAN tam boyla gönderilir. Önceden en küçük emir şartı burada da
        # aranıyordu; boy zaten en küçük emirde (~10 $) olduğundan kalan × fiyat < en küçük + 0,5 çıkıyor, giriş iptal oluyordu.
        # Şart yalnız KISMİ dolumdan kalan parçaya uygulanır (borsa küçük parçayı reddeder).
        if kalan > 0 and (dolan <= 0 or kalan * px >= min_notional):
            try:
                r = await self.piyasa(coin, alis, kalan)     # ağ hatası yükselir: masa 'belirsiz' (maker kısmı dolmuş olabilir)
            except RuntimeError as ex:
                # 1 Ara (dış göz / Neon, doğrulandı): maker kısmı DOLMUŞKEN yedek IOC kesin hatayla (fiyat yok / borsa reddi) düşerse
                # masa girişi 'iptal' yazıyordu -> dolan maker kısmı borsada sahipsiz kalırdı. Kesin hatada IOC gitmedi / dolmadı:
                # dolan kısım pozisyon olarak döner. (Ağ hataları yükselmeye devam eder -> 'belirsiz' -> hesapla eşleştirme.)
                if dolan <= 0:
                    raise
                log.warning("maker giriş: %s kalan IOC hatası (%s) -> yalnız dolan maker kısmı (%.6g)", coin, ex, dolan)
                r = {"durum": "hata", "ham": str(ex)[:120]}
            ham_t = r.get("ham")
            if r["durum"] == "tamam":
                t_boy, t_px = float(r.get("dolan_boy") or 0), float(r.get("ort_fiyat") or 0)
        top = dolan + t_boy
        if top <= 0:
            return {"durum": "dolmadi", "ham": {"maker": st, "taker": ham_t}, "maker_boy": 0.0, "taker_boy": 0.0}
        ort = (dolan * px + t_boy * (t_px or 0)) / top
        return {"durum": "tamam", "dolan_boy": top, "ort_fiyat": ort, "maker_boy": dolan, "maker_px": px,
                "taker_boy": t_boy, "taker_px": t_px, "ham": {"maker": st, "taker": ham_t}, **olcum}

    async def cek(self, hedef_evm: str, usd: float) -> dict:
        """USDC'yi Arbitrum'daki EVM adresine çek (withdraw3). Ücret ~1 $.
        17 Kas'tan beri kal_cekim.py çağırır (panel / Telegram çekim talebi; hedef yalnız kayıtlı anahtar.ana_cuzdan_evm).
        Agent cüzdanına geçilirse imzalayamaz (çekim yine ana anahtarla / elle yapılır)."""
        n = self._nonce()
        eylem, imza = kullanici_imza(self.cuzdan.hesap, {"type": "withdraw3", "destination": hedef_evm,
                                                         "amount": tel(round(usd, 2)), "time": n},
                                     [{"name": "hyperliquidChain", "type": "string"},
                                      {"name": "destination", "type": "string"},
                                      {"name": "amount", "type": "string"}, {"name": "time", "type": "uint64"}],
                                     "HyperliquidTransaction:Withdraw")
        return await self._gonder(eylem, imza, n)

    async def sinif_aktar(self, usd: float, vadeliye: bool = True) -> dict:
        """15 Kas: Hyperliquid içinde spot <-> vadeli (perps) USDC aktarımı (usdClassTransfer; ücretsiz, aynı hesap).
        Neden: Hyperliquid içi "send" ile gelen USDC spot bakiyesine düşer; bot ve sihirbaz vadeli hesap değerini okur
        (kullanıcının 10 USDC'si spot'ta duruyordu). Yalnız sihirbazdan, kullanıcı onayıyla çağrılır; bot kendisi çağırmaz."""
        n = self._nonce()
        eylem, imza = kullanici_imza(self.cuzdan.hesap, {"type": "usdClassTransfer", "amount": tel(round(usd, 2)),
                                                         "toPerp": bool(vadeliye), "nonce": n},
                                     [{"name": "hyperliquidChain", "type": "string"},
                                      {"name": "amount", "type": "string"},
                                      {"name": "toPerp", "type": "bool"}, {"name": "nonce", "type": "uint64"}],
                                     "HyperliquidTransaction:UsdClassTransfer")
        return await self._gonder(eylem, imza, n)

    async def deneme(self) -> dict:
        """Gerçeğe geçiş denemesi: en küçük boyda BTC long aç (~11 $) ve hemen kapat."""
        await self.evren_yukle()
        mid = await self.hl.mid("BTC")
        _, szd, _ = self.evren["BTC"]
        boy = max(10 ** -szd, round(11.5 / mid, szd))
        await self.kaldirac_ayarla("BTC", 2)        # 11 Kas: deneme de izole 2x akışını sınasın (hesap varsayılanı çapraz)
        t0 = time.time()
        a = await self.piyasa("BTC", True, boy)
        if a["durum"] != "tamam":
            return {"ok": False, "adim": "açılış", "sonuc": a}
        k = await self.piyasa("BTC", False, a["dolan_boy"], azalt=True)
        return {"ok": k["durum"] == "tamam", "acilis": a.get("ort_fiyat"), "kapanis": k.get("ort_fiyat"),
                "boy": a["dolan_boy"], "sn": round(time.time() - t0, 1)}

    async def kapat(self):
        await self.c.aclose()
