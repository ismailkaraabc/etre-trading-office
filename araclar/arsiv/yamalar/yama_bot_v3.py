"""2 Kas: Telegram sadeleşmesi — komutlar (oda/aday/gay/uzun/ajanlar/konsey çıktı), Mete-Cüneyt-Cem sahneleri kalktı,
/spot /kaldirac /kasa metinleri muhasebeyle (yatırılan / geri alınan / içeride / toplam; kasa: işlem kârı + SOL etkisi)."""
from pathlib import Path

P = Path("etre2/telegram/bot.py")
s = P.read_text(encoding="utf-8")


def yama(eski, yeni):
    global s
    assert s.count(eski) == 1, eski[:70]
    s = s.replace(eski, yeni)


def sil(bas, son):
    global s
    a, b = s.index(bas), s.index(son)
    s = s[:a] + s[b:]


yama('''KOMUTLAR = [
    ("durum", "Canlı durum görseli: spot + kaldıraç, açık işlemler tablosu, son kapananlar"),
    ("ofis", "Ofisin canlı izometrik görüntüsü · /ofis spot_oda gibi tek oda da olur"),
    ("patron", "Patron şu an ne yapıyor? Anlık sahne (para sayma, puro, sekreter)"),
    ("flort", "Patron şu an kime iltifat ediyor? Anlık görsel"),
    ("gay", "Mete & Cüneyt kafe köşesinde ne konuşuyor? Her seferinde yeni sahne"),
    ("uzun", "Uzun dönem keşif: tutarlı trader kohortu lab'da nasıl gidiyor (önceden sabit ölçüt)"),
    ("gunluk", "Bugünün özeti görseli"),
    ("spot", "Spot: açık işlemler, bugün, son kapananlar"),
    ("kaldirac", "Kaldıraç: açık işlemler, bugün, son kapananlar"),
    ("kasa", "İki kasa: nakit, açık işlem, kâr/zarar, işlem tutarı"),
    ("oda", "Ana oda kadrosu ve puanlar · /oda spot · /oda kaldirac"),
    ("aday", "Aday kadro · /aday spot · /aday kaldirac"),
    ("trader", "Bir trader'ın karnesi · /trader ad"),
    ("cuzdan", "Cüzdan adresleri ve spot bakiye"),
    ("cek", "Ana cüzdana çekim · /cek spot 0,5 · /cek spot fazla"),
    ("kurallar", "İşlem kuralları (Sekreter defteri)"),
    ("ajanlar", "Ajanlar ve son notları"),
    ("konsey", "Konseyin son kararları"),
    ("ayar", "Ayar değiştir (konsey görüşüyle) · /ayar yol değer"),''', '''KOMUTLAR = [
    ("durum", "Canlı durum görseli: kasa, açık işlemler (yatırılan / geri alınan / içeride / K/Z), son kapananlar"),
    ("gunluk", "Bugünün özeti görseli"),
    ("spot", "Spot: her açık işlemin yatırılan, geri alınan, içeride kalan ve toplam kârı"),
    ("kaldirac", "Kaldıraç (USDC): açık işlemler ve son kapananlar"),
    ("kasa", "Kasalar: $ ve SOL, işlem kârı ile SOL fiyat etkisi ayrı"),
    ("ofis", "Ofisin canlı görüntüsü"),
    ("patron", "Patron şu an ne yapıyor? Anlık sahne"),
    ("flort", "Patron şu an kime iltifat ediyor? Anlık görsel"),
    ("trader", "Bir trader'ın karnesi · /trader ad"),
    ("cuzdan", "Cüzdan adresleri ve spot bakiye"),
    ("cek", "Ana cüzdana çekim · /cek spot 0,5 · /cek spot fazla"),
    ("kurallar", "İşlem kuralları"),
    ("ayar", "Ayar değiştir · /ayar yol değer"),''')
yama('''                    await self._cift_zamani()
                    await self._ask_zamani()''', '''                    await self._cift_zamani()''')
