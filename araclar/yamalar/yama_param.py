"""Yama: puan değerleri param["p"] altına yazılır (ham veriler ezilmez); HL birleşik hesap = perps + spot USDC."""
from pathlib import Path

K = Path(__file__).resolve().parent.parent / "etre2"


def yama(dosya, eski, yeni):
    p = K / dosya
    s = p.read_text(encoding="utf-8")
    assert eski in s, (dosya, eski[:60])
    p.write_text(s.replace(eski, yeni), encoding="utf-8")


yama("kadro.py", '''            prm.update({k: v for k, v in ham[tid].items()})''',
     '''            prm["p"] = {k: v for k, v in ham[tid].items() if not k.startswith("_")}    # puan bileşenleri (0–1 / oran)
            prm.update({k: v for k, v in ham[tid].items() if k.startswith("_")})      # özet istatistikler''')
yama("ogrenme.py", '''                degerler[p].append(prm.get(p))''', '''                degerler[p].append((prm.get("p") or {}).get(p))''')
yama("telegram/bot.py", '''            v = prm.get(p_)''', '''            v = (prm.get("p") or {}).get(p_)''')
yama("web/odalar.js", '''typeof p[k] === "number" ? sayi(p[k], 3) : "—"''',
     '''typeof (p.p || {})[k] === "number" ? sayi(p.p[k], 3) : "—"''')
yama("kesif.py", '''                hv = hesap_degeri(st_)
                if hv > 0:                     # birleşik hesapta perps değeri 0 görünebilir: liderlik değeri kalsın
                    prm["hesap"] = hv''', '''                hv = hesap_degeri(st_)
                try:                           # birleşik hesap: teminat USDC spot tarafında durabilir
                    sp = await hl.info({"type": "spotClearinghouseState", "user": a})
                    hv += sum(float(b.get("total") or 0) for b in (sp or {}).get("balances") or []
                              if b.get("coin") in ("USDC", "USDT0", "USDH"))
                except Exception:  # noqa: BLE001
                    pass
                if hv > max(10.0, float(prm.get("hesap") or 0) * 0.05):
                    prm["hesap"] = hv''')
print("tamam")
