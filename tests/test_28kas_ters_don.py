"""28 Kas: TERS SİNYALDE DÖNÜŞ (kaldirac/masa.py _ters_don) — aynı coinde ters yönde açık pozisyon varken seçim ortalaması açıkça
daha yüksek bir trader sinyal verirse pozisyon kapatılır, yeni yönde açılır. Ağ yok.

 1. Daha iyi trader ters yönde: eski pozisyon 'ters_sinyal' ile kapanır, yeni yönde açılır, olay yazılır.
 2. Daha iyi OLMAYAN trader (fark eşiğin altında) ya da AYNI yön: eskisi gibi 'acik_var', pozisyon durur.
 3. Zincirleme dönüş sınırlı: dönen pozisyonu eski (daha düşük) trader geri döndüremez.
 4. kaldirac.ters_don kapalıyken hiç dönülmez; aynı trader'ın kendi ters sinyali bu yoldan dönmez.
 5. Eski trader seçimden düşmüşse (ortalaması bilinmiyor) seçili trader'ın ters sinyali döndürür.
 6. Yeni sinyal giriş süzgecine takılıyorsa (küçük işlem) pozisyon KAPATILMAZ.
"""
from __future__ import annotations

import asyncio
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_28kas_kal_cep as T  # noqa: E402  (kurulum sınıfları; içe aktarırken kendi testlerini koşar ve çıkar -> aşağıda korunur)

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


