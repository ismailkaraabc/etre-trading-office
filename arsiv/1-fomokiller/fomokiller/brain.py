"""Beyin (strateji v5, 8 Ekim 2026): kendi kendine öğrenen giriş/çıkış seçimi.

Neden: v1→v4 dört kez tek tip kural (5 dk, 30 dk, 2x ana para...) 1–3 günlük veriye göre seçildi, hiçbiri sonrasında
tutmadı. v5 kuralı insan seçmez:
  1. LABORATUVAR (book='lab', kâğıt): havuzdaki her trader'ın her YENİ alımı (bölümün ilk alımı) gerçek alış teklifiyle
     açılır ve aynı giriş için ARMS'taki 8 çıkış yöntemi aynı anda sanal olarak izlenir (fiyat: Jupiter orta fiyatı,
     satış anında gerçek satış teklifi; teklif alınamazsa orta fiyat x (1 - ölçülmüş satış farkı)).
  2. ÖĞRENME: biten sanal çıkışlardan her DURUM (alım büyüklüğü x token yaşı = 16 hücre) ve her yöntem için net getiri;
     güven sınırı token-kümeli ve 128 karşılaştırmaya göre düzeltilmiş (Bonferroni z=3.36) + bootstrap %5 + en iyi
     işlem hariç + iki yarı şartı. Trader etkisi ayrı bir hücre değil, büzülmüş bir düzeltme (sadece ENGELLER).
  3. KARAR: yeni alım sinyalinde hücresinde şartları geçen bir yöntem varsa canlı defter (SİM; gerçek para ancak
     GATE + 0,01 SOL deneme ile) o yöntemle girer; tutar güven sınırına göre 0,5x–2x. Yoksa girmez (bu bir arıza değil).
Yöntemler, hücreler ve eşikler veri gelmeden ÖNCE yazıldı (data/reports/v5_tasarim_2026-10-08.md); değişiklik =
yeni sürüm + yeni brain_since. Canlı defterdeki pozisyonlar da çıkışta AYNI arm_step fonksiyonunu kullanır.
"""
from __future__ import annotations

import asyncio
import json
import logging
import math
import random
import time

log = logging.getLogger("brain")

VERSION = "v5"
BRAIN_DEF = "2"               # öğrenme tanımı sürümü (değişince brain_since yeniden başlar; 8 Ekim 23:50: boşluk kuralı,
                              # karar anı durumu signals.brain_cell)

# ---------------------------------------------------------------- yöntemler (sabit; değişirse yeni sürüm)
ARMS = ("t2", "t10", "t30", "tp15", "tp2", "trail", "follow", "runner", "hybrid", "copy", "copy15", "copy15s30",
        "cl", "cl_be", "cl_nl", "cl_ot", "cl_conf", "cl_split", "cl_sp", "cl_lq", "cl2")
ARM_TR = {
    "t2": "2 dk'da sat", "t10": "10 dk'da sat", "t30": "30 dk'da sat",
    "tp15": "1,5x'te sat (yoksa 30 dk, stop %60)", "tp2": "2x'te sat (yoksa 60 dk, stop %60)",
    "trail": "1,25x'ten sonra zirveden %25 düşünce sat (yoksa 60 dk, stop %50)",
    "follow": "trader %90+ satınca sat (en çok 24 sa)",
    "runner": "2x'te ana para, 5/10/20x kademe, zirveden %50, trader satışını oranında takip (24 sa)",
    "hybrid": "karma: 1,5x'te ana para, kalan zirveden %30 düşünce ya da trader yarısını satınca çıkar; "
              "20 dk'da hedef gelmezse çık, stop %35 (en çok 6 sa)",
    "copy": "kopya v7: 2x/4x/8x'te kalanın yarısı, 16x'te hepsi, trader satışını oranında takip, stop %50 (en çok 24 sa)",
    "copy15": "kopya v8: 1,5x'te ana para (2/3), 3x/6x'te kalanın yarısı, 12x'te hepsi, trader satışını oranında takip, "
              "stop %50 (en çok 24 sa)",
    "copy15s30": "kopya v8 + dar stop: copy15 ile aynı, yalnız stop %30 (en çok 24 sa)",
    "cl": "canlı kural eşi: copy15s30 + süreli kâr (6/12/18/24 sa: %10/5/3/1) + süreli stop (1/2/4 sa: -%20/10/5)",
    "cl_be": "canlı kural + kârda başa baş: değer +%20'yi gördükten sonra maliyete inerse çık (fikir 3-1)",
    "cl_nl": "canlı kural + kalkamayan: 15 dk'da değer +%5'i hiç görmediyse çık (fikir 3-2)",
    "cl_ot": "canlı kural + başka trader aynı token'ın %50+'sını satınca çık (fikir 3-5)",
    "cl_conf": "canlı kural, onaylı giriş: 3. dakikada fiyat trader fiyatının üstündeyse o fiyattan (+%2) gir, "
               "değilse girme (fikir 2-4)",
    "cl_split": "canlı kural, bölünmüş giriş: yarısı hemen, diğer yarısı 10 dk içinde fiyat trader fiyatının %2 altına "
                "inerse trader fiyatından (fikir 4-3)",
    "cl_sp": "canlı kural + satış baskısı: 5 dk'da satış sayısı alımın 2 katı ve en az 10 ise çık (fikir 3-3, Dexscreener)",
    "cl_lq": "canlı kural + likidite kaçışı: havuz likiditesi girişteki ilk kaydın %80'ine inerse çık (fikir 3-4, Dexscreener)",
    "cl2": "CANLI v2 eşi (14 Ekim gece): canlı kural + bölünmüş giriş (4-3) + başka trader satınca çık (3-5) + satış "
           "baskısında çık (3-3)",
}
# 13 Ekim gece (kullanıcı: "tüm fikirleri lab'e ekle"): fikir kolları. Yalnız ölçüm - gerçek paraya hiçbir yoldan girmez
# (LAB_ONLY: Brain.rows / keşif / kanıt bunları görmez). 'cl' = canlı kopya kuralının sabit eşi (canlı ayarlar değişse de
# bu tanım değişmez); diğerleri ona tek bir fikir ekler -> fark = fikrin etkisi, gerçek fiyat teklifiyle, ileriye dönük.
# Eşikler 13 Ekim fikir testinde (scratchpad ideas/defs.py) veriye bakmadan yazılanlarla aynı.
CL_ARMS = ("cl", "cl_be", "cl_nl", "cl_ot", "cl_conf", "cl_split", "cl_sp", "cl_lq", "cl2")
FLOW_ARMS = ("cl_sp", "cl_lq", "cl2")      # fikir.FlowWatch kaydını okur (st: sp = satış baskısı, lqr = likidite / ilk kayıt)
CL_LQ_FLOOR = 0.80
LAB_ONLY = frozenset(CL_ARMS)
SELF_ACC = ("cl_conf", "cl_split", "cl2")
SPLIT_ARMS = ("cl_split", "cl2")
OT_ARMS = ("cl_ot", "cl2")
SP_ARMS = ("cl_sp", "cl2")   # kendi giriş fiyatı / tutarı olan kollar (st: e = giriş fiyat katı, u = maliyet payı)
CL_AGE_TP = ((6, 0.10), (12, 0.05), (18, 0.03), (24, 0.01))   # (saat, en az değer kârı)
CL_AGE_SL = ((1, 0.20), (2, 0.10), (4, 0.05))                 # (saat, en çok değer zararı)
CL_BE_TRIGGER, CL_BE_FLOOR = 1.20, 1.00
CL_NL_SEC, CL_NL_PEAK = 900, 1.05
CL_OT_FRAC = 0.5
CL_CONF_SEC, CL_CONF_LATE, CL_CONF_COST = 180, 300, 0.02
CL_SPLIT_SEC, CL_SPLIT_DIP = 600, 0.02
COPY_STOP_CL = 0.7


def _tier(t, age_h):
    b = None
    for h, x in t:
        if age_h >= h and (b is None or h > b[0]):
            b = (h, x)
    return b


def cl_step(arm: str, st: dict, pm: float, age_s: float):
    """Fikir kolları. pm = satış fiyatı / POZİSYONUN giriş fiyatı; st['v'] = kolun toplam değeri / maliyeti (Lab yazar),
    st['tr'] = trader fiyatı / pozisyon giriş fiyatı. Döner arm_step gibi; ayrıca ("skip", neden) = bu kol girmedi."""
    mid = pm / 0.99
    if arm == "cl_conf" and "e" not in st:
        if age_s < CL_CONF_SEC:
            return None
        if age_s > CL_CONF_LATE:
            return "skip", "late"
        tr = st.get("tr")
        if st.get("tx") or not tr or mid < float(tr):
            return "skip", "conf_skip"
        st["e"], st["u"], st["t0"] = round(mid * (1 + CL_CONF_COST), 9), 1.0, age_s
        return None
    if arm in SPLIT_ARMS:
        st.setdefault("e", 1.0)
        st.setdefault("u", 0.5)
        tr = st.get("tr")
        if not st.get("f") and not st.get("sold") and age_s <= CL_SPLIT_SEC and tr and float(tr) < 1                 and mid <= float(tr) * (1 - CL_SPLIT_DIP):
            t = float(tr)                    # ikinci yarı trader fiyatından (limit emri) -> ortalama giriş
            st["f"], st["u"], st["e"] = 1, 1.0, round(1.0 / (0.5 + 0.5 / t), 9)
            st.pop("v", None)
    e = float(st.get("e") or 1.0)
    p = pm / e
    age = age_s - float(st.get("t0") or 0)
    st["peak"] = max(float(st.get("peak") or 1.0), p)
    if age >= MAX_H * 3600:
        return "all", "max_hold_time"
    v = float(st.get("v") or p)
    st["pv"] = max(float(st.get("pv") or 1.0), v)
    if p <= COPY_STOP_CL:
        return "all", "stop_loss"
    lad = COPY15_TP
    i = done = int(st.get("ladder") or 0)
    keep = 1.0
    while i < len(lad) and p >= lad[i][0]:
        keep *= 1 - lad[i][1]
        i += 1
    if i != done:
        st["ladder"] = i
        st["sold"] = 1
        if keep <= 1e-9:
            return "all", "take_profit"
        return "frac", round(1 - keep, 6), "ladder"
    ah = age / 3600
    a = _tier(CL_AGE_TP, ah)
    if a and v >= 1 + a[1]:
        return "all", "age_tp"
    b = _tier(CL_AGE_SL, ah)
    if b and v <= 1 - b[1]:
        return "all", "age_sl"
    if arm == "cl_be" and st["pv"] >= CL_BE_TRIGGER and v <= CL_BE_FLOOR:
        return "all", "breakeven"
    if arm == "cl_nl" and age >= CL_NL_SEC and st["pv"] < CL_NL_PEAK:
        return "all", "no_lift"
    if arm in SP_ARMS and st.get("sp"):
        return "all", "sell_pressure"
    if arm == "cl_lq" and st.get("lqr") is not None and float(st["lqr"]) <= CL_LQ_FLOOR:
        return "all", "liq_drop"
    return None
