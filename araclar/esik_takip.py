"""Spot alım eşiği takibi (ön kayıt araclar/ileri_test_esik_v2.json). Hesap etre2/esik_takip.py'de (panel/Telegram aynı).
Kullanım:
  python araclar/esik_takip.py            # ön kayıt penceresi + 29 Eki 16:11'den beri temiz geçmiş
"""
import sqlite3
import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
from etre2 import esik_takip as ET  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
c = sqlite3.connect(f"file:{KOK / 'veri' / 'etre2.db'}?mode=ro", uri=True)
c.row_factory = sqlite3.Row
f = lambda t: time.strftime("%m-%d %H:%M", time.localtime(t))
p = lambda x: "    —  " if x is None else f"{x * 100:+6.1f}%"
R = ET.ikisi(c)
for ad, r in (("TEMİZ GEÇMİŞ (bilgi)", R["gecmis"]), ("ÖN KAYIT PENCERESİ (karar)", R["pencere"])):
    print(f"\n{ad} · {f(r['bas'])} – {f(min(r['bit'], r['ts']))} · {r['gun']:.1f} gün · açık gölge {r['acik']}")
    print(f"  {'hücre':<28}{'n':>5}{'ort':>9}{'%99,5 GA':>18}{'kazanma':>9}{'gün/işl':>8}{'kopya':>14}{'akış':>9}{'zincir':>9}  etiket")
    for h in r["hucreler"]:
        a, k = h["ana"], h["kopya"]
        ga = f"[{a['ga'][0] * 100:+.1f},{a['ga'][1] * 100:+.1f}]" if a.get("ga") else ""
        kop = f"{p(k.get('ort'))} n{k.get('n', 0)}"
        print(f"  {h['ad'] + ' / ' + h['lik']:<28}{a.get('n', 0):>5}{p(a.get('ort'))}{ga:>18}"
              f"{(a.get('kazanma') or 0) * 100:>8.0f}%{a.get('gunluk') or 0:>8.1f}{kop:>14}{p(a.get('akis_ort'))}{p(a.get('zincir_ort'))}"
              f"  {h['etiket']}{'  (yürürlükteki kural)' if h['kural'] else ''}")
    print("  birikimli ≥X$ & ≥30k (bilgi; 3000$+ kârı alt bantları taşıyabilir): "
          + " · ".join(f"≥{b['esik']} {p(b['ort']).strip()} n{b['n']}" for b in r["birikimli"]))