sil("    async def ask_hazirla(self):", "    async def _cift_zamani(self):")
yama('''        if k == "uzun":
            from ..uzun import rapor_metni
            return "<pre>" + MT.E(await asyncio.to_thread(rapor_metni, m.db)) + "</pre>"
        if k in ("gay", "ask"):
            r = await self.ask_hazirla()
            return r or "Mete ile Cüneyt'in görseli şu an çizilemedi."
''', "")
yama('''        if k in ("oda", "aday"):
            taraf = "kaldirac" if arg and arg[0].startswith("k") else "spot"
            return self._kadro_metni(taraf, ("oda", "deneme") if k == "oda" else ("aday",))
''', "")
sil('        if k == "ajanlar" and not m.ajanlar:', '        if k == "ayar" and len(arg) >= 2 and m.ajanlar:')
sil("    def _kadro_metni(self, taraf: str, durumlar) -> str:", "    def _trader_metni(self, isim: str) -> str:")
a, b = s.index("    def _taraf_metni(self, taraf: str) -> str:"), s.index("    def _trader_metni(self, isim: str) -> str:")
s = s[:a] + '''    def _taraf_metni(self, taraf: str) -> str:
        """2 Kas: her işlem yatırılan → geri alınan · içeride (K/Z'si) · toplam K/Z; $ önce."""
        d = DR.taraf_durum(self.m, taraf, 5)
        k, ay = d["kasa"], d.get("ayrim") or {}
        out = [f"<b>{'SPOT' if taraf == 'spot' else 'KALDIRAÇ · USDC'}</b> · kasa {usd(k['toplam_usd'])}"
               + (f" ({sayi(k['toplam'], 3)} SOL)" if taraf == "spot" else "")
               + f" · başlangıçtan {usd(ay.get('degisim_usd'), True)} · {'GERÇEK' if d['mod'] == 'gercek' else 'SİM'}",
               f"Bugün {d['bugun'].get('acilan', 0)} açıldı, {d['bugun'].get('n', 0) or 0} kapandı", "", f"<b>Açık ({len(d['acik'])})</b>"]
        for a in d["acik"][:20]:
            h = a.get("h") or {}
            yon = (("LONG " if a.get("yon") == "long" else "SHORT ") if taraf != "spot" else "")
            if taraf == "spot":
                ic_kz = (h.get("ic_kz_sol") or 0) * (d.get("sol_usd") or 0)
                out.append(f"<b>{MT.E(a['sembol'] or '?')}</b> · yatırılan {usd(h.get('yatirilan_usd'))} · geri alınan "
                           f"{usd(h.get('geri_usd'))} · içeride {usd(h.get('ic_usd'))} ({usd(ic_kz, True)}) · toplam "
                           f"<b>{usd(a['pnl_usd'], True)} ({yuzde(a['sonuc'], 1)})</b> · {sure(a['yas'])}")
            else:
                out.append(f"<b>{MT.E(a['sembol'] or '?')}</b> {yon}· teminat {usd(h.get('yatirilan_usd'))} · geri alınan "
                           f"{usd(h.get('geri_usd'))} · içeride {usd(h.get('ic_usd'))} · toplam "
                           f"<b>{usd(a['pnl_usd'], True)} ({yuzde(a['sonuc'], 1)})</b> · {sure(a['yas'])}")
        out += ["", "<b>Son kapananlar</b>"]
        for c in d["kapali"]:
            h = c.get("h") or {}
            geri = h.get("geri_usd") if taraf == "spot" else (c.get("maliyet_usd") or 0) + (c.get("pnl_usd") or 0)
            out.append(f"{MT.E(c['sembol'] or '?')} · {usd(c.get('maliyet_usd'))} → {usd(geri)} · "
                       f"{usd(c['pnl_usd'], True)} ({yuzde(c['sonuc'], 1)}) · {c['neden']}")
        return "\\n".join(out)

''' + s[b:]
a, b = s.index("    def _kasa_metni(self) -> str:"), s.index("    async def _cuzdan_metni(self) -> str:")
s = s[:a] + '''    def _kasa_metni(self) -> str:
        """2 Kas: $ önce; spot'ta başlangıçtan değişim = işlem kârı + SOL fiyat etkisi."""
        from .. import muhasebe as MH
        out = ["<b>Kasa</b>"]
        for t in ("spot", "kaldirac"):
            o, ay = self.m.kasa.ozet(t), MH.kasa_ayrimi(self.m, t)
            if t == "spot":
                out.append(f"<b>spot</b> ({'gerçek' if o['mod'] == 'gercek' else 'sim'}): {usd(o['toplam_usd'])} ({sayi(o['toplam'], 4)} SOL)"
                           f" · nakit {usd(o['nakit'] * o['sol_usd'])} · açık {o['acik_n']}")
                out.append(f"  başlangıçtan {usd(ay['degisim_usd'], True)} = işlem kârı {usd(ay['islem_kari_usd'], True)}"
                           f" ({sayi(ay['islem_kari_sol'], 4, True)} SOL) + SOL fiyatı {usd(ay['sol_etkisi_usd'], True)}"
                           + (f" (SOL {usd(ay['sol_usd_bas'], ondalik=0)} → {usd(ay['sol_usd'], ondalik=0)})" if ay.get("sol_usd_bas") else ""))
            else:
                out.append(f"<b>kaldıraç</b> ({'gerçek' if o['mod'] == 'gercek' else 'sim'}, USDC): {usd(o['toplam_usd'])}"
                           f" · serbest {usd(o['nakit'])} · açık {o['acik_n']} · başlangıçtan {usd(ay['degisim_usd'], True)}")
        out.append(f"Kira iadesi (spot, toplam): {sayi(self.m.kasa.kira_geliri('spot'), 5)} SOL")
        return "\\n".join(out)

''' + s[b:]
s = s.replace('''                k = {"acilis": "açılış", "kapanis": "kapanış", "kismi": "kâr/kısmi satış"}.get(o["tur"])
                if o["tur"] == "kadro":
                    k = "oda girişi" if v.get("yeni") in ("oda", "deneme") else "oda çıkışı"
                k = k or "bildirim"''', '''                k = {"acilis": "alım", "kapanis": "kapanış", "kismi": "kâr/kısmi satış"}.get(o["tur"]) or "bildirim"''')
s = s.replace('''            for o in gecerli:
                v = json.loads(o.get("veri") or "{}")
                k = {"acilis"''', '''            for o in gecerli:
                k = {"acilis"''')
P.write_text(s, encoding="utf-8")
print("ok")