# KARMA (11 Ekim, kullanıcı: "trader gibi düşün"): birebir takip (follow) 13/13 trader'da zararlı (-%21 ort, %19
# kârlı) - trader satışını gördüğümüzde fiyat çoktan düşmüş oluyor. Karma çıkış trader'ın alımının yarattığı itişte
# ana parayı kurtarır, kalanı koşturur, trader çıkarken kalanla çıkar, itiş gelmezse beklemez. Eşikler veri
# görülmeden (önceden) seçildi; gerçek paraya yalnız kanıt kapısıyla girer.
HYB_TP, HYB_STOP, HYB_WAIT, HYB_TRAIL, HYB_MAX, HYB_SELL = 1.5, 0.65, 1200, 0.70, 6 * 3600, 0.5
MAX_H = 24.0                  # her yöntem en geç 24 saatte kapanır
STALE_H = 3.0                 # fiyatı bu kadar saattir alınamayan token: kalan kısım değersiz sayılır (ölü token)
LADDER = ((5.0, 0.25), (10.0, 0.25), (20.0, 0.25))
FIXED_EXIT_SEC = {"t2": 120, "t10": 600, "t30": 1800}
# KOPYA v7 kolu (11 Ekim gece): canlı kopya kuralının (kopya.copy_step + mirror, config.copy varsayılanları) laboratuvar
# eşi - gerçek parayı beklemeden bütün havuzda ölçülsün. Sabit (yöntem değişirse yeni sürüm); canlıdan tek farkı 24 sa
# tavanı ve küçük trader satış dilimlerinin birikmemesi (her dilim ayrı satılır, ücret her satışta düşülür).
COPY_TP = ((2.0, 0.5), (4.0, 0.5), (8.0, 0.5), (16.0, 1.0))   # (fiyat katı, KALANIN satılacak oranı)
COPY_STOP = 0.5
# KOPYA v8 kolu (12 Ekim akşam, kullanıcı kararıyla canlıya da alındı): 1,5x'te ana para (kalanın 2/3'ü = 1/1,5), sonra
# 3x/6x'te kalanın yarısı, 12x'te hepsi. Mum replay'i (1077 lab girişi): v7 merdiveninden +1,7..+2,8 puan, 5 günün 4-5'inde
# önde, ama mutlak sonuç yine eksi. 'copy' kolu eski kuralı ölçmeye devam eder -> ikisi aynı girişlerde ileriye karşılaştırılır.
COPY15_TP = ((1.5, 0.6667), (3.0, 0.5), (6.0, 0.5), (12.0, 1.0))
COPY_LADDERS = {"copy": COPY_TP, "copy15": COPY15_TP, "copy15s30": COPY15_TP}
# 12 Ekim akşam: stop sorusu (mum replay'inde %30 stop fiyat modeline göre +2,5 ya da -0,8 puan) ileriye ölçülsün.
# Not: laboratuvar 20 sn'de bir fiyat alır (canlı 10 sn, 0,7 altında 4 sn) -> dakika içi dipleri daha az görür; bu kol
# dar stopu canlıdakinden biraz iyi gösterebilir.
COPY_STOPS = {"copy": COPY_STOP, "copy15": COPY_STOP, "copy15s30": 0.7}


def arm_step(arm: str, st: dict, p: float, age_s: float):
    """Fiyat/zaman olayı. p = şimdiki satış fiyatı / giriş fiyatı (fiyat katı); st değiştirilir (zirve, kademe).
    Döner: None | ("all", neden) | ("frac", elde kalanın oranı, neden)."""
    if arm in CL_ARMS:
        return cl_step(arm, st, p, age_s)
    st["peak"] = max(float(st.get("peak") or 1.0), p)
    if age_s >= MAX_H * 3600:
        return "all", "max_hold_time"
    if arm in FIXED_EXIT_SEC:
        return ("all", "max_hold_time") if age_s >= FIXED_EXIT_SEC[arm] else None
    if arm == "tp15":
        if p >= 1.5:
            return "all", "take_profit"
        if p <= 0.4:
            return "all", "stop_loss"
        return ("all", "max_hold_time") if age_s >= 1800 else None
    if arm == "tp2":
        if p >= 2.0:
            return "all", "take_profit"
        if p <= 0.4:
            return "all", "stop_loss"
        return ("all", "max_hold_time") if age_s >= 3600 else None
    if arm == "trail":
        if st["peak"] >= 1.25 and p <= st["peak"] * 0.75:
            return "all", "trailing_stop"
        if p <= 0.5:
            return "all", "stop_loss"
        return ("all", "max_hold_time") if age_s >= 3600 else None
    if arm == "follow":
        return None
    if arm in COPY_LADDERS:
        lad = COPY_LADDERS[arm]
        if p <= COPY_STOPS[arm]:
            return "all", "stop_loss"
        i = done = int(st.get("ladder") or 0)
        keep = 1.0
        while i < len(lad) and p >= lad[i][0]:   # aynı anda geçilen kademeler birleşir (canlıdaki gibi)
            keep *= 1 - lad[i][1]
            i += 1
        if i == done:
            return None
        st["ladder"] = i
        if keep <= 1e-9:
            return "all", "take_profit"
        return "frac", round(1 - keep, 6), "ladder"
    if arm == "runner":
        if not st.get("principal"):
            if p <= 0.6:
                return "all", "stop_loss"
            if p >= 2.0:
                st["principal"] = 1
                return "frac", min(0.95, 1.0 / p), "initial"
            return None
        i = int(st.get("ladder") or 0)
        if i < len(LADDER) and p >= LADDER[i][0]:
            st["ladder"] = i + 1
            return "frac", LADDER[i][1], "ladder"
        if p <= st["peak"] * 0.5:
            return "all", "trailing_stop"
        return None
    if arm == "hybrid":
        if not st.get("principal"):
            if p <= HYB_STOP:
                return "all", "stop_loss"
            if p >= HYB_TP:
                st["principal"] = 1
                return "frac", min(0.95, 1.0 / p), "initial"
            return ("all", "max_hold_time") if age_s >= HYB_WAIT else None
        if p <= st["peak"] * HYB_TRAIL:
            return "all", "trailing_stop"
        return ("all", "max_hold_time") if age_s >= HYB_MAX else None
    raise ValueError(arm)


def hold_end(arm: str, st: dict) -> float:
    """Yöntemin (şu durumdaki) en geç tutma süresi, sn - boşluk çözümü için."""
    if arm == "hybrid":
        return HYB_MAX if st.get("principal") else HYB_WAIT
    return ARM_HOLD_SEC.get(arm, MAX_H * 3600)


def arm_trader_sell(arm: str, st: dict, frac: float | None):
    """Trader sattı (frac = bakiyesinin sattığı oran; None = tamamı / bilinmiyor). Döner: arm_step gibi."""
    if arm == "follow":
        cum = 1.0 if frac is None else 1 - (1 - float(st.get("pend") or 0)) * (1 - max(0.0, frac))
        if cum >= 0.9:
            return "all", "trader_sold"
        st["pend"] = round(cum, 6)
        return None
    if arm in CL_ARMS:
        if arm == "cl_conf" and "e" not in st:   # henüz girmedi: trader tamamen çıktıysa hiç girmez
            if frac is None or frac >= 0.9:
                st["tx"] = 1
            return None
        if frac is None or frac >= 0.9:
            return "all", "trader_sold"
        st["sold"] = 1
        return "frac", max(0.0, frac), "partial"
    if arm == "runner" or arm in COPY_LADDERS:
        if frac is None or frac >= 0.9:
            return "all", "trader_sold"
        return "frac", max(0.0, frac), "partial"
    if arm == "hybrid":   # trader (birikimli) yarısını sattı = çıkıyor; kalanla biz de çıkarız
        cum = 1.0 if frac is None else 1 - (1 - float(st.get("pend") or 0)) * (1 - max(0.0, frac))
        if cum >= HYB_SELL:
            return "all", "trader_sold"
        st["pend"] = round(cum, 6)
        return None
    return None  # süre / hedef yöntemleri trader satışını yok sayar (tanım gereği)


# ---------------------------------------------------------------- durum (hücre)
SIZE_CLASSES = ((0, 300, "<$300"), (300, 1000, "$300–1k"), (1000, 5000, "$1–5k"), (5000, 1e18, "≥$5k"))
AGE_CLASSES = ((0, 60, "genç <1sa"), (60, 1440, "1–24 sa"), (1440, 1e18, "≥1 gün"))


def size_class(order_usd) -> str:
    u = float(order_usd or 0)
    for lo, hi, name in SIZE_CLASSES:
        if lo <= u < hi:
            return name
    return SIZE_CLASSES[0][2]


def age_class(age_min) -> str:
    if age_min is None:
        return "yaş ?"
    for lo, hi, name in AGE_CLASSES:
        if lo <= float(age_min) < hi:
            return name
    return AGE_CLASSES[-1][2]


def cell_of(order_usd, age_min) -> str:
    return f"{size_class(order_usd)} · {age_class(age_min)}"


CELLS = [f"{s[2]} · {a}" for s in SIZE_CLASSES for a in [x[2] for x in AGE_CLASSES] + ["yaş ?"]]

# ---------------------------------------------------------------- öğrenme şartları (veri gelmeden yazıldı)
MIN_N = 40                    # hücre x yöntem: en az bu kadar biten sanal çıkış
MIN_MINTS = 20                # ... en az bu kadar farklı token (aynı token'a yığılma tek şans olmasın)
Z = 3.36                      # tek taraflı %5 / (8 yöntem x 16 hücre) Bonferroni
MIN_EDGE = 0.005              # güven sınırı en az +%0,5
BOOT = 1000                   # token-kümeli bootstrap (alt %5 > 0 olmalı)
TRADER_K = 20                 # trader düzeltmesi büzülmesi
TRADER_BLOCK = -0.05          # trader'ın bu yöntemdeki büzülmüş farkı bundan kötüyse girilmez
LOOKBACK_D = 14.0             # öğrenme penceresi (gün)
SIZE_MULT = (0.5, 2.0)        # tutar çarpanı aralığı (güven sınırına göre)

# ---------------------------------------------------------------- KEŞİF (9 Ekim, sadece SİM canlı defter)
# Katı şart (yukarıda) hiçbir durumda geçmediğinde canlı defter hiç işlem açmıyordu. Keşif: her yeni alımda her
# yöntemin beklenen getirisi (durum ortalaması, havuz ortalamasına büzülmüş) belirsizliğiyle birlikte örneklenir
# (Thompson örneklemesi); en yüksek örnek > 0 ise o yöntemle YARIM tutarla girilir. Veri kötüleştikçe giriş
# kendiliğinden azalır. Kanıt değildir: keşif işlemleri policy 'exp:<yöntem>' ile ayrı tutulur, gerçek para
# ölçütüne (gate) 10 Ekim'den beri SAYILIR (keşif ana sistem); gerçek modda brain.explore_real açıksa çalışır.
EXP_PREFIX = "exp:"
EXP_K = 20                    # durum ortalaması bu kadar sanal sonuç ağırlığıyla havuz ortalamasına büzülür
EXP_MIN_POOL = 20             # yöntemin tüm durumlarda en az bu kadar sonucu olmalı (yoksa örneklenmez)
EXP_CAP = 2.0                 # tahminde tek işlemin getirisi en çok +%200 sayılır (tek uç değer kararı sürüklemesin)
EXP_MULT = 0.5                # keşif tutarı = risk tutarı x bu
EXP_MIN_COMPLETE = 0.8        # yöntemin biten laboratuvar sonuçlarının en az bu kadarı geçerli olmalı. 9 Ekim: tp2/
                              # follow/runner/trail sonuçlarının ~2/3'ü 'gap' ile geçersiz -> kalanlar hızlı biten uç
                              # sonuçlar (stop / hedef), yavaş süre çıkışları eksik -> sahte yüksek varyans; Thompson
                              # bunu ödüllendiriyordu. Bu yöntemler ölçüm düzelene kadar keşifte seçilmez.


def arm_of(policy) -> str | None:
    """Pozisyonun beyin yöntemi: 'arm:<yöntem>' (katı şartı geçen), 'exp:<yöntem>' (keşif) ya da 'prv:<yöntem>'
    (kanıtlı trader, gerçek para); değilse None."""
    pol = str(policy or "")
    return pol[4:] if pol[:4] in ("arm:", EXP_PREFIX, PRV_PREFIX) else None


# ---------------------------------------------------------------- kanıt kapısı (10 Ekim gece)
# Gerçek para yalnız laboratuvarda kendini KANITLAMIŞ trader'a gider; yöntem de o trader'ın kanıtlı yöntemidir
# (follow/runner dahil). Havuzdaki herkes laboratuvarda (kâğıt) ölçülmeye devam eder = keşif. Kanıt, trader x yöntem
# bazında: en az PROOF_N geçerli sonuç ve PROOF_MINTS farklı token, ortalama > 0, en iyi işlem hariç > 0, zaman sırasına
# göre iki yarı da > 0. Birden çok yöntem geçerse en iyi işlem hariç ortalaması en yüksek olan seçilir (tek dev işleme
# dayanan "kanıt" seçilmesin). Uyarı: 10 Ekim verisinde (17 trader ≥10 sonuç) bu kuralın ileriye dönük gücü
# gösterilemedi; kural kullanıcı kararıyla kondu, karnede izlenir.
PRV_PREFIX = "prv:"
PROOF_N = 8                   # varsayılanlar; ayar: brain.proof_n / proof_mints / proof_halves (10 Ekim 22:00: 12/8/iki yarı
PROOF_MINTS = 6               # çok sertti: 1,9 günlük lab penceresinde medyan trader 3 giriş → 12 sonuç ≈ 8 gün, 2 kanıtlı;
PROOF_HALVES = False          # 8/6/yarısız: 11 kanıtlı. Hiçbir eşik ileriye dönük kenar göstermedi; kullanıcı kararı.)
PROOF_MULT = 1.0              # kanıtlı giriş tam risk tutarıyla
PROOF_WINDOW = 30             # 11 Ekim: kanıt her yöntemde trader'ın SON bu kadar sonucuna bakar (bozulan trader eski
                              # kazançlarıyla kanıtlı kalmasın; ayar brain.proof_window)

