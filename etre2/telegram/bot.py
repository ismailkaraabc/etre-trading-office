"""HABERCİ — Telegram yöneticisi (tüm mesajlar sessiz).

  * Olaylar: açılış / kapanış / kısmi satış, para çekme, uyarı, karar, fren — 45 sn'de bir bültende (tek görsel + kısa özet).
  * Her 5 dk durum görseli (spot + kaldıraç alt alta: kasa, bilanço, açık işlemler + toplam, son 3 kapanan); boşta (açık yok, yeni kapanış yok) saatte bir.
  * 23:55 gün sonu görseli (aynı tasarım, günün özeti).
  * Komutlar yalnız tanımlı sohbetten kabul edilir.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from datetime import datetime

from .. import durum as DR
from ..ayar import KORUMALI_ONEK, ayar_denetle
from ..gorsel.sayfa import ciz_sayfalar                    # 28 Kas: iki tam ekran sayfa (spot · kaldıraç); eski tek kart gorsel/mobil.py
from ..puan import KAL_P, SPOT_P
from ..yardim import maskele
from ..trader import DURUM_TR, ad
from ..yardim import sayi, sure, usd, yuzde
from . import metin as MT
from .api import TgApi


def taraf_coz(x: str) -> str | None:
    """19 Kas (2. dış inceleme): büyük/küçük harf duyarsız, yalnız bilinen adlar; bilinmeyen -> None (sessizce spot değil)."""
    x = (x or "").strip().lower().replace("ı", "i").replace("ç", "c")
    if x in ("spot", "s"):
        return "spot"
    if x in ("kaldirac", "k", "kal", "hl"):
        return "kaldirac"
    return None

log = logging.getLogger("haberci")


BULTEN_SN = 45          # ilk olaydan sonra bu kadar bekle, arada gelenleri aynı bültene topla
BULTEN_N = 10           # 19 Kas: bir bültende en çok bu kadar olay (bulten.ciz_bulten de 10 satır çizer)
TURLER = ("acilis", "kapanis", "kismi", "cekim", "uyari", "karar", "ara", "sistem")   # 2 Kas: kadro (oda) çıktı

# Tek kaynak: Telegram menüsü (setMyCommands), /yardim metni ve cevap() hep bu listeden. Listede olmayan komut yoktur.
KOMUTLAR = [
    ("durum", "Canlı durum görseli: kasa, açık işlemler (yatırılan / geri alınan / içeride / K/Z), son kapananlar"),
    ("gunluk", "Bugünün özeti görseli"),
    ("spot", "Spot: her açık işlemin yatırılan, geri alınan, içeride kalan ve toplam kârı"),
    ("kaldirac", "Kaldıraç (USDC): açık işlemler ve son kapananlar"),
    ("kasa", "Kasalar: toplam, nakit, açık işlem sayısı, başlangıçtan değişim; kanıt / risk özeti"),
    ("trader", "Bir trader'ın karnesi · /trader ad"),
    ("cuzdan", "Cüzdan adresleri ve spot bakiye"),
    ("cek", "Çekim · /cek spot 0,5 (SOL) · /cek spot fazla · /cek kaldirac 50 ($) · /cek kaldirac fazla"),
    ("kurallar", "İşlem kuralları"),
    ("bekci", "Bekçi karnesi: aktif kural hâlâ kârlı mı, giriş kaybı, kaldıraç piyasadan arındırılmış sonuç"),
    ("ayar", "Ayar değiştir · /ayar yol değer"),
    ("dur", "Yeni girişleri durdur · /dur · /dur spot · /dur kaldirac"),
    ("devam", "Yeni girişleri aç · /devam · /devam spot"),
    ("yardim", "Komut listesi"),
]
YETKILI = {"ayar", "cek", "devam"}       # /dur herkese açık (koruyucu)
KULLANIM = {"trader": "/trader ad  (örnek: /trader fauni)", "ayar": "/ayar yol değer  (örnek: /ayar spot.stop_pct 35  — yüzde)",
            "cek": "/cek spot 0,5  ·  /cek spot fazla  ·  /cek kaldirac 50  ·  /cek kaldirac fazla"}
YARDIM = "<b>etre · komutlar</b>\n" + "\n".join(f"/{k} — {MT.E(a)}" for k, a in KOMUTLAR)


# {baslangic}: kasaların başlangıcı (ayardan; sabit sayı yazılmaz) — Haberci.duyuru_metni doldurur
DUYURU = """<b>etre devrede</b>
Spot (Solana token, büyük alım kopyası) ve kaldıraç (Hyperliquid, trend: 6–40 gün yönü) ayrı kasalarla çalışır{baslangic}.
Her 5 dakikada durum görseli, 23:55'te gün sonu özeti, her işlemde teknik ayrıntılı bülten.
Komutlar için /yardim. Bütün mesajlar sessiz."""


class Haberci:
    def __init__(self, m):
        self.m = m
        self.api = TgApi(m.ayar)
        self._gorevler: set = set()
        self.son_durum = float(m.db.meta("tg_son_durum", 0) or 0)
        self.son_kapanis_id = int(m.db.meta("tg_son_kapanis", 0) or 0)
        self.son_gunsonu = m.db.meta("tg_gunsonu", "")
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

    def _gorev(self, coro) -> asyncio.Task:
        """Arka plan görevi: referansı kümede tutulur (olay döngüsü yalnız zayıf referans tutar; referanssız görev çöp
        toplayıcıya gidip sessizce durabilir), bitince kümeden düşer."""
        g = asyncio.create_task(coro)
        kume = self.__dict__.setdefault("_gorevler", set())
        kume.add(g)
        g.add_done_callback(kume.discard)
        return g

    def duyuru_metni(self) -> str:
        """İlk açılış duyurusu; başlangıç tutarı ve spot hesap birimi canlı ayardan."""
        try:
            bas = float(self.m.ayar.get("genel.baslangic_usd") or 0)
            sb = "USDC" if str(self.m.ayar.get("spot.birim") or "SOL").upper() == "USDC" else "SOL"
        except Exception:  # noqa: BLE001
            bas, sb = 0.0, ""
        ek = f"; simülasyonda her masa {usd(bas, ondalik=0)} ile başlar (spot {sb}, kaldıraç USDC)" if bas > 0 and sb else ""
        return DUYURU.format(baslangic=ek)

    async def calis(self):
        self._gorev(self._komut_dongu())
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
                    await self.api.mesaj(self.duyuru_metni())
                    await self.durum_gonder()
                onceki = self.aktif
                if self.aktif:
                    await self._olaylar()
                    await self._durum_zamani()
                    await self._gunsonu_zamani()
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
        # 19 Kas (dış inceleme): LIMIT 60 olay alınıp görsele yalnız ilk 10'u çiziliyor, 60'ın hepsi gönderildi işaretleniyordu
        # (11.+ olay — kritik uyarı dahil — kayboluyordu). Bülten başına en çok BULTEN_N olay; kalanı sonraki turda.
        # 26 Kas: planlayıcı ORDER BY id yüzünden birincil anahtar aralığını seçiyordu; tg_taban sıfırlamadan beri 1 olduğu için
        # her 3 sn'de BÜTÜN olay tablosu taranıyordu (56 bin satır; bekleyen tg=0 olayların hepsi 'atla'/'kadro', eşleşme yok).
        # Olay döngüsünü 8,3 sn'ye kadar kilitliyordu. (tg, tur, id) indeksiyle soğuk önbellekte 180 ms -> 1 ms, sonuç aynı.
        rows = self.m.db.q(f"SELECT * FROM olay INDEXED BY ix_olay_tg_tur WHERE tg=0 AND id>? AND tur IN ({','.join('?' * len(TURLER))})"
                           f" ORDER BY id LIMIT {BULTEN_N}", [taban, *TURLER])
        if not rows:
            return
        if time.time() - rows[0]["ts"] < BULTEN_SN and len(rows) < BULTEN_N:
            return
        idler = [o["id"] for o in rows]
        from ..gorsel.bulten import _satirlar, ciz_bulten, kural_seviye
        # 11 Kas: bülten panel işlem ayrıntısı kadar açık olsun -> pozisyon satırı (giriş fiyatı, zirve, kademe…) ve canlı kurallar
        try:
            kural = kural_seviye(self.m)
        except Exception:  # noqa: BLE001
            kural = {}
        rows = [dict(o) for o in rows]
        for o in rows:
            o["_kural"] = kural
            try:
                pid = json.loads(o.get("veri") or "{}").get("pozisyon")
                if pid:
                    o["_poz"] = self.m.db.one("SELECT giris_fiyat, zirve, dip, son_x, merdiven, ana_para, likidasyon, kaldirac,"
                                              " notional, durum_json FROM pozisyon WHERE id=?", (pid,)) or {}
                    if '"cep": "kosucu"' in (o["_poz"].get("durum_json") or ""):      # 28 Kas: cebin kendi seviyeleri (seçim cebi çekirdek kuralla çıkar)
                        o["_kural"] = kural_seviye(self.m, "kosucu")
            except Exception:  # noqa: BLE001
                pass
        gecerli = [o for o in rows if _satirlar(o, self.m.kayit)]
        if gecerli:
            say = {}
            for o in gecerli:
                k = {"acilis": "alım", "kapanis": "kapanış", "kismi": "kâr/kısmi satış"}.get(o["tur"]) or "bildirim"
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
            ok = await self.api.foto(png, alt, yedek_metin=False) if png else False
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
                # 24 Kas (Neon denetimi): atlanan olaylar 'gönderildi' (tg=1) işaretleniyordu -> akşam kontrolü göremiyordu.
                # tg=2 = gönderilemedi (yeniden denenmez, ama sayılır / bayraklanır).
                self._bulten_hata = 0
                self.m.db.x(f"UPDATE olay SET tg=2 WHERE id IN ({','.join('?' * len(idler))})", idler)
                return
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
        if now - self.son_durum < dk * 60 or now < getattr(self, "_durum_bekle", 0):
            return
        if not self._hareket_var() and now - self.son_durum < float(self.m.ayar.get("telegram.bos_durum_dk")) * 60:
            return
        await self.durum_gonder()

    async def durum_gonder(self, sohbet: str | None = None):
        sayfalar = await asyncio.to_thread(self._kart)
        ok = await self._sayfa_gonder(sayfalar, "", sohbet)
        if ok and not sohbet:
            self.son_durum = time.time()
            self.m.db.meta_yaz("tg_son_durum", self.son_durum)
            self._durum_hata = 0
        elif not ok and not sohbet:
            # 24 Kas (Neon denetimi): başarısız kart 3 sn'de bir yeniden çizilip gönderiliyordu -> artan bekleme (30 sn … 10 dk)
            self._durum_hata = getattr(self, "_durum_hata", 0) + 1
            self._durum_bekle = time.time() + min(600, 30 * 2 ** min(self._durum_hata - 1, 5))
        return ok

    def _kart(self, gun: bool = False) -> list[bytes]:
        """Durum sayfaları: [spot, kaldıraç] (PNG)."""
        veri = DR.tum(self.m)
        if gun:
            return ciz_sayfalar(veri, {t: DR.gun_ozeti(self.m, t) for t in ("spot", "kaldirac")})
        return ciz_sayfalar(veri)

    async def _sayfa_gonder(self, sayfalar: list[bytes], altyazi: str, sohbet: str | None) -> bool:
        album = getattr(self.api, "album", None)
        if album is not None:
            return await album(sayfalar, altyazi, sohbet=sohbet)
        tamam = True
        for n, p in enumerate(sayfalar):
            tamam = await self.api.foto(p, altyazi if n == 0 else "", sohbet=sohbet) and tamam
        return tamam

    async def _gunsonu_zamani(self):
        saat = self.m.ayar.get("telegram.gun_sonu") or "23:55"
        bugun = datetime.now().strftime("%Y-%m-%d")
        if datetime.now().strftime("%H:%M") >= saat and self.son_gunsonu != bugun:
            self.son_gunsonu = bugun
            self.m.db.meta_yaz("tg_gunsonu", bugun)
            await self.gunsonu_gonder()

    async def gunsonu_gonder(self, sohbet: str | None = None):
        sayfalar = await asyncio.to_thread(self._kart, True)
        s, k = DR.gun_ozeti(self.m, "spot"), DR.gun_ozeti(self.m, "kaldirac")
        alt = (f"<b>Gün sonu</b> · spot {usd(s['pnl_usd'], True)} ({s['n']} kapanış) · kaldıraç "
               f"{usd(k['pnl_usd'], True)} ({k['n']} kapanış)")
        try:
            ks = self._kasa_24s()
        except Exception:  # noqa: BLE001
            log.exception("gün sonu kasa değişimi")
            ks = ""
        if ks:
            alt += "\n" + ks
        kal = self.m.kalite.gun_ozeti() if getattr(self.m, "kalite", None) else ""   # 25 Eki: lab kalitesi satırı
        if kal:
            alt += "\n" + kal
        # 24 Kas (Neon denetimi S35): süresi dolmuş iki ölçümün (eşik takibi 9 Kas, kaldıraç ölçümü 12 Kas) satırları her gece
        # altyazıya ekleniyordu (ham '<' ile HTML'i de bozuyordu) -> kaldırıldı; modüller ve panel sayfaları duruyor.
        return await self._sayfa_gonder(sayfalar, alt, sohbet)

    def _kasa_24s(self) -> str:
        """12 Ara: gün sonunda yalnız kapanan işlemlerin K/Z'si yazılıyordu; trendde asıl hareket açık pozisyonlarda. Kasa
        serisinden son 24 saatin değişimi (açıklar dahil; yatırma / çekim düşülür). Spot SOL, kaldıraç $ biriminde."""
        now, parca = time.time(), []
        for taraf, ad in (("spot", "spot"), ("kaldirac", "kaldıraç")):
            mod = self.m.ayar.get(f"genel.mod_{taraf}") or "sim"
            son = self.m.db.one("SELECT ts, deger, deger_usd FROM kasa_seri WHERE taraf=? AND mod=? ORDER BY ts DESC LIMIT 1", (taraf, mod))
            eski = self.m.db.one("SELECT ts, deger, deger_usd FROM kasa_seri WHERE taraf=? AND mod=? AND ts<=? ORDER BY ts DESC LIMIT 1",
                                 (taraf, mod, now - 86400))
            if not son or not eski or now - son["ts"] > 3600 or now - 86400 - eski["ts"] > 3600:
                continue
            akis = 0.0
            for h in self.m.db.q("SELECT tur, sol FROM kasa_hareket WHERE taraf=? AND mod=? AND ts>? AND tur IN ('yatirma','cekim')",
                                 (taraf, mod, eski["ts"])):
                akis += abs(h["sol"] or 0) * (1 if h["tur"] == "yatirma" else -1)
            k = "deger" if taraf == "spot" else "deger_usd"
            ilk, fark = float(eski[k] or 0), float(son[k] or 0) - float(eski[k] or 0) - akis
            if ilk <= 0:
                continue
            tutar = f"{fark:+.4f} SOL" if taraf == "spot" else f"{fark:+.2f} $"
            parca.append(f"{ad} {tutar.replace('.', ',')} ({fark / ilk * 100:+.1f}%)".replace(".", ","))
        return ("Kasa 24 sa (açıklar dahil): " + " · ".join(parca)) if parca else ""

    # ------------------------------------------------------------------ komutlar
    async def _komut_dongu(self):
        """10 Kas: döngü çıplak create_task ile başlıyor ve içindeki tek korumasız satır (ofset yazımı; veritabanı kilitliyse
        hata verir) görevi sessizce öldürebiliyordu: Telegram komutları yeniden başlatmaya dek çalışmazdı."""
        while True:
            try:
                await self._komut_tur()
            except asyncio.CancelledError:
                raise
            except Exception:  # noqa: BLE001
                log.exception("Telegram komut döngüsü hata verdi, 5 sn sonra sürecek")
                await asyncio.sleep(5)

    async def _komut_tur(self):
        if True:
            if not self.aktif:
                await asyncio.sleep(10)
                return
            for u in await self.api.guncellemeler(self.ofset):
                self.ofset = max(self.ofset, int(u.get("update_id", 0)) + 1)
                self.m.db.meta_yaz("tg_ofset", self.ofset)
                msg = u.get("message") or u.get("channel_post") or {}      # 12 Kas: düzenlenen eski komut yeniden çalışmaz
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
                        # 10 Ara (Neon): hata metni HTTP URL'si (içinde API anahtarı) taşıyabilir -> gruba yalnız tür + maskeli kısa metin
                        await self.api.mesaj(f"Komut çalışmadı: {type(e).__name__}: {MT.E(maskele(str(e))[:120])}", sohbet)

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
            # 29 Kas: /durum ve /gunluk artık İKİ sayfa döndürür (liste) -> albüm. 28 Kas'ta kart sayfalara çevrilirken bu yol
            # güncellenmemişti: komut liste ile foto() çağırıp hata veriyordu (otomatik gönderim etkilenmedi).
            ok = (await self._sayfa_gonder(png, metin_, sohbet) if isinstance(png, list)
                  else await self.api.foto(png, metin_, sohbet))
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
        if k in ("spot", "kaldirac"):
            return self._taraf_metni(k)
        if k == "trader" and arg:
            return self._trader_metni(" ".join(arg))
        if k == "kasa":
            return self._kasa_metni()
        if k == "cuzdan":
            return await self._cuzdan_metni()
        if k == "cek":
            return self._cek(arg)
        if k == "bekci" and getattr(m, "bekci", None):
            return await m.bekci.karne()
        if k == "kurallar":
            return "<b>Kurallar</b> (canlı ayarlardan)\n" + "\n".join(
                f"• {MT.E(r['metin'])}" for r in m.ayar.kurallar())[:3900]
        if k == "ayar" and len(arg) >= 2:
            yol, deger = arg[0], " ".join(arg[1:])
            # 12 Kas güvenlik: yönetici listesi (telegram.*) ve nabız adresi de Telegram'dan değişmez — liste boşken
            # gruptaki biri kendini yönetici yapıp gerçek modda da yetkili kalabiliyordu
            if yol.startswith(KORUMALI_ONEK):
                return f"<b>{MT.E(yol)}</b> Telegram'dan değiştirilemez (çekim adresi / gerçek para modu yalnız panelden)." 
            try:
                deger_j = json.loads(deger.replace(",", ".")) if deger[:1] in "[{0123456789-" or deger in ("true", "false") else deger
            except ValueError:
                deger_j = deger
            red = ayar_denetle({yol: deger_j})          # 19 Kas: panelle aynı sınırlar (stop %0,3 / NaN reddedilir)
            if red:
                return f"<b>Ayar reddedildi</b> · {MT.E(red)}"
            o = m.ayar_komutu({yol: deger_j}, f"Telegram: {yol}")
            uyari = (o or {}).get("karar_notu") or ""
            return f"<b>Ayar uygulandı</b> · {MT.E(yol)} = {MT.E(str(deger_j))}" + (
                "\nUyarı: " + MT.E(uyari) if "uyarı" in uyari else "")
        if k in ("dur", "devam"):
            if arg and arg[0].lower() != "hepsi" and taraf_coz(arg[0]) is None:
                return "Taraf anlaşılamadı. Kullanım: /dur spot · /dur kaldirac · /dur hepsi"
            taraflar = ["spot", "kaldirac"] if not arg or arg[0].lower() == "hepsi" else [taraf_coz(arg[0])]
            deg = {f"genel.durdur_{t}": k == "dur" for t in taraflar}
            m.ayar_komutu(deg, f"Telegram /{k}")
            return f"Yeni girişler {'durduruldu' if k == 'dur' else 'açıldı'}: {', '.join(taraflar)} (açık işlemler kurallarla sürer)"
        return None

    def _taraf_metni(self, taraf: str) -> str:
        """2 Kas: her işlem yatırılan → geri alınan · içeride (K/Z'si) · toplam K/Z; $ önce."""
        d = DR.taraf_durum(self.m, taraf, 5)
        k, ay = d["kasa"], d.get("ayrim") or {}
        sol_kasa = taraf == "spot" and (k.get("birim") or "SOL") == "SOL"
        out = [f"<b>{'Spot' if sol_kasa else 'Spot · USDC' if taraf == 'spot' else 'Kaldıraç · USDC'}</b> · kasa {usd(k['toplam_usd'])}"
               + (f" ({sayi(k['toplam'], 3)} SOL)" if sol_kasa else "")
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
        """2 Kas: $ önce; SOL kasalı spot'ta başlangıçtan değişim = işlem kârı + SOL fiyat etkisi. 14 Kas (v3): spot kasası
        USDC ise SOL etkisi yoktur, tek satır; sonda kanıt / risk özeti (m.risk varsa)."""
        from .. import muhasebe as MH
        out = ["<b>Kasa</b>"]
        sol_kasa = True
        for t in ("spot", "kaldirac"):
            o, ay = self.m.kasa.ozet(t), MH.kasa_ayrimi(self.m, t)
            if t == "spot":
                sol_kasa = (o.get("birim") or "SOL") == "SOL"
            if t == "spot" and not sol_kasa:
                out.append(f"<b>Spot</b> ({'gerçek' if o['mod'] == 'gercek' else 'sim'}, USDC): {usd(o['toplam_usd'])}"
                           f" · nakit {usd(o['nakit'])} · açık {o['acik_n']} · başlangıçtan {usd(ay['degisim_usd'], True)}")
            elif t == "spot":
                out.append(f"<b>Spot</b> ({'gerçek' if o['mod'] == 'gercek' else 'sim'}): {usd(o['toplam_usd'])} ({sayi(o['toplam'], 4)} SOL)"
                           f" · nakit {usd(o['nakit'] * o['sol_usd'])} · açık {o['acik_n']}")
                out.append(f"  başlangıçtan {usd(ay['degisim_usd'], True)} = işlem kârı {usd(ay['islem_kari_usd'], True)}"
                           f" ({sayi(ay['islem_kari_sol'], 4, True)} SOL) + SOL fiyatı {usd(ay['sol_etkisi_usd'], True)}"
                           + (f" (SOL {usd(ay['sol_usd_bas'], ondalik=0)} → {usd(ay['sol_usd'], ondalik=0)})" if ay.get("sol_usd_bas") else ""))
            else:
                out.append(f"<b>Kaldıraç</b> ({'gerçek' if o['mod'] == 'gercek' else 'sim'}, USDC): {usd(o['toplam_usd'])}"
                           f" · serbest {usd(o['nakit'])} · açık {o['acik_n']} · başlangıçtan {usd(ay['degisim_usd'], True)}")
        kira = self.m.kasa.kira_geliri("spot")
        out.append(f"Kira iadesi (spot, toplam): {sayi(kira, 5)} SOL" if sol_kasa else f"Kira iadesi (spot, toplam): {usd(kira)}")
        out += self._risk_satirlari()
        return "\n".join(out)

    def _risk_satirlari(self) -> list[str]:
        """Kanıt / risk özeti: m.risk.ozet_satirlari() -> list[str] (Telegram HTML'i; nesne yoksa ya da hata verirse satır yok)."""
        risk = getattr(self.m, "risk", None)
        if risk is None:
            return []
        try:
            return [str(s) for s in (risk.ozet_satirlari() or []) if s]
        except Exception:  # noqa: BLE001
            log.exception("risk özeti satırları")
            return []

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
        if len(arg) < 2:
            return "Kullanım: /cek spot 0,5 (SOL) · /cek spot fazla · /cek kaldirac 50 ($) · /cek kaldirac fazla"
        taraf = taraf_coz(arg[0])
        if taraf is None:            # 19 Kas: 'Kaldirac' (telefon büyük harfi) sessizce spot SOL çekimine dönüyordu
            return "Taraf anlaşılamadı: /cek spot … ya da /cek kaldirac …"
        # 17 Kas: kaldıraç çekimi Arbitrum USDC adresine (panelde girilir), tutar $
        hedef = m.ayar.get("anahtar.ana_cuzdan_evm" if taraf == "kaldirac" else "anahtar.ana_cuzdan")
        if not hedef:
            return ("Kaldıraç çekim adresi (Arbitrum, 0x…) tanımlı değil (panelde Finans sayfasından girilir)." if taraf == "kaldirac"
                    else "Ana cüzdan adresi tanımlı değil (panelde Finans sayfasından girilir).")
        try:
            if arg[1] == "fazla":
                cid = m.kasa.cekim_iste(taraf, None, hedef, hepsi_fazla=True)
            else:
                cid = m.kasa.cekim_iste(taraf, float(arg[1].replace(",", ".")), hedef)
        except (ValueError, TypeError) as e:
            return str(e)
        return f"Çekim talebi #{cid} alındı: en yakın güvenli anda gönderilecek (açık işlemler etkilenmez)."

    async def kapat(self):
        await self.api.kapat()
