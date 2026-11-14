"""2 Kas (kullanıcı, eşik takibi ekranı: "1000–2000 de kârda görünüyor, onu da ana işlemlere alalım"): üçüncü havuz kuralı
BANT — spot.ek_bantlar = [[alt_usd, ust_usd, min_lik], ...]; alım [alt, ust) aralığında ve likidite ≥ min_lik ise açılır,
sinyal.karar_neden 'kural_bant'. Lab (29 Eki 16:11+, 4,3 gün): 1000–2000$ lik 100k+ +%12,1 n32 (kopya +%13 n27),
lik 30–100k +%3,0 n69 (kopya −%5 n28); 2000–3000$ iki bantta da eksi (−%11,9 / −%9,4) -> gürültü olabilir, ayrı ölçülür."""
from pathlib import Path


def yama(yol, eski, yeni):
    p = Path(yol)
    s = p.read_text(encoding="utf-8")
    assert s.count(eski) == 1, (yol, eski[:70], s.count(eski))
    p.write_text(s.replace(eski, yeni), encoding="utf-8")


M = "etre2/spot/masa.py"
yama(M, '''        taban = min(sp["kopya_min_usd"], sp["oran_min_usd"]) if oran_ac else sp["kopya_min_usd"]''',
     '''        bantlar = [b for b in (sp.get("ek_bantlar") or []) if len(b) == 3] if havuz else []
        taban = min([sp["kopya_min_usd"]] + ([sp["oran_min_usd"]] if oran_ac else []) + [float(b[0]) for b in bantlar])''')
yama(M, '''                if usd >= sp["kopya_min_usd"] and lik >= sp["kopya_min_lik"]:
                    kural = "kural_buyuk"''', '''                if usd >= sp["kopya_min_usd"] and lik >= sp["kopya_min_lik"]:
                    kural = "kural_buyuk"
                elif any(float(a) <= usd < float(b) and lik >= float(lk) for a, b, lk in bantlar):
                    kural = "kural_bant"           # 2 Kas: ek alım bandı (ör. 1000–2000$, likidite ≥30k)''')
A = "etre2/ayar.py"
yama(A, '''        "oran_kural": False, "oran_min_usd": 1000.0, "oran_min_lik": 10000.0, "oran_min": 0.10,''',
     '''        "oran_kural": False, "oran_min_usd": 1000.0, "oran_min_lik": 10000.0, "oran_min": 0.10,
        # 2 Kas: ek alım bantları [[alt_usd, ust_usd, min_lik], ...] -> 'kural_bant' (boş = kapalı)
        "ek_bantlar": [],''')
B = "etre2/gorsel/bulten.py"
yama(B, '''{"kural_oran": "kural: alım havuzun %10+'ı · ", "kural_buyuk": "kural: 3000$+ alım · "}''',
     '''{"kural_oran": "kural: alım havuzun %10+'ı · ", "kural_buyuk": "kural: 3000$+ alım · ", "kural_bant": "kural: 1000–2000$ bandı · "}''')
J = "etre2/web/canli.js"
yama(J, '''kural_oran: "kural: alım havuzun %10+\\'ı",''', '''kural_oran: "kural: alım havuzun %10+\\'ı", kural_bant: "kural: ek alım bandı",''')
D = "etre2/durum.py"
yama(D, '''                  "oran": m.ayar.get("spot.oran_min") if m.ayar.get("spot.oran_kural") else None,''',
     '''                  "oran": m.ayar.get("spot.oran_min") if m.ayar.get("spot.oran_kural") else None,
                  "bantlar": m.ayar.get("spot.ek_bantlar") or [],''')
print("ok")
