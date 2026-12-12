"""3 Ara: dış depolardan gelen GİRİŞ KORUMASI fikirlerinin gerçek işlemlerimizde ne yapacağını ölçer (yalnız okur).
Kaynak fikirler: freqtrade korumaları (CooldownPeriod, LowProfitPairs, StoplossGuard), Lindagrey çakışma kuralı.
Her kural yola bağlı benzetilir: engellenen işlem kilit üretmez. 'engellenen net' ARTI ise kural bize para KAYBETTİRİRDİ.
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 araclar\\olcum_koruma.py"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
c = sqlite3.connect(f"file:{(KOK / 'veri' / 'etre2.db').as_posix()}?mode=ro", uri=True)
c.row_factory = sqlite3.Row


def islemler(taraf: str) -> list[dict]:
    bas = c.execute("SELECT MIN(ts) FROM kasa_hareket WHERE mod='gercek' AND taraf=?", (taraf,)).fetchone()[0]
    if bas is None:
        return []
    rs = c.execute("SELECT id, trader_id tid, varlik, yon, acilis_ts a, kapanis_ts k, pnl, cikis_neden n FROM pozisyon"
                   " INDEXED BY ix_poz_acik_acilis WHERE taraf=? AND defter='ana' AND durum='kapali' AND acilis_ts>=? AND gercek=1",
                   (taraf, bas - 60)).fetchall()
    return sorted((dict(r) for r in rs if (r["tid"] or 0) > 0 and r["pnl"] is not None and r["k"] and (r["n"] or "") != "elle"),
                  key=lambda r: r["a"])


def benzet(tr: list[dict], engel) -> tuple[int, float, int]:
    """engel(alinanlar, t) -> bool. Döner: (engellenen sayı, engellenen net, engellenenlerde kazanan)."""
    alinan, n, net, kaz = [], 0, 0.0, 0
    for t in tr:
        if engel(alinan, t):
            n += 1
            net += t["pnl"]
            kaz += t["pnl"] > 0
        else:
            alinan.append(t)
    return n, net, kaz


def bekleme(dk):
    return lambda al, t: any(x["varlik"] == t["varlik"] and x["k"] <= t["a"] and t["a"] - x["k"] < dk * 60 for x in al)


def dusuk_kar(pencere_s, kilit_s, esik, mn=2):
    def f(al, t):
        # coin'in kilidi: herhangi bir kapanış anında, o andan geriye pencere içindeki kapanışların neti < -esik (en az mn işlem)
        ks = sorted((x for x in al if x["varlik"] == t["varlik"] and x["k"] <= t["a"]), key=lambda x: x["k"])
        for i, x in enumerate(ks):
            if t["a"] - x["k"] >= kilit_s * 3600:
                continue
            w = [y for y in ks[:i + 1] if x["k"] - y["k"] <= pencere_s * 3600]
            if len(w) >= mn and sum(y["pnl"] for y in w) < -esik:
                return True
        return False
    return f


def zarar_serisi(k, pencere_s, dur_s):
    def f(al, t):
        ks = sorted((x for x in al if x["k"] <= t["a"] and x["pnl"] < 0), key=lambda x: x["k"])
        for i in range(k - 1, len(ks)):
            if ks[i]["k"] - ks[i - k + 1]["k"] <= pencere_s * 3600 and t["a"] - ks[i]["k"] < dur_s * 3600:
                return True
        return False
    return f


def zit(al, t):
    return any(x["varlik"] == t["varlik"] and x["yon"] != t["yon"] and x["a"] <= t["a"] < x["k"] for x in al)


def ayni(al, t):
    return any(x["varlik"] == t["varlik"] and x["yon"] == t["yon"] and x["a"] <= t["a"] < x["k"] for x in al)


for taraf, birim, olcek in (("kaldirac", "$", 1.0), ("spot", "SOL", 0.01)):
    tr = islemler(taraf)
    if not tr:
        continue
    top = sum(t["pnl"] for t in tr)
    print(f"\n=== {taraf}: {len(tr)} gerçek kopya işlem, net {top:+.4f} {birim}, kazanan %{100 * sum(t['pnl'] > 0 for t in tr) / len(tr):.0f} ===")
    kurallar = [("aynı coin kapanıştan sonra 30 dk bekle", bekleme(30)), ("aynı coin kapanıştan sonra 2 sa bekle", bekleme(120)),
                ("aynı coin kapanıştan sonra 12 sa bekle", bekleme(720)),
                (f"coin 24 sa'te net < −{1.0 * olcek:g}: 24 sa kilit", dusuk_kar(24, 24, 1.0 * olcek)),
                (f"coin 72 sa'te net < −{2.0 * olcek:g}: 72 sa kilit", dusuk_kar(72, 72, 2.0 * olcek)),
                ("6 sa'te 4 zarar: 2 sa dur", zarar_serisi(4, 6, 2)), ("24 sa'te 6 zarar: 6 sa dur", zarar_serisi(6, 24, 6)),
                ("3 sa'te 3 zarar: 3 sa dur", zarar_serisi(3, 3, 3))]
    if taraf == "kaldirac":
        kurallar += [("aynı coinde ZIT yönde açık işlem varken girme", zit), ("aynı coinde AYNI yönde açık işlem varken girme", ayni)]
    else:
        kurallar += [("aynı tokende açık işlem varken girme", ayni)]
    for ad, f in kurallar:
        n, net, kaz = benzet(tr, f)
        yon = "kural KAZANDIRIRDI" if net < 0 else ("kural KAYBETTİRİRDİ" if net > 0 else "etkisiz")
        print(f"  {ad:<48} engellenen {n:>3} (kazanan {kaz:>2}) · engellenen net {net:+.4f} {birim} -> {yon if n else 'hiç tetiklenmedi'}")
    # coin kalıcılığı: bir coinde ilk işlemin işareti sonrakilerin netini öngörüyor mu
    ilk, son = {}, {}
    for t in tr:
        if t["varlik"] not in ilk:
            ilk[t["varlik"]] = t["pnl"]
        else:
            son.setdefault(t["varlik"], []).append(t["pnl"])
    for ad, sec in (("ilk işlemi ZARAR olan coinlerin sonraki işlemleri", lambda v: v < 0), ("ilk işlemi KÂR olan coinlerin sonraki işlemleri", lambda v: v > 0)):
        xs = [p for k, v in son.items() if sec(ilk[k]) for p in v]
        if xs:
            print(f"  {ad:<52} n{len(xs):>3} · net {sum(xs):+.4f} {birim} · kazanan %{100 * sum(p > 0 for p in xs) / len(xs):.0f}")
sys.exit(0)
