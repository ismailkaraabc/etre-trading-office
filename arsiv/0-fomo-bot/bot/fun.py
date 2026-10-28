"""Eğlence mesajları: her olaya (giriş, kâr, zarar, 2x, kademe, zirve koruması, seri...) duruma ve büyüklüğe göre
gaz veren bir mesaj eklenir.

Hazır mesaj havuzları kâr/zarar büyüklüğüne göre kademelidir (küçük kâr ile 10x aynı coşkuyla karşılanmaz).
Kullanıcının Ayarlar'daki kutulara yazdığı mesajlar da kâr/zarar havuzlarına karışır. Aynı mesaj üst üste
tekrar etmesin diye son kullanılanlar hatırlanır.

Yer tutucular: {trader} {token} {kar} {yuzde} {zincir} {sure} {kat} {tutar} {seri}
"""
from __future__ import annotations

import html
import random
from collections import deque

# --------------------------------------------------------------------------- hazır havuzlar
POOLS: dict[str, list[str]] = {
    "entry": [
        "🎯 {trader} tetiği çekti, biz de içerdeyiz! {token} BAŞLIYORUZ",
        "🚪 Kapı açıldı, {token} odasına girdik. Işıkları kapatın, şov başlıyor 🎬",
        "🧲 {trader} {token} aldı, biz de yapıştık. GÖLGE GİBİ TAKİPTEYİZ",
        "🛫 {token} uçağına bindik. Kemerler bağlansın, hedef: AY 🌕",
        "🎰 {token} kolu çekildi... Bakalım bu sefer ne düşecek",
        "👀 {trader} bir şey biliyor. Biz de {token} ile oyundayız",
        "🐺 Sürü ava çıktı: {trader} önde, biz arkada. Av: {token}",
        "⚡ {sure} bile beklemedik, {token} SEPETTE",
        "🧨 Fitil ateşlendi: {token}. Patlama yukarı mı aşağı mı, göreceğiz",
        "🏁 {token} yarışı başladı! {trader} pole pozisyonunda, biz hemen arkasında",
        "📡 Radar {trader} sinyalini yakaladı → {token} pozisyonu AÇILDI",
        "🍿 {token} filmine bilet aldık. Patlamış mısırlar hazır mı?",
        "🤝 {trader} ile ortaklık kuruldu. Konu: {token}. Hisse: {tutar}",
        "🚀 Motorlar ısınıyor... {token} GERİ SAYIM BAŞLADI",
        "🎲 Zarlar atıldı: {token}. Şans cesurdan yanadır!",
    ],
    "win_small": [
        "✅ Ufak ama tatlı: {token} {yuzde}. Damlaya damlaya göl olur 💧",
        "🪙 {kar} cebe girdi. Küçük kazanç da kazançtır, KASA BÜYÜYOR",
        "😌 {token}'den temiz çıkış: {yuzde}. Sakin, kontrollü, profesyonel",
        "🧃 Meyve suyu parası çıktı: {kar}. Devam!",
        "🎯 Nokta atışı! {trader} çıktı, biz de çıktık: {yuzde}",
        "📈 Yeşil yeşildir. {token} {yuzde} ile kapandı",
        "🧱 Tuğla tuğla örüyoruz: +1 kârlı işlem, {kar}",
        "🙂 {sure} içinde {kar}. Kimse şikayet etmesin",
    ],
    "win_mid": [
        "🔥 {token} YAKTI GEÇTİ! {yuzde} ile çıkış, {kar} kasada",
        "💪 İŞTE BU! {trader} yine haklı çıktı: {token} {yuzde}",
        "🤑 {kar} geldi, {sure} sürdü. Mesai böyle yapılır",
        "🖨️ Yazıcı çalışıyor: {token} {yuzde} BRRRRR",
        "😎 {token} bize güzel bir hikaye yazdı: {yuzde}. Sonraki bölüm geliyor",
        "🎉 Konfetiler hazır! {token} {kar} kazandırdı",
        "🍕 Bu akşam pizzalar {token}'den: {kar}!",
        "🏹 Hedefi 12'den vurduk: {token} {yuzde}",
        "📣 DUYDUNUZ MU? {trader} kopyalayan kazanıyor: {yuzde}",
    ],
    "win_big": [
        "🚀🚀 {token} FÜZE GİBİ! {yuzde} ile çıktık, {kar} CEBİMİZDE",
        "💰 PARA BASIYORUZ BEYLER! {token} {yuzde} 💰",
        "🦍 GORİL MODU AKTİF: {token} {yuzde}. Göğüslere vuruyoruz!",
        "👑 KRAL {trader}! {token} ile {kar} kazandırdı. TAÇ SENİN",
        "🔥🔥🔥 ALEV ALEV: {token} {yuzde}. İtfaiye çağırın!",
        "🏆 Şampiyonlar Ligi seviyesi işlem: {token} {yuzde}",
        "💎 ELMAS ELLER KAZANDI! {sure} sabır = {kar}",
        "📞 Ferrari bayisini arayın, {token} {yuzde} yaptı 🏎️",
        "🥂 Şampanyalar patlasın! {kar} — {token} ile tarih yazdık",
        "⚡ ŞİMŞEK HIZINDA {yuzde}! {token} parladı, biz hasat ettik",
    ],
    "win_moon": [
        "🌕🌕🌕 AYA ÇIKTIK!!! {token} {yuzde} — BU BİR TATBİKAT DEĞİLDİR",
        "🚨🚨 ALARM ALARM 🚨🚨 {token} {yuzde} YAPTI! {kar} KASADA!!!",
        "🐋 BALİNA AVI TAMAMLANDI: {token} {yuzde}. Bugün bayram ilan edildi 🎆",
        "🤯 AKLIMIZ DURDU: {sure} içinde {yuzde}! {trader} EFSANE MODDA",
        "👨‍🚀 HOUSTON, BİR SORUNUMUZ VAR: Kâr çok büyük! {token} {kar}",
        "🏰 {token} ile malikane temeli atıldı: {yuzde} 🏰",
        "📜 TARİHE GEÇECEK İŞLEM: {token} {yuzde}. Torunlarımıza anlatacağız",
        "🦄 TEK BOYNUZLU AT YAKALANDI: {token}! {kar} ✨",
        "🔱 {trader} TANRI MODUNDA! {token} {yuzde} — EKRAN GÖRÜNTÜSÜ ALIN",
        "💥💥 PATLADIK!!! {token} {yuzde} 💥💥 MAHALLEYE DUYURUN",
    ],
    "loss_small": [
        "😅 {token} sıyırdı geçti: {yuzde}. Burun kanamadı bile",
        "🤏 Minicik bir çizik: {kar}. Yara bandı yeter",
        "🍃 {token} rüzgar gibi geldi geçti, {yuzde}. Sıradaki!",
        "🧘 Ufak bir {kar}. Nefes al, nefes ver. Oyun devam",
        "🎟️ Bilet parası ödendi: {kar}. Asıl film sonra",
        "🚶 {token}'den sessizce çıktık ({yuzde}). Ayıp etmeden",
        "🪫 {token} şarjı bitti ({yuzde}). Fişi çektik, yenisini takıyoruz 🔌",
        "🐢 {token} kıpırdamadı bile: {kar}. Sıkıcı ama zararsız",
    ],
    "loss_mid": [
        "🫠 {token} bizi biraz üzdü: {kar} ({yuzde}). Moral bozmak YOK!",
        "📉 {trader} bu sefer ıskaladı, {token} {yuzde}. Kral da bazen düşer",
        "🎓 Okul harcı ödendi: {kar}. Diploma yolda",
        "🥊 Bir yumruk yedik ama ringdeyiz! {token} {yuzde}",
        "🌧️ {token} yağmuru: {kar}. Güneş yarın yine doğacak ☀️",
        "🔧 {token} arızalandı ({yuzde}). Tamire gerek yok, YENİSİNE GEÇİYORUZ",
        "🧊 Soğukkanlılık: {kar} gitti, strateji duruyor",
        "🔄 {token} olmadı, OLSUN! Bir sonraki {trader} sinyali bizim",
        "🏋️ Kas yapmak acıtır: {kar}. Ama böyle GÜÇLENİYORUZ",
    ],
    "loss_big": [
        "🛑 STOP ÇALIŞTI: {token} {yuzde}. Kemer bağlıydı, kaza ucuz atlatıldı",
        "🪂 Paraşüt açıldı! {token} düşerken biz {kar} ile atladık",
        "🧯 Yangın söndürüldü: {token} {yuzde}. Bina sağlam, devam!",
        "💀 {token} bizi ısırdı: {kar}. Ama zehir öldürmez, GÜÇLENDİRİR",
        "🤕 Acıdı ama geçecek: {token} {yuzde}. Stop-loss hayat kurtarır",
        "⚔️ Bu muharebe kaybedildi, SAVAŞ DEVAM EDİYOR: {token} {kar}",
        "🌪️ {token} hortumuna yakalandık ({yuzde}). Sığınaktan çıkıp yolumuza bakıyoruz",
    ],
    "rug": [
        "🕳️ {token} bir kara deliğe dönüştü. Rug çekildi, {kar} uzaya gitti 🛸",
        "🧹 {token} süpürüldü. Halıyı çektiler, biz de toz olduk: {kar}",
        "☠️ {token} R.I.P. — Satılamadı, sıfıra yazıldı. Saygı duruşu 🕯️",
        "🎪 {token} sirki kapandı, palyaçolar kaçtı. Zarar: {kar}",
        "🏃 Geliştirici kaçtı, {token} kaldı ortada. Ders: {kar} 📚",
    ],
    "initial": [
        "💰 ANA PARA KURTARILDI! {token} 2x yaptı, kalanı BEDAVA tutuyoruz 🎁",
        "🆓 RİSKSİZ MOD AÇILDI: {token}'de paramız geri geldi, gerisi hediye!",
        "🛡️ Kalkan devrede: {token} ana para cepte. Artık kaybetmek YOK",
        "🎁 {token} bize bedava bilet verdi! Ana para alındı, yolculuk sürüyor",
        "🔐 Kasaya kilitlendi: {kar}. {token}'de kalan kısım TAMAMEN KÂR",
        "😏 {token} 2x. Biz paramızı aldık, kalan kısımla keyif çatıyoruz",
    ],
    "ladder": [
        "🪜 {kat}x BASAMAĞI! {token}'den biraz daha kâr aldık, merdiven yukarı ⬆️",
        "🧗 {token} TIRMANIYOR: {kat}x! Bir parça daha kasaya",
        "🎢 {kat}x roller coaster! {token} yükselirken cebimizi dolduruyoruz",
        "🌾 HASAT ZAMANI: {token} {kat}x, ürünün bir kısmı ambara",
        "📈 {kat}x AŞILDI! {token} durmak bilmiyor, biz de kâr almayı",
        "🏔️ {token} {kat}x zirvesinde bayrak dikti 🚩 Kâr alındı!",
    ],
    "trailing": [
        "🎯 Zirvede sattık sayılır! {token} geri çekilince kârı koruduk: {yuzde}",
        "🦅 Kartal gibi: zirvede tur attık, düşüş başlayınca {kar} ile süzüldük",
        "🧠 AKILLI ÇIKIŞ: {token} zirveden düştü, biz {yuzde} ile çoktan yoldayız",
        "🏄 Dalganın tepesinde sörf yaptık, dalga kırılmadan indik: {kar}",
    ],
    "partial": [
        "✂️ {trader} biraz sattı, biz de makası çalıştırdık. {token}'de kalan duruyor",
        "🍰 Pastadan bir dilim aldık: {token}. Gerisi masada",
        "⚖️ Dengeli oyun: {trader} kısmi sattı, biz de aynısını yaptık",
    ],
    "streak": [
        "🔥 {seri} KAZANÇ ÜST ÜSTE! BU SERİ DURDURULAMAZ 🔥",
        "🎳 {seri} STRIKE ARKA ARKAYA! Kimse bizi durduramaz",
        "🌶️ ACI SERİ: {seri} kârlı işlem peş peşe! Isı yükseliyor",
        "👑 {seri} galibiyet serisi! Şampiyonluk kokusu geliyor",
    ],
}

