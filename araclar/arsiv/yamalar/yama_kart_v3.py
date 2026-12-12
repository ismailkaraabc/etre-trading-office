"""2 Kas: kart.py _blok yeniden — muhasebe sütunları (yatırılan / geri alınan / içeride / içerideki K/Z / toplam K/Z),
kasa ayrımı (işlem kârı + SOL fiyat etkisi), oda hücresi yerine kopya kuralı. Kaldıraç birimi USDC."""
from pathlib import Path

p = Path("etre2/gorsel/kart.py")
s = p.read_text(encoding="utf-8")
a, b = s.index("def _blok("), s.index("def _gun_sonu(")
YENI = Path("araclar/yama_kart_v3_blok.txt").read_text(encoding="utf-8")
s = s[:a] + YENI + s[b:]
s = s.replace("""# tablo sütunlarının SAĞ kenarları (blok içi x'e göre): ana para · değer · K/Z $ · %
SUT_ACIK = (IC - 196, IC - 132, IC - 58, IC)
SUT_KAPALI = (IC - 132, IC - 58, IC)""", """# tablo sütunlarının SAĞ kenarları (blok içi x'e göre)
# açık: yatırılan · geri alınan · içeride · içerideki K/Z · toplam K/Z · %   |   kapanan: yatırılan · geri alınan · K/Z · %
SUT_ACIK = (IC - 316, IC - 252, IC - 188, IC - 126, IC - 44, IC)
SUT_KAPALI = (IC - 188, IC - 120, IC - 50, IC)""")
s = s.replace('("ana para", "K/Z $", "%"), C["soluk"])', '("yatırılan", "geri alınan", "K/Z", "%"), C["soluk"])')
s = s.replace("""            for sx, deger, rk in ((SUT_KAPALI[0], usd(c.get("maliyet_usd")), C["metin"]),
                                  (SUT_KAPALI[1], usd(c["pnl_usd"], True), renk_isaret(c["pnl_usd"])),
                                  (SUT_KAPALI[2], yuzde(c["sonuc"], 1), renk_isaret(c["sonuc"]))):""", """            geri = (c.get("h") or {}).get("geri_usd")
            if geri is None:
                geri = (c.get("maliyet_usd") or 0) + (c.get("pnl_usd") or 0)
            for sx, deger, rk in ((SUT_KAPALI[0], usd(c.get("maliyet_usd")), C["metin"]),
                                  (SUT_KAPALI[1], usd(geri), C["metin"]),
                                  (SUT_KAPALI[2], usd(c["pnl_usd"], True), renk_isaret(c["pnl_usd"])),
                                  (SUT_KAPALI[3], yuzde(c["sonuc"], 1), renk_isaret(c["sonuc"]))):""")
s = s.replace('"her 5 dakikada bir · tutarlar dolar, SOL karşılığıyla"', '"her 5 dakikada bir · $ önce, SOL karşılığı yanında"')
s = s.replace('(veri["kaldirac"], "KALDIRAÇ", "Hyperliquid perps"', '(veri["kaldirac"], "KALDIRAÇ", "Hyperliquid · USDC"')
s = s.replace('(veri["spot"], "SPOT", "meme token · Solana"', '(veri["spot"], "SPOT", "büyük alım kopyası · Solana"')
p.write_text(s, encoding="utf-8")
print("ok")
