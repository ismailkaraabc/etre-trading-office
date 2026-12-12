"""25 Eki: pump akışı keşfi en az kesif_min_dk gözlem ister (bot oranı ancak o zaman anlamlı) + testleri buna göre."""
import io
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]


def yama(ad, pairs):
    p = KOK / ad
    s = io.open(p, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (ad, a[:60], s.count(a))
        s = s.replace(a, b)
    io.open(p, "w", encoding="utf-8").write(s)


yama("tests/test_pumpakis.py", [
    ('''    await pa._olay(P.olay_coz(trade(11, 20, 700_000_000, 1_000_000, False)), "K9")''',
     '''    await pa._olay(P.olay_coz(trade(11, 20, 700_000_000, 1_000_000, False)), "K9")
    ok(P.b58(pk(20)) not in m.kayit.eklenen, "30 dk gözlenmeden eklenmedi (bot oranı ölçülemez)")
    pa._aday[P.b58(pk(20))]["ilk"] -= 3600
    await pa._olay(P.olay_coz(trade(12, 20, 700_000_000, 1_000_000, False)), "K10")'''),
    ('''    await pa._olay(P.olay_coz(trade(11, 21, 100_000_000, 1_000_000, False)), "T9")''',
     '''    pa._aday.get(P.b58(pk(21)), {}).update(ilk=0)
    await pa._olay(P.olay_coz(trade(11, 21, 100_000_000, 1_000_000, False)), "T9")'''),
    ('''        await pa._olay(P.olay_coz(trade(30 + i % 5, 22, 900_000_000, 1_000_000, i % 2 == 0)), f"B{i}")''',
     '''        await pa._olay(P.olay_coz(trade(30 + i % 5, 22, 900_000_000, 1_000_000, i % 2 == 0)), f"B{i}")
        if i == 0:
            pa._aday[P.b58(pk(22))]["ilk"] -= 3600'''),
    ('''            await pa._olay(P.olay_coz(trade(mint, u, 600_000_000, 1_000_000, True)), f"S{u}{i}")
        await pa._olay''',
     '''            await pa._olay(P.olay_coz(trade(mint, u, 600_000_000, 1_000_000, True)), f"S{u}{i}")
        pa._aday[P.b58(pk(u))]["ilk"] -= 3600
        await pa._olay'''),
])
yama("etre2/zincir/pumpakis.py", [
    ('''        sure = max(1.0, (now - a["ilk"]) / 3600)
        if a.get("bot") or a["n"] / sure > self.GURULTU_SAAT and a["n"] >= 20:
            a["bot"] = True
            return
        if len(a["mint"]) >= int(self.ayar("kesif_min_token", 3)) and a["satis"] >= 1 and not a.get("eklendi"):
            self._ekle(w, a, now)''',
     '''        sure = max(0.5, (now - a["ilk"]) / 3600)
        if a.get("bot") or a["n"] / sure > self.GURULTU_SAAT:
            a["bot"] = True
            return
        # en az kesif_min_dk gözlenmeli: bot oranı ancak o zaman anlamlı (dakikada 10 işlem yapan bot 3 tokena çabuk girer)
        if (len(a["mint"]) >= int(self.ayar("kesif_min_token", 3)) and a["satis"] >= 1 and not a.get("eklendi")
                and now - a["ilk"] >= float(self.ayar("kesif_min_dk", 30)) * 60):
            self._ekle(w, a, now)'''),
])
yama("etre2/ayar.py", [('''"kesif_min_sol": 0.5, "kesif_min_token": 3,''',
                        '''"kesif_min_sol": 0.5, "kesif_min_token": 3, "kesif_min_dk": 30,''')])
print("tamam")