# Eski sürümün varsayılanları (Ayarlar kutularında kalmış olabilir; ek mesaj olarak kullanılmaya devam eder)
DEFAULT_WIN = ""
DEFAULT_LOSS = ""
PLACEHOLDERS = "{trader} {token} {kar} {yuzde} {zincir} {sure} {kat} {tutar} {seri}"

_recent: deque[str] = deque(maxlen=40)


def split_lines(text) -> list[str]:
    if isinstance(text, (list, tuple)):
        return [str(t).strip() for t in text if str(t).strip()]
    return [ln.strip() for ln in str(text or "").splitlines() if ln.strip()]


def _held(minutes: float) -> str:
    if minutes < 60:
        return f"{max(1, round(minutes))} dk"
    h = minutes / 60
    return f"{h:.0f} saat" if h < 48 else f"{h / 24:.0f} gün"


class _Keep(dict):
    def __missing__(self, key):  # bilinmeyen {yer_tutucu} olduğu gibi kalsın, hata vermesin
        return "{" + key + "}"


def render(template: str, *, trader: str = "", token: str = "", pnl_usd: float = 0.0, pnl_pct: float = 0.0,
           chain: str = "", minutes: float = 0.0, mult: float = 0.0, size: float = 0.0, streak: int = 0) -> str:
    """Metni doldurur. Metin HTML olarak kaçışlanır (Telegram'da < & gibi karakterler bozmasın)."""
    values = {
        "trader": html.escape(str(trader)), "token": html.escape(str(token)), "zincir": html.escape(str(chain)),
        "kar": f"{'+' if pnl_usd >= 0 else '-'}${abs(pnl_usd):,.2f}", "yuzde": f"{pnl_pct:+.0f}%",
        "sure": _held(minutes), "kat": f"{mult:g}", "tutar": f"${size:,.0f}", "seri": str(streak),
    }
    try:
        return html.escape(template).format_map(_Keep(values))
    except (ValueError, IndexError):  # tek başına { gibi bozuk biçim -> metni olduğu gibi gönder
        return html.escape(template)


