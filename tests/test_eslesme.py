r"""Zincirden cüzdan eşleştirme: işlemci çözümleme ve karar kuralı (ağ yok).
Çalıştırma: .venv\Scripts\python.exe -X utf8 tests\test_eslesme.py"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from etre2.zincir import eslesme as E  # noqa: E402

GECEN, KALAN = 0, []
MINT = "Mint111111111111111111111111111111111111111"


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


def tx(w, tok, sol, usdc=0.0):
    tb = [{"userAccount": w, "mint": MINT, "rawTokenAmount": {"tokenAmount": str(int(tok * 1e6)), "decimals": 6}}]
    if usdc:
        tb.append({"userAccount": w, "mint": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
                   "rawTokenAmount": {"tokenAmount": str(int(usdc * 1e6)), "decimals": 6}})
    return {"accountData": [{"account": w, "nativeBalanceChange": int(sol * 1e9), "tokenBalanceChanges": []},
                            {"account": "ata", "nativeBalanceChange": 0, "tokenBalanceChanges": tb}]}


txs = [tx("ALICI", 1000, -1.0), tx("SATICI", -500, 0.6), tx("USDCALICI", 200, 0, usdc=-150), tx("HAVUZ", 300, 0.0)]
al = E.islemciler(txs, MINT, "buy", 150)
ok(set(al) == {"ALICI", "USDCALICI"}, f"alıcılar (USDC ile alan dahil, kotasyonsuz hesap hariç): {set(al)}")
ok(set(E.islemciler(txs, MINT, "sell", 150)) == {"SATICI"}, "satıcılar")
ok(E.karar({"W1": ["a"], "W2": ["b"]}, set()) is None, "tek görülme yetmez")
ok(E.karar({"W1": ["a", "b"], "W2": ["a"]}, set()) == ("W1", "cift"), "iki farklı tokenda görülen kazanır")
ok(E.karar({"W1": ["a", "a"], "W2": ["b"]}, set()) is None, "aynı token iki kez sayılmaz")
ok(E.karar({"W1": ["a", "b"], "W2": ["a", "b"]}, set()) is None, "berabere -> bekle")
# tutar eşleşmesi
ws = {"ALICI": -1.0, "USDCALICI": -1.0, "KUCUK": -0.2}
ok(E.tutar_eslesen(ws, 150.0, 150.0) == ["ALICI", "USDCALICI"], "tutar: 1 SOL × 150$ = 150$ eşleşir, 0,2 SOL eşleşmez")
ok(E.tutar_eslesen({"A": -1.0}, 150.0, 150.0, pay=0.12) == ["A"] and E.tutar_eslesen({"A": -1.3}, 150.0, 150.0) == [],
   "tutar payı %12")
ok(E.tutar_eslesen(ws, 10.0, 150.0) == [] and E.tutar_eslesen(ws, None, 150.0) == [], "toz / tutarsız alarm aranmaz")
ok(E.karar({"W1": ["a"], "W2": ["a"]}, set(), {"W1": 1}) == ("W1", "tutar"), "tek alarm + tutar tutan tek cüzdan -> bağlanır")
ok(E.karar({"W1": ["a"], "W2": ["b"]}, set(), {"W1": 1, "W2": 1}) is None, "iki ayrı cüzdan tutar tuttu -> çelişki, bekle")
ok(E.karar({"W1": ["a"]}, {"W1"}, {"W1": 2}) is None, "başka trader'a bağlı cüzdan tutar tutsa da alınmaz")
ok(E.karar({"W1": ["a", "b"], "W2": ["c"]}, set(), {"W2": 1}) == ("W1", "cift"), "çift token kanıtı tutara önceliklidir")
ok(E.DOGRULA_KACIRMA["tutar"] < E.DOGRULA_KACIRMA["cift"], "tutarla bağlanan daha çabuk sorgulanır")
htx = [{"accountData": [{"tokenBalanceChanges": [{"mint": "M1"}]}], "tokenTransfers": [{"mint": "M2"}]}, {"tokenTransfers": []}]
ok(E.helius_tokenlar(htx) == {"M1", "M2"} and E.helius_tokenlar([]) == set(), "Helius işlemlerinden dokunulan mintler")
ok(E.karar({"W1": ["a", "b"]}, {"W1"}) is None, "çözülmüş/başkasına bağlı cüzdan yeniden bağlanmaz")
ok(E.karar({"W1": ["a", "b"], "W2": ["c"]}, {"W1"}) is None, "başka trader'a bağlı cüzdan atlanır")
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