async def kos():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = T.M(td)
        m.db.ekle("kasa_hareket", dict(ts=time.time(), taraf="kaldirac", tur="yatirma", sol=20.0, usd=2000.0, mod="sim"))
        m.ayar.ayarla({"kaldirac.secim_ana": True, "kaldirac.trader_kopya": False, "kaldirac.trader_maks_poz": 0, "kaldirac.patlama_n": 99,
                       "boyut.trader_maks_oran": 1.0, "kaldirac.secim_min_trader_usd": 0.0, "kaldirac.secim_min_hesap_usd": 0.0,
                       "kaldirac.secim_maks_poz": 10, "kaldirac.secim_net": 8, "kaldirac.maks_marj_oran": 0.0, "kal_cep.aktif": False,
                       "kaldirac.ters_don": True, "kaldirac.ters_don_fark": 0.005, "kaldirac.secim_min_ort": 0.01}, "test")
        for a in ("0xaaa", "0xbbb", "0xccc"):
            m.kayit.ekle("kaldirac", a, a[-3:], None, "hl")
        ta, tb, tc = sorted(m.kayit.liste("kaldirac"), key=lambda t: t["kimlik"])
        S, A = m.kal_secim, m.kal_masa
        S.secilen, S.bant, S.coinler = {"0xaaa", "0xbbb", "0xccc"}, set(), {f"C{i}" for i in range(10)}
        S._ort = {"0xaaa": 0.020, "0xbbb": 0.040, "0xccc": 0.022}
        say = [0]

        def sinyal(t):
            say[0] += 1
            return m.db.ekle("sinyal", dict(uid=f"t{say[0]}", taraf="kaldirac", trader_id=t["id"], ts=time.time(), alinan_ts=time.time(),
                                            yon="buy", varlik="X", sembol="X", usd=1.0))

        def neden(sid):
            return (m.db.one("SELECT karar_neden FROM sinyal WHERE id=?", (sid,)) or {}).get("karar_neden")

        def poz(coin):
            return [p for p in A.acik() if p["varlik"] == coin]

        # 1. daha iyi trader ters yönde
        await A.olay(T.olay("C1", "short"), ta, sinyal(ta))
        p0 = poz("C1")
        ok(len(p0) == 1 and p0[0]["yon"] == "short", "kurulum: a trader'ı C1 short açtı")
        sid = sinyal(tb)
        await A.olay(T.olay("C1", "long"), tb, sid)
        p1 = poz("C1")
        eski = m.db.one("SELECT durum, cikis_neden FROM pozisyon WHERE id=?", (p0[0]["id"],))
        ok(eski["durum"] == "kapali" and eski["cikis_neden"] == "ters_sinyal", f"daha iyi trader ters yönde: eski pozisyon ters_sinyal ile kapandı ({dict(eski)})")
        ok(len(p1) == 1 and p1[0]["yon"] == "long" and p1[0]["trader_id"] == tb["id"], "yeni yönde (long) b trader'ı adına açıldı")
        ok(m.db.val("SELECT COUNT(*) FROM olay WHERE metin LIKE '%ters sinyal daha iyi trader%'", (), 0) == 1, "dönüş olayı yazıldı")
        # 3. zincirleme: daha düşük trader geri döndüremez
        sid = sinyal(ta)
        await A.olay(T.olay("C1", "short"), ta, sid)
        ok(neden(sid) == "acik_var" and poz("C1")[0]["yon"] == "long", f"daha düşük trader geri döndüremez ({neden(sid)})")
        # 2. fark eşiğin altında (c 0,022 vs a 0,020 -> 0,002 < 0,005)
        await A.olay(T.olay("C2", "long"), ta, sinyal(ta))
        sid = sinyal(tc)
        await A.olay(T.olay("C2", "short"), tc, sid)
        ok(neden(sid) == "acik_var" and poz("C2")[0]["yon"] == "long", f"fark eşiğin altında: dönülmez ({neden(sid)})")
        # aynı yön: daha iyi trader olsa da dönülmez / ikinci pozisyon açılmaz
        sid = sinyal(tb)
        await A.olay(T.olay("C2", "long"), tb, sid)
        ok(neden(sid) == "acik_var" and len(poz("C2")) == 1 and poz("C2")[0]["trader_id"] == ta["id"], "aynı yön: eskisi gibi acik_var")
        # 4. ayar kapalı
        m.ayar.ayarla({"kaldirac.ters_don": False}, "test")
        sid = sinyal(tb)
        await A.olay(T.olay("C2", "short"), tb, sid)
        ok(neden(sid) == "acik_var" and poz("C2")[0]["yon"] == "long", "ters_don kapalı: dönülmez")
        m.ayar.ayarla({"kaldirac.ters_don": True}, "test")
        # 6. yeni sinyal süzgece takılıyor -> pozisyon kapatılmaz
        m.ayar.ayarla({"kaldirac.secim_min_trader_usd": 10_000.0}, "test")
        sid = sinyal(tb)
        await A.olay(T.olay("C2", "short"), tb, sid)
        ok(neden(sid) == "kucuk_islem" and poz("C2")[0]["yon"] == "long", f"yeni sinyal süzgece takılırsa eski pozisyon kapatılmaz ({neden(sid)})")
        m.ayar.ayarla({"kaldirac.secim_min_trader_usd": 0.0}, "test")
        # 5. eski trader seçimden düşmüş
        del S._ort["0xaaa"]
        sid = sinyal(tc)
        await A.olay(T.olay("C2", "short"), tc, sid)
        p2 = poz("C2")
        ok(len(p2) == 1 and p2[0]["yon"] == "short" and p2[0]["trader_id"] == tc["id"], f"eski trader seçimden düşmüş: seçili trader döndürür ({neden(sid)})")
        # seçim ortalaması bilinmeyen (seçili olmayan yolla gelmiş) trader döndüremez
        del S._ort["0xccc"]
        S._ort["0xaaa"] = 0.02
        await A.olay(T.olay("C3", "long"), ta, sinyal(ta))
        sid = sinyal(tc)
        await A.olay(T.olay("C3", "short"), tc, sid)
        ok(neden(sid) == "acik_var" and poz("C3")[0]["yon"] == "long", "ortalaması bilinmeyen trader döndüremez")
        m.db.kapat()


