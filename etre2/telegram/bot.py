"""HABERCİ — Telegram yöneticisi (tüm mesajlar sessiz).

  * Olaylar: açılış/kapanış/kısmi (teknik ayrıntılı metin), ana oda giriş/çıkış (nedenli), para çekme, uyarı, konsey.
  * Her 5 dk durum görseli (spot + kaldıraç alt alta: kasa, ölçüler, açık işlemler tablosu + toplam, son 6 kapanan); boşta (açık yok, yeni kapanış yok) saatte bir.
  * 23:55 gün sonu görseli (aynı tasarım, günün özeti).
  * Karakter sözleri: günde ~35, rastgele saatlerde, gece az; bazen o odanın piksel görseliyle.
  * Komutlar yalnız tanımlı sohbetten kabul edilir.
"""
from __future__ import annotations

import asyncio
import json
import logging
import random
import time
from datetime import datetime

from .. import durum as DR
from ..gorsel.kart import ciz_kart
from ..puan import KAL_P, SPOT_P
from ..trader import DURUM_TR, ad
from ..yardim import sayi, sure, usd, yuzde
from . import metin as MT
from .api import TgApi

log = logging.getLogger("haberci")


def izo_ask_saat():
    from ..gorsel.izo import ASK_SAAT
    return ASK_SAAT
BULTEN_SN = 45          # ilk olaydan sonra bu kadar bekle, arada gelenleri aynı bültene topla
TURLER = ("acilis", "kapanis", "kismi", "kadro", "cekim", "uyari", "karar", "ara", "sistem")

# Tek kaynak: Telegram menüsü (setMyCommands), /yardim metni ve cevap() hep bu listeden. Listede olmayan komut yoktur.
KOMUTLAR = [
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
    ("ayar", "Ayar değiştir (konsey görüşüyle) · /ayar yol değer"),
    ("dur", "Yeni girişleri durdur · /dur · /dur spot · /dur kaldirac"),
    ("devam", "Yeni girişleri aç · /devam · /devam spot"),
    ("yardim", "Komut listesi"),
]
YETKILI = {"ayar", "cek", "devam"}       # /dur herkese açık (koruyucu)
KULLANIM = {"trader": "/trader ad  (örnek: /trader fauni)", "ayar": "/ayar yol değer  (örnek: /ayar spot.stop_pct 0,3)",
            "cek": "/cek spot 0,5  ya da  /cek spot fazla"}
ODA_KISA = {"spot": "spot_oda", "kaldirac": "kaldirac_oda", "lab": "lab_spot", "masa": "spot_masa"}
YARDIM = "<b>ETRE v2 · komutlar</b>\n" + "\n".join(f"/{k} — {MT.E(a)}" for k, a in KOMUTLAR)


DUYURU = """<b>ETRE v2 · Trading Office devrede</b>
Yeni ofis açıldı: spot (Solana meme token) ve kaldıraç (Hyperliquid) eşit ağırlıkta, ikisi de 2 SOL ile simülasyonda başladı.
v1'in bütün verisi arşivde; trader havuzu, gölge sonuçlar ve kalibrasyon v1'den devralındı.
Her 5 dakikada durum görseli, 23:55'te gün sonu özeti, her işlemde teknik ayrıntı, ana oda giriş/çıkışları nedenleriyle.
Komutlar için /yardim. Bütün mesajlar sessiz."""


