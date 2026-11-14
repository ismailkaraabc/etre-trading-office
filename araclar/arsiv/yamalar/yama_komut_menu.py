"""Yama: Telegram komut menüsü tek listeden (KOMUTLAR) — menü, /yardim ve işleyiciler aynı kaynaktan; v1'den kalan menü
silinir. /ofis eklenir, eksik bilgide kullanım örneği döner, durum kartının üstüne canlı ofis bandı."""
from pathlib import Path

K = Path(__file__).resolve().parent.parent / "etre2"


def yama(dosya, eski, yeni):
    p = K / dosya
    s = p.read_text(encoding="utf-8")
    assert eski in s, (dosya, eski[:70])
    p.write_text(s.replace(eski, yeni, 1), encoding="utf-8")


# ---------------------------------------------------------------- api: genel çağrı
yama("telegram/api.py", '''    async def guncellemeler(self, ofset: int) -> list[dict]:''', '''    async def cagri(self, yontem: str, veri: dict | None = None) -> dict:
        """Genel Bot API çağrısı (setMyCommands vb.). Döner: yanıt JSON'u ({} hata)."""
        if not self.token:
            return {}
        try:
            r = await self.c.post(self._url(yontem), json=veri or {}, timeout=20)
            return r.json()
        except (httpx.HTTPError, ValueError) as e:
            log.warning("Telegram %s: %s", yontem, type(e).__name__)
            return {}

    async def guncellemeler(self, ofset: int) -> list[dict]:''')
# ---------------------------------------------------------------- bot: tek komut listesi
yama("telegram/bot.py", '''YARDIM = """<b>ETRE v2 · komutlar</b>
/durum — canlı durum görseli (spot + kaldıraç)
/spot · /kaldirac — açık işlemler ve bugün, ayrıntılı
/oda [spot|kaldirac] — ana oda kadrosu ve puanları
/aday [spot|kaldirac] — aday kadronun ilk 15'i
/trader ad — bir trader'ın karnesi (10 parametre, lab sonuçları)
/kasa — iki kasa: nakit, açık, kâr/zarar, fazla para
/cuzdan — cüzdan adresleri ve içerikleri
/cek spot 0,5 · /cek spot fazla — ana cüzdana çekim talebi
/kurallar — işlem kuralları (Sekreter defteri)
/ajanlar — ajanlar ve son notları
/konsey — son kararlar ve oylar
/ayar yol değer — ayar değiştir (konsey görüşüyle)
/dur [spot|kaldirac] · /devam — yeni girişleri durdur / başlat
/gunluk — bugünün özeti görseli"""
''', '''# Tek kaynak: Telegram menüsü (setMyCommands), /yardim metni ve cevap() hep bu listeden. Listede olmayan komut yoktur.
KOMUTLAR = [
    ("durum", "Canlı durum görseli: spot + kaldıraç, açık işlemler, son 5 kapanan"),
    ("ofis", "Ofisin canlı izometrik görüntüsü · /ofis spot_oda gibi tek oda da olur"),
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
    ("ayar", "Ayar değiştir (konsey görüşüyle) · /ayar yol değer"),
    ("dur", "Yeni girişleri durdur · /dur · /dur spot · /dur kaldirac"),
    ("devam", "Yeni girişleri aç · /devam · /devam spot"),
    ("yardim", "Komut listesi"),
]
KULLANIM = {"trader": "/trader ad  (örnek: /trader fauni)", "ayar": "/ayar yol değer  (örnek: /ayar spot.stop_pct 0,3)",
            "cek": "/cek spot 0,5  ya da  /cek spot fazla"}
ODA_KISA = {"spot": "spot_oda", "kaldirac": "kaldirac_oda", "lab": "lab_spot", "masa": "spot_masa"}
YARDIM = "<b>ETRE v2 · komutlar</b>\\n" + "\\n".join(f"/{k} — {MT.E(a)}" for k, a in KOMUTLAR)
''')
yama("telegram/bot.py", '''    async def calis(self):
        asyncio.create_task(self._komut_dongu())''', '''    async def komut_menusu(self, zorla: bool = False):
        """Telegram'daki komut menüsünü KOMUTLAR'a eşitler (v1'den kalan tüm kapsamlar silinir). Liste değişince bir kez."""
        imza = json.dumps(KOMUTLAR, ensure_ascii=False)
        if not zorla and self.m.db.meta("tg_menu") == imza:
            return
        kapsamlar = [None, {"type": "all_private_chats"}, {"type": "all_group_chats"}, {"type": "all_chat_administrators"}]
        if self.api.sohbet:
            kapsamlar += [{"type": "chat", "chat_id": self.api.sohbet},
                          {"type": "chat_administrators", "chat_id": self.api.sohbet}]
        for k in kapsamlar:
            await self.api.cagri("deleteMyCommands", {"scope": k} if k else {})
        r = await self.api.cagri("setMyCommands", {"commands": [{"command": k, "description": a} for k, a in KOMUTLAR]})
        if r.get("ok"):
            self.m.db.meta_yaz("tg_menu", imza)
            log.info("Telegram komut menüsü güncellendi (%d komut)", len(KOMUTLAR))
        else:
            log.warning("Telegram komut menüsü güncellenemedi: %s", r)

    async def calis(self):
        asyncio.create_task(self._komut_dongu())
        try:
            if self.api.token:
                await self.komut_menusu()
        except Exception:  # noqa: BLE001
            log.exception("komut menüsü")''')
