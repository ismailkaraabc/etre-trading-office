import json, sys, time
sys.path.insert(0, ".")
from etre2.gorsel.bulten import ciz_bulten
class K:
    def get(self, i): return {"ad": "fauni", "kimlik": "x"}
o = lambda tur, taraf, v, **k: {"tur": tur, "taraf": taraf, "veri": json.dumps(v), "kim": "1", "metin": k.get("metin", ""), "onem": 3, "ts": time.time()}
ev = [o("acilis", "spot", {"sembol": "BONK", "usd": 5.4, "sol": 0.052, "trader": "fauni", "trader_usd": 312, "gecikme": 1.1, "fiyat": 0.0000123, "trader_fiyat": 0.0000122, "bant_fark": 0.008, "kayma": 0.003, "ucret": 0.00004, "kira": 0.002}),
      o("kismi", "spot", {"sembol": "PEPE", "neden": "ana_para", "oran": 0.667, "gelen_usd": 5.6, "fiyat": 0.001, "trader": "glabuz"}),
      o("kapanis", "spot", {"sembol": "WIF", "pnl_usd": -1.8, "sonuc": -0.33, "neden": "stop", "sure": 2100, "trader": "Cented", "maliyet_sol": 0.05, "toplam_gelen": 0.0335, "kira": 0.002}),
      o("acilis", "kaldirac", {"sembol": "BTC", "yon": "long", "kaldirac": 5, "teminat": 5.4, "trader": "0x3cc5", "trader_kaldirac": 10, "gecikme": 2.0, "fiyat": 67210, "trader_fiyat": 67180, "bant_fark": 0.0004, "notional": 27, "likidasyon": 55400, "ucret": 0.012}),
      o("kadro", "spot", {"eski": "aday", "yeni": "oda", "neden": "aday + lab testi geçti (son 5 gölge işlemi toplam +%23,1), puan 78"}),
      o("uyari", None, {}, metin="oda izleyicisi 3 dk'dır kopuk (denetimle telafi ediliyor)")]
open("veri/onizleme/bulten.png", "wb").write(ciz_bulten(ev, K(), "2 açılış · 1 kapanış · 1 kâr/kısmi satış · 1 oda girişi · 1 bildirim"))
