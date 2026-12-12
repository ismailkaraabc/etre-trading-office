"""İŞLEM MUHASEBESİ — panel, Telegram kartı, bülten ve gün sonu aynı rakamları buradan alır (2 Kas, kullanıcı:
"ne kadar yatırdık, ne kadarını geri aldık, içeride ne kaldı ve o ne kadar kârda, işlem genelinde ne kadar kârdayız").

Spot işlem (birim SOL; $ karşılıkları o anın SOL fiyatıyla):
  yatırılan   = alım maliyeti (SOL) · $ = açılıştaki SOL fiyatıyla
  geri alınan = satışlardan gelen SOL · $ = HER SATIŞIN kendi anındaki SOL fiyatıyla (islem.fiyat × miktar)
  içeride     = kalan token × son fiyat (SOL ve $ şimdi)
  içerideki K/Z = içeride − kalan payın maliyeti
  ücret       = ağ + öncelik + bahşiş (alım ve satışlar)
  toplam K/Z  = geri alınan + içeride − yatırılan − ücret  (kapanmışta pozisyon.pnl ile birebir; kira hariç: kapanınca geri gelir)
  % = toplam K/Z / yatırılan (SOL bazında: SOL fiyatı oynasa da işlemin kendi başarısı)

Kasa: toplam $ değişim = işlem kârı (her işlemin SOL K/Z'si, kapanış/şimdiki SOL fiyatıyla $) + SOL fiyat etkisi (kalan fark:
kasadaki SOL'un fiyatı değiştikçe oluşan kazanç/kayıp; kira da buraya düşer, küçük).
Kaldıraç birimi USDC: K/Z zaten $ (teminat USDC)."""
from __future__ import annotations


def spot_islem(m, p: dict, su: float, satislar: list[dict] | None = None) -> dict:
    """p: pozisyon satırı (spot). su: şimdiki SOL $. satislar: bu pozisyonun 'satim' islem satırları (yoksa okunur)."""
    if (p.get("birim") or "SOL") == "USDC":
        su = 1.0        # v3: USDC pozisyonunda hesap birimi dolardır ('_sol' adlı alanlar USDC tutarıdır; kz_sol == kz_usd)
    if satislar is None:
        satislar = m.db.q("SELECT miktar, fiyat, tutar FROM islem WHERE pozisyon_id=? AND tur='satim'", (p["id"],))
    maliyet = p["maliyet"] or 0.0
    su_acilis = p["sol_usd_acilis"] or su
    gelen = p["gelen"] or 0.0
    gelen_usd = sum((s["fiyat"] or 0) * (s["miktar"] or 0) for s in satislar)
    if gelen and not gelen_usd:
        gelen_usd = gelen * su
    acik = p["durum"] == "acik"
    kalan = (p["kalan"] or 0.0) if acik else 0.0
    px = p["son_fiyat"] or p["giris_fiyat"] or 0.0
    ic_usd = kalan * px
    ic_sol = ic_usd / su if su else 0.0
    kalan_pay = kalan / p["miktar"] if p["miktar"] else 0.0
    ic_maliyet = maliyet * kalan_pay
    ucret = p["ucret"] or 0.0
    kz_sol = gelen + ic_sol - maliyet - ucret
    if not acik and p["pnl"] is not None:
        kz_sol = p["pnl"]
    su_kz = su if acik else (p["sol_usd_kapanis"] or su)
    return {
        "yatirilan_sol": maliyet, "yatirilan_usd": maliyet * su_acilis,
        "geri_sol": gelen, "geri_usd": gelen_usd,
        "ic_sol": ic_sol, "ic_usd": ic_usd, "ic_pay": kalan_pay,
        "ic_kz_sol": ic_sol - ic_maliyet, "ic_kz_pct": (ic_sol / ic_maliyet - 1) if ic_maliyet > 0 else None,
        "ucret_sol": ucret, "kira_sol": p["kira"] or 0.0,
        "kz_sol": kz_sol, "kz_usd": kz_sol * su_kz, "kz_pct": kz_sol / maliyet if maliyet else 0.0,
        # $ bazında (alım ve satışlar kendi SOL fiyatlarıyla): SOL'un o işlem süresince oynamasını da içerir
        "kz_usd_gercek": gelen_usd + ic_usd - maliyet * su_acilis - ucret * su,
        "birim": p.get("birim") or "SOL",
    }


def kal_islem(p: dict, gr: float, upnl: float) -> dict:
    """Kaldıraç (USDC): teminat yatırılan, kapanan kısımların geri dönen teminat+kârı geri alınan, açık kısım teminat+upnl."""
    teminat = p["maliyet"] or 0.0
    pay = (p["kalan"] or 0) / p["miktar"] if p["miktar"] else (1.0 if p["durum"] == "acik" else 0.0)
    acik = p["durum"] == "acik"
    ic = (teminat * pay + upnl) if acik else 0.0
    ucret = (p["ucret"] or 0) + (p["funding"] or 0)
    kz = gr + (upnl if acik else 0.0) - ucret
    if not acik and p["pnl"] is not None:
        kz = p["pnl"]
    return {"yatirilan_usd": teminat, "geri_usd": p["gelen"] or 0.0, "ic_usd": ic, "ic_kz_usd": upnl if acik else 0.0,
            "ucret_usd": ucret, "kz_usd": kz, "kz_pct": kz / teminat if teminat else 0.0}


