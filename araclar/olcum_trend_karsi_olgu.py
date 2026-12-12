"""KARŞI-OLGU: trend modu (kaldirac/trend.py kuralı) belirli bir tarihten beri açık olsaydı kaldıraç kasası ne olurdu? Salt okunur.
6 Ara (kullanıcı: "trend modu açmış olsaydın en başından bu yana ne kadar kazanmış olurduk").

Kural canlıyla aynı: günde bir (UTC gün başı) her coin için fiyat 7/14/30 gün önceki kapanışla kıyaslanır, çoğunluk yönü; brüt
maruziyet = kasa (coin başı kasa/n). İki yürütme: 'canlı' (yön değişene dek tut; pozisyon değeri serbest kayar) ve 'günlük denge'
(her gün kasa/n'ye eşitle). Ücret %0,055/yön (taker + kayma), HL fonlaması saatlik (fundingHistory) DAHİL.
Kullanım: .venv\\Scripts\\python.exe -X utf8 araclar\\olcum_trend_karsi_olgu.py --bas "2026-11-15 20:53" --kasa 246.79 --coinler BTC,ETH,..."""
from __future__ import annotations

import argparse
import math
import time
from pathlib import Path
import sys

import httpx

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "araclar"))
from olcum_kal_mum import mumlar  # noqa: E402

URL = "https://api.hyperliquid.xyz/info"
UCRET = 0.00055


def post(govde):
    for d in range(8):
        try:
            j = httpx.post(URL, json=govde, timeout=30).json()
            if j is not None:
                return j
        except Exception:  # noqa: BLE001
            pass
        time.sleep(2 + 2 * d)
    return None


