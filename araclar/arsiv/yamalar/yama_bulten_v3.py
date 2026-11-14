"""2 Kas: bülten ve olay metinleri muhasebeyle (yatırılan / geri alınan / içeride / işlem toplamı); oda olayları Telegram'dan
çıkar (havuz sisteminde oda yok, gürültü). Spot satış olaylarına muhasebe anlık görüntüsü (veri.h) eklenir."""
from pathlib import Path


def yama(yol, eski, yeni, n=1):
    p = Path(yol)
    s = p.read_text(encoding="utf-8")
    assert s.count(eski) == n, (yol, eski[:60], s.count(eski))
    p.write_text(s.replace(eski, yeni), encoding="utf-8")


# ---- spot masa: satış olayına muhasebe
yama("etre2/spot/masa.py", '''            self.m.db.guncelle("pozisyon", p["id"], ek)
            t = self.m.kayit.get(p["trader_id"])
            veri = {''', '''            self.m.db.guncelle("pozisyon", p["id"], ek)
            t = self.m.kayit.get(p["trader_id"])
            pp = self.m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],))
            veri = {"h": MH.spot_islem(self.m, pp, su) if pp else None, ''')
yama("etre2/spot/masa.py", "from .. import kurallar as KR\n", "from .. import kurallar as KR\nfrom .. import muhasebe as MH\n")
yama("etre2/spot/masa.py", '''            "kaynak": s.get("kaynak"), "gercek": gercek, "ucret": ucret, "kira": kira})''',
     '''            "kaynak": s.get("kaynak"), "gercek": gercek, "ucret": ucret, "kira": kira,
            "kasa_pct": self.m.ayar.get("spot.kasa_pct"), "risk": (self.m.fiyat.token(mint) or {}).get("risk")})''')

# ---- bülten: spot satırları
B = "etre2/gorsel/bulten.py"
yama(B, '''    if tur == "acilis" and taraf == "spot":
        return {"renk": rk, "baslik": f"SPOT ALIM · {v.get('sembol')}", "sag": usd(v.get("usd")), "sag_renk": C["metin"],
                "satirlar": [f"{v.get('trader')} · trader {usd(v.get('trader_usd'))} aldı · gecikme {sayi(v.get('gecikme') or 0, 1)} sn"
                             + (" · deneme (yarım tutar)" if v.get("deneme") else ""),
                             f"giriş {_fiyat(v.get('fiyat'))} · trader {_fiyat(v.get('trader_fiyat'))} · bant "
                             f"{yuzde(v.get('bant_fark'), 2)} · kayma {yuzde(v.get('kayma'), 2)}",
                             f"{sayi(v.get('sol'), 4)} SOL · ücret {sayi(v.get('ucret') or 0, 5)} · kira {sayi(v.get('kira') or 0, 4)} (geri gelir) · {mod}"]}''',
     '''    if tur == "acilis" and taraf == "spot":
        etiket = [x for x in str(v.get("risk") or "").split(",") if x]
        return {"renk": rk, "baslik": f"SPOT ALIM · {v.get('sembol')}", "sag": f"yatırılan {usd(v.get('usd'))}", "sag_renk": C["metin"],
                "satirlar": [f"{sayi(v.get('sol'), 4)} SOL" + (f" · kasanın %{sayi(v.get('kasa_pct'), 0)}'i" if v.get("kasa_pct") else "")
                             + f" · {v.get('trader')} {usd(v.get('trader_usd'), ondalik=0)} aldı · gecikme {sayi(v.get('gecikme') or 0, 1)} sn",
                             f"giriş {_fiyat(v.get('fiyat'))} · trader {_fiyat(v.get('trader_fiyat'))} · bant "
                             f"{yuzde(v.get('bant_fark'), 2)} · kayma {yuzde(v.get('kayma'), 2)}",
                             f"ücret {sayi(v.get('ucret') or 0, 5)} SOL · kira {sayi(v.get('kira') or 0, 4)} SOL (kapanınca geri) · {mod}"
                             + (f" · etiket: {', '.join(etiket)}" if etiket else "")]}''')