yama("telegram/bot.py", '''        cev = await self.cevap(k, arg)
        if cev is None:
            cev = f"/{MT.E(k)} tanınmadı ya da eksik bilgi var. Komut listesi: /yardim"''', '''        cev = await self.cevap(k, arg)
        if cev is None:
            cev = (f"Eksik bilgi. Kullanım: {MT.E(KULLANIM[k])}" if k in KULLANIM else
                   f"/{MT.E(k)} diye bir komut yok. Çalışan komutlar menüde ve /yardim içinde.")''')
yama("telegram/bot.py", '''        if k == "gunluk":
            return ("<b>Bugünün özeti</b>", await asyncio.to_thread(self._kart, True))''', '''        if k == "gunluk":
            return ("<b>Bugünün özeti</b>", await asyncio.to_thread(self._kart, True))
        if k == "ofis":
            from ..gorsel.ofis import oda_resmi
            oda = ODA_KISA.get(arg[0].lower(), arg[0].lower()) if arg else None
            png = await asyncio.to_thread(oda_resmi, m, oda)
            if png is None:
                return "Böyle bir oda yok. Odalar: " + ", ".join(o for o in ("makam", "sekreterlik", "finans", "denetim",
                    "haberlesme", "arsiv", "koridor", "spot_oda", "spot_masa", "lab_spot", "lab_kaldirac",
                    "kaldirac_masa", "kaldirac_oda"))
            return ("<b>Ofis</b> · canlı görüntü" if not oda else f"<b>Ofis</b> · {MT.E(oda)}", png)''')
yama("telegram/bot.py", '''        if k == "ajanlar" and m.ajanlar:''', '''        if k == "ajanlar" and not m.ajanlar:
            return "Ajanlar henüz hazır değil (motor yeni açıldı), biraz sonra tekrar deneyin."
        if k == "ajanlar" and m.ajanlar:''')
yama("telegram/bot.py", '''    def _kart(self, gun: bool = False) -> bytes:
        veri = DR.tum(self.m)
        if gun:
            return ciz_kart(veri, "gün sonu özeti", {t: DR.gun_ozeti(self.m, t) for t in ("spot", "kaldirac")})
        return ciz_kart(veri)''', '''    def _kart(self, gun: bool = False) -> bytes:
        veri = DR.tum(self.m)
        bant = None
        try:                                              # üstte canlı ofis şeridi: spot odası · masalar · kaldıraç odası sırayla
            from ..gorsel.izo import bant as ofis_bandi
            merkez = [(6, 18), (20, 16), (34, 18)][int(time.time() // 300) % 3]
            bant = ofis_bandi(self.m, merkez=merkez)
        except Exception:  # noqa: BLE001
            log.debug("ofis bandı üretilemedi", exc_info=True)
        if gun:
            return ciz_kart(veri, "gün sonu özeti", {t: DR.gun_ozeti(self.m, t) for t in ("spot", "kaldirac")}, bant=bant)
        return ciz_kart(veri, bant=bant)''')
print("tamam")
