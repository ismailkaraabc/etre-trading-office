"""24 Eki tarama 12: Telegram bülteni gönderilemezse olayları kaybetme; foto altyazı HTML yedeği; zaman aralıkları kalıcı."""
import io
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]


def yama(p, pairs):
    p = KOK / p
    s = io.open(p, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (p.name, a[:70], s.count(a))
        s = s.replace(a, b)
    io.open(p, "w", encoding="utf-8").write(s)


yama("etre2/telegram/bot.py", [
("""        taban = int(self.m.db.meta("tg_taban", 0) or 0)
        rows = self.m.db.q(""",
"""        if time.time() < getattr(self, "_bulten_bekle", 0):
            return                                        # önceki gönderim başarısız: geri çekilme süresi
        taban = int(self.m.db.meta("tg_taban", 0) or 0)
        rows = self.m.db.q("""),
("""                await self.api.mesaj(f"{alt}\\n\\n{metin}"[:3900])
        self.m.db.x(f"UPDATE olay SET tg=1 WHERE id IN ({','.join('?' * len(idler))})", idler)""",
"""                ok = await self.api.mesaj(f"{alt}\\n\\n{metin}"[:3900])
            if not ok:
                # 24 Eki: gönderilemeyen bülten önceden yine 'gönderildi' işaretleniyordu (ağ hatasında olaylar kayboluyordu;
                # son günlerde 49 foto ağ hatası). Artık olaylar bekler, artan aralıkla yeniden denenir; 10 denemede bırakılır.
                self._bulten_hata = getattr(self, "_bulten_hata", 0) + 1
                if self._bulten_hata < 10:
                    self._bulten_bekle = time.time() + min(300, 30 * self._bulten_hata)
                    log.warning("bülten gönderilemedi (%d. deneme), %d olay bekletiliyor", self._bulten_hata, len(idler))
                    return
                log.warning("bülten 10 denemede gönderilemedi, %d olay atlandı", len(idler))
            self._bulten_hata = 0
        self.m.db.x(f"UPDATE olay SET tg=1 WHERE id IN ({','.join('?' * len(idler))})", idler)"""),
("""        if not (9 <= sa < 18) or time.time() - getattr(self, "_son_flort", 0) < 20 * 60:""",
"""        if not (9 <= sa < 18) or time.time() - float(self.m.db.meta("tg_son_flort", 0) or 0) < 20 * 60:"""),
("""            self._son_flort = time.time()""",
"""            self.m.db.meta_yaz("tg_son_flort", time.time())     # 24 Eki: kalıcı (yeniden başlatma aralığı sıfırlamasın)"""),
("""        if not (9 <= sa < 20) or time.time() - getattr(self, "_son_sahne", 0) < 45 * 60:""",
"""        if not (9 <= sa < 20) or time.time() - float(self.m.db.meta("tg_son_sahne", 0) or 0) < 45 * 60:"""),
("""            self._son_sahne = time.time()""",
"""            self.m.db.meta_yaz("tg_son_sahne", time.time())"""),
])
yama("etre2/telegram/api.py", [
("""        await self._hiz()
        for i in range(3):
            try:
                r = await self.c.post(self._url("sendPhoto"), data={
                    "chat_id": sohbet or self.sohbet, "caption": altyazi[:MAKS_ALTYAZI], "parse_mode": "HTML",
                    "disable_notification": "true" if sessiz else "false"},
                    files={"photo": ("etre.png", png, "image/png")}, timeout=60)
                j = r.json()
                if j.get("ok"):
                    self.gonderilen.append(time.time())
                    return True""",
"""        await self._hiz()
        veri = {"chat_id": sohbet or self.sohbet, "caption": altyazi[:MAKS_ALTYAZI], "parse_mode": "HTML",
                "disable_notification": "true" if sessiz else "false"}
        for i in range(3):
            try:
                r = await self.c.post(self._url("sendPhoto"), data=veri,
                                      files={"photo": ("etre.png", png, "image/png")}, timeout=60)
                j = r.json()
                if j.get("ok"):
                    self.gonderilen.append(time.time())
                    return True
                if "parse" in str(j.get("description") or "").lower() and "parse_mode" in veri:
                    # 24 Eki: altyazıdaki HTML bozuksa görsel kaybolmasın (mesaj() gibi düz metne düşer)
                    veri.pop("parse_mode", None)
                    veri["caption"] = re.sub(r"<[^>]+>", "", veri["caption"])
                    continue"""),
])
print("tamam")