def exit_pool(pnl_pct: float, reason: str | None = None) -> str:
    """Çıkışın türüne ve büyüklüğüne göre havuz adı."""
    if reason == "unsellable_writeoff":
        return "rug"
    if reason == "trailing_stop" and pnl_pct > 0:
        return "trailing"
    if pnl_pct >= 400:
        return "win_moon"
    if pnl_pct >= 100:
        return "win_big"
    if pnl_pct >= 25:
        return "win_mid"
    if pnl_pct > 0:
        return "win_small"
    if reason == "stop_loss" or pnl_pct <= -35:
        return "loss_big"
    if pnl_pct <= -12:
        return "loss_mid"
    return "loss_small"


def choose(pool: str, cfg_notify=None, rng=random) -> str | None:
    """Havuzdan (kullanıcının ek mesajlarıyla birlikte) yakın zamanda kullanılmamış bir şablon seçer."""
    items = list(POOLS.get(pool, []))
    if cfg_notify is not None and pool.startswith(("win", "trailing")):
        items += split_lines(getattr(cfg_notify, "win_messages", []))
    elif cfg_notify is not None and pool.startswith(("loss", "rug")):
        items += split_lines(getattr(cfg_notify, "loss_messages", []))
    if not items:
        return None
    fresh = [t for t in items if t not in _recent] or items
    tpl = rng.choice(fresh)
    _recent.append(tpl)
    return tpl


def line(pool: str, cfg_notify=None, rng=random, **values) -> str | None:
    """Havuzdan seçip doldurulmuş mesaj satırı döner (eğlence mesajları kapalıysa None)."""
    if cfg_notify is not None and not getattr(cfg_notify, "fun_enabled", True):
        return None
    tpl = choose(pool, cfg_notify, rng)
    return render(tpl, **values) if tpl else None


def pick(cfg_notify, pnl_usd: float, rng=random) -> str | None:
    """Geriye dönük uyumluluk: kâr/zarar yönüne göre bir şablon."""
    return choose("win_mid" if pnl_usd > 0 else "loss_mid", cfg_notify, rng)
