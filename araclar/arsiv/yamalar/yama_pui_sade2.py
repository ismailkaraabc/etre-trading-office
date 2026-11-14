"""24 Eki: sade Telegram rötuşları — blok alt başlığı beyaz bantta görünür olsun (başlık genişliğine göre konum, soluk renk);
grafikte son değere çok yakın en yüksek/en düşük etiketi atlanır (kutuyla çakışıyordu). Satır sonu korunur."""
from pathlib import Path

K = Path(__file__).resolve().parents[1] / "etre2" / "gorsel"


def yama(ad, degisim):
    p = K / ad
    b = p.read_bytes()
    crlf = b"\r\n" in b
    s = b.decode("utf-8").replace("\r\n", "\n")
    for a, y in degisim:
        assert a in s, (ad, a[:80])
        s = s.replace(a, y, 1)
    if crlf:
        s = s.replace("\n", "\r\n")
    p.write_bytes(s.encode("utf-8"))


yama("kart.py", [(
    '''    icer = t.baslik_bandi(x, y, BW, baslik, renk, sag="GERÇEK" if d["mod"] == "gercek" else "SİM",
                          sag_renk=C["sari"] if d["mod"] == "gercek" else C["beyaz"])
    t.yazi(x + 8 + 6 * len(baslik) + 14, y + 5, alt_baslik + (" · YENİ GİRİŞ DURDURULDU" if d.get("durdur") else ""), 10.5,
           C["sari"] if d.get("durdur") else C["beyaz"])''',
    '''    icer = t.baslik_bandi(x, y, BW, baslik, renk, sag="GERÇEK" if d["mod"] == "gercek" else "SİM",
                          sag_renk=C["sari"] if d["mod"] == "gercek" else C["beyaz"])
    bg = Tuval(10, 10).piksel(0, 0, baslik)                 # başlık genişliği (alt başlık yanına)
    t.yazi(x + 9 + bg + 10, y + 4, alt_baslik + (" · YENİ GİRİŞ DURDURULDU" if d.get("durdur") else ""), 10.5,
           C["eksi"] if d.get("durdur") else C["soluk"])''')])

yama("pui.py", [(
    '''        for q, yuk in ((ust, True), (alt, False)):
            if q == nokta[-1]:
                continue''',
    '''        for q, yuk in ((ust, True), (alt, False)):
            if q == nokta[-1] or abs(q[0] - nokta[-1][0]) < 70 * S:      # son değer kutusuyla çakışmasın
                continue''')])
print("ok")
