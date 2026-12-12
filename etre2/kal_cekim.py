"""17 Kas (kullanıcı: "10.000'ı geçenleri kaldıraç için ayrı istediğim zaman ana cüzdana çekebilmek istiyorum"):
Hyperliquid kaldıraç kasasından ARBITRUM USDC çekimi (withdraw3) kullanıcının kayıtlı EVM adresine (anahtar.ana_cuzdan_evm).

Kurallar (spot çekimiyle aynı güvenlik):
* Talep yalnız panelden ya da Telegram /cek (yönetici) ile; tutar USD. 'fazla para' talebi her turda yeniden hesaplanır
  (kasa 10.000 $ tavanının altına inerse kalan çekilmez) ve kasada 2 pozisyonluk teminat bırakılır.
* Adres değişince gerçek çekim 12 saat bekler (meta ana_cuzdan_evm_degisti).
* Uçuşta/belirsiz kaldıraç emri varken gönderilmez. Kaynak tutar Hyperliquid'in 'withdrawable' değeridir (açık pozisyon
  teminatına dokunulmaz); Hyperliquid ücreti ~1 $ çekilen tutardan düşer.
* Kesin ret (HL {"status":"err"}) -> not + tek Telegram. Sonucu belirsiz yanıt (ağ / 5xx) -> talep 'belirsiz' olur ve ASLA yeniden
  gönderilmez (çift çekim yok); kullanıcı HL'den bakar.
* Kasa hareketi BURADA YAZILMAZ: Hyperliquid defteri (motor.kal_yatirma_tara, userNonFundingLedgerUpdates 'withdraw') çekimi
  ücretiyle birlikte 'cekim' olarak yazar; burada da yazılsa iki kez sayılırdı. Burada yalnız talep (cekim tablosu) güncellenir.
"""
from __future__ import annotations

import logging
import re
import time

log = logging.getLogger(__name__)

EVM = re.compile(r"^0x[0-9a-fA-F]{40}$")
MIN_USD = 5.0              # HL ücreti ~1 $; daha küçük çekim anlamsız
UCRET_USD = 1.0
BEKLE_SN = 12 * 3600


def gecerli_evm(a: str) -> bool:
    return bool(EVM.match((a or "").strip()))


def tampon_usd(m) -> float:
    """'fazla para' çekiminde kasada bırakılan: 2 pozisyonluk teminat (seçimli kopya boyu)."""
    k = m.kasa.ozet("kaldirac")
    tavan = m.kasa.tavan_usd()                         # 9 Ara: 0 = sınırsız (önce 'or 10000' 0'ı 10.000'e çeviriyordu)
    oran = float(m.ayar.get("kaldirac.secim_marj_oran") or 0.5)
    n = max(1, int(m.ayar.get("kaldirac.secim_maks_poz") or 10))
    return 2 * min(k["toplam_usd"] or 0, tavan) * oran / n


def _not(m, c: dict, metin: str, durum: str | None = None, olay_onem: int = 3):
    eski = c.get("notlar") or ""
    yeni = ("fazla para · " + metin) if eski.startswith("fazla para") else metin
    if eski != yeni:
        m.db.olay("cekim", f"Kaldıraç çekimi #{c['id']}: {metin}", taraf="kaldirac", onem=olay_onem)
    if durum:
        m.db.x("UPDATE cekim SET notlar=?, durum=?, son_ts=? WHERE id=?", (yeni, durum, time.time(), c["id"]))
    else:
        m.db.x("UPDATE cekim SET notlar=?, son_ts=? WHERE id=?", (yeni, time.time(), c["id"]))


