"""karar_v1 ileri testi değerlendirmesi (ölçütler araclar/ileri_test_karar_v1.json, DONDURULMUŞ).

Çalıştır:  .venv/Scripts/python.exe -X utf8 araclar/ileri_test_karar.py
Pencere bitmeden çalıştırmak serbest (ara durum); karar yalnız pencere sonunda geçerli.
"""
from __future__ import annotations

import json
import sqlite3
import statistics as st
import sys
import time
from datetime import datetime
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
OLCUT = json.loads((KOK / "araclar" / "ileri_test_karar_v1.json").read_text(encoding="utf-8"))


def cl(x):
    return max(-1.0, min(3.0, x))


def degerlendir(db_yol=KOK / "veri" / "etre2.db") -> dict:
    bas = datetime.fromisoformat(OLCUT["pencere"]["bas"]).timestamp()
    bit = datetime.fromisoformat(OLCUT["pencere"]["bit"]).timestamp()
    c = sqlite3.connect(f"file:{db_yol}?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    O = OLCUT["olcutler"]
    out: dict = {"pencere_bitti": time.time() >= bit, "simdi": datetime.now().isoformat(timespec="minutes")}

    def ana(taraf):
        # 27 Eki: sim kasa dönemi sıfırlandı, eski kapanışlar defter='ana_arsiv' (ölçüm kaynağı aynı ana masa işlemleri)
        rows = c.execute("SELECT sonuc_pct, pnl, kapanis_ts, deneme FROM pozisyon WHERE taraf=? AND defter IN ('ana','ana_arsiv')"
                         " AND durum='kapali'"
                         " AND kapanis_ts>=? AND kapanis_ts<? AND sonuc_pct IS NOT NULL", (taraf, bas, bit)).fetchall()
        y = [cl(r["sonuc_pct"]) for r in rows]
        return rows, y

    def havuz(taraf):
        rows = c.execute("SELECT sonuc FROM lab_sonuc WHERE taraf=? AND kol='ana' AND COALESCE(kaynak,'v2')='v2'"
                         " AND cikis_ts>=? AND cikis_ts<?", (taraf, bas, bit)).fetchall()
        return [cl(r["sonuc"]) for r in rows]

    # K1
    G = O["K1_spot_ana"]
    rows, y = ana("spot")
    hv = havuz("spot")
    k1 = dict(n=len(y), ort=st.mean(y) if y else float("nan"), kazanma=(sum(v > 0 for v in y) / len(y)) if y else float("nan"),
              havuz_n=len(hv), havuz_ort=st.mean(hv) if hv else float("nan"))
    k1["fark"] = k1["ort"] - k1["havuz_ort"] if y and hv else float("nan")
    k1["gecti"] = (k1["n"] >= G["min_n"] and k1["ort"] >= G["ort_gte"] and k1["kazanma"] >= G["kazanma_gte"]
                   and k1["fark"] >= G["havuz_fark_gte"])
    out["K1"] = k1
    # K2
    G = O["K2_kaldirac_ana"]
    _, yk = ana("kaldirac")
    k2 = dict(n=len(yk), ort=st.mean(yk) if yk else float("nan"))
    k2["yeterli"] = k2["n"] >= G["min_n"]
    k2["gecti"] = k2["yeterli"] and k2["ort"] >= G["ort_gte"]
    out["K2"] = k2
    # K3
    G = O["K3_kalite"]
    r = c.execute("SELECT SUM(kol='ana') n, SUM(kol='ana:kayip:gec') k FROM lab_sonuc WHERE taraf='spot' AND cikis_ts>=? AND cikis_ts<?"
                  " AND kol IN ('ana','ana:kayip:gec')", (bas, bit)).fetchone()
    n, k = int(r["n"] or 0), int(r["k"] or 0)
    p = c.execute("SELECT kayma_pct, gecikme_sn FROM pozisyon WHERE taraf='spot' AND defter='lab' AND acilis_ts>=? AND acilis_ts<?",
                  (bas, bit)).fetchall()
    ka = [100 * x["kayma_pct"] for x in p if x["kayma_pct"] is not None]
    ge = [x["gecikme_sn"] for x in p if x["gecikme_sn"] is not None]
    k3 = dict(kayip_pct=100 * k / (n + k) if n + k else 0.0, kayma_pct=st.median(ka) if ka else float("nan"),
              gecikme_sn=st.median(ge) if ge else float("nan"), golge=n + k)
    k3["gecti"] = (k3["kayip_pct"] < G["kayip_pct_lt"] and k3["kayma_pct"] < G["kayma_pct_lt"] and k3["gecikme_sn"] < G["gecikme_sn_lt"])
    out["K3"] = k3
    # K4
    G = O["K4_tutarlilik"]
    gun: dict[str, float] = {}
    for r in rows:
        g = datetime.fromtimestamp(r["kapanis_ts"]).strftime("%m-%d")
        gun[g] = gun.get(g, 0.0) + float(r["pnl"] or 0)
    k4 = dict(gun_n=len(gun), pozitif=sum(v > 0 for v in gun.values()), gunler={g: round(v, 4) for g, v in sorted(gun.items())})
    k4["oran"] = k4["pozitif"] / k4["gun_n"] if gun else float("nan")
    k4["gecti"] = bool(gun) and k4["oran"] >= G["gun_pozitif_oran_gte"]
    out["K4"] = k4
    # karar
    if not k3["gecti"]:
        out["karar"] = "BELİRSİZ: " + OLCUT["karar"]["belirsiz"]
    elif k1["gecti"] and k4["gecti"] and (k2["gecti"] or not k2["yeterli"]):
        out["karar"] = "GEÇTİ: " + OLCUT["karar"]["gec"]
    else:
        out["karar"] = "KALDI: " + OLCUT["karar"]["kal"]
    return out


def main():
    s = degerlendir()
    pc = OLCUT["pencere"]
    print(f"karar_v1 · pencere {pc['bas']} – {pc['bit']} · {'BİTTİ' if s['pencere_bitti'] else 'SÜRÜYOR (ara durum)'} · {s['simdi']}")
    k = s["K1"]
    print(f"K1 spot ana masa: n{k['n']} ort %{k['ort']*100:+.2f} kazanma %{k['kazanma']*100:.0f} | havuz n{k['havuz_n']} %{k['havuz_ort']*100:+.2f}"
          f" | fark {k['fark']*100:+.1f} puan -> {'GEÇTİ' if k['gecti'] else 'kaldı'}")
    k = s["K2"]
    print(f"K2 kaldıraç ana masa: n{k['n']} ort %{k['ort']*100:+.2f} -> {'GEÇTİ' if k['gecti'] else ('yetersiz n' if not k['yeterli'] else 'kaldı')}")
    k = s["K3"]
    print(f"K3 kalite: gölge {k['golge']} yetim %{k['kayip_pct']:.1f} kayma +%{k['kayma_pct']:.2f} gecikme {k['gecikme_sn']:.1f} sn -> {'GEÇTİ' if k['gecti'] else 'kaldı'}")
    k = s["K4"]
    print(f"K4 tutarlılık: {k['pozitif']}/{k['gun_n']} gün pozitif ({k['oran']*100:.0f}%) {k['gunler']} -> {'GEÇTİ' if k['gecti'] else 'kaldı'}")
    print("KARAR:", s["karar"] if s["pencere_bitti"] else "(pencere bitmeden karar yok) ara durum: " + s["karar"].split(":")[0])


if __name__ == "__main__":
    main()