def kasa_ayrimi(m, taraf: str = "spot") -> dict:
    """Spot kasanın $ değişimini işlem kârı ve SOL fiyat etkisi olarak ayırır (dönem = bu modun kasa hareketleri)."""
    k = m.kasa.ozet(taraf)
    su = k["sol_usd"] or 0
    gercek = 1 if k["mod"] == "gercek" else 0
    har = m.db.one("SELECT COALESCE(SUM(usd),0) u, COALESCE(SUM(sol),0) s FROM kasa_hareket WHERE taraf=? AND mod=?",
                   (taraf, k["mod"])) or {"u": 0, "s": 0}
    if taraf != "spot":
        return {"toplam_usd": k["toplam_usd"], "net_yatirilan_usd": har["u"], "degisim_usd": k["toplam_usd"] - har["u"],
                "islem_kari_usd": k["toplam_usd"] - har["u"], "sol_etkisi_usd": 0.0}
    kap = m.db.one("SELECT COALESCE(SUM(pnl * COALESCE(sol_usd_kapanis, ?)),0) u, COALESCE(SUM(pnl),0) s FROM pozisyon"
                   " WHERE taraf='spot' AND defter='ana' AND durum='kapali' AND gercek=?", (su, gercek)) or {"u": 0, "s": 0}
    acik_sol = 0.0
    for p in m.db.q("SELECT * FROM pozisyon WHERE taraf='spot' AND defter='ana' AND durum='acik' AND gercek=?", (gercek,)):
        acik_sol += spot_islem(m, p, su)["kz_sol"]
    islem_usd = (kap["u"] or 0) + acik_sol * su
    degisim = k["toplam_usd"] - (har["u"] or 0)
    # 17 Kas: gerçek modda nakit ZİNCİR bakiyesidir; defterin beklediği nakitten farkı (kapanan token hesabının kirası zincirde
    # kapatılana dek kilitli, gerçek pozisyona ait olmayan eski hesapların kira iadesi, deftere girmeyen gaz) SOL fiyat etkisine
    # karışıyordu. Ayrı kalem: 'zincir farkı'. Sim'de nakit defterin kendisi -> 0.
    fark_sol = 0.0
    if gercek:
        kapn = m.db.val("SELECT COALESCE(SUM(gelen - maliyet - ucret - funding),0) FROM pozisyon WHERE taraf='spot'"
                        " AND defter='ana' AND durum='kapali' AND gercek=1", (), 0) or 0.0
        acik = m.db.q("SELECT gelen, maliyet, ucret, kira FROM pozisyon WHERE taraf='spot' AND defter='ana' AND durum='acik'"
                      " AND gercek=1")
        defter_nakit = ((har["s"] or 0) + kapn + sum((p["gelen"] or 0) - (p["maliyet"] or 0) - (p["ucret"] or 0) for p in acik)
                        - sum(p["kira"] or 0 for p in acik))
        fark_sol = (k.get("nakit") or 0) - defter_nakit
        # 8 Ara (Neon bulgusu): SOL koruması USDC'deyken zincir nakdi park USDC'nin bugünkü SOL karşılığını içerir, defter çıkan SOL'ü
        # (s_out) bilir. Aradaki açık koruma sonucu 'zincir farkı (kira / gaz)' değildir: oradan çıkar; SOL fiyat etkisine düşer
        # (USDC'de beklemek SOL fiyatından kaçınmaktır). Gerçekleşince kasa_hareket 'koruma' olarak deftere girer.
        from .spot.koruma import koruma_durum
        kd = koruma_durum(m.db)
        if kd.get("durum") == "usdc" and su:
            fark_sol -= float(k.get("park_sol") or float(kd.get("u") or 0) / su) - float(kd.get("s_out") or 0)
    fark_usd = fark_sol * su
    return {"birim": k["birim"], "toplam_usd": k["toplam_usd"], "toplam_sol": k["toplam"], "net_yatirilan_usd": har["u"] or 0,
            "net_yatirilan_sol": har["s"] or 0, "degisim_usd": degisim, "degisim_sol": k["toplam"] - (har["s"] or 0),
            "islem_kari_usd": islem_usd, "islem_kari_sol": (kap["s"] or 0) + acik_sol,
            "zincir_farki_usd": fark_usd, "zincir_farki_sol": fark_sol,
            "sol_etkisi_usd": degisim - islem_usd - fark_usd,
            "sol_usd_bas": (har["u"] / har["s"]) if har["s"] else None, "sol_usd": su}
