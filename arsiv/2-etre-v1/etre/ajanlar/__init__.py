"""Ofisin çalışanları (v3). Her modül bir ajan sınıfı tanımlar; kayıt sırası = tick sırası.
Kimlikler ofis3 aktör kimlikleriyle aynıdır: patron, sekreter, finans, haber_sef, denetci, gozcu, lab1_mudur, lab2_mudur, arsivci."""
from .finans import Finans
from .teyze import Gozcu
from .lab1_odasi import Lab1Mudur
from .lab2_odasi import Lab2Mudur
from .arsiv_odasi import Arsivci
from .haber import HaberSefi
from .denetim import Denetci
from .sekreter import Sekreter
from .patron import Patron

AJANLAR = (Finans, Gozcu, Lab1Mudur, Lab2Mudur, Arsivci, HaberSefi, Denetci, Sekreter, Patron)
