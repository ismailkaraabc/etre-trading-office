"""Görsel kimlik: tasarım belirteçleri (renk/yazı), piksel yazı tipi, logo, Telegram kartları, piksel ofis üretici.

Tek tasarım dili (panel, Telegram, ofis aynı):
  zemin #0E1420 · yüzey #161F2E · çizgi #26344B · metin #E9EEF5 · soluk #8FA0B8
  altın #F2B544 (marka) · spot camgöbeği #2CC6A8 · kaldıraç mor #8E7CF2 · artı #3DD68C · eksi #FF5E5E
"""
RENK = {
    "zemin": (14, 20, 32), "yuzey": (22, 31, 46), "yuzey2": (28, 39, 57), "cizgi": (38, 52, 75), "metin": (233, 238, 245),
    "soluk": (143, 160, 184), "altin": (242, 181, 68), "spot": (44, 198, 168), "kaldirac": (142, 124, 242),
    "arti": (61, 214, 140), "eksi": (255, 94, 94), "beyaz": (255, 255, 255),
}


def hex_(r) -> str:
    return "#%02X%02X%02X" % r[:3]
