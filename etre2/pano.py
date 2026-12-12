"""Windows panosuna metin yazma (15 Kas 2026).

Neden: masaüstü penceresinde (pywebview / WebView2) navigator.clipboard izinsiz kalıyor, kullanıcı cüzdan adresini kopyalayamadı.
pywebview'e js_api verilmez (v1 dersi: kilitlenme), bu yüzden panel adresi yerel sunucuya POST eder, motor (aynı Windows
oturumu) panoya yazar. Yalnız kısa, tek satırlık metin kabul edilir (adres, mint, kimlik).
"""
from __future__ import annotations

import ctypes
import sys
import time

CF_UNICODETEXT = 13
GMEM_MOVEABLE = 0x0002
EN_UZUN = 200


def gecerli(metin) -> bool:
    return isinstance(metin, str) and 0 < len(metin) <= EN_UZUN and metin.isprintable() and "\n" not in metin


def yaz(metin: str) -> bool:
    """Metni panoya yazar; başarıda True. Windows dışında False."""
    if not gecerli(metin) or sys.platform != "win32":
        return False
    u32, k32 = ctypes.windll.user32, ctypes.windll.kernel32
    u32.OpenClipboard.argtypes = [ctypes.c_void_p]
    u32.SetClipboardData.argtypes = [ctypes.c_uint, ctypes.c_void_p]
    u32.SetClipboardData.restype = ctypes.c_void_p
    k32.GlobalAlloc.argtypes = [ctypes.c_uint, ctypes.c_size_t]
    k32.GlobalAlloc.restype = ctypes.c_void_p
    k32.GlobalLock.argtypes = [ctypes.c_void_p]
    k32.GlobalLock.restype = ctypes.c_void_p
    k32.GlobalUnlock.argtypes = [ctypes.c_void_p]
    k32.GlobalFree.argtypes = [ctypes.c_void_p]
    veri = metin.encode("utf-16-le") + b"\x00\x00"
    for _ in range(10):                     # pano başka bir süreçte açıksa kısa süre bekle
        if u32.OpenClipboard(None):
            break
        time.sleep(0.05)
    else:
        return False
    try:
        u32.EmptyClipboard()
        h = k32.GlobalAlloc(GMEM_MOVEABLE, len(veri))
        if not h:
            return False
        p = k32.GlobalLock(h)
        if not p:
            k32.GlobalFree(h)
            return False
        ctypes.memmove(p, veri, len(veri))
        k32.GlobalUnlock(h)
        if not u32.SetClipboardData(CF_UNICODETEXT, h):
            k32.GlobalFree(h)
            return False
        return True                          # başarıda belleğin sahibi artık pano
    finally:
        u32.CloseClipboard()