def aktif_cikis():
    """28 Kas: seçimli kopyada aktif çıkış (kurallar.kaldirac_aktif) — gölgedeki 'ana' kolunun eşikleri kendi kaldıracımıza ölçeklenir."""
    from etre2 import kurallar as KR
    from etre2.kurallar import Durum, KaldiracKural
    K = KaldiracKural(stop=0.30, ana_r=1.0, zirve_kur=0.40, zirve_dusus=0.45, sureli_stop=((12.0, 0.25), (24.0, 0.15), (48.0, 0.05)),
                      sureli_kar=((24.0, 0.10), (48.0, 0.05)), maks_saat=168)
    Ka = KR.kaldirac_aktif(K, 2, 5)                 # biz 2x, gölge 5x -> f = 0,4
    ok(abs(Ka.stop - 0.12) < 1e-9 and abs(Ka.zirve_kur - 0.16) < 1e-9, "eşikler f = 2/5 ile ölçeklenir (stop %12 teminat = %6 fiyat)")
    ok(all(abs(x[1] - y) < 1e-9 for x, y in zip(Ka.sureli_kar, (0.04, 0.02))) and abs(Ka.sureli_stop[0][1] - 0.10) < 1e-9, "süreli kâr / stop ölçeklenir")
    ok(Ka.ana_r == float("inf") and Ka.maks_saat == 168 and Ka.ayna, "kısmi ana para kapalı, süre sınırı 168 sa, ayna açık")
    ok(KR.kaldirac_aktif(K, 2, 2).stop == 0.30 and KR.kaldirac_aktif(K, 2, None).stop == 0.30, "gölge kaldıracı bizimkiyle aynı / bilinmiyor: ölçek 1")

    def adim(r, saat, zirve=0.0):
        return [x[0] for x in KR.kaldirac_adim(Durum(kalan=1.0, gelen=0.0, ana=False, zirve=zirve), r, saat, Ka)]
    ok(adim(-0.13, 1) == ["stop"], "fiyat −%6,5 (teminat −%13): stop")
    ok(adim(-0.05, 1) == [], "fiyat −%2,5: ilk saatlerde tutulur")
    ok(adim(-0.11, 13) == ["sureli_stop"] and adim(-0.07, 25) == ["sureli_stop"] and adim(-0.03, 49) == ["sureli_stop"], "süreli stop: 12 sa / 24 sa / 48 sa eşikleri")
    ok(adim(0.05, 25) == ["sureli_kar"] and adim(0.03, 25) == [] and adim(0.03, 49) == ["sureli_kar"], "süreli kâr: 24 sa'te +%2 fiyat, 48 sa'te +%1")
    ok(adim(0.10, 5, zirve=0.20) == ["zirve"], "zirve +%20 teminat görüldükten sonra %45 geri verince çıkış")
    ok(adim(0.10, 5, zirve=0.12) == [], "zirve eşiğe (%16) ulaşmadıysa zirve kuralı çalışmaz")
    ok(adim(0.9, 2) == [], "büyük kârda kısmi satış yok (trader'ı ve zirve kuralını bekler)")
    ok(adim(0.0, 169) == ["maks_sure"] and adim(0.0, 100) == [], "48 sa sınırı yok; 168 sa'te kapanır")


