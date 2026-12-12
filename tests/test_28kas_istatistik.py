"""28 Kas: araclar/istatistik.py (şans/beceri istatistikleri) + etre2/hl/borsa.py imzasının RESMÎ Hyperliquid SDK ile karşılaştırması.

 1. PSR / DSR / en kısa geçmiş / Šidák / Benjamini–Hochberg: bilinen sınır durumlar ve tek yönlülük.
 2. Seçim yanlılığı: 200 becerisiz adayın en iyisi PSR'de 'iyi' görünür ama DSR'de geçemez (aracın var oluş nedeni).
 3. Resmî SDK kuruluysa (araç ortamı .venv-arac): tel() == float_to_wire, eylem_hash == action_hash, l1_imza ve kullanici_imza
    resmî imzalarla BİREBİR aynı (tek kullanımlık rastgele anahtar; ağ yok). SDK yoksa bu bölüm atlanır (motor ortamı).
"""
from __future__ import annotations

import random
import sys
from pathlib import Path
from statistics import pvariance

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "araclar"))

import istatistik as IS  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


def istatistik():
    rnd = random.Random(7)
    sifir = [rnd.gauss(0, 0.05) for _ in range(400)]
    iyi = [rnd.gauss(0.02, 0.05) for _ in range(400)]
    ok(abs(IS.sharpe([1, 2, 3, 4, 5]) - 3 / (2.5 ** 0.5)) < 1e-9, "sharpe: ortalama / örneklem sapması")
    ok(IS.sharpe([1]) == 0 and IS.sharpe([2, 2, 2]) == 0, "sharpe: tek değer ve sıfır oynaklık 0")
    ok(0.05 < IS.psr(sifir) < 0.95, "becerisiz dizi: PSR kararsız bölgede")
    ok(IS.psr(iyi) > 0.99, "ortalaması açıkça artı dizi: PSR ~1")
    ok(IS.psr([-x for x in iyi]) < 0.01, "ortalaması açıkça eksi dizi: PSR ~0")
    ok(IS.psr(iyi, 0.2) < IS.psr(iyi, 0.0), "eşik yükseldikçe PSR düşer")
    ok(IS.psr([0.1, 0.2]) == 0.5, "üçten az gözlem: bilgi yok (0,5)")
    ok(IS.beklenen_en_iyi_sr(1, 0.1) == 0 and IS.beklenen_en_iyi_sr(50, 0) == 0, "tek aday ya da sıfır varyans: şans beklentisi 0")
    ok(IS.beklenen_en_iyi_sr(1000, 0.1) > IS.beklenen_en_iyi_sr(10, 0.1) > 0, "aday çoğaldıkça şans eseri en iyi SR büyür")
    ok(abs(IS.beklenen_en_iyi_sr(100, 0.04) / IS.beklenen_en_iyi_sr(100, 0.01) - 2) < 1e-9, "şans beklentisi SR sapmasıyla orantılı")
    ok(IS.dsr(iyi, 500, 0.01) < IS.psr(iyi), "DSR, PSR'den küçük (seçim cezası)")
    ok(IS.en_kisa_gecmis(sifir, 5.0) == float("inf"), "SR eşiğin altındaysa gereken geçmiş sonsuz")
    g = IS.en_kisa_gecmis(iyi)
    ok(3 < g < len(iyi), "güçlü dizide gereken geçmiş eldeki veriden kısa")
    ok(IS.en_kisa_gecmis(iyi, 0.1) > g, "eşik yükseldikçe gereken geçmiş uzar")
    ok(abs(IS.sidak(0.01, 1) - 0.01) < 1e-12 and 0.63 < IS.sidak(0.01, 100) < 0.64, "Šidák: 100 denemede p 0,01 -> 0,63")
    ok(IS.bh_gecen([0.001, 0.002, 0.5, 0.8, 0.9], 0.10) == 2, "Benjamini–Hochberg: iki gerçek, üç gürültü")
    ok(IS.bh_gecen([0.5, 0.6, 0.9], 0.10) == 0, "Benjamini–Hochberg: hepsi gürültü")
    # seçim yanlılığı: hiçbirinin becerisi yok, en iyisi seçiliyor
    adaylar = [[rnd.gauss(0, 0.04) for _ in range(15)] for _ in range(200)]
    srs = [IS.sharpe(a) for a in adaylar]
    en_iyi = adaylar[max(range(200), key=lambda i: srs[i])]
    ok(IS.psr(en_iyi) > 0.95, "200 becerisiz adayın en iyisi tek başına bakınca 'kanıtlı' görünür (tuzak)")
    ok(IS.dsr(en_iyi, 200, pvariance(srs)) < 0.95, "aynı aday seçim düzeltmesiyle geçemez")
    ok(IS.bh_gecen([1 - IS.psr(a) for a in adaylar], 0.10) <= 3, "becerisiz 200 adayda yanlış keşif sınırlı")


