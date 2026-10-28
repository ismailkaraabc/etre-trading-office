"""Ayarlar: settings.json (iç içe JSON). Program çalışırken dosya değişirse yeniden okunur.

Kod her ayarı kullanırken `cfg.risk.size_pct` gibi okur (referans tutmaz); dosya değişince yeni değer anında geçerli
olur. Bağlantı ayarları (keys, endpoints, web) değişirse çekirdek kendini yeniden başlatır.

v6 (11 Ekim 2026): bölümler sadeleştirildi. Eski bölümler (exits, roster, mirror, discover, trade.zone_*) açılışta
dosyadan temizlenir (yedek: settings_v5.json); roster.pool_max -> scout.pool_max, roster.auto_expand -> scout.auto_research.
"""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SETTINGS_PATH = ROOT / "settings.json"

DEFAULTS: dict = {
    "keys": {"fomo_api_key": "", "helius_rpc": "", "telegram_token": "", "telegram_chat_id": "",
             "rpc2_http": "", "rpc2_ws": "",   # 15 Ekim: ikinci sağlayıcı (Chainstack) - hız gerektirmeyen işler
             "jupiter_api_key": "",   # developers.jup.ag/portal (varsa api.jup.ag kullanılır)
             "birdeye_api_key": ""},  # isteğe bağlı: kadro yöneticisi Birdeye kaynağı (birdeye.so, ücretsiz paket 30k kredi/ay)
    "mode": "sim",      # sim = gerçek işlem yok | live = canlı defterin işlemleri cüzdandan GERÇEKTEN yapılır
    "paused": False,    # acil durdurma: yeni giriş yok (açık pozisyonların çıkışları yine yönetilir)
    "trade": {
        "extra_latency_sec": 3.0,      # SİM: işlemimizin zincire girmesi için beklenen süre
        "fee_sol": 0.0005,             # SİM: işlem başı ağ + öncelik ücreti (her alım ve satım için ayrı)
        "ata_rent_sol": 0.00204,       # yeni token hesabı kirası (hesap kapatılınca geri gelir)
        "rent_refunded": True,         # SİM: kira satıştan sonra geri alınmış sayılır
        "close_fee_sol": 0.000005,     # token hesabını kapatma işleminin ücreti
        "slippage_bps": 1500,          # gerçek SATIŞTA izin verilen azami kayma (%15; çıkış her koşulda olmalı)
        "slippage_bps_buy": 800,       # gerçek ALIMDA azami kayma (%8)
        "priority_fee_pct": 0.5,       # gerçek işlemde öncelik ücreti tavanı: işlem tutarının %'si
        "max_entry_delay_sec": 15,     # trader'ın işleminden bu kadar sn sonra ulaşan alıma girilmez
        "max_round_trip_loss_pct": 15, # al-sat maliyeti (likidite/honeypot) bunu aşarsa girilmez
        # TOPLAM GİRİŞ+ÇIKIŞ MALİYETİ (13 Ekim): fiyat etkisi/makas (al-sat teklifi) + vergi + ağ/öncelik ücretleri + tip
        # + geri gelmeyen kira, tutara oranla bunu aşarsa girilmez (0 = kapalı)
        "max_total_cost_pct": 8,
        "skip_freezable": True,        # dondurma yetkisi olan token'lara girilmez
        "max_transfer_fee_bps": 100,   # Token-2022 transfer vergisi bu kadar baz puana kadar olanlara girilir
        "crowd_window_min": 30,        # kalabalık penceresi (bkz. brain.crowd_skip_at)
        "untradable_ttl_min": 15,      # Jupiter "not tradable" dediği token'a bu kadar dk tekrar teklif sorulmaz
        "feature_wait_sec": 3.0,       # token bilgisi (yaş, likidite) için karar anında en fazla bu kadar sn beklenir
    },
    "live": {
        "start_balance_sol": 1.65,     # SİM kasası. Gerçek modda cüzdan bakiyesi kullanılır
        "paper_exact": False,          # 17 Ekim: mode='sim' iken gerçek modun bütün giriş kuralları (birebir SİM)
        "sim_since": 0,                # SİM kasası bu andan sonra açılan sim pozisyonlarını sayar (yeniden başlangıç)
        "max_open": 8,                 # keşif dışı (katı) girişlerde azami açık pozisyon
        "reserve_sol": 0.05,           # cüzdanda ücretler için hep kalacak SOL
        "min_priority_lamports": 100_000,    # öncelik ücreti tabanı (0.0001 SOL)
        "max_priority_lamports": 1_000_000,  # öncelik ücreti tavanı (0.001 SOL)
        # HELIUS SENDER (12 Ekim akşam): işlem ayrıca Helius Sender'ın SWQOS yoluna gönderilir (ücretsiz plan dahil, kredi
        # harcamaz; bahşiş şart, swqos_only'de en az 5.000 lamport). Ölçüm: trader'dan sonra ortanca 9 blok, çoğu
        # gönderimden zincire girişte. Kurulamazsa / 3 kez üst üste zincire girmezse eski yola (Jupiter /swap) döner.
        "sender": True,
        "sender_tip_lamports": 10_000,       # 0,00001 SOL
    },
    # Kasa ve risk (oranlar kasa değerine göre; SİM ve CANLI aynı). Bkz. KASA_VE_RISK.md
    "risk": {
        "size_pct": 6.0,               # işlem tutarı = kasa değerinin %'si (keşif bunun yarısıyla girer)
        "min_size_sol": 0.05,
        "max_size_sol": 0.5,
        "max_price_impact_pct": 3.0,   # alımın fiyat etkisi bunu aşarsa tutar küçültülür
        "max_exposure_pct": 100,       # açık pozisyonların toplam maliyeti kasanın bu %'sini aşamaz (100 = tavan yok)
        "per_trader_max": 2,
        "max_entries_hour": 6,
        "max_entries_day": 30,
        "daily_loss_pct": 10,          # bugün kasa %10 düştüyse yarına kadar yeni giriş yok
        "weekly_loss_pct": 20,
        "dd_half_pct": 15,             # zirveden %15 düşüşte tutar yarıya iner
        "dd_pause_pct": 30,            # zirveden %30 düşüşte yeni giriş durur; elle devam ettirilene kadar
        # GERÇEK PARADA ZARARDAKİ TRADER (12 Ekim): son real_block_days günde bu trader'dan en az real_block_n gerçek
        # işlem kapanmış ve toplamı eksiyse ona gerçek para gitmez (laboratuvar ölçmeye devam eder). Eski işlemler
        # pencereden çıkınca kendiliğinden açılır. (0 = kapalı)
        "real_block_n": 4,
        "real_block_days": 7,
    },
    # Kumbara: kârı botun cüzdanından KENDİ ana cüzdanına otomatik aktarma (adres sadece panelden girilir)
    "vault": {
        "auto_sweep": True,
        "milestones": [[10, 20], [20, 20], [50, 20], [100, 20]],  # [kasa / yatırılan katı, aktarılacak %]
        "excess_cap_mult": 1.25,
        "min_transfer_sol": 0.05,
        "address_lock_hours": 24,
    },
    # Trader profili (profile.py): havuza alma/çıkarma için yapı (bot / hızlı al-sat / normal)
    "profile": {
        "window_days": 14,
        "min_buys": 6,
        "max_buys_day": 80,            # günde bundan fazla alım = bot
        "min_hold_min": 5,             # pozisyonun yarısını medyan bu kadar dk'dan önce satıyorsa hızlı al-sat
        "min_mcap_usd": 100000,
        "min_age_min": 60,
        "min_distinct": 4,
        "screen_max_tx": 80,           # aday ön elemesinde okunacak en fazla işlem (her biri 1 RPC isteği)
        "rescreen_days": 7,
        "screen_per_run": 15,
        "prune": True,                 # havuzdan profil kuralıyla çıkar: bot / hızlı al-sat
        "prune_min_buys": 20,
        "prune_bt_min_n": 8,
        "inactive_days": 3,
    },
    # KADRO YÖNETİCİSİ (scout.py): havuzu araştırır, ekler, çıkarır, Telegram'a bildirir. Havuzun işi beyne veri sağlamak.
    "scout": {
        "enabled": True,
        "dry_run": False,
        "auto_research": True,         # liderlik tablosu + kazanan token ortaklarından yeni aday ara
        "pool_max": 140,               # izlenen havuzun azami büyüklüğü
        "board_days": 14,              # karne penceresi (gün)
        "board_k": 10,                 # karne skoru büzülmesi: ort x n/(n+k)
        "idle_days": 2,                # bu kadar gündür yeni token alımı yoksa çıkar
        # 13 Ekim gece (kullanıcı: "daha çok onaylı trader"): lab seçimi (copy.select 'lab') pencerede lab_min_n sonuç ister;
        # günde lab_min_n / window_days'ten az YENİ token alan trader hiç onaylanamaz. Ölçüm (111 trader): profilde
        # günde <1 yeni token -> 5 sonuca 12-14 gün; 1-2 -> 5 gün; 2-5 -> 3 gün; ≥5 -> 1 gün.
        "accept_new_tokens_day": 1.0,  # ön eleme: taranan geçmişte günde en az bu kadar farklı token (0 = kapalı)
        "slow_days": 4,                # havuzda: son bu kadar günde lab'ın ölçebileceği hızda yeni token yoksa 'yavaş' çıkar
        "weak_min_n": 15,              # beyin karnesi zayıf: en az bu kadar laboratuvar sonucu ...
        "weak_score": -0.05,           # ... ve büzülmüş skor bundan kötü
        "untradable_min": 10,          # kopyalanamıyor: en az bu kadar zamanında gelen yeni alım ...
        "untradable_rate": 0.3,        # ... ve bunların bu orandan azı laboratuvara girebildi
        "guard_min_n": 8,              # en az bu kadar sonuçla skoru pozitif olan bot/kopyalanamaz diye çıkarılmaz
        "accept_buys_day": 2.0,        # kabul: günde en az bu kadar alım
        "accept_min_mints": 4,         # kabul: en az bu kadar farklı token
        "maintain_hours": 6,
        "research_hours": 8,
        "screen_per_run": 25,          # bir araştırmada zincir geçmişi incelenecek en fazla yeni cüzdan
        "add_per_run": 8,
        "protect_days": 3,             # yeni eklenen bu kadar gün otomatik çıkarılmaz
        "manual_protect_days": 14,     # panelden eklenen bu kadar gün otomatik çıkarılmaz
        "readd_days": 14,              # çıkarılan bu kadar gün sonra yeniden aday olabilir (bot hariç)
        "report_max_names": 25,
        # kazanan token ortakları: son winner_hours saatte en az winner_mult kat yükselen token'ların FOMO sahipleri
        "holder_tokens": 3,
        "winner_mult": 2.0,
        "winner_hours": 48,
        "holder_min_cost_usd": 100,    # ortak en az bu kadarla girmiş olmalı
        "holder_requery_days": 7,
        "min_credits": 40000,          # FOMO kredisi bunun altına inerse ortak kaynağı kullanılmaz
        "lb_windows": ["7d", "30d", "all"],
        # öncü cüzdanlar (zincir): kazanan token'larda trader'ımızdan önce alanlar
        "leader_hours": 72,            # bu kadar saatteki laboratuvar kazananları
        "lead_window_min": 30,         # trader'ımızın alımından önceki bu kadar dakika
        "leader_tokens": 4,            # bir araştırmada en fazla bu kadar token
        "leader_max_tx": 150,          # token başına en fazla bu kadar işlem okunur (1 RPC / işlem)
        "leader_rpc_per_run": 700,     # bir araştırmada öncü taramasının RPC bütçesi
        "leader_min_usd": 100,         # öncü alım en az bu kadar $
        "leader_min_hits": 2,          # en az bu kadar farklı kazananda öncü olan cüzdan aday olur
        "leader_min_lead_sec": 20,     # trader'ımızdan en az bu kadar sn önce almış olmalı (aynı anda alan = kopya bot)
        "birdeye_tokens": 3,           # Birdeye anahtarı varsa: araştırma başına en fazla bu kadar token
        "swap_per_run": 3,             # havuz doluyken uygun aday için en fazla bu kadar negatif karneli trader çıkar
        "swap_min_n": 8,               # ... karnesinde en az bu kadar laboratuvar sonucu olan
        # GeckoTerminal (12 Ekim akşam, FOMO dışı kaynak; ücretsiz, anahtarsız): Solana'da öne çıkan havuzların son
        # işlemlerinden alıcı cüzdanlar aday olur (ön eleme + kopya onayı her zamanki gibi). 0 = kapalı.
        "gt_pools": 8,                 # araştırma başına okunacak öne çıkan havuz
        "gt_min_liq_usd": 20000,       # bundan sığ havuzlar atlanır
        "gt_min_usd": 200,             # bir havuzda en az bu kadar $ alım yapan cüzdan aday
        "gt_max_trades": 12,           # bir havuzda bundan çok işlemi olan cüzdan bot sayılır
    },
    # KOPYA SİSTEMİ (kopya.py, v7, 11 Ekim akşam): ANA SİSTEM. Kendi parasıyla kârlı trader'ı seç, yeni alımına en
    # yakın fiyatla gir; 2x'te yarısını sat, kalanı kademeli; trader kısmen satarsa aynı oranda, tamamını satarsa hepsini
    # sat. Süre sınırı yok. Açıkken gerçek/SİM canlı defter kararını beyin değil bu sistem verir (laboratuvar ölçmeye devam).
    "copy": {
        "enabled": True,
        # SEÇİM KAYNAĞI (13 Ekim gece, kullanıcı: "geçmişe değil geleceğe güveniyorum"): "lab" = gerçek para yalnız,
        # trader'ı izlemeye başladığımızdan beri laboratuvarda canlı kuralla (lab_arm kolu) kopyaladığımızda kâr ettiğimiz
        # trader'lara; trader'ın kendi geçmiş kârına bakılmaz. "own" = eski kural (kendi işlemlerinden puan).
        "select": "lab",
        "lab_arm": "copy15s30",        # canlı kuralın lab ikizi (1,5x merdiven, %30 stop, aynalama)
        "lab_min_n": 5,                # pencerede en az bu kadar lab kopya sonucu (kapanmış ya da 2 sa'ten eski açık)
        "window_days": 7,              # trader seçimi: kendi işlemlerinin bakıldığı pencere (gün)
        "min_trades": 8,               # pencerede en az bu kadar işlem (kapanmış ya da 2 sa'ten eski açık)
        # KADEMELİ ONAY (12 Ekim akşam, kullanıcı): işlem sayısı min_trades'ten azsa çok yüksek kârla da onay olur.
        # [en az işlem, işlem başı en az %, en iyi hariç en az %]; diğer şartlar ($ kârı, ilk satış süresi) aynen geçerli.
        # Not: 3-7 işlemde yüksek getiri çoğu zaman şanstır (tek 10x); geçmişte bu kademelerden 9 işlem çıkıyor (hepsi eksi,
        # örnek yorumlanamayacak kadar küçük). [] = kapalı.
        "tiers": [[3, 100, 50], [5, 50, 25]],
        "min_roi_pct": 0,              # işlem başı ortalama getirisi (eşit ağırlık) bundan büyük olmalı (%)
        "require_ex_best": True,       # en iyi işlemi hariç de kârlı olmalı (tek şanslı işlemle seçilmez)
        "require_usd_profit": True,    # toplam $ kârı (açıklar bugünkü fiyatla) pozitif olmalı
        "min_hold_sec": 120,           # ilk satışını medyan bu kadar sn'den sonra yapmalı (saniyelik al-sat kopyalanamaz)
        "refresh_min": 10,             # kadro puanı yenileme aralığı (dk)
        # 12 Ekim akşam (kullanıcı: "limit emir gibi"): trader'ın fiyatına %1 yakınsa hemen gir, değilse düşüş beklemesi
        # (aşağıda) trader'ın fiyatı +%1'e inerse girer. Eski: 15 / bekleme hedefi 0.
        "max_chase_pct": 1,            # dolum trader'ın fiyatından bu kadar % pahalıysa hemen girme
        # DÜŞÜŞ BEKLEME (12 Ekim): fiyat kaçtıysa hemen vazgeçme; trader tamamını satmadıkça chase_wait_min dk boyunca
        # her chase_wait_sec sn'de teklif al, dolum trader'ın fiyatına (+chase_wait_pct %) inerse gir. Aynı anda en
        # fazla chase_wait_max token izlenir (Jupiter isteği). (chase_wait_min 0 = kapalı, eskisi gibi atla)
        "chase_wait_min": 20,
        "chase_wait_pct": 1,
        "chase_wait_sec": 15,
        "chase_wait_max": 4,
        # TEPE KURALI (12 Ekim gece, kullanıcı: "%10'u geçip geri geldiyse girmemeli"): fiyat trader'ınkinin bu kadar %
        # üstüne çıktıysa (sinyalde ya da beklerken) geri dönüş = yükseliş bitti, çöküş -> girilmez. Örnek EQsU: sinyalde
        # +%53, tepe +%55, çöküşte trader fiyatından girildi, 32 sn'de -%55. Mum replay (onaylı trader'lar, bekleyip
        # girilenler): tepe <%10 -%18, %10-30 -%17, %30-100 -%27; kural toplamı -%16,1 -> -%12,3 (n106 -> 59). 0 = kapalı.
        "chase_wait_peak_pct": 10,
        # TEKRAR GİRİŞ BEKLEMESİ (11 Ekim gece): bu token'dan son X dk'da çıktıysak (gerçek defter ya da laboratuvarın
        # runner/kopya kolu) başka trader'ın alımıyla yeniden girilmez. Ölçüm (laboratuvar, 7 gün): böyle girişler
        # runner -%20 (n 59) / t10 -%10 (n 76) / tp2 -%12 (n 43); genelde -%7 / +%1 / +%3. (0 = kapalı)
        "reentry_cooldown_min": 30,
        # İNANCA GÖRE TUTAR (12 Ekim gece, kullanıcı): trader'ın bu alımı, son 7 gündeki kendi alımlarının medyanının kaç
        # katı (en az conviction_min_n alım varsa). [[eşik, çarpan], ...]: oran ≥ eşik olan en büyük satırın çarpanı.
        # Mum replay (onaylı trader'lar, yeni merdiven): ≤0,5x -%37 (n14), 0,5-1,5x -%25 (n59), 1,5-3x -%15 (n42),
        # ≥3x -%4 (n59) - hepsi eksi, ama büyük alım = daha az kötü. Tutar yine risk.min/max_size_sol içinde. [] = kapalı.
        "conviction": [[0, 0.5], [0.5, 1.0], [1.5, 1.5], [3, 2.0]],
        "conviction_min_n": 5,
        # 14 Ekim (kullanıcı): çarpan trader'ın alımının MUTLAK $ tutarından ("usd") ya da eski kural olan kendi
        # medyanının katından ("rel"). usd tablosu: <100$ 1x, 100$ 1,1x, 200$ 1,2x ... 900$ 1,9x, ≥1000$ 2x.
        # Ölçüm (lab cl, 13-14 Ekim n729, ≥20$): alım $ dilimleri arasında getiri farkı yok (20-50$ -%8, 100-300$
        # -%7,5, ≥1000$ -%8,2) -> beklenen etki ~0, yalnız büyük alımlarda tutar artar.
        "conviction_mode": "usd",
        "conviction_usd": [[0, 1.0], [100, 1.1], [200, 1.2], [300, 1.3], [400, 1.4], [500, 1.5], [600, 1.6],
                           [700, 1.7], [800, 1.8], [900, 1.9], [1000, 2.0]],
        # KALABALIK ÖNCELİĞİ (12 Ekim gece, kullanıcı): FOMO takipçisi ≥ crowd_followers olan trader'ın ya da
        # ≥ crowd_usd'lik alımında takipçiler aynı token'a koşar -> alım sabit (yüksek) öncelik ücretiyle gönderilir.
        # Ölçüm: txs.ctx 'crowd' + zincir bloğu farkı. crowd_priority_lamports 0 = kapalı.
        "crowd_followers": 10000,
        "crowd_usd": 3000,
        "crowd_priority_lamports": 300_000,   # 0,0003 SOL (normal 'veryHigh' tahmini ~0,0001)
        # 12 Ekim akşam (v8, kullanıcı kararı): 1,5x'te ana para (kalanın 2/3'ü), 3x/6x'te kalanın yarısı, 12x'te hepsi.
        # Önceki v7: [[2, .5], [4, .5], [8, .5], [16, 1]]. Laboratuvarda ikisi yan yana ölçülür (copy / copy15 kolu).
        "tp": [[1.5, 0.6667], [3, 0.5], [6, 0.5], [12, 1.0]],   # [fiyat katı, KALANIN satılacak oranı]
        "stop_pct": 50,                # değer girişin bu kadar % altına inerse hepsi (0 = kapalı)
        # 13 Ekim (kullanıcı kararı): uzun bekleyen pozisyonda süreye bağlı kâr hedefi. [saat, en az kâr %]: pozisyon
        # bu kadar saattir açıksa ve toplam değeri (satılanlar dahil, ücret düşülmüş) maliyetin bu kadar % üstündeyse
        # hepsi satılır. En uzun geçen süre geçerli. Replay: işlem başı +0.1..+0.3 puan (az işlemi etkiler). [] = kapalı.
        "age_tp": [[6, 10], [12, 5], [18, 3], [24, 1]],
        # Süreli stop (13 Ekim, kullanıcı kararı): [saat, en çok zarar %]: bu kadar saattir açık ve toplam değer maliyetin
        # bu kadar % altındaysa hepsi satılır. Replay: lab +0.42 (iki yarıda da +), canlı fiyat yolu +0.32 puan/işlem. [] = kapalı.
        "age_sl": [[1, 20], [2, 10], [4, 5]],
        # 14 Ekim gece (kullanıcı; lab fikir kolları 2 günde önde: 4-3 +2,0 / 3-5 +1,2 / 3-3 +1,0 puan, lab eşi 'cl2'):
        # BÖLÜNMÜŞ GİRİŞ: ilk alım tutarın yarısı (en az risk.min_size_sol); kalan, split_sec içinde fiyat trader'ın alım
        # fiyatının split_dip_pct altına inerse alınır (yalnız trader fiyatı bizim girişimizin altındaysa - lab kuralı).
        "split_enabled": True,
        "split_first": 0.5,
        "split_sec": 600,
        "split_dip_pct": 2,
        "split_min_sol": 0.01,         # ikinci alım bundan küçük kalacaksa bölünmez
        # BAŞKA TRADER SATINCA ÇIK: aynı token'ı tutan başka (havuzdaki) bir trader tutuğunun en az bu kadarını satarsa hepsi.
        "other_sold": True,
        "other_sold_frac": 0.5,
        # SATIŞ BASKISINDA ÇIK: Dexscreener 5 dk'da satış sayısı ≥ 10 ve ≥ 2 x alım (açık gerçek pozisyonlar 15 sn'de bir).
        "sell_pressure": True,
        "mirror_min_sol": 0.005,       # trader'ın kısmi satışından bizim dilimimiz bundan küçükse birikir (ücrete değsin)
        "warmup_trades": 30,           # kopya sisteminin ilk bu kadar girişi ...
        "warmup_mult": 0.5,            # ... bu çarpanla (yarım tutar; mekanik hataya karşı)
        "kill_n": 5,                   # onaylı trader'ı kopyalamaktan bizim sonucumuz: en az bu kadar işlem ve ...
        "kill_loss_units": 2.0,        # ... toplam zarar bu kadar pozisyonu (getiri toplamı ≤ -2) geçerse askıya al
        "suspend_hours": 72,
    },
    # BEYİN (brain.py): laboratuvar (her yeni alımda 8 çıkış yöntemi sanal) + öğrenilen modelle canlı defter kararı
    "brain": {
        "enabled": True,
        "lab_max_open": 3000,
        "refresh_min": 10,
        "explore": True,               # KEŞİF = ANA SİSTEM: katı şart geçmeyen durumda Thompson örneklemesiyle yarım tutar
        "explore_real": False,         # True: gerçek modda da keşif çalışır (panelden canlıya geçiş yine deneme şartlı)
        "explore_limits": False,       # False: keşifte sayı sınırları yok; zarar/düşüş/toplam açık korumaları geçerli
        "crowd_skip_at": 1,            # aynı token'ı son crowd_window_min dk'da en az bu kadar başka trader aldıysa girme
        "max_chase_pct": 10,           # dolum trader'ın fiyatından bu kadar % pahalıysa girme (0 = kapalı). 10 Ekim gece: %10-30
                                       # arası laboratuvarda iki yarıda da zararlı (t10 −3/−18, n33); gerçekte 5-30 arası −19/−5
        "max_bs5m": 2.0,               # son 5 dk alım hacmi / satım hacmi bu kadar ve üstüyse girme (0 = kapalı). İki yarıda da
                                       # zararlı: t10 −5/−16 (n61), tp2 −9/−61 (n10) = momentum tepesinden alım
        "min_liq_usd": 20000,          # LİKİDİTE BANDI (11 Ekim): token havuz likiditesi ($) bundan azsa girme (0 = kapalı).
                                       # Ölçüm (14 gün, ilk alım, 10 dk, lab ölçeği): $20–100k +%6,6 [+0,9, +12,9], 7 günün 6'sı
                                       # kârlı, en iyi 5 hariç +%2,6; <$20k −%2,4; ≥$100k −%0,3. Laboratuvar (gerçek teklif) aynı
                                       # sıra: t10 band +%2,3 / <$20k +%0,4 / ≥$100k −%2,0 (4 yöntemde de band en iyi). Gerçek para:
                                       # <$20k 20 işlemde −%20/işlem. Likidite bilinmiyorsa filtre uygulanmaz; laboratuvar etkilenmez.
        "max_liq_usd": 100000,         # ... bundan çok ya da eşitse girme (0 = kapalı): büyük token'da 10 dk'lık kenar maliyeti karşılamıyor
        "live_stop": 0.5,              # süre yöntemleri (t2/t10/t30) ve follow'da değer girişin bu kadar altına inerse sat (0 = kapalı)
        "proven_only": True,           # GERÇEK modda gerçek para yalnız laboratuvarda kanıtlı trader'a (kendi yöntemiyle)
        "proof_n": 8,                  # kanıt: bir yöntemde en az bu kadar geçerli laboratuvar sonucu
        "proof_mints": 6,              # ... en az bu kadar farklı token
        "proof_halves": False,         # True: zaman sırasına göre iki yarı da kârlı olmalı (daha sert)
        "proof_window": 30,            # kanıt her yöntemde trader'ın son bu kadar sonucuna bakar
        # KILL SWITCH: kanıtlı trader gerçek parada bozulursa askıya alınır (yeniden kanıt = askıdan sonraki yeni sonuçlar)
        "kill_n": 5,                   # ilk kanıttan beri en az bu kadar gerçek işlem ve ...
        "kill_mean": -0.10,            # ... ortalama bundan kötüyse askıya al
        "kill_loss_units": 2.0,        # ya da toplam gerçek zarar bu kadar pozisyonu geçerse (getiri toplamı <= -2) askıya al
    },
    "monitor": {"interval_sec": 10, "quote_live_sec": 60, "noprice_live_sec": 10, "missed_sell_check_sec": 60,
                # STOP YAKINI (11 Ekim gece): 10 sn'lik turda stop'lar eşiğin 7-10 puan altında doldu (fiyat iki tur
                # arasında 0,52 -> 0,38; satış tetikten 0,3 sn sonra gerçekleşiyor = gecikme turda). Fiyatı giriş
                # katının altındaki gerçek pozisyonlar (en kötü fast_max tanesi) her fast_sec'te gerçek teklifle izlenir.
                # fast_max 1: satış emri de aynı Jupiter hakkını (10 istek / 10 sn) kullanır, stop anında 429 yenmesin.
                "fast_below": 0.7, "fast_sec": 4, "fast_max": 1,
                # ANLIK FİYAT (12 Ekim gece, poolwatch.py): gerçek pozisyonların havuzu WebSocket'ten dinlenir; havuz
                # fiyatı pool_poke_pct oynayınca hemen gerçek teklif alınır. WebSocket verisi Helius kredisi yer:
                # son 1 saatte pool_ws_max_mb_h MB'ı (~2 kredi / 0,1 MB) aşarsa oturum boyunca kapanır.
                "pool_ws": True, "pool_poke_pct": 5, "pool_ws_max_mb_h": 15,
                "audit_sec": 3600, "reconcile_sec": 20,
                "rpc_bg_rps": 5,                 # arka plan RPC istekleri saniyede en fazla
                "jup_limit": 10, "jup_window_sec": 10, "jup_reserve": 3,   # Jupiter ücretsiz anahtar: 10 istek / 10 sn
                "wallet_check_sec": 180},        # cüzdan bakiye/token kontrolü aralığı (işlem hareketi varken her tur)
    "notify": {
        "enabled": True,
        "status_minutes": 5,           # 14 Ekim: her X dakikada kasa + işlemler tek görsel, altyazısız (0 = kapalı)
        "trades_minutes": 0,           # kullanılmıyor (14 Ekim'den beri status_minutes görseline dahil)
        "stall_minutes": 60,           # zincir bağlıyken bu kadar dk sinyal gelmezse uyarı (0 = kapalı)
        "quiet_hours": [],             # bu saatler arasında durum mesajı gönderilmez (uyarılar ve gerçek işlemler gider)
        "daily_hour": 21,              # her akşam bu saatte günlük rapor
        "alerts": True,
    },
    "endpoints": {
        "jupiter": "https://api.jup.ag",
        "public_rpc": "https://api.mainnet-beta.solana.com",
        "fomo_api": "https://api.fomoapi.io",
        "fomo_ws": "wss://api.fomoapi.io/ws/alerts",
    },
    "web": {"port": 8765},
    "system": {"keep_display_on": True},   # Modern Bekleme'li dizüstüler: ekran kapanınca program askıya alınmasın
}

