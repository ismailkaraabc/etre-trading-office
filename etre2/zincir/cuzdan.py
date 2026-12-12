"""Cüzdan anahtarları: Windows DPAPI ile şifreli dosyalarda (yalnız bu Windows kullanıcısı çözebilir).

  veri/cuzdan/spot.dat      Solana anahtarı (v1 bot cüzdanı aynen taşınır: aynı adres, aynı bakiye)
  veri/cuzdan/kaldirac.dat  Hyperliquid (EVM) anahtarı (v2 üretir)
Anahtar hiçbir zaman kayıt dosyasına, ayara ya da panele yazılmaz; yalnız yedek için açıkça istenirse gösterilir.
"""
from __future__ import annotations

import ctypes
import shutil
from ctypes import wintypes
from pathlib import Path

from .. import VERI

KLASOR = VERI / "cuzdan"


class _Blob(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


def dpapi(veri: bytes, sifrele: bool) -> bytes:
    buf = ctypes.create_string_buffer(veri, len(veri))
    inp = _Blob(len(veri), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    out = _Blob()
    fn = ctypes.windll.crypt32.CryptProtectData if sifrele else ctypes.windll.crypt32.CryptUnprotectData
    if not fn(ctypes.byref(inp), None, None, None, None, 0, ctypes.byref(out)):
        raise OSError("DPAPI işlemi başarısız")
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(out.pbData)


class SolanaCuzdan:
    def __init__(self, dosya: Path | None = None):
        self.dosya = dosya or KLASOR / "spot.dat"
        self._kp = None

    def var(self) -> bool:
        return self.dosya.exists()

    @property
    def kp(self):
        if self._kp is None:
            from solders.keypair import Keypair
            self._kp = Keypair.from_bytes(dpapi(self.dosya.read_bytes(), sifrele=False))
        return self._kp

    @property
    def adres(self) -> str | None:
        try:
            return str(self.kp.pubkey()) if self.var() else None
        except OSError:
            return None

    def olustur(self) -> str:
        from solders.keypair import Keypair
        if self.var():
            raise RuntimeError("cüzdan zaten var")
        kp = Keypair()
        self._yaz(bytes(kp))
        return str(kp.pubkey())

    def ice_aktar_dosya(self, kaynak: Path) -> str:
        """v1 wallet.dat (aynı DPAPI biçimi) -> spot.dat; çözülebildiğini doğrular."""
        if self.var():
            return self.adres
        from solders.keypair import Keypair
        kp = Keypair.from_bytes(dpapi(kaynak.read_bytes(), sifrele=False))
        KLASOR.mkdir(parents=True, exist_ok=True)
        shutil.copy2(kaynak, self.dosya)
        self._kp = kp
        return str(kp.pubkey())

    def disa_aktar(self) -> str:
        return str(self.kp)

    def _yaz(self, ham: bytes):
        KLASOR.mkdir(parents=True, exist_ok=True)
        self.dosya.write_bytes(dpapi(ham, sifrele=True))
        self._kp = None


class EvmCuzdan:
    """Hyperliquid hesabı (EVM). eth_account ile."""

    def __init__(self, dosya: Path | None = None):
        self.dosya = dosya or KLASOR / "kaldirac.dat"
        self._acct = None

    def var(self) -> bool:
        return self.dosya.exists()

    @property
    def hesap(self):
        if self._acct is None:
            from eth_account import Account
            self._acct = Account.from_key(dpapi(self.dosya.read_bytes(), sifrele=False))
        return self._acct

    @property
    def adres(self) -> str | None:
        try:
            return self.hesap.address if self.var() else None
        except OSError:
            return None

    def olustur(self) -> str:
        from eth_account import Account
        if self.var():
            return self.adres
        a = Account.create()
        KLASOR.mkdir(parents=True, exist_ok=True)
        self.dosya.write_bytes(dpapi(bytes(a.key), sifrele=True))
        self._acct = a
        return a.address

    def disa_aktar(self) -> str:
        return "0x" + bytes(self.hesap.key).hex()


def gecerli_solana_adresi(adres: str) -> bool:
    """Ana cüzdan adresi kontrolü: geçerli base58, 32 bayt ve eğri üzerinde (program adresi değil)."""
    try:
        from solders.pubkey import Pubkey
        pk = Pubkey.from_string(adres.strip())
        return pk.is_on_curve()
    except Exception:  # noqa: BLE001
        return False