# ---------------------------------------------------------------- trader yaşam döngüsü (11 Ekim)
# gözlem (laboratuvar) -> KANITLI (gerçek para) -> ASKIDA (kill switch) -> yeniden kanıt ya da çıkarılma (scout).
# Kill switch YALNIZ gerçek para sonucuna bakar: ilk kanıttan (ya da askıdan dönüşten) beri gerçek defterde (a) en az
# kill_n işlem ve ortalama <= kill_mean ya da (b) toplam zarar >= kill_loss_units pozisyon (getiri toplamı <= -units;
# kasa büyüdükçe ölçeklenir). "Üst üste N zarar" bilerek yok. Eşikler 13 kanıtlı trader'ın kanıtlı yöntemdeki
# laboratuvar sırasıyla denendi: 3 / -%15 / 0,12 SOL 2'sini (glabuz sonunda +%30, bystevenr +%11) ilk işlemlerde
# atardı; 5 / -%10 / 2 pozisyon hiçbirini atmıyor. Sayaç başlangıcı (anchor) yalnız ilk kanıtta ve askıdan dönüşte
# sıfırlanır: kanıtın kısa süre düşüp geri gelmesi (laboratuvar gürültüsü) gerçek zararları affetmez. Kanıt düşüşü
# LIFE_GRACE ardışık yenilemeden sonra yazılır (gidip gelme mesaj yağdırmasın). Askıya alınan trader'ın askı anından
# ÖNCEKİ laboratuvar sonuçları kanıtta sayılmaz -> yeniden kanıt için sıfırdan proof_n yeni sonuç gerekir.
LIFE_SCHEMA = """
CREATE TABLE IF NOT EXISTS trader_life (trader_id INTEGER PRIMARY KEY, state TEXT, since REAL, reason TEXT, arm TEXT,
    anchor REAL);
CREATE TABLE IF NOT EXISTS trader_life_log (ts REAL, trader_id INTEGER, old TEXT, new TEXT, reason TEXT);
"""
LIFE_TR = {"proven": "💎 kanıtlı (gerçek para)", "suspended": "⛔ askıda", "none": "🔬 gözlem"}
KILL_N, KILL_MEAN, KILL_LOSS_UNITS = 5, -0.10, 2.0
LIFE_GRACE = 3                # kanıt bu kadar ardışık yenilemede (~30 dk) yoksa "gözleme döndü" yazılır


def kill_rules(cfg=None) -> tuple[int, float, float]:
    b = getattr(cfg, "brain", None) if cfg is not None else None
    g = (lambda k, d: getattr(b, k, d) if b is not None else d)
    return int(g("kill_n", KILL_N)), float(g("kill_mean", KILL_MEAN)), float(g("kill_loss_units", KILL_LOSS_UNITS))


def kill_verdict(rets: list[float], pnls: list[float], rules: tuple[int, float, float] | None = None) -> str | None:
    """Gerçek defter sonuçları (sayaç başlangıcından beri) -> askı nedeni ya da None. pnls yalnız mesaj için (SOL)."""
    kn, km, ku = rules or (KILL_N, KILL_MEAN, KILL_LOSS_UNITS)
    n = len(rets)
    if n >= kn and sum(rets) / n <= km:
        return f"gerçek parada {n} işlem, ortalama {sum(rets) / n * 100:+.0f}% (sınır {km * 100:+.0f}%)"
    if ku > 0 and n and sum(rets) <= -ku:
        return (f"gerçek parada {n} işlemde toplam {sum(rets):+.1f} pozisyon zarar ({sum(pnls):+.3f} SOL; "
                f"sınır -{ku:g} pozisyon)")
    return None


def proof_rules(cfg=None) -> tuple[int, int, bool]:
    """(en az sonuç, en az token, iki yarı şartı) - ayar bölümü brain'den, yoksa sabitler."""
    b = getattr(cfg, "brain", None) if cfg is not None else None
    g = (lambda k, d: getattr(b, k, d) if b is not None else d)
    return int(g("proof_n", PROOF_N) or PROOF_N), int(g("proof_mints", PROOF_MINTS) or PROOF_MINTS), bool(g("proof_halves", PROOF_HALVES))


def proof_window(cfg=None) -> int:
    b = getattr(cfg, "brain", None) if cfg is not None else None
    return int((getattr(b, "proof_window", PROOF_WINDOW) if b is not None else PROOF_WINDOW) or PROOF_WINDOW)


def proof_of(rows: list[dict], rules: tuple[int, int, bool] | None = None, window: int = PROOF_WINDOW) -> dict | None:
    """rows: bir trader'ın geçerli laboratuvar sonuçları [{arm, ret, mint, ts}]. Döner: kanıtlı yöntem ve istatistiği
    {arm, n, mints, mean, ex_top, a, b, win} ya da None."""
    need_n, need_m, halves = rules or (PROOF_N, PROOF_MINTS, PROOF_HALVES)
    by: dict = {}
    for r in rows:
        if r.get("ret") is not None:
            by.setdefault(r["arm"], []).append(r)
    best = None
    for arm, rs in by.items():
        rs.sort(key=lambda r: float(r.get("ts") or 0))
        rs = rs[-window:] if window and window > 0 else rs
        v = [min(EXP_CAP, float(r["ret"])) for r in rs]
        n = len(v)
        if n < need_n or len({r["mint"] for r in rs}) < need_m:
            continue
        mean = sum(v) / n
        ex = (sum(v) - max(v)) / (n - 1)
        h = n // 2
        a, b = sum(v[:h]) / h, sum(v[h:]) / (n - h)
        if not (mean > 0 and ex > 0 and (not halves or (a > 0 and b > 0))):
            continue
        s = {"arm": arm, "n": n, "mints": len({r["mint"] for r in rs}), "mean": mean, "ex_top": ex, "a": a, "b": b,
             "win": sum(1 for x in v if x > 0) / n}
        if best is None or ex > best["ex_top"]:
            best = s
    return best


def proof_table(rows: list[dict], rules: tuple[int, int, bool] | None = None, compl: dict | None = None,
                after: dict | None = None, window: int = PROOF_WINDOW) -> dict:
    """{trader_id: proof_of(...)} - yalnız kanıtlı olanlar. compl: yöntem -> geçerli sonuç oranı (Brain.completion);
    oranı EXP_MIN_COMPLETE altındaki yöntemler kanıt sayılmaz (keşifle aynı kural). 11 Ekim: tp2/trail/runner
    sonuçlarının yarıdan fazlası 'gap' ile iptaldi; iptaller yavaş biten (60 dk tutma) kayıplardı -> kalanlar sahte
    kârlı görünüyor, kanıt kapısı 4 trader'a tp2 seçti, gerçekte -%13/işlem (mum ölçümü: tp2 havuzda -%4)."""
    # after: {trader_id: ts} askıdaki trader'lar - yalnız askı anından sonraki sonuçlar sayılır
    skip = {a for a, c in (compl or {}).items() if c < EXP_MIN_COMPLETE}
    after = after or {}
    by: dict = {}
    for r in rows:
        if r["arm"] in skip:
            continue
        if r["trader_id"] in after and float(r.get("ts") or 0) <= after[r["trader_id"]]:
            continue
        by.setdefault(r["trader_id"], []).append(r)
    out = {}
    for tid, rs in by.items():
        p = proof_of(rs, rules, window)
        if p:
            out[tid] = p
    return out


def proof_text(table: dict, names: dict, rules: tuple[int, int, bool] | None = None) -> str:
    """Telegram / panel satırı: kanıtlı trader'lar ve yöntemleri."""
    need_n, need_m, halves = rules or (PROOF_N, PROOF_MINTS, PROOF_HALVES)
    if not table:
        return (f"💎 Kanıtlı trader yok (şart: bir yöntemde ≥{need_n} laboratuvar sonucu, ≥{need_m} token, ortalama ve "
                f"en iyi hariç > 0{', iki yarı > 0' if halves else ''}) → gerçek para beklemede, laboratuvar ölçüyor.")
    items = sorted(table.items(), key=lambda kv: -kv[1]["ex_top"])
    L = [f"💎 Kanıtlı trader ({len(items)}) - gerçek para yalnız bunlara, kendi yöntemleriyle:"]
    for tid, p in items:
        L.append(f"• {names.get(tid) or f'#{tid} (havuzda değil)'}: {ARM_TR.get(p['arm'], p['arm'])} · {p['n']} sonuç · ort {p['mean'] * 100:+.0f}% "
                 f"· en iyi hariç {p['ex_top'] * 100:+.0f}% · %{p['win'] * 100:.0f} kârlı")
    return "\n".join(L)


def life_events_text(ev: list[dict], names: dict) -> str:
    """Yaşam döngüsü olayları -> tek Telegram mesajı (HTML kaçışlı)."""
    import html as _h
    e = (lambda x: _h.escape(str(x), quote=False))
    up = [x for x in ev if x["new"] == "proven"]
    down = [x for x in ev if x["new"] != "proven"]
    L = ["🧬 <b>Kadro değişti</b> (kanıt kapısı / kill switch)"]
    if up:
        L.append(f"\n💎 <b>Gerçek paraya alındı ({len(up)})</b>:")
        L += [f"• <b>{e(names.get(x['tid'], '#' + str(x['tid'])))}</b> — {e(x['reason'])}" for x in up[:30]]
    for x in down:
        tag = "⛔ <b>ASKIYA ALINDI</b>" if x["new"] == "suspended" else "🔬 kanıtı düştü, gözleme döndü"
        L.append(f"{tag}: <b>{e(names.get(x['tid'], '#' + str(x['tid'])))}</b> — {e(x['reason'])}")
    if any(x["new"] == "suspended" for x in down):
        L.append("Askıdaki trader'a gerçek para gitmez; laboratuvar ölçmeye devam eder, askıdan sonraki yeni sonuçlarla "
                 "yeniden kanıtlarsa geri döner.")
    return "\n".join(L)[:3900]


def life_summary(life: dict, names: dict, now: float | None = None) -> str:
    """/kadro ve panel: kanıtlı / askıda sayıları + askıdakiler (neden ve süre)."""
    now = now or time.time()
    pr = [t for t, L in life.items() if L["state"] == "proven"]
    sp = [(t, L) for t, L in life.items() if L["state"] == "suspended"]
    s = f"🧬 Yaşam döngüsü: 💎 {len(pr)} kanıtlı · ⛔ {len(sp)} askıda"
    for t, L in sorted(sp, key=lambda kv: -float(kv[1]["since"] or 0))[:8]:
        s += (f"\n   ⛔ {names.get(t, '#' + str(t))} ({(now - float(L['since'] or now)) / 3600:.0f} sa önce): "
              f"{L['reason'] or ''}")
    return s


def explore_stats(rows: list[dict], compl: dict | None = None) -> dict:
    """Keşif tahmini için yöntem bazında havuz (n, kırpılmış ortalama, sd), durum x yöntem (n, ortalama) ve
    tamamlanma oranı (compl: yöntem -> geçerli sonuç / biten; verilmezse 1 sayılır)."""
    pool: dict = {}
    cell: dict = {}
    for r in rows:
        x = min(EXP_CAP, r["ret"])
        pool.setdefault(r["arm"], []).append(x)
        cell.setdefault((row_cell(r), r["arm"]), []).append(x)
    P = {}
    for a, xs in pool.items():
        n = len(xs)
        m = sum(xs) / n
        sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1)) if n > 1 else 1.0
        P[a] = {"n": n, "mean": m, "sd": max(sd, 0.05)}
    C = {k: {"n": len(xs), "mean": sum(xs) / len(xs)} for k, xs in cell.items()}
    return {"pool": P, "cell": C, "compl": dict(compl or {})}