RESTART_SECTIONS = ("keys", "endpoints", "web")
LIVE_READY = False


def deep_merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def migrate(raw: dict) -> tuple[dict, bool]:
    """Eski ayar dosyasını v6 düzenine getir: taşınan anahtarlar, silinen bölümler. Döner: (temiz, değişti mi)."""
    raw = copy.deepcopy(raw or {})
    changed = False
    roster = raw.get("roster") or {}
    sc = raw.setdefault("scout", {})
    if "pool_max" in roster and "pool_max" not in sc:
        sc["pool_max"] = roster["pool_max"]
    if "auto_expand" in roster and "auto_research" not in sc:
        sc["auto_research"] = roster["auto_expand"]
    if "v5_holder_min_cost_usd" in sc:
        sc["holder_min_cost_usd"] = sc.pop("v5_holder_min_cost_usd")
    tr = raw.get("trade") or {}
    if "zone_wait_sec" in tr and "feature_wait_sec" not in tr:
        tr["feature_wait_sec"] = tr["zone_wait_sec"]
    for sec in list(raw):
        if sec not in DEFAULTS:
            raw.pop(sec)
            changed = True
    for sec, d in list(raw.items()):
        if isinstance(d, dict) and isinstance(DEFAULTS.get(sec), dict):
            for k in list(d):
                if k not in DEFAULTS[sec]:
                    d.pop(k)
                    changed = True
    return raw, changed