class Haberci:
    def __init__(self, m):
        self.m = m
        self.api = TgApi(m.ayar)
        self.son_durum = float(m.db.meta("tg_son_durum", 0) or 0)
        self.son_kapanis_id = int(m.db.meta("tg_son_kapanis", 0) or 0)
        self.son_gunsonu = m.db.meta("tg_gunsonu", "")
        self.soz_saat: dict[str, float] = {}
        self.ofset = int(m.db.meta("tg_ofset", 0) or 0)

    @property
    def aktif(self) -> bool:
        return bool(self.m.ayar.get("telegram.aktif")) and bool(self.api.token)

    async def komut_menusu(self, zorla: bool = False):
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
            log.exception("komut menüsü")
        if self.m.db.meta("tg_taban") is None:
            self.m.db.meta_yaz("tg_taban", int(self.m.db.val("SELECT COALESCE(MAX(id),0) FROM olay", (), 0)))
        onceki = self.aktif
        while True:
            try:
                if self.aktif and not onceki:
                    # yeni açıldı: geçmiş olaylar gönderilmez
                    self.m.db.meta_yaz("tg_taban", int(self.m.db.val("SELECT COALESCE(MAX(id),0) FROM olay", (), 0)))
                if self.aktif and not self.m.db.meta("tg_duyuru_v2"):
                    self.m.db.meta_yaz("tg_duyuru_v2", time.time())
                    await self.api.mesaj(DUYURU)
                    await self.durum_gonder()
                onceki = self.aktif
                if self.aktif:
                    await self._olaylar()
                    await self._durum_zamani()
                    await self._gunsonu_zamani()
                    await self._soz_zamani()
                    await self._sahne_zamani()
                    await self._flort_zamani()
                    await self._cift_zamani()
                    await self._ask_zamani()
            except Exception:  # noqa: BLE001
                log.exception("haberci döngüsü")
            await asyncio.sleep(3)

    # ------------------------------------------------------------------ olaylar
    async def _olaylar(self):
        """Olaylar BÜLTEN olarak gönderilir: ilk bekleyen olaydan BULTEN_SN sonra (ya da 10 olay birikince) hepsi tek
        görselde; açıklamada kısa özet. Görsel üretilemezse derli toplu tek metin."""
        if time.time() < getattr(self, "_bulten_bekle", 0):
            return                                        # önceki gönderim başarısız: geri çekilme süresi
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
                metin = "\n\n".join(t for t in (MT.olay_metni(o, self.m.kayit) for o in gecerli) if t)
                ok = await self.api.mesaj(f"{alt}\n\n{metin}"[:3900])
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
        self.m.db.x(f"UPDATE olay SET tg=1 WHERE id IN ({','.join('?' * len(idler))})", idler)

    # ------------------------------------------------------------------ zamanlı görseller
    def _hareket_var(self) -> bool:
        acik = self.m.db.val("SELECT COUNT(*) FROM pozisyon WHERE defter='ana' AND durum='acik'", (), 0)
        son = self.m.db.val("SELECT COALESCE(MAX(id),0) FROM pozisyon WHERE defter='ana' AND durum='kapali'", (), 0)
        yeni = son > self.son_kapanis_id
        self.son_kapanis_id = max(self.son_kapanis_id, son)
        self.m.db.meta_yaz("tg_son_kapanis", self.son_kapanis_id)
        return bool(acik) or yeni

    async def _durum_zamani(self):
        now = time.time()
        dk = float(self.m.ayar.get("telegram.durum_dk"))
        if now - self.son_durum < dk * 60:
            return
        if not self._hareket_var() and now - self.son_durum < float(self.m.ayar.get("telegram.bos_durum_dk")) * 60:
            return
        await self.durum_gonder()

    async def durum_gonder(self, sohbet: str | None = None):
        png = await asyncio.to_thread(self._kart)
        ok = await self.api.foto(png, "", sohbet=sohbet)
        if ok and not sohbet:
            self.son_durum = time.time()
            self.m.db.meta_yaz("tg_son_durum", self.son_durum)
        return ok

    def _kart(self, gun: bool = False) -> bytes:
        veri = DR.tum(self.m)
        bant = None
        try:                                              # üstte canlı ofis şeridi: spot odası · masalar · kaldıraç odası sırayla
            from ..gorsel.izo import bant as ofis_bandi
            merkez = [(6, 20), (27, 18), (48, 20)][int(time.time() // 300) % 3]
            bant = ofis_bandi(self.m, merkez=merkez)
        except Exception:  # noqa: BLE001
            log.debug("ofis bandı üretilemedi", exc_info=True)
        if gun:
            return ciz_kart(veri, "gün sonu özeti", {t: DR.gun_ozeti(self.m, t) for t in ("spot", "kaldirac")}, bant=bant)
        return ciz_kart(veri, bant=bant)

    async def _gunsonu_zamani(self):
        saat = self.m.ayar.get("telegram.gun_sonu") or "23:55"
        bugun = datetime.now().strftime("%Y-%m-%d")
        if datetime.now().strftime("%H:%M") >= saat and self.son_gunsonu != bugun:
            self.son_gunsonu = bugun
            self.m.db.meta_yaz("tg_gunsonu", bugun)
            await self.gunsonu_gonder()

    async def gunsonu_gonder(self, sohbet: str | None = None):
        png = await asyncio.to_thread(self._kart, True)
        s, k = DR.gun_ozeti(self.m, "spot"), DR.gun_ozeti(self.m, "kaldirac")
        alt = (f"<b>Gün sonu</b> · spot {usd(s['pnl_usd'], True)} ({s['n']} kapanış) · kaldıraç "
               f"{usd(k['pnl_usd'], True)} ({k['n']} kapanış)")
        kal = self.m.kalite.gun_ozeti() if getattr(self.m, "kalite", None) else ""   # 25 Eki: lab kalitesi satırı
        if kal:
            alt += "\n" + kal
        return await self.api.foto(png, alt, sohbet=sohbet)

    # ------------------------------------------------------------------ patron sahneleri ve /ofis lafları
    def _bakis(self) -> str:
        """/ofis'e bakınca o an ofiste olan biri laf atar (100 replik)."""
        from ..sozler import KARAKTER
        from ..sozler.sahne import BAKIS
        kod = random.choice([k for k in KARAKTER if k != "patron"] + ["patron"])
        k = KARAKTER[kod]
        return f"<i>{MT.E(k['ad'])} ({MT.E(k['unvan'])}):</i> “{MT.E(random.choice(BAKIS))}”"

    async def sahne_hazirla(self, an: str | None = None):
        from ..gorsel.izo import an_resmi
        from ..sozler.sahne import PARA, PURO, SEKRETER
        an = an or random.choices(["para_say", "puro", "sekreter"], weights=[0.45, 0.3, 0.25])[0]
        png = await asyncio.to_thread(an_resmi, self.m, an)
        if not png:
            return None
        if an == "sekreter":
            p_, s_ = random.choice(SEKRETER)
            alt = f"<b>Etre</b> · Patron: “{MT.E(p_)}”\n<b>Selin</b> · Sekreter: “{MT.E(s_)}”"
        else:
            alt = f"<b>Etre</b> · Patron: “{MT.E(random.choice(PARA if an == 'para_say' else PURO))}”"
        return (alt, png)

    async def flort_hazirla(self):
        """Sıradaki flört repliği (100'lük karışık sıra, tekrarsız; bitince yeni karışık sıra) + o an ofisteki bir kadın."""
        from ..gorsel import izo
        from ..sozler.flort import FLORT
        sira = self.m.db.meta("flort_sira") or []
        i = int(self.m.db.meta("flort_i", 0) or 0)
        if not sira or i >= len(sira) or len(sira) != len(FLORT):
            sira, i = random.sample(range(len(FLORT)), len(FLORT)), 0
            self.m.db.meta_yaz("flort_sira", sira)
        p_, k_ = FLORT[sira[i]]
        self.m.db.meta_yaz("flort_i", i + 1)
        sa = datetime.now().hour
        v = "gunduz" if 8 <= sa < 18 else ("aksam" if sa >= 18 or sa < 2 else "gece")
        kadinlar = [x for x in izo._personel() if x["gorunum"].get("kadin") and x["vardiya"] == v
                    and x["kod"] not in izo.AYAKTA]
        if not kadinlar:
            return None
        hedef = random.choice(kadinlar)
        png = await asyncio.to_thread(izo.flort_resmi, self.m, hedef["kod"], p_, k_)
        if not png:
            return None
        alt = (f"<b>Etre</b> → <b>{MT.E(hedef['ad'])}</b> ({MT.E(hedef['unvan'])}): “{MT.E(p_)}”\n"
               f"<b>{MT.E(hedef['ad'])}</b>: “{MT.E(k_)}”")
        return (alt, png)

    async def _flort_zamani(self):
        """Patron ofisteyken (09–18) günde ~telegram.flort_gunluk flört anı; iki an arası en az 20 dk."""
        dk = int(time.time() // 60)
        if getattr(self, "_son_flort_dk", 0) == dk:
            return
        self._son_flort_dk = dk
        sa = datetime.now().hour
        if not (9 <= sa < 18) or time.time() - float(self.m.db.meta("tg_son_flort", 0) or 0) < 20 * 60:
            return
        hedef = float(self.m.ayar.get("telegram.flort_gunluk") or 0)
        if hedef <= 0 or random.random() > hedef / (9 * 60):
            return
        r = await self.flort_hazirla()
        if r:
            self.m.db.meta_yaz("tg_son_flort", time.time())     # 24 Eki: kalıcı (yeniden başlatma aralığı sıfırlamasın)
            await self.api.foto(r[1], r[0])

    async def ask_hazirla(self):
        """Sıradaki Mete & Cüneyt (ve Cem) senaryosu: 300'lük karışık sıra, tekrarsız; bitince yeni karışık sıra."""
        from ..gorsel import izo
        from ..sozler.ask import ADLAR, ASK
        sira = self.m.db.meta("ask_sira") or []
        i = int(self.m.db.meta("ask_i", 0) or 0)
        if not sira or i >= len(sira) or len(sira) != len(ASK):
            sira, i = random.sample(range(len(ASK)), len(ASK)), 0
            self.m.db.meta_yaz("ask_sira", sira)
        sen = ASK[sira[i]]
        self.m.db.meta_yaz("ask_i", i + 1)
        png = await asyncio.to_thread(izo.ask_resmi, self.m, sen)
        if not png:
            return None
        return (chr(10).join(f"<b>{ADLAR[k]}</b>: “{MT.E(t)}”" for k, t in sen), png)

    async def _ask_zamani(self):
        """10:00–16:00 arası her saat, o saate özgü rastgele bir dakikada bir kafe anı (dakika tarih+saatten
        tohumlanır: yeniden başlatma onu değiştirmez; gönderilen saat meta'da; kaçan saat sonradan telafi edilmez)."""
        simdi = datetime.now()
        if self.m.ayar.get("telegram.ask_saatlik") is False or not (izo_ask_saat()[0] <= simdi.hour < izo_ask_saat()[1]):
            return
        anahtar = simdi.strftime("%Y-%m-%d %H")
        if simdi.minute < random.Random(anahtar).randint(2, 57) or self.m.db.meta("tg_ask") == anahtar:
            return
        self.m.db.meta_yaz("tg_ask", anahtar)
        r = await self.ask_hazirla()
        if r:
            await self.api.foto(r[1], r[0])

    async def _cift_zamani(self):
        """Akşam 18:30 patron günün çiftiyle çıkar; sabah 08:50 dünün çiftiyle gelir (her biri günde bir kez)."""
        from ..gorsel import izo
        from ..sozler.flort import CIKIS, GIRIS
        simdi = datetime.now()
        bugun, hm = simdi.strftime("%Y-%m-%d"), simdi.strftime("%H:%M")
        for anahtar, saat, giris in (("tg_cift_giris", "08:50", True), ("tg_cift_cikis", "18:30", False)):
            if hm < saat or hm >= ("10:00" if giris else "20:00") or self.m.db.meta(anahtar) == bugun:
                continue
            self.m.db.meta_yaz(anahtar, bugun)
            gun = izo.gun_no()
            kod = izo.cift(gun - 1 if giris else gun)
            if not kod:
                continue
            kim = next((x for x in izo._personel() if x["kod"] == kod), {"ad": kod})
            p_, k_ = random.choice(GIRIS if giris else CIKIS)
            png = await asyncio.to_thread(izo.kapi_resmi, self.m, kod, p_, k_, giris)
            bas = "Patron ve " + kim["ad"] + (" ofise birlikte geldi" if giris else " birlikte çıktı")
            alt = f"<b>{MT.E(bas)}</b>\n<b>Etre</b>: “{MT.E(p_)}”\n<b>{MT.E(kim['ad'])}</b>: “{MT.E(k_)}”"
            if png:
                await self.api.foto(png, alt)

    async def _sahne_zamani(self):
        """Gündüz (09–20) günde ~telegram.sahne_gunluk kez patron anı görseli."""
        dk = int(time.time() // 60)
        if getattr(self, "_son_sahne_dk", 0) == dk:
            return
        self._son_sahne_dk = dk
        sa = datetime.now().hour
        if not (9 <= sa < 20) or time.time() - float(self.m.db.meta("tg_son_sahne", 0) or 0) < 45 * 60:
            return
        hedef = float(self.m.ayar.get("telegram.sahne_gunluk") or 0)
        if hedef <= 0 or random.random() > hedef / (11 * 60):
            return
        r = await self.sahne_hazirla()
        if r:
            self.m.db.meta_yaz("tg_son_sahne", time.time())
            await self.api.foto(r[1], r[0])

    # ------------------------------------------------------------------ karakter sözleri
    async def _soz_zamani(self):
        if not hasattr(self, "_son_soz_dk"):
            self._son_soz_dk = 0
        dk = int(time.time() // 60)
        if dk == self._son_soz_dk:
            return
        self._son_soz_dk = dk
        hedef = float(self.m.ayar.get("telegram.soz_gunluk"))
        gece = self.m.ayar.get("telegram.gece_az") or [1, 8]
        sa = datetime.now().hour
        w = 0.3 if gece[0] <= sa < gece[1] else 1.0
        if random.random() > hedef / (1440 * 0.8) * w:
            return
        await self.soz_gonder()

    async def soz_gonder(self, kod: str | None = None, sohbet: str | None = None) -> bool:
        try:
            from ..sozler import KARAKTER, soz
        except Exception:  # noqa: BLE001
            return False
        now = time.time()
        adaylar = [k for k in KARAKTER if now - self.soz_saat.get(k, 0) > 3600] if not kod else [kod]
        if not adaylar:
            return False
        kod = kod or random.choices(adaylar, weights=[KARAKTER[k].get("agirlik", 1.0) for k in adaylar])[0]
        metin = soz(kod, self.m)
        if not metin:
            return False
        self.soz_saat[kod] = now
        k = KARAKTER[kod]
        basl = f"<b>{k['ad']}</b> · {k['unvan']}"
        if random.random() < 0.3:
            try:
                from ..gorsel.ofis import oda_resmi
                png = await asyncio.to_thread(oda_resmi, self.m, k["oda"], kod)
                if png:
                    return await self.api.foto(png, f"{basl}\n{MT.E(metin)}", sohbet=sohbet)
            except Exception:  # noqa: BLE001
                log.debug("oda resmi üretilemedi", exc_info=True)
        return await self.api.mesaj(f"{basl}\n{MT.E(metin)}", sohbet=sohbet)

    # ------------------------------------------------------------------ komutlar
    async def _komut_dongu(self):
        while True:
            if not self.aktif:
                await asyncio.sleep(10)
                continue
            for u in await self.api.guncellemeler(self.ofset):
                self.ofset = max(self.ofset, int(u.get("update_id", 0)) + 1)
                self.m.db.meta_yaz("tg_ofset", self.ofset)
                msg = u.get("message") or u.get("channel_post") or u.get("edited_message") or {}
                sohbet = str((msg.get("chat") or {}).get("id") or "")
                kimden = str((msg.get("from") or {}).get("id") or "")
                t = (msg.get("text") or "").strip()
                if t.startswith("/"):
                    log.info("Telegram komutu: %s (sohbet %s, gönderen %s %s%s)", t[:40], sohbet, kimden,
                             (msg.get("from") or {}).get("username") or "",
                             "" if sohbet == self.api.sohbet else " — tanımlı sohbet değil, yok sayıldı")
                if sohbet != self.api.sohbet:
                    continue
                if t.startswith("/"):
                    try:
                        await self.komut(t, sohbet, kimden)
                    except Exception as e:  # noqa: BLE001
                        log.exception("komut %s", t)
                        await self.api.mesaj(f"Komut çalışmadı: {MT.E(str(e)[:200])}", sohbet)

    def yetki(self, k: str, kimden: str) -> str | None:
        """Yetkili komutlar (para/ayar). 24 Eki: sohbet bir GRUP; önceden gruptaki herkes /ayar ile çekim adresini
        (anahtar.ana_cuzdan) ve gerçek para modunu değiştirebiliyordu. Artık anahtar.* / genel.mod_* Telegram'dan hiç
        değişmez; /ayar /cek /devam yalnız telegram.yonetici listesindekiler (liste boşsa: yalnız iki taraf da sim iken
        herkes; gerçek modda liste şart). /dur (koruyucu) herkese açık."""
        if k not in YETKILI:
            return None
        yon = [str(x) for x in (self.m.ayar.get("telegram.yonetici") or [])]
        if yon:
            return None if kimden in yon else "Bu komut yalnız yöneticiye açık."
        gercek = any(self.m.ayar.get(f"genel.mod_{t}") == "gercek" for t in ("spot", "kaldirac"))
        return ("Gerçek modda bu komut için yönetici tanımlı olmalı (telegram.yonetici: Telegram kullanıcı numaranız; "
                "kayıtta 'gönderen' olarak görünür).") if gercek else None

    async def komut(self, t: str, sohbet: str, kimden: str = ""):
        parca = t.split()
        k = parca[0].split("@")[0][1:].lower()
        arg = parca[1:]
        engel = self.yetki(k, kimden)
        if engel:
            log.warning("Telegram /%s reddedildi (gönderen %s): %s", k, kimden, engel)
            await self.api.mesaj(MT.E(engel), sohbet)
            return
        cev = await self.cevap(k, arg)
        if cev is None:
            cev = (f"Eksik bilgi. Kullanım: {MT.E(KULLANIM[k])}" if k in KULLANIM else
                   f"/{MT.E(k)} diye bir komut yok. Çalışan komutlar menüde ve /yardim içinde.")
        if isinstance(cev, tuple):
            metin_, png = cev
            ok = await self.api.foto(png, metin_, sohbet)
        else:
            ok = await self.api.mesaj(cev, sohbet)
        log.info("Telegram komutu /%s yanıtlandı: %s", k, "tamam" if ok else "GÖNDERİLEMEDİ")

    async def cevap(self, k: str, arg: list[str]):
        m = self.m
        if k in ("start", "yardim", "help"):
            return YARDIM
        if k == "durum":
            return ("", await asyncio.to_thread(self._kart))
        if k == "gunluk":
            return ("<b>Bugünün özeti</b>", await asyncio.to_thread(self._kart, True))
        if k == "ofis":
            from ..gorsel.ofis import oda_resmi
            oda = ODA_KISA.get(arg[0].lower(), arg[0].lower()) if arg else None
            png = await asyncio.to_thread(oda_resmi, m, oda, None, 2, 0 if oda else 3)
            if png is None:
                return "Böyle bir oda yok. Odalar: " + ", ".join(o for o in ("makam", "sekreterlik", "finans", "denetim",
                    "haberlesme", "arsiv", "koridor", "spot_oda", "spot_masa", "lab_spot", "lab_kaldirac",
                    "kaldirac_masa", "kaldirac_oda"))
            return ((("<b>Ofis</b> · canlı görüntü" if not oda else f"<b>Ofis</b> · {MT.E(oda)}") + chr(10) + self._bakis()), png)
        if k == "uzun":
            from ..uzun import rapor_metni
            return "<pre>" + MT.E(await asyncio.to_thread(rapor_metni, m.db)) + "</pre>"
        if k in ("gay", "ask"):
            r = await self.ask_hazirla()
            return r or "Mete ile Cüneyt'in görseli şu an çizilemedi."
        if k == "flort":
            r = await self.flort_hazirla()
            return r or "Patron şu an ofiste değil."
        if k == "patron":
            an = {"para": "para_say", "puro": "puro", "sekreter": "sekreter"}.get((arg[0].lower() if arg else ""))
            r = await self.sahne_hazirla(an)
            return r or "Patron şu an ofiste değil."
        if k in ("spot", "kaldirac"):
            return self._taraf_metni(k)
        if k in ("oda", "aday"):
            taraf = "kaldirac" if arg and arg[0].startswith("k") else "spot"
            return self._kadro_metni(taraf, ("oda", "deneme") if k == "oda" else ("aday",))
        if k == "trader" and arg:
            return self._trader_metni(" ".join(arg))
        if k == "kasa":
            return self._kasa_metni()
        if k == "cuzdan":
            return await self._cuzdan_metni()
        if k == "cek":
            return self._cek(arg)
        if k == "kurallar":
            return "<b>Kurallar</b> (Sekreter defteri, canlı ayarlardan)\n" + "\n".join(
                f"• {MT.E(r['metin'])}" for r in m.ayar.kurallar())[:3900]
        if k == "ajanlar" and not m.ajanlar:
            return "Ajanlar henüz hazır değil (motor yeni açıldı), biraz sonra tekrar deneyin."
        if k == "ajanlar" and m.ajanlar:
            out = ["<b>Ajanlar</b>"]
            for a in m.ajanlar.ajanlar:
                son = m.db.one("SELECT metin FROM ajan_not WHERE ajan=? ORDER BY id DESC LIMIT 1", (a.kod,))
                out.append(f"<b>{a.ad}</b> · {a.unvan}" + (f"\n  {MT.E(son['metin'][:160])}" if son else ""))
            return "\n".join(out)
        if k == "konsey":
            rows = m.db.q("SELECT id, baslik, durum, karar_notu, kaynak FROM oneri ORDER BY id DESC LIMIT 8")
            return "<b>Konsey · son kararlar</b>\n" + "\n".join(
                f"#{r['id']} {MT.E(r['baslik'])} — {r['durum']} ({MT.E(r['karar_notu'] or '')})" for r in rows) if rows else "Kayıt yok"
        if k == "ayar" and len(arg) >= 2 and m.ajanlar:
            yol, deger = arg[0], " ".join(arg[1:])
            if yol.startswith(("anahtar.", "genel.mod_")):
                return f"<b>{MT.E(yol)}</b> Telegram'dan değiştirilemez (çekim adresi / gerçek para modu yalnız panelden)." 
            try:
                deger_j = json.loads(deger.replace(",", ".")) if deger[:1] in "[{0123456789-" or deger in ("true", "false") else deger
            except ValueError:
                deger_j = deger
            o = m.ajanlar.konsey.kullanici_komutu({yol: deger_j}, f"Telegram: {yol}")
            oylar = json.loads(o.get("oylar") or "{}")
            itiraz = [f"{v['ad']}: {v['gerekce']}" for v in oylar.values() if v["oy"] < 0]
            return f"<b>Ayar uygulandı</b> · {MT.E(yol)} = {MT.E(str(deger_j))}" + (
                "\nİtirazlar: " + MT.E("; ".join(itiraz)) if itiraz else "\nAjanların itirazı yok")
        if k in ("dur", "devam"):
            taraflar = ["spot", "kaldirac"] if not arg or arg[0] == "hepsi" else ["kaldirac" if arg[0].startswith("k") else "spot"]
            deg = {f"genel.durdur_{t}": k == "dur" for t in taraflar}
            if m.ajanlar:
                m.ajanlar.konsey.kullanici_komutu(deg, f"Telegram /{k}")
            else:
                m.ayar.ayarla(deg, "telegram")
            return f"Yeni girişler {'durduruldu' if k == 'dur' else 'açıldı'}: {', '.join(taraflar)} (açık işlemler kurallarla sürer)"
        return None

    def _taraf_metni(self, taraf: str) -> str:
        d = DR.taraf_durum(self.m, taraf, 5)
        k = d["kasa"]
        out = [f"<b>{'SPOT' if taraf == 'spot' else 'KALDIRAÇ'}</b> · kasa {usd(k['toplam_usd'])} "
               f"({yuzde(k['kar_zarar_pct'], 2)}) · {'GERÇEK' if d['mod'] == 'gercek' else 'SİM'}",
               f"Bugün {d['bugun'].get('acilan', 0)} açıldı, {d['bugun'].get('n', 0) or 0} kapandı · oda {d['oda']['n']}"
               f"+{d['oda']['deneme']} · aday {d['oda']['aday']}", "", "<b>Açık</b>"]
        for a in d["acik"][:20]:
            out.append(f"{MT.E(a['sembol'] or '?')} {('LONG ' if a.get('yon') == 'long' else 'SHORT ') if taraf != 'spot' else ''}"
                       f"{yuzde(a['sonuc'], 1)} · {MT.E(a['trader'])} · {sure(a['yas'])}")
        out += ["", "<b>Son kapananlar</b>"]
        for c in d["kapali"]:
            out.append(f"{MT.E(c['sembol'] or '?')} {yuzde(c['sonuc'], 1)} ({usd(c['pnl_usd'], True)}) · {c['neden']}")
        return "\n".join(out)

    def _kadro_metni(self, taraf: str, durumlar) -> str:
        lst = sorted(self.m.kayit.liste(taraf, durumlar), key=lambda t: -(t.get("puan") or 0))[:20]
        out = [f"<b>{'Ana oda' if 'oda' in durumlar else 'Aday kadro'} · {taraf}</b> ({len(lst)})"]
        for t in lst:
            prm = json.loads(t.get("param") or "{}")
            out.append(f"{MT.E(ad(t))} · puan {sayi(t.get('puan') or 0, 0)} · gölge n{prm.get('_n', 0)} "
                       f"ort {yuzde(prm.get('_ort'), 1)}" + (" · deneme" if t["durum"] == "deneme" else ""))
        return "\n".join(out)

    def _trader_metni(self, isim: str) -> str:
        t = self.m.kayit.adla("spot", isim) or self.m.kayit.adla("kaldirac", isim)
        if not t:
            return "Bulunamadı"
        prm = json.loads(t.get("param") or "{}")
        k = self.m.kadro[t["taraf"]]
        ts = k.test(t)
        out = [f"<b>{MT.E(ad(t))}</b> · {t['taraf']} · {DURUM_TR.get(t['durum'], t['durum'])} · puan {sayi(t.get('puan') or 0, 0)}",
               f"Neden: {MT.E(t.get('durum_neden') or '')}",
               f"Lab testi: son {ts['n']}/{ts['gerek']} gölge işlem toplam {yuzde(ts['toplam'], 1)}"
               + (" — geçti" if ts["gecti"] else "")]
        for p_ in (SPOT_P if k.taraf == "spot" else KAL_P):
            v, s = (prm.get("p") or {}).get(p_), (prm.get("s") or {}).get(p_)
            out.append(f"  {p_}: " + (f"sıra {sayi(s, 0)} (ham {sayi(v, 3)})" if isinstance(v, (int, float)) and s is not None
                                      else sayi(v, 3) if isinstance(v, (int, float)) else "— (35)"))
        if prm.get("bayrak"):
            out.append(f"Bayrak: {MT.E(prm['bayrak'])}")
        lider = prm.get("lider") or {}
        if lider:
            out.append("FOMO liderlik: " + " · ".join(f"{p} #{v.get('sira')} ({v.get('pnl') or 0:+,.0f}$)" for p, v in lider.items()))
        if t["durum"] in ("aday", "izleniyor"):
            try:
                out.append(f"Koltuk: {MT.E(k.koltuk_engeli(t))}")
            except Exception:  # noqa: BLE001
                pass
        return "\n".join(out)

    def _kasa_metni(self) -> str:
        out = ["<b>Kasa</b>"]
        for t in ("spot", "kaldirac"):
            o = self.m.kasa.ozet(t)
            out.append(f"<b>{'spot' if t == 'spot' else 'kaldıraç'}</b> ({'gerçek' if o['mod'] == 'gercek' else 'sim'}): {usd(o['toplam_usd'])} ≈ {sayi(o['toplam'], 4)} SOL · nakit "
                       f"{sayi(o['nakit'], 4) if t == 'spot' else usd(o['nakit'])} · açık {o['acik_n']} · kâr/zarar "
                       f"{yuzde(o['kar_zarar_pct'], 2)} · işlem tutarı {usd(o['islem_usd'])}"
                       + (f" · fazla {usd(o['fazla_usd'])}" if o["fazla_usd"] > 0 else ""))
        out.append(f"Kira iadesi (spot, toplam): {sayi(self.m.kasa.kira_geliri('spot'), 5)} SOL")
        return "\n".join(out)

    async def _cuzdan_metni(self) -> str:
        m = self.m
        out = ["<b>Cüzdanlar</b>", f"Spot: <code>{m.spot_cuzdan.adres}</code>",
               f"Kaldıraç (Hyperliquid): <code>{m.kal_cuzdan.adres}</code>",
               f"Ana cüzdan: <code>{m.ayar.get('anahtar.ana_cuzdan') or 'tanımlı değil'}</code>"]
        try:
            bal = await m.yurutucu.bakiye()
            out.append(f"Spot bakiye: {sayi(bal or 0, 4)} SOL")
        except Exception:  # noqa: BLE001
            pass
        return "\n".join(out)

    def _cek(self, arg: list[str]) -> str:
        m = self.m
        hedef = m.ayar.get("anahtar.ana_cuzdan")
        if not hedef:
            return "Ana cüzdan adresi tanımlı değil (Finans odasından girilir)."
        if len(arg) < 2:
            return "Kullanım: /cek spot 0,5  ya da  /cek spot fazla"
        taraf = "kaldirac" if arg[0].startswith("k") else "spot"
        if arg[1] == "fazla":
            cid = m.kasa.cekim_iste(taraf, None, hedef, hepsi_fazla=True)
        else:
            cid = m.kasa.cekim_iste(taraf, float(arg[1].replace(",", ".")), hedef)
        return f"Çekim talebi #{cid} alındı: en yakın güvenli anda gönderilecek (açık işlemler etkilenmez)."

    async def kapat(self):
        await self.api.kapat()