yama(B, '''        if taraf == "spot":
            alt = (f"yatırılan {sayi(v.get('maliyet_sol') or 0, 4)} SOL → dönen {sayi(v.get('toplam_gelen') or 0, 4)} SOL"
                   f" + kira {sayi(v.get('kira') or 0, 4)} · {mod}")
            bas = f"SPOT SATIŞ · {v.get('sembol')}"''', '''        if taraf == "spot":
            h = v.get("h") or {}
            bas = f"SPOT KAPANDI · {v.get('sembol')}"
            if h:
                return {"renk": rk, "baslik": bas, "sag": f"{usd(p, True)}  {yuzde(v.get('sonuc'), 1)}", "sag_renk": _renk(p),
                        "satirlar": [f"yatırılan {usd(h.get('yatirilan_usd'))} → geri alınan {usd(h.get('geri_usd'))}"
                                     f" · ücret {sayi(h.get('ucret_sol') or 0, 4)} SOL · kira {sayi(h.get('kira_sol') or 0, 4)} SOL iade",
                                     f"işlem kârı {usd(h.get('kz_usd'), True)} ({sayi(h.get('kz_sol') or 0, 4, True)} SOL)"
                                     f" · son satış: {neden_tr(v.get('neden'))} · süre {sure(v.get('sure'))} · {v.get('trader')} · {mod}"]}
            alt = (f"yatırılan {sayi(v.get('maliyet_sol') or 0, 4)} SOL → dönen {sayi(v.get('toplam_gelen') or 0, 4)} SOL"
                   f" + kira {sayi(v.get('kira') or 0, 4)} · {mod}")''')
yama(B, '''        sag = usd(v.get("gelen_usd")) if taraf == "spot" else usd(v.get("parca_pnl"), True)
        return {"renk": rk, "baslik": f"{'SPOT' if taraf == 'spot' else 'KALDIRAÇ'} {b} · {v.get('sembol')}", "sag": sag,
                "sag_renk": C["arti"],''', '''        sag = usd(v.get("gelen_usd")) if taraf == "spot" else usd(v.get("parca_pnl"), True)
        h = v.get("h") or {}
        if taraf == "spot" and h:
            return {"renk": rk, "baslik": f"SPOT {b} · {v.get('sembol')}", "sag": f"{sag} geri alındı", "sag_renk": C["arti"],
                    "satirlar": [f"%{sayi((v.get('oran') or 0) * 100, 0)} satıldı · {neden_tr(n)} · fiyat {_fiyat(v.get('fiyat'))} · {mod}",
                                 f"yatırılan {usd(h.get('yatirilan_usd'))} · geri alınan {usd(h.get('geri_usd'))} · içeride "
                                 f"{usd(h.get('ic_usd'))} ({yuzde(h.get('ic_kz_pct'), 0)})",
                                 f"işlem toplamı {usd(h.get('kz_usd'), True)} ({yuzde(h.get('kz_pct'), 1)})"]}
        return {"renk": rk, "baslik": f"{'SPOT' if taraf == 'spot' else 'KALDIRAÇ'} {b} · {v.get('sembol')}", "sag": sag,
                "sag_renk": C["arti"],''')
yama(B, '''    if tur == "kadro":
        eski, yeni = v.get("eski"), v.get("yeni")''', '''    if tur == "kadro":
        return None                                       # 2 Kas: oda giriş/çıkışı Telegram'a gitmez (gürültü)
        eski, yeni = v.get("eski"), v.get("yeni")''')
yama(B, "ETRE V2 · İŞLEM BÜLTENİ", "ETRE · İŞLEM BÜLTENİ")
# ---- metin yedeği (görsel gönderilemezse)
M = "etre2/telegram/metin.py"
yama(M, '''def spot_kapanis(v: dict) -> str:
    p = v.get("pnl_usd") or 0
    return "\\n".join([''', '''def spot_kapanis(v: dict) -> str:
    p = v.get("pnl_usd") or 0
    h = v.get("h") or {}
    if h:
        return "\\n".join([
            f"<b>SPOT · KAPANDI</b> · {E(str(v.get('sembol')))} · {usd(p, True)} ({yuzde(v.get('sonuc'), 1)})",
            f"Yatırılan {usd(h.get('yatirilan_usd'))} → geri alınan {usd(h.get('geri_usd'))} · işlem kârı "
            f"{usd(h.get('kz_usd'), True)} ({sayi(h.get('kz_sol') or 0, 4, True)} SOL)",
            f"Son satış {neden_tr(v.get('neden'))} · süre {sure(v.get('sure'))} · kira iadesi {sayi(h.get('kira_sol') or 0, 4)} SOL · {_mod(v)}"])
    return "\\n".join([''')
yama(M, '''    if tur == "kadro":
        t = kayit.get''', '''    if tur == "kadro":
        return None                                       # 2 Kas: oda olayları Telegram'a gitmez
        t = kayit.get''')
# bot: kadro olay türü bültene alınmaz
yama("etre2/telegram/bot.py", 'TURLER = ("acilis", "kapanis", "kismi", "kadro", "cekim", "uyari", "karar", "ara", "sistem")',
     'TURLER = ("acilis", "kapanis", "kismi", "cekim", "uyari", "karar", "ara", "sistem")   # 2 Kas: kadro (oda) çıktı')
print("ok")