def hl_sdk():
    try:
        from eth_account import Account
        from hyperliquid.utils import signing as SG
    except ImportError:
        print("resmî Hyperliquid SDK kurulu değil: imza karşılaştırması atlandı (araç ortamıyla çalıştır: .venv-arac)")
        return
    from etre2.hl import borsa as B
    rnd = random.Random(11)
    for x in (0.0, 1.0, 0.5, 123.456, 0.00012345, 98765.4321, 1e-8, 42.10000000, 0.07051, 3.3, 1234567.0):
        ok(B.tel(x) == SG.float_to_wire(x), f"tel({x}) == float_to_wire")
    hesap = Account.from_key(bytes(rnd.getrandbits(8) for _ in range(32)))      # tek kullanımlık deneme anahtarı
    eylemler = [
        {"type": "order", "orders": [{"a": 5, "b": True, "p": B.tel(101.25), "s": B.tel(0.37), "r": False, "t": {"limit": {"tif": "Ioc"}}}], "grouping": "na"},
        {"type": "order", "orders": [{"a": 142, "b": False, "p": B.tel(0.07051), "s": B.tel(1250.0), "r": True, "t": {"limit": {"tif": "Ioc"}}}], "grouping": "na"},
        {"type": "updateLeverage", "asset": 12, "isCross": False, "leverage": 2},
        {"type": "updateLeverage", "asset": 0, "isCross": True, "leverage": 20},
    ]
    for i, e in enumerate(eylemler):
        nonce = 1_795_000_000_000 + i * 977
        ok(B.eylem_hash(e, nonce) == SG.action_hash(e, None, nonce, None), f"eylem_hash == action_hash ({e['type']} #{i})")
        bizim, resmi = B.l1_imza(hesap, e, nonce), SG.sign_l1_action(hesap, e, None, nonce, None, True)
        ok(bizim == resmi, f"l1_imza resmî imzayla aynı ({e['type']} #{i})")
    # sıra duyarlılığı: alan sırası değişirse hash değişir (msgpack sıralı) -> SDK'nın emir tel sırası bizimkiyle aynı olmalı
    from hyperliquid.utils.signing import order_request_to_order_wire, order_wires_to_order_action
    tel_sdk = order_request_to_order_wire({"coin": "X", "is_buy": True, "sz": 0.37, "limit_px": 101.25, "order_type": {"limit": {"tif": "Ioc"}},
                                           "reduce_only": False}, 5)
    ok(order_wires_to_order_action([tel_sdk]) == eylemler[0], "emir eylemi SDK'nın ürettiğiyle alan sırası dahil aynı")
    # kullanıcı imzalı eylemler: çekim ve sınıf aktarımı
    n = 1_795_000_123_456
    e1, i1 = B.kullanici_imza(hesap, {"type": "withdraw3", "destination": "0x000000000000000000000000000000000000dEaD", "amount": B.tel(12.5), "time": n},
                              [{"name": "hyperliquidChain", "type": "string"}, {"name": "destination", "type": "string"},
                               {"name": "amount", "type": "string"}, {"name": "time", "type": "uint64"}], "HyperliquidTransaction:Withdraw")
    # SDK kullanıcı imzalarında signatureChainId'yi 0x66eee yazar; alan serbesttir ("can be any chain"), biz Arbitrum'u (0xa4b1)
    # yazıyoruz. Karşılaştırma: aynı zincir kimliğiyle SDK'nın yük kurucusu + imzalayıcısı bizimkiyle aynı imzayı vermeli.
    def resmi(eylem, tipler, ana_tip):
        e = {**eylem, "signatureChainId": "0xa4b1", "hyperliquidChain": "Mainnet"}
        return e, SG.sign_inner(hesap, SG.user_signed_payload(ana_tip, tipler, e))
    T1 = [{"name": "hyperliquidChain", "type": "string"}, {"name": "destination", "type": "string"},
          {"name": "amount", "type": "string"}, {"name": "time", "type": "uint64"}]
    r1, s1 = resmi({"type": "withdraw3", "destination": "0x000000000000000000000000000000000000dEaD", "amount": B.tel(12.5), "time": n},
                   T1, "HyperliquidTransaction:Withdraw")
    ok(i1 == s1, "çekim (withdraw3) imzası SDK imzalayıcısıyla aynı")
    ok(e1 == r1, "çekim eylemi SDK'nın tamamladığı alanlarla aynı (signatureChainId, hyperliquidChain)")
    ok(T1 == SG.WITHDRAW_SIGN_TYPES, "çekim alan tipleri SDK'nın tanımıyla aynı")
    e2, i2 = B.kullanici_imza(hesap, {"type": "usdClassTransfer", "amount": B.tel(25.0), "toPerp": True, "nonce": n},
                              [{"name": "hyperliquidChain", "type": "string"}, {"name": "amount", "type": "string"},
                               {"name": "toPerp", "type": "bool"}, {"name": "nonce", "type": "uint64"}], "HyperliquidTransaction:UsdClassTransfer")
    T2 = [{"name": "hyperliquidChain", "type": "string"}, {"name": "amount", "type": "string"},
          {"name": "toPerp", "type": "bool"}, {"name": "nonce", "type": "uint64"}]
    r2, s2 = resmi({"type": "usdClassTransfer", "amount": B.tel(25.0), "toPerp": True, "nonce": n}, T2, "HyperliquidTransaction:UsdClassTransfer")
    ok(i2 == s2, "sınıf aktarımı (usdClassTransfer) imzası SDK imzalayıcısıyla aynı")
    ok(e2 == r2, "sınıf aktarımı eylemi SDK'nınkiyle aynı")
    ok(T2 == SG.USD_CLASS_TRANSFER_SIGN_TYPES, "sınıf aktarımı alan tipleri SDK'nın tanımıyla aynı")

istatistik()
hl_sdk()
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
