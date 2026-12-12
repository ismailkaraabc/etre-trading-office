import sys, runpy
sys.path.insert(0, ".")
from etre2.gorsel import kart as K
from etre2.gorsel.izo import bant
asil = K.ciz_kart
K.ciz_kart = lambda v, *a, **k: asil(v, *a, bant=bant(None), **k)
runpy.run_path("araclar/kart_onizle.py", run_name="__main__", init_globals={})
