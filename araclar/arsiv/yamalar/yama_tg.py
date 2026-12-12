"""Bir kerelik yama: Telegram'da toplu kadro olaylarını tek mesajda özetle + ilk açılış duyurusu."""
from pathlib import Path

p = Path(__file__).resolve().parent.parent / "etre2" / "telegram" / "bot.py"
s = p.read_text(encoding="utf-8")


def degistir(eski, yeni):
    global s
    assert eski in s, eski[:70]
    s = s.replace(eski, yeni)


degistir('''        metinler, idler = [], []
        for o in rows:
            idler.append(o["id"])
            try:
                t = MT.olay_metni(o, self.m.kayit)''', '''        metinler, idler = [], []
        kadro = [o for o in rows if o["tur"] == "kadro" and (o.get("onem") or 0) >= 3]
        if len(kadro) > 5:                                  # toplu kadro hareketi (ör. ilk tur): tek özet mesaj
            satirlar = []
            for o in kadro:
                v = json.loads(o.get("veri") or "{}")
                t = self.m.kayit.get(int(o["kim"])) if str(o.get("kim") or "").isdigit() else None
                girdi = v.get("yeni") in ("oda", "deneme")
                satirlar.append(f"{'+' if girdi else '−'} {'spot' if o.get('taraf') == 'spot' else 'kaldıraç'} · "
                                f"{MT.E(ad(t))}{' (deneme)' if v.get('yeni') == 'deneme' else ''} · "
                                f"{MT.E(str(v.get('neden') or '')[:90])}")
            g = sum(1 for x in satirlar if x.startswith("+"))
            await self.api.mesaj(f"<b>ANA ODA · TOPLU GÜNCELLEME</b> · {g} giriş, {len(satirlar) - g} çıkış\\n"
                                 + "\\n".join(satirlar[:40]) + (f"\\n… ve {len(satirlar) - 40} daha" if len(satirlar) > 40 else ""))
            kid = {o["id"] for o in kadro}
            idler.extend(kid)
            rows = [o for o in rows if o["id"] not in kid]
        for o in rows:
            idler.append(o["id"])
            try:
                t = MT.olay_metni(o, self.m.kayit)''')

degistir('''                if self.aktif and not onceki:
                    # yeni açıldı: geçmiş olaylar gönderilmez
                    self.m.db.meta_yaz("tg_taban", int(self.m.db.val("SELECT COALESCE(MAX(id),0) FROM olay", (), 0)))''',
         '''                if self.aktif and not onceki:
                    # yeni açıldı: geçmiş olaylar gönderilmez
                    self.m.db.meta_yaz("tg_taban", int(self.m.db.val("SELECT COALESCE(MAX(id),0) FROM olay", (), 0)))
                if self.aktif and not self.m.db.meta("tg_duyuru_v2"):
                    self.m.db.meta_yaz("tg_duyuru_v2", time.time())
                    await self.api.mesaj(DUYURU)
                    await self.durum_gonder()''')

degistir('''class Haberci:''', '''DUYURU = """<b>ETRE v2 · Trading Office devrede</b>
Yeni ofis açıldı: spot (Solana meme token) ve kaldıraç (Hyperliquid) eşit ağırlıkta, ikisi de 2 SOL ile simülasyonda başladı.
v1'in bütün verisi arşivde; trader havuzu, gölge sonuçlar ve kalibrasyon v1'den devralındı.
Her 5 dakikada durum görseli, 23:55'te gün sonu özeti, her işlemde teknik ayrıntı, ana oda giriş/çıkışları nedenleriyle.
Komutlar için /yardim. Bütün mesajlar sessiz."""


class Haberci:''')
p.write_text(s, encoding="utf-8")
print("tamam")