async def buyuk_hesap():
    """28 Kas: dilime özel boy — büyük hesaplı trader'ın (≥ kaldirac.buyuk_hesap_usd) işlemi yarım boyla açılır."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = T.M(td)
        m.db.ekle("kasa_hareket", dict(ts=time.time(), taraf="kaldirac", tur="yatirma", sol=20.0, usd=2000.0, mod="sim"))
        m.ayar.ayarla({"kaldirac.secim_ana": True, "kaldirac.trader_kopya": False, "kaldirac.trader_maks_poz": 0, "kaldirac.patlama_n": 99,
                       "boyut.trader_maks_oran": 1.0, "kaldirac.secim_min_trader_usd": 0.0, "kaldirac.secim_min_hesap_usd": 0.0, "kaldirac.secim_maks_inanc": 0.0,
                       "kaldirac.secim_maks_poz": 10, "kaldirac.secim_net": 8, "kaldirac.maks_marj_oran": 0.0, "kal_cep.aktif": False,
                       "kaldirac.buyuk_hesap_usd": 100000.0, "kaldirac.buyuk_hesap_kat": 0.5}, "test")
        m.kayit.ekle("kaldirac", "0xaaa", "a", None, "hl")
        ta = m.kayit.liste("kaldirac")[0]
        S, A = m.kal_secim, m.kal_masa
        S.secilen, S.bant, S.coinler = {"0xaaa"}, set(), {f"C{i}" for i in range(10)}
        say = [0]

        async def ac(coin, hesap):
            say[0] += 1
            sid = m.db.ekle("sinyal", dict(uid=f"h{say[0]}", taraf="kaldirac", trader_id=ta["id"], ts=time.time(), alinan_ts=time.time(),
                                           yon="buy", varlik="X", sembol="X", usd=1.0))
            await A.olay({**T.olay(coin, "long"), "hesap": hesap}, ta, sid)
            return next((p for p in A.acik() if p["varlik"] == coin), None)
        p1 = await ac("C1", 20_000.0)
        p2 = await ac("C2", 250_000.0)
        p3 = await ac("C3", None)
        ok(p1 and p2 and p3, "üç pozisyon da açıldı")
        ok(p1 and p2 and abs(p2["maliyet"] / p1["maliyet"] - 0.5) < 0.03, f"büyük hesap (250 bin $): yarım teminat ({p2 and p2['maliyet']} / {p1 and p1['maliyet']})")
        ok(p1 and p3 and abs(p3["maliyet"] / p1["maliyet"] - 1.0) < 0.03, "hesabı bilinmeyen trader: tam boy")
        m.ayar.ayarla({"kaldirac.buyuk_hesap_usd": 0.0}, "test")
        p4 = await ac("C4", 250_000.0)
        ok(p1 and p4 and abs(p4["maliyet"] / p1["maliyet"] - 1.0) < 0.03, "ayar 0: büyük hesap kuralı kapalı, tam boy")
        # 30 Kas: 10x üstü kaldıraçla açan trader'ın işlemi kopyalanmaz
        m.ayar.ayarla({"kaldirac.secim_maks_trader_kaldirac": 10.0}, "test")

        async def ack(coin, kal):
            say[0] += 1
            sid = m.db.ekle("sinyal", dict(uid=f"k{say[0]}", taraf="kaldirac", trader_id=ta["id"], ts=time.time(), alinan_ts=time.time(),
                                           yon="buy", varlik="X", sembol="X", usd=1.0))
            await A.olay({**T.olay(coin, "long"), "kaldirac": kal}, ta, sid)
            return next((p for p in A.acik() if p["varlik"] == coin), None), m.db.one("SELECT karar_neden FROM sinyal WHERE id=?", (sid,))
        p5, r5 = await ack("C5", 20.0)
        ok(p5 is None and r5["karar_neden"] == "yuksek_kaldirac", f"trader 20x: kopyalanmaz ({r5})")
        p6, r6 = await ack("C6", 10.0)
        ok(p6 is not None, f"trader 10x: kopyalanır ({r6})")
        m.ayar.ayarla({"kaldirac.secim_maks_trader_kaldirac": 0.0}, "test")
        p7, r7 = await ack("C7", 25.0)
        ok(p7 is not None, f"ayar 0: kural kapalı ({r7})")
        m.db.kapat()


def kosucu_kilit():
    """28 Kas: koşucu cebinde 2x'in altında kâr kilidi (kurallar.KOSUCU_KILIT) — erken satış yok, yalnız taban yükselir."""
    from etre2 import kurallar as KR
    from etre2.kurallar import Durum, SpotKural
    K0 = SpotKural(stop=0.40, ana_x=1.5, zirve_dusus=0.30, zirve_kur=1.2, sureli_stop=(), sureli_kar=(), maks_saat=48)
    ok(KR.spot_kural_cep(K0, "kosucu") is K0, "29 Kas: 2x kuralı kapalıyken koşucu cebi çekirdek kuralı kullanır (kilit yok)")
    from dataclasses import replace as _rp
    K0 = _rp(K0, kosucu_2x=True)
    Kk = KR.spot_kural_cep(K0, "kosucu")
    ok(Kk.kilit == ((1.3, 1.10), (1.6, 1.25)) and K0.kilit == () and KR.spot_kural_cep(K0, None).kilit == (), "kilit yalnız koşucu cebinde")

    def yol(xs, K=Kk):
        D = Durum()
        out = []
        for x in xs:
            out += [(t, round(px, 2)) for t, _, px in KR.spot_adim(D, x, 1.0, K)]
        return out
    ok(yol([1.1, 1.25, 1.05, 0.9]) == [] and yol([1.29, 1.05]) == [], "zirve 1,3x'i görmediyse kilit yok (stop 0,60'a kadar tutulur)")
    ok(yol([1.2, 1.42, 1.15]) == [], "zirve 1,42x, fiyat 1,15x: tabanın (1,10x) üstünde, tutulur")
    ok(yol([1.2, 1.42, 1.15, 1.09]) == [("kar_kilidi", 1.09)], "zirve 1,42x sonrası 1,10x'in altına inince tamamı satılır (+%9 korunur)")
    ok(yol([1.64, 1.36]) == [], "zirve 1,64x, fiyat 1,36x: taban 1,25x, tutulur")
    ok(yol([1.64, 1.36, 1.24]) == [("kar_kilidi", 1.24)], "zirve 1,64x sonrası 1,25x'in altı: satılır (+%24 korunur)")
    ok(yol([1.3, 1.9, 2.05])[0][0] == "ana_para", "2x'e ulaşırsa kilit satmaz, ana para alınır")
    ok(all(t != "kar_kilidi" for t, _ in yol([1.7, 2.1, 1.2])), "ana para alındıktan sonra kilit devre dışı (zirveden düşüş kuralı sürer)")
    ok(yol([0.59]) == [("stop", 0.59)], "stop aynen çalışır")
    ok(all(t != "kar_kilidi" for t, _ in yol([1.4, 1.02], K0)) and yol([1.4, 1.02], K0) == [], "çekirdek kuralda kilit yok")


asyncio.run(kos())
aktif_cikis()
asyncio.run(buyuk_hesap())
kosucu_kilit()
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