async def isle(m, c: dict, simdi: float | None = None) -> str:
    """Tek gerçek kaldıraç çekim talebini bir adım ilerletir. Döner: 'gonderildi' | 'bekliyor' | 'tamam' | 'hata' | 'belirsiz'."""
    simdi = simdi or time.time()
    hedef = (m.ayar.get("anahtar.ana_cuzdan_evm") or "").strip()
    if not gecerli_evm(hedef):
        _not(m, c, "Arbitrum (EVM) ana cüzdan adresi tanımlı değil (panel > Finans)")
        return "hata"
    if simdi - float(m.db.meta("ana_cuzdan_evm_degisti") or 0) < BEKLE_SN:
        return "bekliyor"                             # adres yeni değişti: 12 sa güvenlik beklemesi
    if m.db.val("SELECT COUNT(*) FROM pozisyon WHERE taraf='kaldirac' AND defter='ana' AND gercek=1"
                " AND durum IN ('aciliyor','belirsiz')", (), 0):
        return "bekliyor"
    kalan = float(c["istenen_sol"] or 0) - float(c["gonderilen_sol"] or 0)      # kaldıraç talebinde tutar USD
    fazla = (c.get("notlar") or "").startswith("fazla para")
    tampon = 0.0
    if fazla:
        fz = float(m.kasa.ozet("kaldirac").get("fazla_usd") or 0)
        if fz < MIN_USD:
            m.db.x("UPDATE cekim SET durum='tamam', son_ts=?, notlar=? WHERE id=?",
                   (simdi, "fazla para: kasa tavanın altına indi, kalan kısım çekilmedi", c["id"]))
            return "tamam"
        kalan = min(kalan, fz)
        tampon = tampon_usd(m)
    try:
        st = await m.hl.durum(m.kal_cuzdan.adres)
        cekilebilir = float((st or {}).get("withdrawable") or 0)
    except Exception as e:  # noqa: BLE001
        log.info("kaldıraç çekimi: hesap okunamadı: %s", e)
        return "bekliyor"
    parca = round(min(kalan, cekilebilir - tampon), 2)
    if parca < MIN_USD:
        return "bekliyor"
    # 24 Kas (Neon denetimi S34/8): hesap okunurken (ağ beklemesi) durum değişmiş olabilir — o arada yeni bir gerçek emir uçuşa
    # geçtiyse çekilebilir tutar eskidir (emrin teminatı çekilebilirdi), talep başka bir yerden işlendiyse ikinci kez giderdi.
    # Okumadan SONRA yeniden bakılır; buradan gönderim kilidine kadar bekleme yok.
    c2 = m.db.one("SELECT durum FROM cekim WHERE id=?", (c["id"],))
    if not c2 or c2["durum"] not in ("bekliyor", "kismi"):
        return "bekliyor"
    if m.db.val("SELECT COUNT(*) FROM pozisyon WHERE taraf='kaldirac' AND defter='ana' AND gercek=1"
                " AND durum IN ('aciliyor','belirsiz')", (), 0):
        return "bekliyor"
    # 19 Kas (dış inceleme): gönderimden ÖNCE kilit. Önceden kayıt gönderimden sonra yazılıyordu; HL çekimi kabul edip süreç tam o
    # an kesilirse (gözetmen yeniden başlatması, elektrik) talep 'bekliyor' kalır, elle tutarlı talep ikinci kez giderdi.
    # 'gonderiliyor' talep bekleyen_cekimler'e girmez: kesintide kendiliğinden yeniden gönderilmez (HL defteri gerçeği yazar).
    onceki_durum = c.get("durum") or "bekliyor"
    m.db.x("UPDATE cekim SET durum='gonderiliyor', son_ts=? WHERE id=?", (simdi, c["id"]))
    try:
        await m.borsa.cek(hedef, parca)
    except RuntimeError as e:                         # Hyperliquid kesin reddetti: para çıkmadı -> kilit geri alınır
        m.db.x("UPDATE cekim SET durum=? WHERE id=?", (onceki_durum, c["id"]))
        _not(m, c, f"Hyperliquid reddetti: {str(e)[:160]}")
        return "hata"
    except Exception as e:  # noqa: BLE001  (ağ / 5xx: çekim gitmiş olabilir -> yeniden GÖNDERİLMEZ)
        _not(m, c, f"{parca:,.2f} $ çekiminin sonucu belirsiz ({type(e).__name__}); yeniden gönderilmeyecek — Hyperliquid'de "
                   "kontrol edin. Gittiyse kasa hareketi Hyperliquid defterinden yazılır.", durum="belirsiz")
        return "belirsiz"
    top = float(c["gonderilen_sol"] or 0) + parca
    # 19 Kas: 'fazla' talebi ilk parçada koşulsuz tamam sayılıyordu; çekilebilir tutar tampon yüzünden kısıtlıysa kalan fazla
    # hiç çekilmezdi. Artık fazla da kalan tutar (o anki fazla) karşılandıysa tamam; değilse kısmi, sonraki turda yeniden hesaplanır.
    durum = "tamam" if top >= float(c["istenen_sol"] or 0) - 0.01 or (fazla and parca >= kalan - 0.01) else "kismi"
    m.db.x("UPDATE cekim SET gonderilen_sol=?, durum=?, son_ts=? WHERE id=?", (top, durum, simdi, c["id"]))
    m.db.meta_yaz("kal_cekim_son_ts", simdi)
    m.db.olay("cekim", f"kaldıraç: {parca:,.2f} $ USDC Arbitrum adresine çekildi ({hedef[:6]}…{hedef[-4:]}; Hyperliquid ücreti "
                       f"~{UCRET_USD:.0f} $, varış ~5 dk)", taraf="kaldirac", onem=3,
              veri={"usd": parca, "talep": c["id"], "hedef": hedef})
    return "gonderildi"