def explore(model: dict | None, order_usd, age_min, trader_id, rnd: random.Random | None = None):
    """Keşif kararı: (yöntem | None, bilgi). Bilgi decide() ile aynı alanlar + explore=True, örnek (draw)."""
    cell = cell_of(order_usd, age_min)
    info = {"cell": cell, "explore": True}
    ex = (model or {}).get("explore") or {}
    pool = ex.get("pool") or {}
    if not pool:
        return None, dict(info, reason="brain_cold")
    rnd = rnd or random
    best = None
    for a in ARMS:
        if a in LAB_ONLY:
            continue
        P = pool.get(a)
        if not P or P["n"] < EXP_MIN_POOL:
            continue
        if (ex.get("compl") or {}).get(a, 1.0) < EXP_MIN_COMPLETE:
            continue
        c = (ex.get("cell") or {}).get((cell, a)) or {"n": 0, "mean": 0.0}
        n_c = c["n"]
        est = (n_c * c["mean"] + EXP_K * P["mean"]) / (n_c + EXP_K)
        se = P["sd"] / math.sqrt(n_c + EXP_K)
        draw = rnd.gauss(est, se)
        if best is None or draw > best[0]:
            best = (draw, a, est, se, n_c)
    if best is None:
        return None, dict(info, reason="brain_cold")
    draw, arm, est, se, n_c = best
    adj = (model.get("trader") or {}).get((trader_id, arm))
    if adj is not None and adj < TRADER_BLOCK:
        return None, dict(info, reason="brain_trader_weak", arm=arm, adj=adj)
    if draw <= 0:
        return None, dict(info, reason="explore_negative", arm=arm, mean=est)
    return arm, dict(info, arm=arm, mean=est, lcb=est - 1.65 * se, n=n_c, mult=EXP_MULT, adj=adj, draw=draw)


def book_stats(db, since: float, prefix: str) -> dict:
    """Canlı defterde bir policy önekinin sonucu (SİM + GERÇEK; gerçek kısım ayrıca): kapanan n, ortalama, kârlı
    oranı, toplam kâr, açık sayısı."""
    rows = db.q("SELECT pnl_sol, cost_sol, real FROM positions WHERE book='live' AND status='closed' AND "
                "opened_ts>=? AND cost_sol>0 AND policy LIKE ?", (since, prefix + "%"))
    xs = [(r["pnl_sol"] or 0) / r["cost_sol"] for r in rows]
    rr = [(r["pnl_sol"] or 0) / r["cost_sol"] for r in rows if r["real"]]
    op = db.one("SELECT COUNT(*) c FROM positions WHERE book='live' AND status='open' AND policy LIKE ?",
                (prefix + "%",))["c"]
    n = len(xs)
    return {"n": n, "open": op, "mean": (sum(xs) / n) if n else None,
            "win": (sum(1 for x in xs if x > 0) / n) if n else None,
            "pnl": sum((r["pnl_sol"] or 0) for r in rows),
            "n_real": len(rr), "mean_real": (sum(rr) / len(rr)) if rr else None,
            "win_real": (sum(1 for x in rr if x > 0) / len(rr)) if rr else None,
            "pnl_real": sum((r["pnl_sol"] or 0) for r in rows if r["real"])}


def explore_text(e: dict) -> str:
    if not e["n"] and not e["open"]:
        return "🔎 Keşif (kanıt değil): henüz işlem yok"
    s = f"🔎 Keşif (SİM+gerçek, kanıt değil): {e['n']} kapandı"
    if e["n"]:
        s += f" · işlem başı {e['mean'] * 100:+.1f}% · %{e['win'] * 100:.0f} kârlı · toplam {e['pnl']:+.4f} SOL"
    if e.get("n_real"):
        s += (f" · 💎 gerçek: {e['n_real']} işlem, işlem başı {e['mean_real'] * 100:+.1f}%, "
              f"%{e['win_real'] * 100:.0f} kârlı, {e['pnl_real']:+.4f} SOL")
    return s + f" · {e['open']} açık"


# ---------------------------------------------------------------- gerçek paraya öneri (canlı defter, ileriye dönük)
GATE_N = 50
GATE_BOOT = 2000


def stats(rows: list[tuple[str, float, float]], boot: bool = True) -> dict:
    """rows = [(mint, ts, getiri)] -> n, token sayısı, ortalama, küme-sağlam SE, güven sınırı, bootstrap %5, en iyi
    hariç, iki yarı (giriş sırasına göre)."""
    n = len(rows)
    out = {"n": n, "mints": 0, "mean": None, "lcb": None, "boot5": None, "ex_top": None, "a": None, "b": None}
    if not n:
        return out
    v = [r[2] for r in rows]
    mean = sum(v) / n
    g: dict = {}
    for m, _, x in rows:
        g.setdefault(m, []).append(x)
    k = len(g)
    out.update(mints=k, mean=mean)
    if n > 1:
        out["ex_top"] = (sum(v) - max(v)) / (n - 1)
    rr = sorted(rows, key=lambda r: r[1])
    h = n // 2
    if h:
        out["a"] = sum(r[2] for r in rr[:h]) / h
        out["b"] = sum(r[2] for r in rr[h:]) / (n - h)
    if k >= 2:
        # küme-sağlam (token) standart hata: sum_g (sum_i (x - mean))^2 / n^2 x k/(k-1)
        s2 = sum(sum(x - mean for x in xs) ** 2 for xs in g.values()) / (n * n) * k / (k - 1)
        out["lcb"] = mean - Z * math.sqrt(max(s2, 0.0))
    if boot and k >= 3:
        keys = list(g)
        rnd = random.Random(5)
        ms = []
        for _ in range(BOOT):
            tot = cnt = 0
            for _ in keys:
                xs = g[keys[rnd.randrange(k)]]
                tot += sum(xs)
                cnt += len(xs)
            ms.append(tot / cnt)
        ms.sort()
        out["boot5"] = ms[int(0.05 * BOOT)]
    return out


def passes(s: dict) -> tuple[bool, str]:
    if s["n"] < MIN_N:
        return False, f"veri birikiyor ({s['n']}/{MIN_N})"
    if s["mints"] < MIN_MINTS:
        return False, f"token çeşitliliği az ({s['mints']}/{MIN_MINTS})"
    fails = []
    if s["lcb"] is None or s["lcb"] <= MIN_EDGE:
        fails.append("güven sınırı düşük")
    if s["boot5"] is None or s["boot5"] <= 0:
        fails.append("bootstrap alt ucu ≤ 0")
    if (s["ex_top"] or 0) <= 0:
        fails.append("en iyi işlem hariç zararda")
    if (s["a"] or 0) <= 0 or (s["b"] or 0) <= 0:
        fails.append("iki yarıda da kârlı değil")
    return (not fails), ("geçiyor" if not fails else "; ".join(fails))


def row_cell(r: dict) -> str:
    """Öğrenme satırının durumu: karar anında kaydedilen (signals.brain_cell) varsa o, yoksa sonradan hesaplanan.
    Karar anında token yaşı gelmemiş olabilir; öğrenme kararla AYNI bilgiyi kullanmalı."""
    return r.get("brain_cell") or cell_of(r.get("order_usd"), r.get("age_min"))


def build_model(rows: list[dict], compl: dict | None = None) -> dict:
    """rows: [{arm, ret, mint, ts, trader_id, order_usd, age_min}] (biten sanal çıkışlar). Döner:
    {"cells": {cell: {arm: stats+ok+why}}, "best": {cell: arm|None}, "trader": {(tid, arm): düzeltme}, "n": ...}."""
    by: dict = {}
    for r in rows:
        by.setdefault((row_cell(r), r["arm"]), []).append(r)
    cells: dict = {}
    best: dict = {}
    cmean: dict = {}
    for (cell, arm), rs in by.items():
        pts = [(r["mint"], r["ts"], r["ret"]) for r in rs]
        s = stats(pts, boot=False)
        pre = (s["n"] >= MIN_N and s["mints"] >= MIN_MINTS and (s["lcb"] or 0) > MIN_EDGE and (s["ex_top"] or 0) > 0
               and (s["a"] or 0) > 0 and (s["b"] or 0) > 0)
        if pre:  # bootstrap pahalı: sadece diğer şartları geçen adaylarda
            s = stats(pts, boot=True)
        ok, why = passes(s)
        s.update(ok=ok, why=why)
        cells.setdefault(cell, {})[arm] = s
        cmean[(cell, arm)] = s["mean"]
    for cell, arms in cells.items():
        good = [(s["lcb"], a) for a, s in arms.items() if s["ok"]]
        best[cell] = max(good)[1] if good else None
    tr: dict = {}
    for r in rows:
        key = (r["trader_id"], r["arm"])
        d = tr.setdefault(key, [0.0, 0])
        d[0] += r["ret"] - (cmean.get((row_cell(r), r["arm"])) or 0)
        d[1] += 1
    trader = {k: (s / n) * n / (n + TRADER_K) for k, (s, n) in tr.items() if n}
    return {"cells": cells, "best": best, "trader": trader, "n": len(rows), "ts": time.time(),
            "explore": explore_stats(rows, compl)}


def decide(model: dict | None, order_usd, age_min, trader_id) -> tuple[str | None, dict]:
    """(yöntem | None, bilgi). Bilgi: hücre, ortalama, güven sınırı, n, tutar çarpanı ya da engel nedeni."""
    cell = cell_of(order_usd, age_min)
    info = {"cell": cell}
    if not model:
        return None, dict(info, reason="brain_cold")
    arm = (model.get("best") or {}).get(cell)
    if not arm:
        return None, dict(info, reason="brain_no_edge")
    s = model["cells"][cell][arm]
    adj = (model.get("trader") or {}).get((trader_id, arm))
    if adj is not None and adj < TRADER_BLOCK:
        return None, dict(info, reason="brain_trader_weak", arm=arm, adj=adj)
    mult = min(SIZE_MULT[1], max(SIZE_MULT[0], (s["lcb"] or 0) / 0.02))
    return arm, dict(info, arm=arm, mean=s["mean"], lcb=s["lcb"], n=s["n"], mult=mult, adj=adj)


def gate(db, since: float) -> dict:
    """Gerçek paraya öneri ölçütü (ileriye dönük, canlı defterin gerçekten yaptığı işlemler): canlı defterde (SİM) v5
    ile ≥GATE_N kapanmış işlem (katı arm: + keşif exp: - 10 Ekim'den beri keşif ana sistem), ortalama > 0,
    token-kümeli bootstrap %95 alt ucu > 0, en iyi işlem hariç > 0."""
    # meta gate_since: ölçüt bu andan SONRAKİ işlemlerle (ileriye dönük) değerlendirilir. 10 Ekim 09:23'te keşif ana
    # sistem yapıldı; ona karar verdiren 129 işlem ölçütü kendi kendine geçirmesin diye sayılmaz (keşif özetinde görünür).
    since = max(float(since or 0), float(db.get_meta("gate_since") or 0))
    # 10 Ekim akşam: GERÇEK işlemler de sayılır (real=1). Canlıya geçildikten sonra ölçüt sadece SİM'i gösteriyordu
    # (gerçek defter -%13 iken "+%4,8" yazıyordu). Gerçek kısım ayrıca raporlanır (n_real / mean_real / pnl_real).
    rows = db.q("SELECT mint, opened_ts, pnl_sol, cost_sol, real FROM positions WHERE book='live' AND status='closed' "
                "AND opened_ts>=? AND cost_sol>0 AND (policy LIKE 'arm:%' OR policy LIKE 'exp:%' OR policy LIKE 'prv:%')", (since,))
    v = [(r["mint"], r["opened_ts"], (r["pnl_sol"] or 0) / r["cost_sol"]) for r in rows]
    n = len(v)
    rr = [(r["pnl_sol"] or 0) / r["cost_sol"] for r in rows if r["real"]]
    out = {"n": n, "need": GATE_N, "left": max(0, GATE_N - n), "mean": None, "lo": None, "ex_top": None,
           "win": None, "ok": False, "state": "empty" if not n else "collecting",
           "pnl": sum((r["pnl_sol"] or 0) for r in rows),
           "n_real": len(rr), "mean_real": (sum(rr) / len(rr)) if rr else None,
           "pnl_real": sum((r["pnl_sol"] or 0) for r in rows if r["real"])}
    if not n:
        return out
    xs = [x for _, _, x in v]
    out["mean"] = sum(xs) / n
    out["win"] = sum(1 for x in xs if x > 0) / n
    out["ex_top"] = (sum(xs) - max(xs)) / (n - 1) if n > 1 else None
    g: dict = {}
    for m, _, x in v:
        g.setdefault(m, []).append(x)
    keys = list(g)
    if len(keys) >= 3:
        rnd = random.Random(7)
        ms = []
        for _ in range(GATE_BOOT):
            tot = cnt = 0
            for _ in keys:
                vv = g[keys[rnd.randrange(len(keys))]]
                tot += sum(vv)
                cnt += len(vv)
            ms.append(tot / cnt)
        ms.sort()
        out["lo"] = ms[int(0.025 * GATE_BOOT)]
    if n >= GATE_N:
        ok = out["mean"] > 0 and (out["lo"] or -1) > 0 and (out["ex_top"] or -1) > 0
        out["ok"], out["state"] = ok, ("passed" if ok else "failed")
    return out