def fonlama(coin: str, bas: float, bit: float) -> dict:
    """saat (sn, saat başına yuvarlı) -> oran (long öder +). Önbellek: veri/kal_mum/<coin>_fon.json"""
    import json
    yol = KOK / "veri" / "kal_mum" / f"{coin}_fon.json"
    if yol.exists():
        d = {int(k): v for k, v in json.loads(yol.read_text()).items()}
        # 9 Ara: sonradan listelenen coinde min(d) hiçbir zaman bas'a inmez -> her koşu yeniden çekiyordu; paralel ızgarada HL hız
        # sınırını canlı motorla paylaşıp motorun HL çağrılarını boşa düşürdü (08:29–08:49, 11:55–12:10). Bir günden yeni dosya yeter.
        if d and max(d) >= bit - 3 * 3600 and (min(d) <= bas + 7200 or time.time() - yol.stat().st_mtime < 86400):
            return d
    out, t = {}, int(bas * 1000)
    while t < bit * 1000:
        j = post({"type": "fundingHistory", "coin": coin, "startTime": t, "endTime": int(bit * 1000)}) or []
        if not j:
            break
        for f in j:
            out[int(f["time"]) // 3_600_000 * 3600] = float(f["fundingRate"])
        son = max(int(f["time"]) for f in j)
        if son <= t:
            break
        t = son + 1
        time.sleep(0.2)
    yol.write_text(json.dumps(out))
    return out


def hacim_gunluk(coin: str, bas: float, bit: float) -> dict:
    """gün (sn) -> USD hacim (v × kapanış). Önbellek: veri/kal_mum/<coin>_1d_v.json"""
    import json
    yol = KOK / "veri" / "kal_mum" / f"{coin.replace('/', '_')}_1d_v.json"
    if yol.exists():
        d = {int(k): v for k, v in json.loads(yol.read_text()).items()}
        if not d or (max(d) >= bit - 3 * 86400):
            return d
    j = post({"type": "candleSnapshot", "req": {"coin": coin, "interval": "1d", "startTime": int(bas * 1000),
                                                "endTime": int(bit * 1000)}}) or []
    d = {int(m["t"]) // 1000: float(m["v"]) * float(m["c"]) for m in j} if isinstance(j, list) else {}
    yol.write_text(json.dumps(d))
    time.sleep(0.15)
    return d


def senaryo_veri(a, coins, P, H, bas, GUNLER):
    """9 Ara (kullanıcı: "geçmişin tam tersi olsa bile para kazandıracak sistemler"). Döner: P, H, F(boş), bas.
    ayna: log fiyat ters (p0² / p; tepe ↔ dip) · ters: saatlik seri zamanda tersten · sentetik: ortak piyasa etkeni + coin gürültüsü,
    coin oynaklığı gerçek 30 g oynaklığından, senaryoya özgü sürüklenme / sıçrama. Fonlama yok."""
    import math as m_
    import random
    import zlib
    S = a.senaryo.split(":")
    if S[0] in ("ayna", "ters", "ayna_ters"):
        P2, H2 = {}, {}
        for c in P:
            ts = sorted(P[c])
            if not ts:
                continue
            p0 = P[c][ts[0]]
            pr = [P[c][t] for t in ts]
            hl = [H[c].get(t, (P[c][t], P[c][t])) for t in ts]
            if "ters" in S[0]:
                # saatlik getiriler tersten: yeni seri p0'dan başlar, k. adımın getirisi eski serinin (N-k). getirisi
                r = [pr[i] / pr[i - 1] for i in range(1, len(pr))][::-1]
                hr = [(hl[i][0] / pr[i], hl[i][1] / pr[i]) for i in range(1, len(pr))][::-1]
                pr2, hl2 = [p0], [(p0, p0)]
                for k, x in enumerate(r):
                    pr2.append(pr2[-1] * x)
                    hl2.append((pr2[-1] * hr[k][0], pr2[-1] * hr[k][1]))
                pr, hl = pr2, hl2
            if "ayna" in S[0]:
                hl = [(p0 * p0 / d, p0 * p0 / t_) for t_, d in hl]
                pr = [p0 * p0 / x for x in pr]
            P2[c] = dict(zip(ts, pr))
            H2[c] = dict(zip(ts, hl))
        return P2, H2, {c: {} for c in P2}, bas
    tur, tohum = S[1], int(S[2]) if len(S) > 2 else 1
    R = random.Random(tohum * 7919 + zlib.crc32(tur.encode()) % 1000)
    gecmis = (max(GUNLER) + 8) * 24
    toplam = gecmis + a.sure * 24
    t0 = int(bas) // 3600 * 3600 - gecmis * 3600
    sig_f = 0.03 / m_.sqrt(24)                       # piyasa etkeni saatlik
    mu = [0.0] * toplam                              # etkenin saatlik log sürüklenmesi
    sok = [0.0] * toplam                             # etkene eklenen sıçrama
    for i in range(gecmis, toplam):
        g = (i - gecmis) / 24
        if tur == "yukari":
            mu[i] = 0.004 / 24
        elif tur == "asagi":
            mu[i] = -0.004 / 24
        elif tur == "testere":
            mu[i] = 0.12 * (2 * m_.pi / 16) * m_.cos(2 * m_.pi * g / 16 + tohum) / 24
        elif tur == "sicrama":
            mu[i] = -0.003 / 24
        elif tur == "rejim":
            blok = [("yukari", 1), ("testere", 0), ("asagi", -1), ("testere", 0), ("rastgele", 0), ("yukari", 1)]
            R2 = random.Random(tohum)
            sira = blok[:]
            R2.shuffle(sira)
            b_ = sira[int(g // 30) % len(sira)]
            mu[i] = (0.004 * b_[1] / 24) if b_[0] != "testere" else 0.12 * (2 * m_.pi / 16) * m_.cos(2 * m_.pi * g / 16) / 24
    if tur == "sicrama":
        bas_g = 10 + tohum % 20
        for gg in range(bas_g, a.sure - 3, 30):
            i0 = gecmis + gg * 24
            for k in range(3):
                sok[i0 + k] += 0.20 / 3
            for k in range(3, 51):
                sok[i0 + k] -= 0.20 / 48
    if tur == "cokus":
        for gg, buyuk in ((60 + tohum % 10, -0.35), (120 + tohum % 10, 0.30)):
            i0 = gecmis + gg * 24
            for k in range(24):
                sok[i0 + k] += buyuk / 24
    f = [R.gauss(0, sig_f) + mu[i] + sok[i] for i in range(toplam)]
    P2, H2 = {}, {}
    for c in coins:
        # coinin gerçek oynaklığı (önbellek), yoksa %5
        sd = 0.05
        try:
            import json as js
            x = js.loads((KOK / "veri" / "kal_mum" / f"{c}_1h.json").read_text())
            ks = sorted(int(k) for k in x)[-31 * 24:]
            cl = [x[str(k)][3] for k in ks]
            gr = [cl[j] / cl[j - 24] - 1 for j in range(24, len(cl), 24)]
            if len(gr) > 10:
                sd = (sum(v * v for v in gr) / len(gr)) ** 0.5
        except Exception:  # noqa: BLE001
            pass
        beta = min(1.5, 0.6 * sd / 0.03)               # coinin piyasaya duyarlılığı (korelasyon ≈ 0,6; en çok 1,5)
        sig_e = m_.sqrt(max(sd * sd - (beta * 0.03) ** 2, 1e-8)) / m_.sqrt(24)
        Rc = random.Random(zlib.crc32(f"{c}|{tohum}|{tur}".encode()))
        p = 100.0
        Pc, Hc = {}, {}
        for i in range(toplam):
            r = beta * f[i] + Rc.gauss(0, sig_e)
            p1 = p * m_.exp(r)
            ek = abs(Rc.gauss(0, sig_e + beta * sig_f)) * 0.5
            Pc[t0 + i * 3600] = p1
            Hc[t0 + i * 3600] = (max(p, p1) * m_.exp(ek), min(p, p1) * m_.exp(-ek))
            p = p1
        P2[c], H2[c] = Pc, Hc
    return P2, H2, {c: {} for c in coins}, float(t0 + gecmis * 3600)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bas", default="2026-11-15 20:53")
    ap.add_argument("--kasa", type=float, default=246.79)
    ap.add_argument("--lev", type=float, default=0.0, help="coin başı izole kaldıraç (0 = max(kat, 2))")
    ap.add_argument("--kat", type=float, default=1.0, help="brüt maruziyet = kasa × kat; coin başı izole kaldıraç = max(kat, 2)")
    ap.add_argument("--stop_oran", type=float, default=0.8, help="9 Ara: yedek stop likidasyon mesafesinin bu payında (canlı 0.8); "
                    "1.0 = yedek stop YOK, yalnız borsa tasfiyesi (izole teminatın tamamı gider)")
    ap.add_argument("--sok", default="", help="9 Ara: BTC son S saatte en az X oynarsa (X,S; ör. 0.05,4) zamanından önce tepki (--sok_mod)")
    ap.add_argument("--sok_mod", default="oku", help="oku: yönü hemen yeniden oku (çevir) · kapat: BTC hareketine ters bacakları kapat, "
                    "bir sonraki zamanlı okumaya kadar açma")
    ap.add_argument("--buyut", type=float, default=0.0, help="9 Ara: zamanlı okumada açık bacağın değeri hedefin (kasa × kat / n) "
                    "1/(1+E) altındaysa hedefe büyütülür (ortalama giriş, stop yeniden; 0 = yok)")
    ap.add_argument("--buyut_mod", default="yukari", help="yukari: yalnız büyüt · iki: hedefin (1+E) üstündeyse küçült de")
    ap.add_argument("--senaryo", default="gercek", help="9 Ara senaryo simülatörü: gercek | ayna (fiyat ters: yükseliş düşüş olur) | "
                    "ters (zaman tersten) | ayna_ters | sentetik:<tur>:<tohum> (tur: rastgele yukari asagi testere sicrama cokus rejim)")
    ap.add_argument("--sure", type=int, default=180, help="sentetik senaryoda gün")
    ap.add_argument("--risk_esit", type=float, default=0.0, help="9 Ara: stop = K × 30 g günlük oynaklık, kaldıraç stoptan; ağırlık ∝ 1/oynaklık "
                    "(her stop aşağı yukarı aynı $ kaybettirir; toplam maruziyet kasa × kat)")
    ap.add_argument("--risk_yenile", type=float, default=0.0, help="risk_esit: zamanlı okumada açık bacağın stop mesafesi / güncel oynaklık "
                    "bu değerin altına düştüyse bacak kapatılıp güncel oynaklıkla aynı yönde yeniden açılır (0 = yok; yeni açılışlar her "
                    "zaman güncel oynaklıkla)")
    ap.add_argument("--min_notional", type=float, default=10.0, help="HL en küçük emir; daha küçük bacak bu tutara çıkarılır (canlı)")
    ap.add_argument("--bit", default="", help="bitiş (YYYY-MM-DD HH:MM; boş = şimdi) — paralel koşularda sabitle")
    ap.add_argument("--lev_maks", type=float, default=10.0, help="risk_esit kaldıraç tavanı")
    ap.add_argument("--notr", type=int, default=0, help="9 Ara: piyasa-nötr: skorda en üst N long, en alt N short, gerisi boş")
    ap.add_argument("--skor", default="trend", help="notr skoru: trend (gün kıyaslarının ortalama log getirisi) | donus (−3 g getiri; ortalamaya dönüş)")
    ap.add_argument("--testere", default="", help="9 Ara: X,G — son G günde yön X kez döndüyse coin boş bekler")
    ap.add_argument("--seri", default="", help="saatlik kasa serisini bu dosyaya yaz (json)")
    ap.add_argument("--stop_bekle", action="store_true", help="yedek stoptan sonra o coin ertesi gün hedefine kadar açılmaz")
    ap.add_argument("--oynak", action="store_true", help="ağırlık ∝ 1 / 30 günlük oynaklık (eşit risk)")
    ap.add_argument("--sabit", default="", help="long|short: yön kuralı yerine hep aynı yön (kıyas)")
    ap.add_argument("--iz", default="", help="kâr kilidi A,G (ör. 0.15,0.5)")
    ap.add_argument("--tp", type=float, default=0.0, help="sabit kâr al (fiyat getirisi, ör. 0.2)")
    ap.add_argument("--aralik", type=int, default=24, help="yön kaç saatte bir hesaplanır")
    ap.add_argument("--ofset", type=int, default=0, help="hesap saati (UTC)")
    ap.add_argument("--gunler", default="7,14,30", help="yön oyu için gün kıyasları")
    ap.add_argument("--esik", default="cogun", help="cogun | oybirligi (hepsi aynı değilse nakit) | kademeli (boy = |oy| / n)")
    ap.add_argument("--min_oy", type=int, default=0, help="7 Ara: |oy| bunun altındaysa trend belirsiz -> pozisyon yok (9 dönemde 3/5/7/9)")
    ap.add_argument("--guc", type=float, default=0.0, help="7 Ara: verim oranı (|14 g değişim| / günlük değişimlerin toplamı) bunun altındaysa belirsiz -> pozisyon yok")
    ap.add_argument("--guc_gun", type=int, default=14)
    ap.add_argument("--dagit", type=float, default=0.0, help="7 Ara: belirsiz coinlerin payını açık coinlere dağıt (çarpan tavanı, ör. 1.5; 0 = nakit kalır)")
    ap.add_argument("--oy_tur", default="sayi", help="10 Ara: sayi (oy çoğunluğu, canlı) | sigma (Σ log getiri / √gün işareti)")
    ap.add_argument("--hiz_gec", type=int, default=0, help="10 Ara: gün ≤ N dönemlerin hepsi çoğunluğa ters ise hızlı yöne geç")
    ap.add_argument("--sigma_kisa", type=int, default=0, help="10 Ara: >0 ise risk eşitleme σ'sı max(σ_N gün, σ_30 gün)")
    ap.add_argument("--cevir_min", type=int, default=0, help="10 Ara: açık pozisyonu ters çevirmek için |oy| en az N (tampon)")
    ap.add_argument("--teyit", type=int, default=0, help="yön dönüşü ancak N gün üst üste görülünce uygulanır")
    ap.add_argument("--coinler", default="BTC,ETH,HYPE,ZEC,SOL,STRK,XRP,NEAR,XMR,kPEPE,LIT,ALGO,DOGE,PUMP,XPL,SUI,FARTCOIN,BNB,AAVE,ADA")
    ap.add_argument("--evren", type=int, default=0, help="7 Ara: >0 ise liste elle değil, her --evren_yenile günde o güne kadarki "
                    "--evren_gun günlük HL hacmine göre en büyük N coin (delist olanlar dahil havuz; geleceği görmez)")
    ap.add_argument("--evren_gun", type=int, default=30)
    ap.add_argument("--evren_atla", type=int, default=0, help="hacim sırasında ilk K coini atla (ör. 20 -> 21..40. sıralar)")
    ap.add_argument("--evren_yenile", type=int, default=30)
    ap.add_argument("--evren_haric", default="", help="havuzdan çıkarılacak coinler (virgüllü)")
    a = ap.parse_args()
    coins = a.coinler.split(",")
    GUNLER = [int(x) for x in a.gunler.split(",")]
    G: dict = {}
    OY: dict = {}             # 10 Ara: coin -> son ham oy (cevir_min tamponu için)
    bekleyen: dict = {}       # teyit: coin -> (yön, kaç gündür)
    bas = time.mktime(time.strptime(a.bas, "%Y-%m-%d %H:%M"))
    simdi = time.mktime(time.strptime(a.bit, "%Y-%m-%d %H:%M")) if a.bit else time.time()
    import json as _json
    _mY = KOK / "veri" / "kal_mum" / "_meta.json"
    if _mY.exists() and time.time() - _mY.stat().st_mtime < 86400:
        meta = _json.loads(_mY.read_text())
    else:
        meta = post({"type": "meta"}) or {"universe": []}
        _mY.write_text(_json.dumps(meta))
    MAKS = {u["name"]: float(u.get("maxLeverage") or 20) for u in meta["universe"]}
    SECIM: list = []          # [(t, [coin...])] — hacim evreni
    if a.evren:
        haric = set(a.evren_haric.split(",")) if a.evren_haric else set()
        havuz = [u["name"] for u in meta["universe"] if not u["name"].startswith("#") and u["name"] not in haric]
        V = {c: hacim_gunluk(c, bas - (a.evren_gun + max(GUNLER) + 5) * 86400, simdi) for c in havuz}
        t = bas
        while t < simdi:
            puan = {}
            for c, v in V.items():
                if not v or min(v) > t - (max(GUNLER) + 2) * 86400:     # yön hesabı için yeterli geçmiş yok
                    continue
                puan[c] = sum(x for g, x in v.items() if t - a.evren_gun * 86400 <= g < t)
            SECIM.append((t, sorted(puan, key=puan.get, reverse=True)[a.evren_atla:a.evren_atla + a.evren]))
            t += a.evren_yenile * 86400
        coins = sorted(set().union(*[set(s) for _, s in SECIM]))
        for t_, s in SECIM:
            print(f"EVREN {time.strftime('%Y-%m-%d', time.gmtime(t_))}: {','.join(s)}")
    P, H, F = {}, {}, {}
    SOK = tuple(float(x) for x in a.sok.split(",")) if a.sok else None
    for c in ([] if a.senaryo.startswith("sentetik") else coins + (["BTC"] if SOK and "BTC" not in coins else [])):
        M = mumlar(c, "1h", bas - (max(GUNLER) + 2) * 86400, simdi)
        P[c] = {int(m[0]): m[4] for m in M}
        H[c] = {int(m[0]): (m[2], m[3]) for m in M}          # (tepe, dip)
        F[c] = fonlama(c, bas, simdi)
    if a.senaryo != "gercek":
        P, H, F, bas = senaryo_veri(a, coins, P, H, bas, GUNLER)
        if SOK and "BTC" not in P:
            SOK = None
    saatler = sorted(t for t in set().union(*[set(v) for v in P.values()]) if t >= bas)

    def fiyat(c, t):
        v = P[c]
        while t not in v and t > bas - (max(GUNLER) + 10) * 86400:
            t -= 3600
        return v.get(t)

    def yon(c, t):
        p = fiyat(c, t)
        if not p:
            return 0
        oy = 0
        for g in GUNLER:
            e = fiyat(c, t - g * 86400)
            if not e:
                return 0
            oy += 1 if p > e else -1 if p < e else 0
        if a.sabit:
            return 1 if a.sabit == "long" else -1
        OY[c] = oy
        if a.oy_tur == "sigma":                              # 10 Ara (Dudler vd.): oy sayısı değil, log getiri / √gün toplamının işareti
            s_ = sum(math.log(p / fiyat(c, t - g * 86400)) / math.sqrt(g) for g in GUNLER)
            oy = len(GUNLER) if s_ > 0 else -len(GUNLER) if s_ < 0 else 0
        if a.hiz_gec:                                        # 10 Ara (Goulding-Harvey-Mazzoleni): hızlı dönemler oybirliğiyle
            hz = [1 if p > fiyat(c, t - g * 86400) else -1 for g in GUNLER if g <= a.hiz_gec]   # çoğunluğa ters -> hızlı yön
            if hz and abs(sum(hz)) == len(hz) and oy * hz[0] < 0:
                oy = hz[0] * len(GUNLER)
        G[c] = abs(oy) / len(GUNLER) if a.esik == "kademeli" else 1.0
        if a.esik == "oybirligi" and abs(oy) < len(GUNLER):
            return 0
        if a.min_oy and abs(oy) < a.min_oy:
            return 0
        if a.guc:
            ks = [fiyat(c, t - k * 86400) for k in range(a.guc_gun + 1)]
            if all(ks):
                yol = sum(abs(ks[k] - ks[k + 1]) for k in range(a.guc_gun))
                if yol and abs(ks[0] - ks[-1]) / yol < a.guc:
                    return 0
        return 1 if oy > 0 else -1 if oy < 0 else 0

    def oynaklik(c, t):
        import statistics as st_
        r = []
        for k in range(30):
            p1, p0 = fiyat(c, t - k * 86400), fiyat(c, t - (k + 1) * 86400)
            if p1 and p0:
                r.append(p1 / p0 - 1)
        s30 = st_.pstdev(r) if len(r) > 10 else None
        if s30 and a.sigma_kisa:                             # 10 Ara (Neon): σ = max(σ_kısa, σ_30) — oynaklık sıçramasına hızlı tepki
            k_ = r[:a.sigma_kisa]
            if len(k_) >= 3:
                s30 = max(s30, st_.pstdev(k_))
        return s30

    # canlı yürütme: yön değişene dek tut; borsa yedek stopu (likidasyon mesafesinin %80'i) çalışırsa kapanır, motor (esitle, 5 dk)
    # aynı yön hâlâ hedefteyse bir sonraki saatte yeniden açar.
    kasa = a.kasa
    poz: dict = {}            # coin -> [yön, adet, stop fiyatı]
    ucret = fon = 0.0
    zirve, dd, dusuk = kasa, 0.0, kasa
    cevirme = stoplar = soklar = buyutme = kucultme = 0
    sok_kullanildi = False
    hedef: dict = {}
    gun = None
    onceki_t = None
    aktif = list(coins) if not SECIM else SECIM[0][1]
    n = a.evren or len(coins)
    W: dict = {}
    BACAK: list = []          # 7 Ara: bacak sonuçları (açılış -> kapanış fiyat getirisi, kaldıraçsız)
    bekle: set = set()
    ORTA = None
    ZR: dict = {}
    izb: set = set()
    IZ = tuple(float(x) for x in a.iz.split(",")) if a.iz else None
    TST = tuple(float(x) for x in a.testere.split(",")) if a.testere else None
    SONY: dict = {}
    DON: dict = {}
    SIG: dict = {}
    TT = [0]
    RED = [0]
    YENI = [0]
    YEN: set = set()
    SERI: list = []
    MARJ = [0.0]
    BRUT: list = []

    def risk_lev(c, sig):
        """stop mesafesi K × oynaklık; kaldıraç bu stop likidasyon yolunun stop_oran'ı olacak şekilde (tavan lev_maks / coin tavanı)."""
        m = MAKS.get(c, 20.0)
        hedef_d = a.risk_esit * sig
        lev = 1 / (hedef_d / min(a.stop_oran, 1.0) + 1 / (2 * m))
        lev = float(max(1, int(min(lev, a.lev_maks, m - 1))))
        return lev, min(a.stop_oran, 1.0) * (1 / lev - 1 / (2 * m))

    def ac(c, y, p):
        nonlocal kasa, ucret
        m = MAKS.get(c, 20.0)
        lev = max(1.0, min(a.lev or max(a.kat, 2.0), m - 1))
        d = min(a.stop_oran, 1.0) * (1 / lev - 1 / (2 * m))
        if a.risk_esit:
            sig = SIG.get(c) or oynaklik(c, TT[0])
            if sig:
                lev, d = risk_lev(c, sig)
        adet = max(kasa, 0) * a.kat * W.get(c, 1 / n) * G.get(c, 1.0) / p
        if 0 < adet * p < a.min_notional:
            adet = a.min_notional / p
        kilit = sum(x[1] * x[3] / x[4] for x in poz.values())
        if kilit + adet * p / lev > max(kasa, 0) * 0.98:          # canlı nakit_yok: serbest teminat yetmez
            RED[0] += 1
            return
        poz[c] = [y, adet, p * (1 - d) if y > 0 else p * (1 + d), p, lev]
        if kasa > 0:                                     # açılış anında kilitli teminat / kasa (> 1 = bu boy açılamazdı)
            MARJ[0] = max(MARJ[0], sum(x[1] * x[3] / x[4] for x in poz.values()) / kasa)
        ucret += adet * p * UCRET
        kasa -= adet * p * UCRET

    for t in saatler:
        TT[0] = t
        if onceki_t is not None:
            for c in list(poz):
                y, adet, sp, _g = poz[c][:4]
                p0, p1 = fiyat(c, onceki_t), fiyat(c, t)
                tepe, dip = H[c].get(t, (p1, p1))
                if p0 and ((y > 0 and dip and dip <= sp) or (y < 0 and tepe and tepe >= sp)):
                    if a.stop_oran >= 1.0:                        # 9 Ara: tasfiye -> izole teminatın tamamı gider
                        cik = poz[c][3] * (1 - y / poz[c][4])     # bacak getirisi = -1/kaldıraç (teminat sıfır)
                        kasa += y * adet * (cik - p0)
                    else:
                        cik = sp * (1 - 0.004 * y)                # stop piyasa emri, kayma
                        kasa += y * adet * (cik - p0) - adet * cik * UCRET
                        ucret += adet * cik * UCRET
                    BACAK.append((c, y * (cik / poz[c][3] - 1), "stop")); poz.pop(c); ZR.pop(c, None)
                    stoplar += 1
                    bekle.add(c)
                    continue
                # 7 Ara: kâr kilidi (--iz A,G: kâr A'yı görünce zirve kârın G payı geri verilirse çık) / sabit kâr al (--tp).
                # Çıkıştan sonra o coin bir sonraki yön kontrolüne kadar açılmaz (izb). Aynı saatte önce stop, sonra kilit, sonra tp.
                gi = poz[c][3]
                en_iyi = y * ((tepe if y > 0 else dip) / gi - 1) if (tepe and dip) else 0.0
                en_kotu = y * ((dip if y > 0 else tepe) / gi - 1) if (tepe and dip) else 0.0
                zr = ZR.get(c, 0.0)
                cik_r = None
                if IZ and zr >= IZ[0] and en_kotu <= zr * (1 - IZ[1]):
                    cik_r, neden = zr * (1 - IZ[1]) - 0.004, "kilit"
                elif a.tp and en_iyi >= a.tp:
                    cik_r, neden = a.tp, "tp"
                if cik_r is not None and p0:
                    cik = gi * (1 + y * cik_r)
                    kasa += y * adet * (cik - p0) - adet * cik * UCRET
                    ucret += adet * cik * UCRET
                    BACAK.append((c, cik_r, neden)); poz.pop(c); ZR.pop(c, None)
                    izb.add(c)
                    continue
                ZR[c] = max(zr, en_iyi)
                if p0 and p1:
                    kasa += y * adet * (p1 - p0)
                fr = F[c].get(t)
                if fr and p1:
                    f_ = y * adet * p1 * fr
                    kasa -= f_
                    fon += f_
        onceki_t = t
        if kasa <= 0:
            break
        g = time.strftime("%Y-%m-%d", time.gmtime(t))
        zamanli = gun is None or (a.aralik == 24 and g != gun and time.gmtime(t).tm_hour == a.ofset) or (a.aralik != 24 and (t // 3600) % a.aralik == a.ofset % a.aralik and t != gun)
        sok = 0
        if SOK and not sok_kullanildi and not zamanli:           # 9 Ara: BTC şoku (dönem başına en çok bir kez)
            b1, b0 = fiyat("BTC", t), fiyat("BTC", t - int(SOK[1]) * 3600)
            if b1 and b0 and abs(b1 / b0 - 1) >= SOK[0]:
                sok = 1 if b1 > b0 else -1
                sok_kullanildi = True
                soklar += 1
        if sok and a.sok_mod == "kapat":
            for c in list(poz):
                if poz[c][0] == -sok:
                    p = fiyat(c, t)
                    ucret += poz[c][1] * p * UCRET
                    kasa -= poz[c][1] * p * UCRET
                    BACAK.append((c, poz[c][0] * (p / poz[c][3] - 1), "sok")); poz.pop(c); ZR.pop(c, None)
                    izb.add(c)
        if zamanli or (sok and a.sok_mod == "oku"):
            if zamanli:
                sok_kullanildi = False
            gun = g if a.aralik == 24 else t
            if SECIM:
                aktif = [s for t_, s in SECIM if t_ <= t][-1]
            yeni ={c: yon(c, t) for c in aktif}
            if a.cevir_min and hedef:                       # 10 Ara (Carver tampon): açık yönü çevirmek için |oy| ≥ N
                for c in aktif:
                    h0 = hedef.get(c)
                    if h0 and yeni[c] == -h0 and abs(OY.get(c, 0)) < a.cevir_min:
                        yeni[c] = h0
            if a.teyit and hedef:
                for c in aktif:
                    if yeni[c] != hedef.get(c):
                        y0, k0 = bekleyen.get(c, (None, 0))
                        k0 = k0 + 1 if y0 == yeni[c] else 1
                        bekleyen[c] = (yeni[c], k0)
                        if k0 < a.teyit:
                            yeni[c] = hedef.get(c)
                    else:
                        bekleyen.pop(c, None)
            if a.notr:                                           # 9 Ara: piyasa-nötr sıralama
                sk = {}
                for c in aktif:
                    p_ = fiyat(c, t)
                    if not p_:
                        continue
                    if a.skor == "donus":
                        e_ = fiyat(c, t - 3 * 86400)
                        if e_:
                            sk[c] = -math.log(p_ / e_)
                    else:
                        es = [fiyat(c, t - g_ * 86400) for g_ in GUNLER]
                        if all(es):
                            sk[c] = sum(math.log(p_ / e_) for e_ in es) / len(es)
                sira = sorted(sk, key=sk.get, reverse=True)
                N_ = min(a.notr, len(sira) // 2)
                yeni = {c: 0 for c in aktif}
                for c in sira[:N_]:
                    yeni[c] = 1
                for c in sira[-N_:] if N_ else []:
                    yeni[c] = -1
                W = {c: 1 / (2 * N_) for c in sira[:N_] + sira[-N_:]} if N_ else {}
                G.update({c: 1.0 for c in aktif})
            if TST:                                              # 9 Ara: testere freni
                for c in aktif:
                    y_ = yeni.get(c, 0)
                    if y_ and SONY.get(c) and y_ != SONY[c]:
                        DON.setdefault(c, []).append(t)
                    if y_:
                        SONY[c] = y_
                    if sum(1 for x in DON.get(c, []) if x > t - TST[1] * 86400) >= TST[0]:
                        yeni[c] = 0
            hedef = yeni
            if a.dagit:
                na = sum(1 for c in aktif if hedef.get(c))
                k_ = min(a.dagit, n / na) if na else 1.0
                W = {c: k_ / n for c in aktif}
            bekle.clear()
            izb.clear()
            if a.risk_esit:                                      # 9 Ara: risk eşitleme
                v_ = {c: oynaklik(c, t) for c in aktif}
                v_ = {c: x for c, x in v_.items() if x}
                if a.notr:
                    v_ = {c: x for c, x in v_.items() if c in W}
                top_ = sum(1 / x for x in v_.values()) or 1
                W = {c: (1 / x) / top_ * (len(v_) / n if not a.notr else 1.0) for c, x in v_.items()}
                SIG.update(v_)
                if a.risk_yenile:                                # açık bacağın stopu güncel oynaklığa göre fazla yakın
                    for c in list(poz):
                        if c in SIG and poz[c][0] == hedef.get(c) and abs(poz[c][2] / poz[c][3] - 1) / SIG[c] < a.risk_yenile:
                            YEN.add(c)
            if a.oynak:
                v = {c: oynaklik(c, t) for c in aktif if hedef.get(c)}
                ters = {c: 1 / x for c, x in v.items() if x}
                top = sum(ters.values()) or 1
                W = {c: min(3 / n, x / top) for c, x in ters.items()}
            for c in list(poz):
                if poz[c][0] != hedef.get(c) or c in YEN:
                    if c in YEN:
                        YENI[0] += 1
                        cevirme -= 1
                    p = fiyat(c, t)
                    ucret += poz[c][1] * p * UCRET
                    kasa -= poz[c][1] * p * UCRET
                    BACAK.append((c, poz[c][0] * (p / poz[c][3] - 1), "don")); poz.pop(c); ZR.pop(c, None)
                    cevirme += 1
            YEN.clear()
            if a.buyut and zamanli:                              # 9 Ara: kasa büyüdü, bacak küçük kaldı -> hedefe büyüt
                for c in list(poz):
                    p = fiyat(c, t)
                    if not p:
                        continue
                    y, adet0, _sp, gi0, lev_ = poz[c][:5]
                    hedef_n = max(kasa, 0) * a.kat * W.get(c, 1 / n) * G.get(c, 1.0)
                    simdi_n = adet0 * p
                    if hedef_n > simdi_n * (1 + a.buyut):
                        ek = (hedef_n - simdi_n) / p
                        yeni = adet0 + ek
                        gi = (adet0 * gi0 + ek * p) / yeni
                        buyutme += 1
                    elif a.buyut_mod == "iki" and simdi_n > hedef_n * (1 + a.buyut):
                        ek = (hedef_n - simdi_n) / p
                        yeni, gi = adet0 + ek, gi0
                        kucultme += 1
                    else:
                        continue
                    ucret += abs(ek) * p * UCRET
                    kasa -= abs(ek) * p * UCRET
                    d = min(a.stop_oran, 1.0) * (1 / lev_ - 1 / (2 * MAKS.get(c, 20.0)))
                    poz[c][1], poz[c][3] = yeni, gi
                    poz[c][2] = gi * (1 - d) if y > 0 else gi * (1 + d)
        for c in aktif:                                          # eksik olanı aç (gün başı ya da stoptan sonra)
            y = hedef.get(c)
            if y and c not in poz and not (a.stop_bekle and c in bekle) and c not in izb:
                p = fiyat(c, t)
                if p:
                    ac(c, y, p)
        # açık zarar dahil kasa
        deger = kasa
        if kasa > 0:                                             # 10 Ara: brüt maruziyet / kasa (aynı riskle kıyas için)
            BRUT.append(sum(x[1] * (fiyat(c, t) or x[3]) for c, x in poz.items()) / kasa)
        if a.seri and t % (6 * 3600) == 0:
            SERI.append((t, round(kasa, 4)))
        if ORTA is None and t >= (saatler[0] + saatler[-1]) / 2:
            ORTA = kasa
        zirve = max(zirve, deger)
        dd = min(dd, deger / zirve - 1)
        dusuk = min(dusuk, deger)
    if a.seri:
        Path(a.seri).write_text(_json.dumps(SERI))
    print(f"SONUC|{a.senaryo}|{(max(kasa, 0) / a.kasa - 1) * 100:.2f}|{dd * 100:.2f}|{stoplar}|{cevirme}|{MARJ[0]:.2f}|{RED[0]}|{YENI[0]}")
    print(f"MARUZ|{sum(BRUT) / max(1, len(BRUT)):.3f}|{max(BRUT, default=0):.3f}|{buyutme}|{kucultme}")
    h1 = (ORTA / a.kasa - 1) * 100 if ORTA else 0; h2 = (max(kasa, 0) / ORTA - 1) * 100 if ORTA else 0
    print(f"ÖZET {a.gunler} {a.esik} minoy{a.min_oy} guc{a.guc:g} dagit{a.dagit:g} teyit{a.teyit} aralık{a.aralik} iz{a.iz or "-"} tp{a.tp or "-"}: toplam {(max(kasa, 0) / a.kasa - 1) * 100:+.1f}% · H1 {h1:+.1f}% · H2 {h2:+.1f}% · DD {dd * 100:.1f}% · getiri/DD {((max(kasa, 0) / a.kasa - 1) * 100) / max(1e-9, -dd * 100):.2f} · çevirme {cevirme} · stop {stoplar} · şok {soklar} · büyütme {buyutme} · küçültme {kucultme}")
    print(f"kat {a.kat:g}x · {n} coin · {a.kasa:.2f} $ -> {max(kasa, 0):.2f} $ · net {max(kasa, 0) - a.kasa:+.2f} $ ({(max(kasa, 0) / a.kasa - 1) * 100:+.1f}%) · "
          f"en büyük düşüş {dd * 100:.1f}% · en düşük {dusuk:.2f} $ · yedek stop {stoplar} · çevirme {cevirme} · ücret {ucret:.2f} $ · fonlama {fon:+.2f} $")
    if BACAK and any(x[1] > 0 for x in BACAK) and any(x[1] <= 0 for x in BACAK):
        import statistics as st_
        r = [x[1] for x in BACAK]
        k = [x for x in r if x > 0]
        z = [x for x in r if x <= 0]
        s = sorted(r, reverse=True)
        print(f"BACAKLAR (kaldıraçsız fiyat getirisi): n{len(r)} · kârda kapanan %{100 * len(k) / len(r):.0f} · ort kazanç +%{st_.fmean(k) * 100:.1f}"
              f" · ort kayıp −%{-st_.fmean(z) * 100:.1f} · ort {st_.fmean(r) * 100:+.2f}% · medyan {st_.median(r) * 100:+.2f}%"
              f" · en iyi %10 bacağın toplam kâra payı %{100 * sum(s[:len(s) // 10]) / max(1e-9, sum(r)):.0f} · stopla kapanan {sum(1 for x in BACAK if x[2] == 'stop')}")
        for e, (lo, hi) in (("−%10'dan kötü", (-9, -0.10)), ("−%10..0", (-0.10, 0)), ("0..+%10", (0, 0.10)), ("+%10..+%30", (0.10, 0.30)), ("+%30 üstü", (0.30, 9))):
            v = [x for x in r if lo < x <= hi]
            print(f"   {e:14s} n{len(v):4d} · toplam {sum(v) * 100:+8.1f} puan")
    return 0


if __name__ == "__main__":
    sys.exit(main())