class Section:
    def __init__(self, d: dict):
        object.__setattr__(self, "_d", d)

    def __getattr__(self, k):
        try:
            return self._d[k]
        except KeyError:
            raise AttributeError(k) from None


class Settings:
    def __init__(self, path: Path = SETTINGS_PATH):
        self.path = Path(path)
        raw = self._read() or {}
        clean, changed = migrate(raw)
        self.data = deep_merge(DEFAULTS, clean)
        self.mtime = self._mtime()
        if changed and self.path.exists():
            try:
                bak = self.path.with_name(self.path.stem + "_v5.json")
                if not bak.exists():
                    bak.write_text(json.dumps(raw, ensure_ascii=False, indent=2), encoding="utf-8")
                self._write(clean)
            except OSError:
                pass

    def __getattr__(self, k):
        d = self.__dict__.get("data", {})
        if k not in d:
            raise AttributeError(k)
        v = d[k]
        return Section(v) if isinstance(v, dict) else v

    # -- dosya
    def _mtime(self) -> float:
        try:
            return self.path.stat().st_mtime
        except OSError:
            return 0.0

    def _read(self) -> dict | None:
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        except Exception:  # noqa: BLE001 - yarım yazılmış dosya: sonra tekrar dene
            return None

    def _write(self, data: dict):
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)
        self.mtime = self._mtime()

    def save(self):
        self._write(self.data)

    def update(self, patch: dict):
        self.data = deep_merge(self.data, patch)
        self.save()

    def reload_if_changed(self) -> set[str] | None:
        """Dosya dışarıdan değiştiyse yeniden oku. Dönüş: değişen üst bölümler (değişmediyse None)."""
        m = self._mtime()
        if not m or m == self.mtime:
            return None
        raw = self._read()
        if raw is None:
            return None
        new = deep_merge(DEFAULTS, migrate(raw)[0])
        changed = {k for k in set(new) | set(self.data) if new.get(k) != self.data.get(k)}
        self.data, self.mtime = new, m
        return changed

    # -- türetilmiş değerler
    @property
    def rpc_http(self) -> str:
        h = (self.data["keys"].get("helius_rpc") or "").strip()
        return h if h.startswith("http") else self.data["endpoints"]["public_rpc"]

    @property
    def jup_base(self) -> str:
        base = (self.data["endpoints"].get("jupiter") or "https://api.jup.ag").rstrip("/")
        if self.data["keys"].get("jupiter_api_key") and "lite-api.jup.ag" in base:
            return "https://api.jup.ag"
        return base

    @property
    def jup_headers(self) -> dict:
        k = (self.data["keys"].get("jupiter_api_key") or "").strip()
        return {"x-api-key": k} if k else {}

    @property
    def rpc2_http(self) -> str:
        h = (self.data["keys"].get("rpc2_http") or "").strip()
        return h if h.startswith("http") else ""

    @property
    def rpc2_ws(self) -> str:
        w = (self.data["keys"].get("rpc2_ws") or "").strip()
        return w if w.startswith("ws") else self.rpc2_http.replace("https://", "wss://").replace("http://", "ws://")

    @property
    def rpc_ws(self) -> str:
        return self.rpc_http.replace("https://", "wss://").replace("http://", "ws://")
