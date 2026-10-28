"""Yama: Telegram olayları toplu görselli bülten + komut tanılama kaydı + kanal/düzenlenmiş mesaj desteği."""
from pathlib import Path

p = Path(__file__).resolve().parent.parent / "etre2" / "telegram" / "bot.py"
s = p.read_text(encoding="utf-8")
bas = s.index("    async def _olaylar(self):")
son = s.index("    # ------------------------------------------------------------------ zamanlı görseller")
yeni = '''    async def _olaylar(self):
        """Olaylar BÜLTEN olarak gönderilir: ilk bekleyen olaydan BULTEN_SN sonra (ya da 10 olay birikince) hepsi tek
        görselde; açıklamada kısa özet. Görsel üretilemezse derli toplu tek metin."""
        taban = int(self.m.db.meta("tg_taban", 0) or 0)
        rows = self.m.db.q(f"SELECT * FROM olay WHERE tg=0 AND id>? AND tur IN ({','.join('?' * len(TURLER))})"
                           " ORDER BY id LIMIT 60", [taban, *TURLER])
        if not rows:
            return
        if time.time() - rows[0]["ts"] < BULTEN_SN and len(rows) < 10:
            return
        idler = [o["id"] for o in rows]
        from ..gorsel.bulten import _satirlar, ciz_bulten
        gecerli = [o for o in rows if _satirlar(o, self.m.kayit)]
        if gecerli:
            say = {}
            for o in gecerli:
                v = json.loads(o.get("veri") or "{}")
                k = {"acilis": "açılış", "kapanis": "kapanış", "kismi": "kâr/kısmi satış"}.get(o["tur"])
                if o["tur"] == "kadro":
                    k = "oda girişi" if v.get("yeni") in ("oda", "deneme") else "oda çıkışı"
                k = k or "bildirim"
                say[k] = say.get(k, 0) + 1
            ozet = " · ".join(f"{n} {k}" for k, n in say.items())
            kap = [json.loads(o.get("veri") or "{}") for o in gecerli if o["tur"] == "kapanis"]
            pnl = sum((v.get("pnl_usd") or 0) for v in kap)
            alt = f"<b>İşlem bülteni</b> · {ozet}" + (f" · kapanışlar toplamı {usd(pnl, True)}" if kap else "")
            png = None
            try:
                png = await asyncio.to_thread(ciz_bulten, gecerli, self.m.kayit, ozet)
            except Exception:  # noqa: BLE001
                log.exception("bülten görseli")
            ok = await self.api.foto(png, alt) if png else False
            if not ok:
                metin = "\\n\\n".join(t for t in (MT.olay_metni(o, self.m.kayit) for o in gecerli) if t)
                await self.api.mesaj(f"{alt}\\n\\n{metin}"[:3900])
        self.m.db.x(f"UPDATE olay SET tg=1 WHERE id IN ({','.join('?' * len(idler))})", idler)

'''
s = s[:bas] + yeni + s[son:]
eski = '''            for u in await self.api.guncellemeler(self.ofset):
                self.ofset = max(self.ofset, int(u.get("update_id", 0)) + 1)
                self.m.db.meta_yaz("tg_ofset", self.ofset)
                msg = u.get("message") or {}
                sohbet = str((msg.get("chat") or {}).get("id") or "")
                if sohbet != self.api.sohbet:
                    continue
                t = (msg.get("text") or "").strip()'''
yeni2 = '''            for u in await self.api.guncellemeler(self.ofset):
                self.ofset = max(self.ofset, int(u.get("update_id", 0)) + 1)
                self.m.db.meta_yaz("tg_ofset", self.ofset)
                msg = u.get("message") or u.get("channel_post") or u.get("edited_message") or {}
                sohbet = str((msg.get("chat") or {}).get("id") or "")
                t = (msg.get("text") or "").strip()
                if t.startswith("/"):
                    log.info("Telegram komutu: %s (sohbet %s%s)", t[:40], sohbet,
                             "" if sohbet == self.api.sohbet else " — tanımlı sohbet değil, yok sayıldı")
                if sohbet != self.api.sohbet:
                    continue'''
assert eski in s
s = s.replace(eski, yeni2)
s = s.replace('''TURLER = (''', '''BULTEN_SN = 45          # ilk olaydan sonra bu kadar bekle, arada gelenleri aynı bültene topla
TURLER = (''', 1)
eski3 = '''        if isinstance(cev, tuple):
            metin_, png = cev
            await self.api.foto(png, metin_, sohbet)
        else:
            await self.api.mesaj(cev, sohbet)'''
yeni3 = '''        if isinstance(cev, tuple):
            metin_, png = cev
            ok = await self.api.foto(png, metin_, sohbet)
        else:
            ok = await self.api.mesaj(cev, sohbet)
        log.info("Telegram komutu /%s yanıtlandı: %s", k, "tamam" if ok else "GÖNDERİLEMEDİ")'''
assert eski3 in s
s = s.replace(eski3, yeni3)
p.write_text(s, encoding="utf-8")
print("tamam")