def gate_text(g: dict) -> str:
    if not g["n"]:
        return f"gerçek para ölçütü: ileriye dönük kapanmış işlem henüz yok (0/{g['need']})"
    ex = f" (en iyi hariç {g['ex_top'] * 100:+.1f}%)" if g.get("ex_top") is not None and g["n"] >= 5 else ""
    head = (f"gerçek para ölçütü: {g['n']}/{g['need']} işlem · işlem başı {g['mean'] * 100:+.1f}%{ex} · "
            f"%{g['win'] * 100:.0f} kârlı")
    if g.get("n_real"):
        head += (f" · 💎 gerçek para: {g['n_real']} işlem, işlem başı {g['mean_real'] * 100:+.1f}% "
                 f"({g['pnl_real']:+.4f} SOL)")
    tail = {"collecting": f" → veri birikiyor ({g['left']} işlem daha)",
            "passed": " → ✅ sağlandı (0,01 SOL deneme işleminden sonra gerçek paraya geçilebilir)",
            "failed": " → ❌ sağlanmadı: gerçek paraya geçilmemeli"}.get(g["state"], "")
    return head + tail


# ---------------------------------------------------------------- laboratuvar (sanal çıkış izleyici)
SCHEMA = """
CREATE TABLE IF NOT EXISTS lab_arms (pid INTEGER, arm TEXT, st TEXT, held REAL DEFAULT 1, realized REAL DEFAULT 0,
    done INTEGER DEFAULT 0, ret REAL, exit_ts REAL, reason TEXT, q INTEGER, PRIMARY KEY (pid, arm));
CREATE INDEX IF NOT EXISTS idx_lab_arms_done ON lab_arms(done, pid);
CREATE TABLE IF NOT EXISTS lab_cal (ts REAL, pid INTEGER, liq REAL, mid_sol REAL, quote_sol REAL);
"""
CADENCE = ((3900, 20), (4 * 3600, 120), (1e18, 600))   # (yaş < x sn, fiyat güncelleme aralığı sn)
# 11 Ekim: ilk kademe 3600 idi = tp2/trail tutma bitişiyle (60 dk) aynı an -> 60. dakikada aralık 20->120 sn'ye
# atlayınca "boşluk" görülüyor, tutma bitişi boşluğa düşüyor ve sonuç iptal ediliyordu (tp2 sonuçlarının %60'ı).
QUOTES_PER_PASS = 10          # bir turda en fazla bu kadar pozisyon için gerçek satış teklifi (gerisi orta fiyat)
QUOTE_TIME_BUDGET = 15.0      # bir turda teklife harcanacak en fazla süre (sn)
DEFAULT_HAIRCUT = 0.02        # orta fiyattan satış teklifine fark (ölçüm birikene kadar)
GAP_FACTOR, GAP_MIN = 3.0, 120.0  # fiyat yolu bu kadar izlenmediyse (bot kapalı / uyku / API yok) açık yöntemler geçersiz
FIXED_LATE = 60.0             # t2/t10/t30 hedef anından bu kadar sn sonra değerlendirilirse geçersiz (geç fiyat yanıltır)
# 10 Ekim akşam: boşlukta HER yöntem düşürülüyordu -> tp2/trail/follow/runner sonuçlarının %45-65'i 'gap' ile
# geçersizdi (2441 sonucun 947'si); kalanlar hızlı biten uç sonuçlar -> ölçüm çarpık, beyin hiç öğrenemiyordu.
# Yeni kural: süre yöntemleri (t2/t10/t30) boşluktan etkilenmez (hedef anı boşluktaysa 'late' zaten düşürür);
# follow kısa boşlukta (API kesintisi) kalır, uzun boşlukta (bot kapalıydı: trader satışı kaçmış olabilir) düşer;
# hedef/stop yöntemleri (tp15/tp2/trail/runner) 1 dk'lık mumlar (paths.py) gelene kadar ertelenir: mumda eşik
# aşılmamışsa devam, aşılmış olabilirse 'gap'.
GAP_DOWN_SEC = 900.0          # bundan uzun boşluk = bot kapalıydı (follow/runner trader satışını kaçırmış olabilir)
GAP_WAIT_MAX = 1800.0         # mum verisi bu kadar sn içinde gelmezse ertelenen yöntem geçersiz
# 14 Ekim gece: boşluğu mumlarla oynatılan yöntemler (merdiven + stop + süreli kurallar; trader satışı ayrıca gelir)
GAP_MARGIN = 0.03             # mum (USD) ile orta fiyat (SOL) farkı payı: eşiğe bu kadar yaklaşmak 'aşılmış' sayılır
ARM_HOLD_SEC = {"tp15": 1800, "tp2": 3600, "trail": 3600, "runner": MAX_H * 3600, "follow": MAX_H * 3600,
                "copy": MAX_H * 3600, "copy15": MAX_H * 3600, "copy15s30": MAX_H * 3600}
TRADER_ARMS = ("follow", "runner", "hybrid", "copy", "copy15", "copy15s30") + CL_ARMS   # trader satışına tepki veren yöntemler
REPLAY_ARMS = frozenset(COPY_LADDERS) | frozenset(CL_ARMS)


def cadence(age_s: float) -> float:
    for lim, every in CADENCE:
        if age_s < lim:
            return every
    return CADENCE[-1][1]


def liq_bucket(liq) -> str:
    if liq is None:
        return "?"
    return "<20k" if liq < 2e4 else "20-100k" if liq < 1e5 else "100k+"


