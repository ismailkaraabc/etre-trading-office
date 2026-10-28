"""Yama: kasa grafiği kendi biriminde (spot SOL, kaldıraç USD) — SOL fiyatı oynayınca sahte dalga olmasın;
bülten başlıklarında ad/sembol İngilizce büyük harf."""
from pathlib import Path

K = Path(__file__).resolve().parent.parent / "etre2"


def yama(dosya, eski, yeni, say=1):
    p = K / dosya
    s = p.read_text(encoding="utf-8")
    assert s.count(eski) >= 1, (dosya, eski[:60])
    p.write_text(s.replace(eski, yeni), encoding="utf-8")


yama("durum.py", '''        "seri": [[r["ts"], r["deger_usd"]] for r in seri],''',
     '''        "seri": [[r["ts"], r["deger"] if taraf == "spot" else r["deger_usd"]] for r in seri],
        "seri_birim": "SOL" if taraf == "spot" else "USD",''')
# kart: grafik etiketi birime göre
yama("gorsel/kart.py", '''def _grafik(k: Kart, x, y, w, h, seri, renk):''', '''def _grafik(k: Kart, x, y, w, h, seri, renk, birim="USD"):''')
yama("gorsel/kart.py", '''    k.yazi(x + w - 16, y + 10, usd(hi), 18, renk=RENK["soluk"], sag=True)
    k.yazi(x + w - 16, y + h - 30, usd(lo), 18, renk=RENK["soluk"], sag=True)''', '''    fmt = (lambda v: f"{v:.4f} SOL".replace(".", ",")) if birim == "SOL" else usd
    k.yazi(x + w - 16, y + 10, fmt(hi), 18, renk=RENK["soluk"], sag=True)
    k.yazi(x + w - 16, y + h - 30, fmt(lo), 18, renk=RENK["soluk"], sag=True)''')
yama("gorsel/kart.py", '''    _grafik(k, x, y, SUT, 190, d["seri"], renk)''', '''    _grafik(k, x, y, SUT, 190, d["seri"], renk, d.get("seri_birim", "USD"))''')
yama("gorsel/kart.py", '''    if hi - lo < 1e-9:
        hi, lo = hi * 1.01 + 0.01, lo * 0.99''', '''    if hi - lo < max(1e-9, abs(hi) * 0.002):          # değişim yoksa düz çizgi (ölçek şişirilmez)
        hi, lo = hi * 1.002 + 1e-6, lo * 0.998''')
# bülten başlıklarında İngilizce büyük harf
yama("gorsel/bulten.py", '''def _satirlar(o: dict, kayit) -> dict | None:
    """Olay -> {renk, baslik, sag, sag_renk, satirlar[]}."""
    v = json.loads(o.get("veri") or "{}")''', '''def _satirlar(o: dict, kayit) -> dict | None:
    """Olay -> {renk, baslik, sag, sag_renk, satirlar[]}."""
    v = json.loads(o.get("veri") or "{}")
    if v.get("sembol"):
        v["sembol"] = str(v["sembol"]).upper()''')
yama("gorsel/bulten.py", '''        ad = (t or {}).get("ad") or ((t or {}).get("kimlik") or "?")[:10]''',
     '''        ad = ((t or {}).get("ad") or ((t or {}).get("kimlik") or "?")[:10]).upper()''')
print("tamam")