class Lab:
    """Sanal çıkış izleyici. db: fomokiller.db.DB; jup: pricing.Jupiter; fee_fn/rent_back_fn: engine'in ücretleri."""

    def __init__(self, db, jup, fee_fn, rent_back_fn):
        self.db, self.jup, self.fee_fn, self.rent_back_fn = db, jup, fee_fn, rent_back_fn
        self.db.db.executescript(SCHEMA)
        self.db.db.commit()
        self._tried: dict = {}       # pid -> son fiyat deneme anı (fiyat yoksa da sıklık korunur)
        self._hc: dict = {}
        self._hc_ts = 0.0
        self.lock = asyncio.Lock()
        self.counts = {"quotes": 0, "mid_exits": 0, "stale": 0, "closed": 0, "void_gap": 0, "void_late": 0,
                       "api_down": 0, "gap_wait": 0, "gap_bridged": 0, "gap_closed": 0}
        self._api_warn = 0.0

    def open(self, pid: int):
        self.db.db.executemany("INSERT OR IGNORE INTO lab_arms(pid, arm, st) VALUES (?,?,'{}')",
                               [(pid, a) for a in ARMS])
        self.db.db.commit()

    # -- satış farkı (orta fiyat -> gerçek satış teklifi), likidite kademesine göre, son 3 gün
    def haircut(self, liq) -> float:
        now = time.time()
        if now - self._hc_ts > 600:
            self._hc_ts = now
            rows = self.db.q("SELECT liq, mid_sol, quote_sol FROM lab_cal WHERE ts>=? AND mid_sol>0", (now - 3 * 86400,))
            by: dict = {}
            for r in rows:
                h = 1 - (r["quote_sol"] or 0) / r["mid_sol"]
                by.setdefault(liq_bucket(r["liq"]), []).append(h)
                by.setdefault("*", []).append(h)
            self._hc = {k: sorted(v)[len(v) // 2] for k, v in by.items() if len(v) >= 20}
        h = self._hc.get(liq_bucket(liq), self._hc.get("*", DEFAULT_HAIRCUT))
        return min(0.15, max(0.0, h))

    def _void(self, pid: int, arm: str | None, reason: str, now: float):
        """Yöntem(ler) geçersiz: fiyat yolu izlenmedi -> sonuç öğrenmeye girmez (ret NULL)."""
        if arm:
            self.db.db.execute("UPDATE lab_arms SET done=1, ret=NULL, held=0, exit_ts=?, reason=? WHERE pid=? AND arm=?",
                               (now, reason, pid, arm))
        else:
            self.db.db.execute("UPDATE lab_arms SET done=1, ret=NULL, held=0, exit_ts=?, reason=? WHERE pid=? AND done=0",
                               (now, reason, pid))

    def _apply(self, p, row, act, px_sol: float, q: int, now: float):
        """Bir yöntemin satışını uygula. px_sol = token başına net satış fiyatı (SOL)."""
        kind = act[0]
        held, realized = float(row["held"]), float(row["realized"])
        frac = 1.0 if kind == "all" else max(0.0, min(1.0, float(act[1])))
        reason = act[-1]
        sold = held * frac
        tok, cost = float(p["tokens"]), float(p["cost_sol"])
        if row["arm"] in SELF_ACC:            # kendi girişi: token = u/e x pozisyonun tokeni, maliyet = u x maliyet
            sd = self._st(row)
            e = float(sd.get("e") or 1.0)
            u = float(sd.get("u") or (0.5 if row["arm"] in SPLIT_ARMS else 1.0))
            tok, cost = tok * u / e, cost * u
        if sold > 0:
            realized += sold * tok * px_sol - self.fee_fn()
        held -= sold
        st = row["st"] if isinstance(row["st"], str) else json.dumps(row["st"])
        if kind == "all" or held <= 1e-6:
            ret = (realized + self.rent_back_fn()) / cost - 1
            self.db.db.execute("UPDATE lab_arms SET held=0, realized=?, done=1, ret=?, exit_ts=?, reason=?, q=?, st=? "
                               "WHERE pid=? AND arm=?", (realized, ret, now, reason, q, st, p["id"], row["arm"]))
        else:
            self.db.db.execute("UPDATE lab_arms SET held=?, realized=?, st=? WHERE pid=? AND arm=?",
                               (held, realized, st, p["id"], row["arm"]))

    async def _price_for(self, p, liq, mid_sol, quotes_left: list, t_end: float, now: float):
        """Satış fiyatı: önce gerçek teklif (bütçe varsa), yoksa orta fiyat x (1 - satış farkı). (px, q)."""
        if quotes_left[0] > 0 and time.monotonic() < t_end:
            quotes_left[0] -= 1
            try:
                gross, _ = await self.jup.sell(p["mint"], float(p["tokens"]), low=True)
                self.counts["quotes"] += 1
                px = gross / float(p["tokens"]) if p["tokens"] else 0.0
                if mid_sol:
                    self.db.db.execute("INSERT INTO lab_cal(ts, pid, liq, mid_sol, quote_sol) VALUES (?,?,?,?,?)",
                                       (now, p["id"], liq, mid_sol, px))
                return px, 1
            except Exception:  # noqa: BLE001  (istek sınırı / rota yok: orta fiyatla)
                pass
        self.counts["mid_exits"] += 1
        return (mid_sol or 0.0) * (1 - self.haircut(liq)), 0

    def _liq(self, p):
        if not p["signal_id"]:
            return None
        r = self.db.one("SELECT liq FROM signals WHERE id=?", (p["signal_id"],))
        return r["liq"] if r else None

    # -- gözlem boşluğu (bkz. GAP_DOWN_SEC açıklaması)
    @staticmethod
    def _st(r) -> dict:
        return json.loads(r["st"] or "{}") if isinstance(r["st"], str) else dict(r["st"] or {})

    def _gap(self, p, rows, last: float, now: float) -> list:
        """Boşluk görüldü. Döner: bu turda değerlendirilecek yöntemler (ertelenenler/düşenler hariç)."""
        keep = []
        for r in rows:
            arm = r["arm"]
            if arm in FIXED_EXIT_SEC:
                keep.append(r)              # hedef anı boşluktaysa 'late' düşürür, değilse fiyat yolu önemsiz
                continue
            if now - last > GAP_DOWN_SEC and arm in TRADER_ARMS:
                self.counts["void_gap"] += 1  # bot kapalıydı: trader satışı kaçmış olabilir
                self._void(p["id"], arm, "gap", now)
                continue
            if arm == "follow":
                keep.append(r)              # satış zincirden gelir; fiyat yolu önemsiz
                continue
            st = self._st(r)
            g = st.get("gap")
            st["gap"] = [float(g[0]) if g else last, now]
            self.db.db.execute("UPDATE lab_arms SET st=? WHERE pid=? AND arm=?", (json.dumps(st), p["id"], arm))
            self.counts["gap_wait"] += 1
        return keep

    def _covered(self, mint: str, until: float) -> bool:
        try:
            ps = self.db.one("SELECT done_until FROM path_status WHERE mint=?", (mint,))
            if ps and (ps["done_until"] or 0) >= until - 90:
                return True
            mx = self.db.one("SELECT MAX(ts) t FROM candles WHERE mint=?", (mint,))
            return bool(mx and mx["t"] and mx["t"] >= until - 120)
        except Exception:  # noqa: BLE001  (tablo yok: eski kurulum)
            return False

    @staticmethod
    def _crossed(arm: str, st: dict, lo: float, hi: float) -> bool:
        """Boşlukta görülen en düşük/en yüksek fiyat katı yöntemin bir eşiğini aşmış olabilir mi (sıra bilinmez)."""
        m = GAP_MARGIN
        peak = max(float(st.get("peak") or 1.0), hi)
        if arm == "tp15":
            return hi >= 1.5 * (1 - m) or lo <= 0.4 * (1 + m)
        if arm == "tp2":
            return hi >= 2.0 * (1 - m) or lo <= 0.4 * (1 + m)
        if arm == "trail":
            if lo <= 0.5 * (1 + m) or (peak >= 1.25 and lo <= peak * 0.75 * (1 + m)):
                return True
            st["peak"] = peak
            return False
        if arm == "runner":
            if not st.get("principal"):
                return lo <= 0.6 * (1 + m) or hi >= 2.0 * (1 - m)
            i = int(st.get("ladder") or 0)
            thr = LADDER[i][0] if i < len(LADDER) else float("inf")
            if hi >= thr * (1 - m) or lo <= peak * 0.5 * (1 + m):
                return True
            st["peak"] = peak
            return False
        if arm in COPY_LADDERS:
            lad = COPY_LADDERS[arm]
            i = int(st.get("ladder") or 0)
            thr = lad[i][0] if i < len(lad) else float("inf")
            st["peak"] = peak
            return lo <= COPY_STOPS[arm] * (1 + m) or hi >= thr * (1 - m)
        if arm == "hybrid":
            if not st.get("principal"):
                return lo <= HYB_STOP * (1 + m) or hi >= HYB_TP * (1 - m)
            if lo <= peak * HYB_TRAIL * (1 + m):
                return True
            st["peak"] = peak
            return False
        return True

    def _gap_levels(self, arm: str, st: dict) -> tuple[float, float]:
        """(stop, sıradaki kademe) tetik fiyat katı cinsinden (pozisyon girişine göre; cl kolunda kendi girişi e ile)."""
        e = float(st.get("e") or 1.0) if arm in CL_ARMS else 1.0
        lad = COPY_LADDERS.get(arm, COPY15_TP)
        i = int(st.get("ladder") or 0)
        stop = (COPY_STOPS.get(arm) if arm not in CL_ARMS else COPY_STOP_CL) or 0.0
        return stop * e, (lad[i][0] * e if i < len(lad) else float("inf"))

    def _replay_gap(self, p, r, st: dict, now: float, sol_usd: float):
        """Boşluğu 1 dk mumlarla oynat: her mumda açılış, en düşük/en yüksek, kapanış sırayla yöntemin kendi kuralına
        (arm_step / cl_step) verilir; satış canlı kuralla aynı tetikte. Dolum: stop = min(eşik, açılış), kademe =
        max(eşik, açılış), diğerleri o noktanın fiyatı; satış farkı (haircut) düşülür. Aynı mumda hem aşağı hem yukarı
        olay mümkünse sıra bilinmez -> geçersiz. Akış (satış baskısı vb.) geçmiş mumlara uygulanmaz.
        Döner: 'done' (kapandı) | 'keep' (devam; durum yazıldı) | 'void'."""
        arm, pid = r["arm"], p["id"]
        g0, g1 = float(st["gap"][0]), float(st["gap"][1])
        opened = float(p["opened_ts"] or 0)
        end = opened + hold_end(arm, st)
        until = min(end, g1)
        entry_sol = float(p["entry_price_sol"] or 0)
        entry_usd = entry_sol * float(p["sol_usd_open"] or sol_usd or 0)
        if entry_usd <= 0 or entry_sol <= 0:
            return "void"
        try:
            cs = self.db.q("SELECT ts, o, h, l, c FROM candles WHERE mint=? AND ts BETWEEN ? AND ? ORDER BY ts",
                           (p["mint"], int(g0) - 60, int(until)))
        except Exception:  # noqa: BLE001
            return "void"
        hc = self.haircut(self._liq(p))
        tpm = lambda usd: float(usd) / entry_usd * 0.99   # noqa: E731  (tetik ölçeği: canlı defterle aynı orta x 0,99)
        px_of = lambda pm: pm / 0.99 * entry_sol * (1 - hc)   # noqa: E731  (satış fiyatı, SOL)
        stt = dict(st)
        stt.pop("gap", None)
        row = dict(r)

        def step(state, rw, pm, age):
            s2 = json.loads(json.dumps(state))
            if arm in CL_ARMS:
                self._cl_prep(p, rw, s2, pm, flow=False)
            return arm_step(arm, s2, pm, age), s2

        last_c = None
        for c in cs:
            t0 = float(c["ts"])
            if t0 + 60 < g0:
                continue
            o, lo, hi, cl = tpm(c["o"]), tpm(c["l"]), tpm(c["h"]), tpm(c["c"])
            last_c = (t0 + 59, cl)
            # aynı mumda aşağı ve yukarı olayın ikisi de mümkün mü (mum öncesi durumdan)
            a_lo, _ = step(stt, row, lo, t0 + 30 - opened)
            a_hi, _ = step(stt, row, hi, t0 + 30 - opened)
            if a_lo and a_hi and a_lo != a_hi:
                return "void"
            seq = [(t0, o), (t0 + 30, hi), (t0 + 30, lo), (t0 + 59, cl)] if a_hi and not a_lo \
                else [(t0, o), (t0 + 30, lo), (t0 + 30, hi), (t0 + 59, cl)]
            for t, pm in seq:
                if t < g0 - 1:
                    continue
                prev = stt
                a, stt = step(stt, row, pm, t - opened)
                if not a:
                    continue
                if a[0] == "skip":
                    return "void"
                stop_thr, lad_thr = self._gap_levels(arm, prev)   # olaydan önceki durum: ilk geçilen kademe (temkinli)
                if a[-1] == "stop_loss":
                    fill = min(stop_thr, o) if stop_thr > 0 else pm
                elif a[-1] in ("ladder", "take_profit") and lad_thr != float("inf"):
                    fill = max(lad_thr, o)
                else:
                    fill = pm
                self._apply(p, dict(row, st=stt), a, px_of(fill), 0, t)
                nr = self.db.one("SELECT * FROM lab_arms WHERE pid=? AND arm=?", (pid, arm))
                if not nr or nr["done"]:
                    return "done"
                row = dict(nr)
        if end <= g1 + 1:                   # tutma süresi boşlukta bitti: son mum kapanışıyla
            if not last_c:
                return "void"
            self._apply(p, dict(row, st=stt), ("all", "max_hold_time"), px_of(last_c[1]), 0, last_c[0])
            return "done"
        self.db.db.execute("UPDATE lab_arms SET st=? WHERE pid=? AND arm=?", (json.dumps(stt), pid, arm))
        return "keep"

    def _resolve_gap(self, p, r, st: dict, now: float, sol_usd: float):
        """Ertelenen yöntem: 'keep' (devam), 'void' (geçersiz), 'wait' (mum bekleniyor) ya da ('close', px_sol):
        tutma süresi boşluğun içinde bitti ve mumlar o ana kadar eşik aşılmadığını gösteriyor -> süre sonundaki
        mum kapanışıyla (satış farkı düşülmüş) 'max_hold_time' kapanır. (11 Ekim: eskiden 'void' idi -> tp2/trail'in
        60 dk tutma sonuçları -çoğu zarar- ölçümden siliniyor, kalan hızlı hedef/stop sonuçları yöntemi kârlı gösteriyordu.)"""
        g0, g1 = float(st["gap"][0]), float(st["gap"][1])
        arm = r["arm"]
        end = (p["opened_ts"] or 0) + hold_end(arm, st)
        until = min(end, g1)
        if not self._covered(p["mint"], until):
            return "void" if now - g1 > GAP_WAIT_MAX else "wait"
        try:
            c = self.db.one("SELECT MIN(l) lo, MAX(h) hi, COUNT(*) n FROM candles WHERE mint=? AND ts BETWEEN ? AND ?",
                            (p["mint"], g0 - 60, until))
        except Exception:  # noqa: BLE001
            return "void"
        entry_usd = float(p["entry_price_sol"] or 0) * float(p["sol_usd_open"] or sol_usd or 0)
        if c and c["n"]:
            if entry_usd <= 0:
                return "void"
            if arm in REPLAY_ARMS:
                return "replay"             # 14 Ekim: mumlarla oynat (bkz. _replay_gap)
            if self._crossed(arm, st, float(c["lo"]) / entry_usd, float(c["hi"]) / entry_usd):
                return "void"
        if end > g1:
            return "keep"                   # (mum yoksa: o dakikalarda işlem olmamış, eşik aşılmamış sayılır)
        # tutma süresi boşlukta bitti: süre sonundaki (ya da ondan önceki son) mumun kapanışı = çıkış fiyatı
        last = self.db.one("SELECT c FROM candles WHERE mint=? AND ts BETWEEN ? AND ? ORDER BY ts DESC LIMIT 1",
                           (p["mint"], g0 - 60, end))
        if not last or not last["c"] or not sol_usd:
            return "void"
        return "close", float(last["c"]) / float(sol_usd) * (1 - self.haircut(self._liq(p)))

    def _pending(self, p, rows, now: float, sol_usd: float, extend: set | None = None) -> list:
        """Mum bekleyen (st.gap) yöntemleri çöz; devam edenleri değerlendirme listesine ekle.
        extend: bu turda yeni boşluk görüldü -> zaten bekleyen bu yöntemlerin penceresi şimdiye uzar."""
        out = list(rows)
        have = {r["arm"] for r in rows}
        for r in self.db.q("SELECT * FROM lab_arms WHERE pid=? AND done=0 AND st LIKE '%\"gap\"%'", (p["id"],)):
            if r["arm"] in have:
                continue
            st = self._st(r)
            if "gap" not in st:
                continue
            if extend and r["arm"] in extend:
                st["gap"][1] = now
            res = self._resolve_gap(p, r, st, now, sol_usd)
            if res == "wait":
                continue
            if res == "replay":
                res = self._replay_gap(p, r, st, now, sol_usd)
                if res == "done":
                    self.counts["gap_replayed"] = self.counts.get("gap_replayed", 0) + 1
                    continue
                if res == "keep":
                    self.counts["gap_replayed"] = self.counts.get("gap_replayed", 0) + 1
                    nr = self.db.one("SELECT * FROM lab_arms WHERE pid=? AND arm=?", (p["id"], r["arm"]))
                    if nr and not nr["done"]:
                        out.append(dict(nr))
                    continue
            if res == "void":
                self.counts["void_gap"] += 1
                self._void(p["id"], r["arm"], "gap", now)
                continue
            if isinstance(res, tuple):      # ('close', px): tutma süresi boşlukta bitti, mum kapanışıyla kapan
                self.counts["gap_closed"] += 1
                st.pop("gap", None)
                self._apply(p, dict(r, st=st), ("all", "max_hold_time"), float(res[1]), 0, now)
                continue
            st.pop("gap", None)
            self.counts["gap_bridged"] += 1
            self.db.db.execute("UPDATE lab_arms SET st=? WHERE pid=? AND arm=?", (json.dumps(st), p["id"], r["arm"]))
            out.append(dict(r, st=json.dumps(st)))
        return out

    async def mark_pass(self, poss, sol_usd_fn):
        """Laboratuvar pozisyonlarını yaşına göre güncelle, yöntemleri ilerlet, satışları uygula."""
        now = time.time()
        due = [p for p in poss if now - self._tried.get(p["id"], 0) >= cadence(now - (p["opened_ts"] or now))]
        if not due:
            return
        for p in due:
            self._tried[p["id"]] = now
        prices = await self.jup.prices_usd(list({p["mint"] for p in due}) + ["So11111111111111111111111111111111111111112"],
                                           low=True)
        sol_usd = await sol_usd_fn()
        # fiyat API'si bu turda çalıştı mı: her istekte SOL da sorulur ve SOL'un fiyatı hep vardır -> SOL geldiyse API
        # çalışıyor. (Eskiden "başka token fiyatı geldi mi"ye bakılıyordu: tek başına kalan ölü token API kesintisi
        # sanılıp sonra "boşluk" diye öğrenmeden düşüyordu -> batan token'lar istatistikten kayboluyordu.)
        # Çalışmadıysa hiçbir şey değerlendirilmez, izleme anı ilerlemez -> kesinti uzarsa boşluk kuralı devreye girer.
        api_ok = bool(prices.get("So11111111111111111111111111111111111111112")) and bool(sol_usd)
        if not api_ok:
            self.counts["api_down"] += 1
            if now - self._api_warn > 600:  # 10 Ekim: neden kesildiği görülsün (10 saatte 258 tur boşa gitmişti)
                self._api_warn = now
                log.warning("laboratuvar: fiyat API'si cevap vermedi (%s); bu tur değerlendirilmedi",
                            getattr(self.jup, "price_err", None) or "SOL fiyatı gelmedi")
            return
        quotes_left, t_end = [QUOTES_PER_PASS], time.monotonic() + QUOTE_TIME_BUDGET
        async with self.lock:
            for p in due:
                age = now - (p["opened_ts"] or now)
                usd = prices.get(p["mint"])
                rows = self.db.q("SELECT * FROM lab_arms WHERE pid=? AND done=0", (p["id"],))
                if not rows:
                    self._close_container(p, now)
                    continue
                waiting = {r["arm"] for r in rows if "gap" in self._st(r)}  # mum bekleyenler: _pending çözer
                rows = [r for r in rows if r["arm"] not in waiting]
                last = p["last_quote_ts"] or p["opened_ts"] or now
                limit = max(GAP_MIN, GAP_FACTOR * cadence(last - (p["opened_ts"] or last)))
                self.db.update(p["id"], last_quote_ts=now)
                if now - last > limit:  # bot kapalıydı / uyku / API yoktu: bu arada ne olduğu bilinmiyor
                    rows = self._gap(p, rows, last, now)
                rows = self._pending(p, rows, now, sol_usd, waiting if now - last > limit else set())
                if not rows:
                    self.db.db.commit()
                    if not self.db.one("SELECT 1 FROM lab_arms WHERE pid=? AND done=0", (p["id"],)):
                        self._close_container(p, now)
                    continue
                if not usd:
                    seen = p["mark_ts"] or p["opened_ts"] or now
                    if now - seen >= STALE_H * 3600:  # ölü token (API çalışıyor, bu token'ın fiyatı yok): kalan 0
                        self.counts["stale"] += 1
                        for r in rows:
                            self._apply(p, r, ("all", "stale"), 0.0, 0, now)
                        self.db.db.commit()
                        self._close_container(p, now)
                    continue
                mid_sol = usd / sol_usd
                # tetik fiyatı canlı defterle AYNI kural (engine.check: orta fiyat x 0,99); satış = gerçek teklif
                pm = mid_sol * 0.99 / float(p["entry_price_sol"]) if p["entry_price_sol"] else 1.0
                self.db.update(p["id"], mark_ts=now, last_mark_sol=float(p["tokens"]) * mid_sol,
                               max_ratio=max(p["max_ratio"] or pm, pm), min_ratio=min(p["min_ratio"] or pm, pm))
                acts = []
                for r in rows:
                    st = json.loads(r["st"] or "{}")
                    if r["arm"] in CL_ARMS:
                        self._cl_prep(p, r, st, pm)
                    a = arm_step(r["arm"], st, pm, age)
                    r = dict(r, st=st)
                    if a and a[0] == "skip":         # fikir kolu girmedi (onaylı giriş şartı tutmadı): sonuç yok
                        self.db.db.execute("UPDATE lab_arms SET st=? WHERE pid=? AND arm=?",
                                           (json.dumps(st), p["id"], r["arm"]))
                        self._void(p["id"], r["arm"], a[1], now)
                        continue
                    if a and r["arm"] in FIXED_EXIT_SEC and age - FIXED_EXIT_SEC[r["arm"]] > FIXED_LATE:
                        self.counts["void_late"] += 1  # hedef anı kaçtı: geç fiyatla sonuç yazılmaz
                        self._void(p["id"], r["arm"], "late", now)
                        continue
                    if a:
                        acts.append((r, a))
                    else:
                        self.db.db.execute("UPDATE lab_arms SET st=? WHERE pid=? AND arm=?",
                                           (json.dumps(st), p["id"], r["arm"]))
                if acts:
                    liq = self._liq(p)
                    px, q = await self._price_for(p, liq, mid_sol, quotes_left, t_end, now)
                    for r, a in acts:
                        self._apply(p, r, a, px, q, now)
                self.db.db.commit()
                if not self.db.one("SELECT 1 FROM lab_arms WHERE pid=? AND done=0", (p["id"],)):
                    self._close_container(p, now)

    def _cl_prep(self, p, r, st: dict, pm: float, flow: bool = True):
        """Fikir kolu: trader fiyatı oranı (bir kez) ve kolun toplam değeri / maliyeti (satılanlar dahil, ücret düşülmüş).
        flow=False: boşluk oynatması - güncel akış verisi geçmiş mumlara uygulanmaz."""
        if "tr" not in st:
            ep, su, tp = p["entry_price_sol"], p["sol_usd_open"], p["trader_price_usd"]
            st["tr"] = round(float(tp) / (float(ep) * float(su)), 9) if (ep and su and tp) else None
        if flow and r["arm"] in FLOW_ARMS:
            from .fikir import flow_state   # (döngüsel içe aktarma yok: fikir brain'i içe aktarmaz)
            try:
                fs = flow_state(self.db, p["mint"], float(p["opened_ts"] or 0))
            except Exception:  # noqa: BLE001  (tablo yok / kesinti: bu turda akış bilgisi yok)
                fs = {}
            st["sp"] = fs.get("sp", 0)
            if fs.get("lqr") is not None:
                st["lqr"] = fs["lqr"]
        tok, cost = float(p["tokens"] or 0), float(p["cost_sol"] or 0)
        if not tok or not cost or (r["arm"] == "cl_conf" and "e" not in st):
            return
        e = float(st.get("e") or 1.0)
        u = float(st.get("u") or (0.5 if r["arm"] in SPLIT_ARMS else 1.0))
        tok, cost = tok * u / e, cost * u
        held = float(r["held"])
        gross = held * tok * pm * float(p["entry_price_sol"])
        st["v"] = round((float(r["realized"]) + gross - (self.fee_fn() if held > 1e-9 else 0)
                         + self.rent_back_fn()) / cost, 6)

    async def on_other_sell(self, p, frac: float | None):
        """Başka bir trader aynı token'ı sattı (fikir 3-5): 'cl_ot' kolu %50+ satışta gerçek teklifle çıkar."""
        if frac is not None and frac < CL_OT_FRAC:
            return
        now = time.time()
        async with self.lock:
            rs = [r for r in self.db.q("SELECT * FROM lab_arms WHERE pid=? AND done=0 AND arm IN (%s)"
                                       % ",".join("?" * len(OT_ARMS)), (p["id"], *OT_ARMS)) if "gap" not in self._st(r)]
            if not rs:
                return
            p = self.db.position(p["id"]) or p
            if p["status"] != "open":
                return
            mid = (p["last_mark_sol"] / float(p["tokens"])) if (p["last_mark_sol"] and p["tokens"]) else None
            px, q = await self._price_for(p, self._liq(p), mid, [1], time.monotonic() + 10, now)
            if not px and mid:
                px = mid * (1 - self.haircut(self._liq(p)))
            if not px:
                return
            for r in rs:
                self._apply(p, dict(r, st=self._st(r)), ("all", "other_sold"), px, q, now)
            self.db.db.commit()
            if not self.db.one("SELECT 1 FROM lab_arms WHERE pid=? AND done=0", (p["id"],)):
                self._close_container(p, now)

    async def on_trader_sell(self, p, frac: float | None):
        """Trader sattı: follow / runner / hybrid / copy yöntemleri tepki verir (gerçek teklifle, düşük öncelik)."""
        now = time.time()
        async with self.lock:
            rows = self.db.q("SELECT * FROM lab_arms WHERE pid=? AND done=0 AND arm IN (%s)" % ",".join("?" * len(TRADER_ARMS)),
                             (p["id"], *TRADER_ARMS))
            acts = []
            for r in rows:
                st = json.loads(r["st"] or "{}")
                a = arm_trader_sell(r["arm"], st, frac)
                r = dict(r, st=st)
                if a:
                    acts.append((r, a))
                else:
                    self.db.db.execute("UPDATE lab_arms SET st=? WHERE pid=? AND arm=?", (json.dumps(st), p["id"], r["arm"]))
            if acts:
                mid = (p["last_mark_sol"] / float(p["tokens"])) if (p["last_mark_sol"] and p["tokens"]) else None
                px, q = await self._price_for(p, self._liq(p), mid, [1], time.monotonic() + 10, now)
                if not px and mid:
                    px = mid * (1 - self.haircut(self._liq(p)))
                for r, a in acts:
                    self._apply(p, r, a, px, q, now)
            self.db.db.commit()
            if not self.db.one("SELECT 1 FROM lab_arms WHERE pid=? AND done=0", (p["id"],)):
                self._close_container(p, now)

    def _close_container(self, p, now: float):
        """Bütün yöntemler bitti: laboratuvar pozisyonu kapanır (pnl = 'follow' yöntemi, birebir defterle karşılaştırma)."""
        cur = self.db.position(p["id"])
        if not cur or cur["status"] != "open":
            return
        r = self.db.one("SELECT ret FROM lab_arms WHERE pid=? AND arm='follow'", (p["id"],))
        ret = r["ret"] if r and r["ret"] is not None else -1.0
        self.db.x("UPDATE positions SET status='closed', closed_ts=?, pnl_sol=?, proceeds_sol=?, exit_reason='lab_done' "
                  "WHERE id=?", (now, ret * cur["cost_sol"], (1 + ret) * cur["cost_sol"], p["id"]))
        self._tried.pop(p["id"], None)
        self.counts["closed"] += 1


# ---------------------------------------------------------------- beyin (model önbelleği)
class Brain:
    def __init__(self, db, path=None, cfg=None):
        self.db = db
        self.cfg = cfg              # kanıt eşikleri (brain.proof_*) buradan; None → sabitler
        self.path = path            # verilirse öğrenme okuması (iş parçacığında) kendi bağlantısıyla yapılır
        self.model: dict | None = None
        self.refreshed = 0.0
        self.db.db.executescript(LIFE_SCHEMA)
        if "anchor" not in {r[1] for r in self.db.db.execute("PRAGMA table_info(trader_life)")}:
            self.db.db.execute("ALTER TABLE trader_life ADD COLUMN anchor REAL")
            self.db.db.execute("UPDATE trader_life SET anchor=since WHERE anchor IS NULL")
        self.db.db.commit()
        self._miss: dict = {}       # kanıtlı ama bu yenilemede kanıtı yok: ardışık sayı (LIFE_GRACE)

    def since(self) -> float:
        return float(self.db.get_meta("brain_since") or time.time())

    def rows(self) -> list[dict]:
        since = max(self.since(), time.time() - LOOKBACK_D * 86400)
        q = ("SELECT a.arm, a.ret, p.mint, p.opened_ts ts, p.trader_id, p.order_usd, s.age_min, s.brain_cell "
             "FROM lab_arms a "
             "JOIN positions p ON p.id=a.pid LEFT JOIN signals s ON s.id=p.signal_id "
             "WHERE a.done=1 AND a.ret IS NOT NULL AND p.book='lab' AND p.opened_ts>=?")
        return [r for r in self._read(q, (since,)) if r["arm"] not in LAB_ONLY]   # fikir kolları öğrenmeye girmez

    def completion(self) -> dict:
        """Yöntem -> biten laboratuvar sonuçlarından geçerli (ret var) olanların oranı (gap/late/stale düşer)."""
        since = max(self.since(), time.time() - LOOKBACK_D * 86400)
        rs = self._read("SELECT a.arm, COUNT(*) d, SUM(a.ret IS NOT NULL) v FROM lab_arms a JOIN positions p ON "
                        "p.id=a.pid WHERE a.done=1 AND p.book='lab' AND p.opened_ts>=? GROUP BY a.arm", (since,))
        return {r["arm"]: (r["v"] or 0) / r["d"] for r in rs if r["d"] and r["arm"] not in LAB_ONLY}

    def _read(self, q: str, args: tuple) -> list[dict]:
        if self.path:
            import sqlite3
            c = sqlite3.connect(f"file:{self.path}?mode=ro", uri=True, timeout=30)
            c.row_factory = sqlite3.Row
            try:
                return [dict(r) for r in c.execute(q, args).fetchall()]
            finally:
                c.close()
        return [dict(r) for r in self.db.q(q, args)]

    def refresh(self) -> dict:
        rows = self.rows()
        self.model = build_model(rows, self.completion())
        susp = {r["trader_id"]: float(r["since"] or 0) for r in
                self._read("SELECT trader_id, since FROM trader_life WHERE state='suspended'", ())}
        self.model["proof"] = proof_table(rows, proof_rules(self.cfg), self.model["explore"].get("compl"), susp,
                                          proof_window(self.cfg))
        self.refreshed = time.time()
        return self.model

    def life(self) -> dict:
        return {r["trader_id"]: dict(r) for r in self.db.q("SELECT * FROM trader_life")}

    def _set_life(self, tid, old, new, reason, arm=None, now=None, anchor=None):
        now = now or time.time()
        self.db.db.execute("INSERT OR REPLACE INTO trader_life(trader_id, state, since, reason, arm, anchor) "
                           "VALUES (?,?,?,?,?,?)", (tid, new, now, reason, arm, anchor))
        self.db.db.execute("INSERT INTO trader_life_log(ts, trader_id, old, new, reason) VALUES (?,?,?,?,?)",
                           (now, tid, old, new, reason))

    def real_since(self, tid, since: float) -> tuple[list[float], list[float]]:
        rs = self.db.q("SELECT pnl_sol, cost_sol FROM positions WHERE book='live' AND real=1 AND status='closed' AND "
                       "trader_id=? AND opened_ts>=? AND cost_sol>0 AND policy LIKE ?", (tid, since, PRV_PREFIX + "%"))
        return [(r["pnl_sol"] or 0) / r["cost_sol"] for r in rs], [(r["pnl_sol"] or 0) for r in rs]

    def lifecycle(self, now: float | None = None) -> list[dict]:
        """refresh'ten sonra (ana iş parçacığında): durum geçişleri + kill switch. Askıya alınan trader modelin kanıt
        tablosundan hemen çıkar. Döner: olaylar [{tid, old, new, reason, proof}]."""
        if not self.model:
            return []
        now = now or time.time()
        proof = self.model.setdefault("proof", {})
        life = self.life()
        rules = kill_rules(self.cfg)
        ev = []
        for tid, L in life.items():
            if L["state"] != "proven":
                continue
            anchor = float(L.get("anchor") or L["since"] or 0)
            rets, pnls = self.real_since(tid, anchor)
            why = kill_verdict(rets, pnls, rules)
            if why:
                self._set_life(tid, "proven", "suspended", why, L.get("arm"), now, anchor)
                proof.pop(tid, None)
                self._miss.pop(tid, None)
                ev.append({"tid": tid, "old": "proven", "new": "suspended", "reason": why})
            elif tid not in proof:
                self._miss[tid] = self._miss.get(tid, 0) + 1
                if self._miss[tid] >= LIFE_GRACE:   # (bu arada gerçek para zaten gitmez: proof() None)
                    why = "laboratuvardaki son sonuçları artık kanıt şartını geçmiyor"
                    self._set_life(tid, "proven", "none", why, L.get("arm"), now, anchor)
                    self._miss.pop(tid, None)
                    ev.append({"tid": tid, "old": "proven", "new": "none", "reason": why})
            else:
                self._miss.pop(tid, None)
        for tid, p in proof.items():
            L = life.get(tid)
            if L and L["state"] == "proven":
                if L.get("arm") != p["arm"]:
                    self.db.db.execute("UPDATE trader_life SET arm=? WHERE trader_id=?", (p["arm"], tid))
                continue
            old = L["state"] if L else "none"
            why = (f"{ARM_TR.get(p['arm'], p['arm'])}: son {p['n']} sonuç ort {p['mean'] * 100:+.0f}%, "
                   f"en iyi hariç {p['ex_top'] * 100:+.0f}%")
            # sayaç: ilk kanıt ya da askıdan dönüş = yeni başlangıç; gözlemden geri dönüş = eski sayaç sürer (sessiz)
            back = bool(L and old == "none" and L.get("anchor"))
            self._set_life(tid, old, "proven", why, p["arm"], now, float(L["anchor"]) if back else now)
            ev.append({"tid": tid, "old": old, "new": "proven", "reason": why, "proof": p, "quiet": back})
        self.db.db.commit()
        return ev

    def proof(self, trader_id) -> dict | None:
        """Trader'ın kanıtlı yöntemi (gerçek para kapısı); model yoksa / kanıt yoksa None."""
        return ((self.model or {}).get("proof") or {}).get(trader_id)

    def decide(self, order_usd, age_min, trader_id):
        return decide(self.model, order_usd, age_min, trader_id)

    def explore(self, order_usd, age_min, trader_id):
        return explore(self.model, order_usd, age_min, trader_id)

    def summary(self) -> dict:
        m = self.model or {"cells": {}, "best": {}, "n": 0}
        lab_open = self.db.one("SELECT COUNT(*) c FROM positions WHERE book='lab' AND status='open'")["c"]
        lab_n = self.db.one("SELECT COUNT(*) c FROM positions WHERE book='lab' AND opened_ts>=?", (self.since(),))["c"]
        table = []
        for cell in CELLS:
            arms = (m["cells"] or {}).get(cell) or {}
            row = {"cell": cell, "best": (m.get("best") or {}).get(cell), "arms": {}}
            for a in ARMS:
                s = arms.get(a)
                if s:
                    row["arms"][a] = {k: s.get(k) for k in ("n", "mints", "mean", "lcb", "ex_top", "ok", "why")}
            table.append(row)
        tw = self.db.q("SELECT p.pnl_sol / p.cost_sol lr, a.ret ar FROM positions p JOIN positions l ON "
                       "l.signal_id=p.signal_id AND l.book='lab' JOIN lab_arms a ON a.pid=l.id AND a.arm=substr(p.policy, 5) "
                       "WHERE p.book='live' AND p.status='closed' AND p.policy LIKE 'arm:%' AND a.done=1 AND p.opened_ts>=? "
                       "AND p.cost_sol>0", (self.since(),))
        vr = {r["reason"]: r["c"] for r in self.db.q(
            "SELECT a.reason, COUNT(*) c FROM lab_arms a JOIN positions p ON p.id=a.pid WHERE p.book='lab' AND "
            "p.opened_ts>=? AND a.reason IN ('gap','late','stale') GROUP BY 1", (self.since(),))}
        twin = {"n": len(tw)}
        if tw:
            twin.update(live=sum(r["lr"] for r in tw) / len(tw), lab=sum(r["ar"] for r in tw) / len(tw))
            twin["gap"] = twin["live"] - twin["lab"]
        ex = book_stats(self.db, self.since(), EXP_PREFIX)
        ex["text"] = explore_text(ex)
        return {"version": VERSION, "since": self.since(), "refreshed": self.refreshed, "done": m.get("n", 0),
                "twin": twin, "voids": vr, "explore": ex,
                "lab_open": lab_open, "lab_n": lab_n, "ok_cells": sum(1 for c in (m.get("best") or {}).values() if c),
                "cells": table, "arms": [{"id": a, "tr": ARM_TR[a]} for a in ARMS],
                "rules": {"min_n": MIN_N, "min_mints": MIN_MINTS, "z": Z, "min_edge": MIN_EDGE}}

    @staticmethod
    def describe() -> list[str]:
        return [
            "STRATEJİ v5 — kendi kendine öğrenen sistem: kuralı insan seçmez, veri seçer.",
            f"LABORATUVAR (kâğıt): havuzdaki her trader'ın her yeni alımı açılır; aynı giriş için {len(ARMS)} çıkış yöntemi "
            "aynı anda izlenir: " + "; ".join(ARM_TR[a] for a in ARMS) + ".",
            f"ÖĞRENME: her durum (trader alım büyüklüğü x token yaşı, {len(CELLS)} durum) ve yöntem için net getiri; "
            f"en az {MIN_N} sonuç / {MIN_MINTS} farklı token, çoklu karşılaştırmaya göre düzeltilmiş güven sınırı "
            f"> +%{MIN_EDGE * 100:g}, en iyi işlem hariç ve iki yarıda da kârlı olmalı.",
            "KARAR: yeni alımın durumunda şartları geçen yöntem varsa canlı defter o yöntemle girer (tutar güvene göre "
            f"{SIZE_MULT[0]:g}x–{SIZE_MULT[1]:g}x); yoksa girmez. Trader'ın o yöntemde belirgin kötü sonucu varsa girmez.",
            "KEŞİF = ANA SİSTEM: şartı geçen yöntem yoksa her yöntemin beklenen getirisi belirsizliğiyle örneklenir; "
            f"en iyi örnek > 0 ise o yöntemle {EXP_MULT:g}x tutarla girilir. İşlem sayısı sınırı yok; zarar, düşüş ve "
            "toplam açık maliyet korumaları var. SİM ve gerçek modda aynı kurallar (gerçekte brain.explore_real).",
            f"GERÇEK PARAYA ÖNERİ: canlı defterde (SİM + gerçek, katı + keşif) en az {GATE_N} kapanmış işlem, ortalama > 0, "
            "token bazında %95 aralığın alt ucu > 0, en iyi işlem hariç > 0; ayrıca 0,01 SOL deneme işlemi.",
            "GİRİŞ FİLTRESİ (10 Ekim gece, v5.1): aynı token'ı son 30 dk'da başka takipli trader da aldıysa girilmez "
            "(kalabalık = geç kalınmış alım; laboratuvarda iki dönemde de -%11, filtre işlem başı +%2 -> +%5); dolum "
            "trader'ın fiyatından %30'dan pahalıysa girilmez. Laboratuvar her alımı ölçmeye devam eder.",
            "LİKİDİTE BANDI (11 Ekim, brain.min_liq_usd / max_liq_usd): canlı defter yalnız havuz likiditesi $20k–100k arası "
            "token'lara girer. 14 günlük ölçümde ilk alımlarda 10 dk: $20–100k +%6,6 (7 günün 6'sı kârlı, en iyi 5 hariç +%2,6), "
            "<$20k −%2,4, ≥$100k −%0,3; laboratuvar (gerçek teklif) 4 yöntemde de aynı sırada; gerçek parada <$20k 20 işlemde "
            "−%20. Likidite bilinmiyorsa engellemez; laboratuvar her alımı ölçmeye devam eder.",
            "CANLI DEFTER KORUMASI (10 Ekim): süre yöntemlerinde (2/10/30 dk) ve trader takibinde (follow) değer girişin "
            "%50 altına inerse beklemeden satılır (ayar brain.live_stop; laboratuvar ölçümünü değiştirmez). 160 keşif "
            "işleminde toplam kârı +0,02 SOL artırıp en kötü işlemi -%93'ten -%55'e indirirdi.",
            f"KANIT KAPISI (10 Ekim gece, brain.proven_only): gerçek modda gerçek para yalnız laboratuvarda kanıtlı trader'a "
            f"gider, o trader'ın kanıtlı yöntemiyle (trader'ı takip / 2x'te ana para dahil) ve tam tutarla. Kanıt: bir "
            f"yöntemde ≥{PROOF_N} geçerli sonuç, ≥{PROOF_MINTS} token, ortalama > 0, en iyi işlem hariç > 0 (ayar brain.proof_n / "
            "proof_mints / proof_halves). "
            "Havuzdaki herkes laboratuvarda ölçülmeye devam eder (keşif = laboratuvar); kanıtsız trader'a gerçek para yok.",
            f"YAŞAM DÖNGÜSÜ (11 Ekim): gözlem → kanıtlı (gerçek para) → askıda → yeniden kanıt ya da çıkarılma. Kanıt her "
            f"yöntemde trader'ın son {PROOF_WINDOW} sonucuna bakar (bozulan trader kanıtını kaybeder). KILL SWITCH: kanıtlı "
            f"olduğundan beri gerçek parada ≥{KILL_N} işlem ve ortalama ≤ {KILL_MEAN * 100:+.0f}% ya da toplam zarar ≥ "
            f"{KILL_LOSS_UNITS:g} pozisyon → askı; yeniden kanıt için askıdan sonraki yeni sonuçlar gerekir (ayar brain.kill_*).",
            "KARMA ÇIKIŞ (laboratuvarda, kanıtla gerçeğe geçer): " + ARM_TR["hybrid"] + ". Birebir takip (trader satınca "
            "sat) laboratuvarda 13/13 trader'da zararlı (-%21 ort, %19 kârlı): trader'ın satışını gördüğümüzde fiyat çoktan düşmüş.",
            "KADRO KAYNAKLARI: FOMO liderlik, FOMO kazanan token ortakları, zincirden öncü cüzdanlar (kazananlarda trader'ımızdan "
            "önce alanlar), isteğe bağlı Birdeye. Hepsi önce yalnız laboratuvara girer; havuz doluyken negatif karneli çıkar.",
        ]
