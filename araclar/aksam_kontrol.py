"""Akşam kontrolü (GERÇEK PARA, salt okunur; 15 Kas). Her akşam tek komut:
    .venv\\Scripts\\python.exe -X utf8 araclar\\aksam_kontrol.py [--hepsi] [--kaydetme]
Pencere = SON KONTROLDEN BU YANA (veri/aksam/son.json); ilk çalıştırmada gerçeğe geçişten bu yana. Her çalıştırma bir anlık görüntü
(veri/aksam/AAAAAAGG_SSDD.json) yazar; ertesi akşam farkı ondan gösterir. --kaydetme: görüntü yazmaz (deneme amaçlı).
Bölümler (öncelik sırasıyla): 0 bayraklar · 1 para mutabakatı (zincir / Hyperliquid ↔ defter) · 2 motor sürekliliği (stoplar
borsada değil, motorun içinde) · 3 Telegram · 4 gerçek işlemler (yalnız gercek=1; lab ikizi ile fark) · 5 risk / devre kesici ·
6 günlük uyarıları · 7 sağlık · 8 kalan SİM pozisyonlar · 9 ön kayıtlı deneyler. "Daha kârlı yol" kesitleri her akşam YAPILMAZ (çoklu test): yalnız
önceden tanımlı ölçüler; haftalık ölçüm araçları --hepsi ile hatırlatılır. Adres ve anahtar YAZDIRILMAZ."""
from __future__ import annotations

import argparse
import http.client
import json
import re
import sqlite3
import subprocess
import sys
import time
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
KOK = Path(__file__).resolve().parent.parent
VERI = KOK / "veri"
AKSAM = VERI / "aksam"
API = "http://127.0.0.1:8800"
HL_INFO = "https://api.hyperliquid.xyz/info"

BAYRAK: list[tuple[str, str]] = []   # (KIRMIZI|SARI, metin)


def bayrak(sev: str, metin: str):
    BAYRAK.append((sev, metin))


def get(yol: str, zaman: float = 20):
    with urllib.request.urlopen(API + yol, timeout=zaman) as r:
        return json.loads(r.read().decode("utf-8"))


def hl(tur: str, kullanici: str):
    # 28 Kas: Hyperliquid bağlantıyı ara sıra kesiyor (12 denemenin 1'i: WinError 10054 / RemoteDisconnected) -> 3 deneme.
    # Önceden tek kesinti borsa mutabakatı bölümünün tamamını "okunamadı" yapıyordu.
    for deneme in range(3):
        req = urllib.request.Request(HL_INFO, data=json.dumps({"type": tur, "user": kullanici}).encode(),
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read().decode("utf-8"))
        except (OSError, http.client.HTTPException):
            if deneme == 2:
                raise
            time.sleep(1.5 * (deneme + 1))


def t(ts) -> str:
    return time.strftime("%d.%m %H:%M", time.localtime(ts)) if ts else "-"


def sure(sn: float) -> str:
    sn = max(0, sn)
    return f"{sn / 3600:.1f} sa" if sn >= 3600 else f"{sn / 60:.0f} dk"


def baslik(s: str):
    print(f"\n=== {s} " + "=" * max(3, 74 - len(s)))


def bolum(fn):
    """Bölüm hata verirse sessizce geçme: yazdır + SARI bayrak."""
    def sar(*a, **k):
        try:
            return fn(*a, **k)
        except Exception as e:  # noqa: BLE001
            print(f"  !! bölüm okunamadı: {type(e).__name__}: {e}")
            bayrak("SARI", f"{fn.__name__} bölümü okunamadı ({type(e).__name__})")
    return sar


# ---------------------------------------------------------------- 1. mutabakat
@bolum
def mutabakat(c, cuzdan, durum, an):
    baslik("1. PARA MUTABAKATI (zincir / borsa ↔ defter)")
    # --- spot: zincirdeki SOL ↔ defter formülü (kasa.ozet'in gerçek moddaki zincir yerine koymasından önceki hal)
    sp = cuzdan.get("spot", {})
    ks = cuzdan.get("kasa", {}).get("spot", {})
    su = float(ks.get("sol_usd") or cuzdan.get("sol_usd") or 0)
    har = c.execute("SELECT COALESCE(SUM(sol),0) FROM kasa_hareket WHERE taraf='spot' AND mod='gercek'").fetchone()[0]
    kap = c.execute("SELECT COALESCE(SUM(gelen-maliyet-ucret-funding),0), COUNT(*) FROM pozisyon WHERE taraf='spot'"
                    " AND defter='ana' AND durum='kapali' AND gercek=1").fetchone()
    acik = [dict(r) for r in c.execute("SELECT * FROM pozisyon WHERE taraf='spot' AND defter='ana' AND durum='acik'"
                                       " AND gercek=1")]
    akis = sum((p["gelen"] or 0) - (p["maliyet"] or 0) - (p["ucret"] or 0) for p in acik)
    kira = sum(p["kira"] or 0 for p in acik)
    defter_nakit = har + kap[0] + akis - kira
    zincir = float(sp.get("sol") or 0)
    fark = zincir - defter_nakit
    print(f"  SPOT  zincir SOL {zincir:.5f} · defter nakit {defter_nakit:.5f} · fark {fark:+.5f} SOL ({fark * su:+.2f} $)"
          f"  [kapanan gerçek {kap[1]}, açık gerçek {len(acik)}, kilitli kira {kira:.4f}]")
    if abs(fark) > max(0.01, 0.01 * max(zincir, 1e-9)):
        bayrak("KIRMIZI", f"spot zincir ↔ defter farkı {fark:+.4f} SOL ({fark * su:+.2f} $): ücret/gaz/kira deftere yanlış yazılıyor"
                          " ya da dışarıdan para hareketi var")
    elif abs(fark) > 0.002:
        bayrak("SARI", f"spot zincir ↔ defter küçük farkı {fark:+.4f} SOL (gaz/kira birikimi olabilir)")
    an["spot_zincir_sol"], an["spot_defter_fark_sol"] = zincir, fark
    # tokenlar: cüzdanda olup açık gerçek işlemi olmayan (sahipsiz) / açık işlemi olup cüzdanda olmayan
    toks = sp.get("tokenlar") or []
    sahipsiz = [x for x in toks if not x.get("acik_islem") and float(x.get("usd") or 0) >= 0.5]
    kirinti = [x for x in toks if not x.get("acik_islem") and float(x.get("usd") or 0) < 0.5]
    for x in sahipsiz:
        print(f"  !! sahipsiz token {x.get('sembol')} ≈ {float(x.get('usd') or 0):.2f} $ (açık gerçek işlem yok; kimse satmaz)")
        bayrak("SARI", f"cüzdanda sahipsiz token {x.get('sembol')} ≈ {float(x.get('usd') or 0):.2f} $")
    if kirinti:
        print(f"  kırıntı tokenlar (<0,5 $, yalnız bilgi): " + ", ".join(f"{x.get('sembol')}" for x in kirinti)
              + f" · her biri ~0,002 SOL kira kilitler")
    cuzdan_mint = {x.get("mint") for x in toks if float(x.get("miktar") or 0) > 0}
    for p in acik:
        if p["varlik"] not in cuzdan_mint:
            print(f"  !! açık gerçek spot #{p['id']} {p['sembol']} tokenı cüzdanda YOK")
            bayrak("KIRMIZI", f"açık gerçek spot #{p['id']} {p['sembol']} tokenı cüzdanda yok (defter hayalet pozisyon)")
    # gaz: SOL birimde işlem parası da gaz da aynı SOL
    rez = float(ks.get("nakit") or 0) - float(ks.get("serbest") or 0)
    print(f"  gaz/rezerv: serbest {float(ks.get('serbest') or 0):.4f} SOL (rezerv {rez:.3f}) · ana cüzdan "
          f"{float(cuzdan.get('ana', {}).get('sol') or 0):.4f} SOL")
    if float(ks.get("serbest") or 0) < 0.05:
        bayrak("KIRMIZI", "spot serbest SOL < 0,05: satış işlemi için gaz kalmayabilir")
    # ayrım: işlem kârı ↔ SOL fiyat etkisi
    ay = (durum.get("spot") or {}).get("ayrim") or {}
    if ay:
        print(f"  spot dolar değişimi {float(ay.get('degisim_usd') or 0):+.2f} $ = işlem kârı "
              f"{float(ay.get('islem_kari_usd') or 0):+.2f} $ + SOL fiyat etkisi {float(ay.get('sol_etkisi_usd') or 0):+.2f} $"
              f" (SOL {float(ay.get('sol_usd_bas') or 0):.2f} -> {float(ay.get('sol_usd') or 0):.2f})")
        an["spot_islem_kari_usd"] = float(ay.get("islem_kari_usd") or 0)

    # --- kaldıraç: Hyperliquid hesap değeri ↔ defter, pozisyonlar iki yönde
    kk = cuzdan.get("kasa", {}).get("kaldirac", {})
    adres = (cuzdan.get("kaldirac") or {}).get("adres")
    hl_deger = float(kk.get("toplam_usd") or 0)
    defter = kk.get("defter_usd")
    if defter is not None:
        f2 = hl_deger - float(defter)
        print(f"  KALDIRAÇ  HL hesap değeri {hl_deger:.2f} $ · defter {float(defter):.2f} $ · fark {f2:+.2f} $"
              " (fonlama tahmini + açık pnl anlık farkı içerir)")
        an["kal_hl_usd"], an["kal_defter_fark_usd"] = hl_deger, f2
        if abs(f2) > max(2.0, 0.01 * hl_deger):
            bayrak("KIRMIZI", f"kaldıraç HL ↔ defter farkı {f2:+.2f} $")
        elif abs(f2) > 0.5:
            bayrak("SARI", f"kaldıraç HL ↔ defter farkı {f2:+.2f} $")
    kacik = [dict(r) for r in c.execute("SELECT id,varlik,yon,kalan,giris_fiyat,son_fiyat FROM pozisyon WHERE"
                                        " taraf='kaldirac' AND defter='ana' AND durum='acik' AND gercek=1")]
    if adres:
        st_ = hl("clearinghouseState", adres)
        emir = hl("openOrders", adres)
        borsa = {}
        for ap in st_.get("assetPositions") or []:
            p = ap.get("position") or {}
            szi = float(p.get("szi") or 0)
            if szi:
                borsa[p.get("coin")] = {"szi": szi, "lik": p.get("liquidationPx"), "upnl": float(p.get("unrealizedPnl") or 0),
                                        "lev": (p.get("leverage") or {}).get("value"),
                                        "tip": (p.get("leverage") or {}).get("type")}
        ms = st_.get("marginSummary") or {}
        print(f"  HL (doğrudan): hesap {float(ms.get('accountValue') or 0):.2f} $ · kullanılan teminat "
              f"{float(ms.get('totalMarginUsed') or 0):.2f} $ · çekilebilir {float(st_.get('withdrawable') or 0):.2f} $ · "
              f"pozisyon {len(borsa)} · açık emir {len(emir)}")
        defterde = defaultdict(float)
        for p in kacik:
            defterde[p["varlik"]] += (p["kalan"] or 0) * (1 if p["yon"] == "long" else -1)
        for coin in sorted(set(borsa) | set(defterde)):
            b = borsa.get(coin, {}).get("szi", 0.0)
            d = defterde.get(coin, 0.0)
            ok = abs(b - d) <= 0.02 * max(abs(b), abs(d), 1e-12)
            ek = ""
            if coin in borsa:
                x = borsa[coin]
                ek = f" · {x['tip']} {x['lev']}x · lik {x['lik']} · upnl {x['upnl']:+.2f} $"
            print(f"   {'  ' if ok else '!!'} {coin}: borsa {b:+.6g} · defter {d:+.6g}{ek}")
            if not ok:
                bayrak("KIRMIZI", f"kaldıraç {coin}: borsa boyu {b:+.6g} ≠ defter {d:+.6g}")
        if emir:
            print(f"  açık emirler (bot IOC kullanır, kalıcı emir beklenmez): {[(e.get('coin'), e.get('side'), e.get('sz')) for e in emir][:6]}")
            bayrak("SARI", f"Hyperliquid'de {len(emir)} açık emir var (bot kalıcı emir kullanmaz)")
        an["kal_hl_poz"] = len(borsa)
    if kacik or (adres and an.get("kal_hl_poz")):
        print("  NOT: fiyat stopu (kaldirac.secim_stop_fiyat_pct, 23 Kas'tan beri %15) borsada emir olarak DURMUYOR; motor kapalıyken yalnız izole teminat (2x) korur.")


# ---------------------------------------------------------------- 2. süreklilik
@bolum
def sureklilik(c, saglik, bas, an):
    baslik("2. MOTOR SÜREKLİLİĞİ (stoplar motorun içinde)")
    mb = float((saglik.get("motor") or {}).get("baslangic") or 0)
    print(f"  motor ayakta: {sure(time.time() - mb)} (başlangıç {t(mb)})")
    yb, kd = [], []
    gl = VERI / "kayit" / "gozetmen.log"
    if gl.exists():
        for s in gl.read_text(encoding="utf-8", errors="replace").splitlines():
            m = re.match(r"(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)", s)
            if not m:
                continue
            ts = time.mktime(time.strptime(m.group(1), "%Y-%m-%d %H:%M:%S"))
            if ts < bas:
                continue
            if "motor başlatılıyor" in s:
                yb.append(ts)
            elif re.search(r"çöktü|öldü|yanıt vermiyor|takıl|hata|ERROR|WARNING", s):
                kd.append(s[:160])
    print(f"  pencerede motor başlatma: {len(yb)}" + (f" ({', '.join(t(x)[6:] for x in yb[-8:])})" if yb else ""))
    for s in kd[-6:]:
        print(f"   gözetmen: {s}")
    if len(kd) > 0:
        bayrak("SARI", f"gözetmen günlüğünde {len(kd)} sorun satırı")
    # kasa_seri 5 dk'da bir yazılır: 15 dk+ boşluk = motor kapalı / takılı
    seri = [r[0] for r in c.execute("SELECT DISTINCT ts FROM kasa_seri WHERE mod='gercek' AND ts>? ORDER BY ts", (bas,))]
    bos = [(a, b) for a, b in zip(seri, seri[1:]) if b - a > 900]
    if seri and time.time() - seri[-1] > 900:
        bos.append((seri[-1], time.time()))
    top = sum(b - a for a, b in bos)
    print(f"  kasa serisinde 15 dk+ boşluk: {len(bos)} (toplam {sure(top)})"
          + "".join(f"\n   {t(a)} -> {t(b)} ({sure(b - a)})" for a, b in bos[-5:]))
    acik_g = c.execute("SELECT COUNT(*) FROM pozisyon WHERE defter='ana' AND durum='acik' AND gercek=1").fetchone()[0]
    if bos and top > 1800:
        bayrak("KIRMIZI" if acik_g else "SARI", f"motor {sure(top)} boyunca kasa yazmadı (açık gerçek pozisyon {acik_g})")
    an["motor_baslatma"], an["kesinti_sn"] = len(yb), top


# ---------------------------------------------------------------- 3. telegram
@bolum
def telegram(c, saglik, bas):
    baslik("3. TELEGRAM (uyarı kanalı)")
    son_ok = c.execute("SELECT MAX(ts) FROM olay WHERE tg=1").fetchone()[0]
    bek = c.execute("SELECT COUNT(*) FROM olay WHERE tg=0 AND onem>=2 AND tur!='kadro' AND ts>?", (bas,)).fetchone()[0]
    bek3 = c.execute("SELECT COUNT(*) FROM olay WHERE tg=0 AND onem>=3 AND tur!='kadro' AND ts>?", (bas,)).fetchone()[0]
    tg = saglik.get("telegram") or {}
    print(f"  aktif {tg.get('aktif')} · son başarılı gönderim {t(son_ok)} ({sure(time.time() - (son_ok or 0))} önce) · "
          f"pencerede gönderilmemiş önemli olay {bek} (kritik {bek3})")
    print("  (not: tg=0 bazı türlerde bilerek gönderilmeyen olayları da sayar; asıl ölçü son başarılı gönderim)")
    if not son_ok or time.time() - son_ok > 3 * 3600:
        bayrak("KIRMIZI", f"Telegram {sure(time.time() - (son_ok or 0))} sessiz: gerçek parada uyarı kanalı yok")
    # 24 Kas: 10 denemede gönderilemeyip atlanan olaylar (tg=2)
    dusen = c.execute("SELECT COUNT(*), COALESCE(SUM(onem>=3),0) FROM olay WHERE tg=2 AND ts>?", (bas,)).fetchone()
    if dusen[0]:
        print(f"  !! Telegram'a GÖNDERİLEMEYEN olay: {dusen[0]} (kritik {dusen[1]})")
        bayrak("KIRMIZI" if dusen[1] else "SARI", f"Telegram'a gönderilemeyen {dusen[0]} olay (kritik {dusen[1]})")


# ---------------------------------------------------------------- 4. gerçek işlemler
@bolum
def islemler(c, bas, gbas, an, hepsi):
    baslik("4. GERÇEK İŞLEMLER (yalnız gercek=1; SİM ayrı)")
    for taraf in ("spot", "kaldirac"):
        g0 = gbas.get(taraf) or bas
        R = [dict(r) for r in c.execute(
            "SELECT * FROM pozisyon WHERE taraf=? AND defter='ana' AND gercek=1 AND acilis_ts>=? ORDER BY acilis_ts",
            (taraf, g0 - 60))]
        kap = [r for r in R if r["durum"] == "kapali"]
        kopya = [r for r in kap if (r["trader_id"] or 0) != 0]
        birim = "SOL" if taraf == "spot" else "$"
        pnl = sum(r["pnl"] or 0 for r in kopya)
        pnl_usd = sum((r["pnl"] or 0) * ((r["sol_usd_kapanis"] or 0) if taraf == "spot" else 1) for r in kopya)
        kaz = sum(1 for r in kopya if (r["pnl"] or 0) > 0)
        pen = [r for r in kopya if (r["kapanis_ts"] or 0) >= bas]
        print(f"  {taraf.upper()} gerçek dönem ({t(g0)}+): açılan {len(R)} · kapanan kopya {len(kopya)} · kazanan {kaz} · "
              f"net {pnl:+.4f} {birim}" + (f" ({pnl_usd:+.2f} $)" if taraf == "spot" else "")
              + f" · bu pencerede kapanan {len(pen)} ({sum(r['pnl'] or 0 for r in pen):+.4f} {birim})")
        an[f"{taraf}_gercek_n"], an[f"{taraf}_gercek_pnl"] = len(kopya), pnl
        if taraf == "spot":
            # 25 Kas: genç havuz pilotu (spot.genc_pilot) ayrı satır — küçük boylu gerçek deneme, 30 işlem / −0,25 SOL'de durur
            pl = [r for r in R if '"pilot": "genc"' in (r["durum_json"] or "")]
            if pl:
                pk = [r for r in pl if r["durum"] == "kapali"]
                print(f"   GENÇ HAVUZ PİLOTU: açılan {len(pl)} · kapanan {len(pk)} · kazanan {sum(1 for r in pk if (r['pnl'] or 0) > 0)} · net "
                      f"{sum(r['pnl'] or 0 for r in pk):+.4f} SOL · en iyi "
                      f"{max(((r['pnl'] or 0) / r['maliyet'] * 100 for r in pk if r['maliyet']), default=0):+.0f}% · en kötü "
                      f"{min(((r['pnl'] or 0) / r['maliyet'] * 100 for r in pk if r['maliyet']), default=0):+.0f}%")
        if taraf == "spot" and kopya:
            # 24 Kas (dış göz / Neon): bekçinin 'kopya' kolu geç FOMO sinyallerini (akis) görmüyor; gerçek sonuç kaynağa göre ayrı
            ky: dict = {}
            for r in kopya:
                k = (c.execute("SELECT kaynak FROM sinyal WHERE id=?", (r["sinyal_id"],)).fetchone() or [None])[0] or "?"
                ky.setdefault(k, []).append(r)
            print("   kaynağa göre: " + " · ".join(
                f"{k} n{len(L)} ort {sum((x['pnl'] or 0) / x['maliyet'] for x in L if x['maliyet']) / len(L) * 100:+.1f}% "
                f"({sum(x['pnl'] or 0 for x in L):+.4f} SOL)" for k, L in sorted(ky.items(), key=lambda a: -len(a[1]))))
        elle = [r for r in kap if (r["trader_id"] or 0) == 0]
        if elle:
            print(f"   elle (sonuca karışmaz): {len(elle)} işlem, {sum(r['pnl'] or 0 for r in elle):+.4f} {birim}")
        # ilk 20 gerçek işlem tek tek (gerçek yol zincirde yeni); sonra yalnız pencere
        goster = R if (len(R) <= 20 or hepsi) else [r for r in R if (r["acilis_ts"] or 0) >= bas or r["durum"] == "acik"]
        for r in goster[-25:]:
            # 21 Kas (dış göz): ikiz = masanın kuralıyla gerçek teklif (spot 'kopya') / canlı masa ikizi (kaldıraç 'canli', 2x'e
            # çevrilir) — önceden okunan fiyatlı eski 'ana' kolun medyanıydı. Ortalama.
            kol = "kopya" if taraf == "spot" else "canli"
            ikiz = [x[0] * (1.0 if taraf == "spot" else 2.0 / max(1.0, x[1] or 1)) for x in c.execute(
                "SELECT l.sonuc, p.kaldirac FROM lab_sonuc l JOIN pozisyon p ON p.id=l.pozisyon_id WHERE p.defter='lab' AND p.taraf=?"
                " AND p.sinyal_id=? AND (l.kol=? OR l.kol=?) AND l.sonuc IS NOT NULL",
                (taraf, r["sinyal_id"], kol, kol + ":akisgec:gec"))] if r["sinyal_id"] else []
            ik = (f"{kol} ikizi ort {100 * sum(ikiz) / len(ikiz):+.1f}% (n{len(ikiz)})" if ikiz else f"{kol} ikizi yok/açık")
            sp = (f"{100 * r['sonuc_pct']:+.1f}%" if r["sonuc_pct"] is not None else r["durum"])
            print(f"   #{r['id']} {t(r['acilis_ts'])} {(r['sembol'] or '')[:10]:10s} {r['yon'] or '':5s} maliyet {r['maliyet'] or 0:.4f}"
                  f" gelen {r['gelen'] or 0:.4f} ücret {r['ucret'] or 0:.4f} kira {r['kira'] or 0:.4f} fon {r['funding'] or 0:.4f}"
                  f" · {sp} · gecikme {r['gecikme_sn'] or 0:.0f} sn · kayma {100 * (r['kayma_pct'] or 0):+.2f}% · "
                  f"{r['cikis_neden'] or r['durum']} · {ik}")
        # yürütme hataları
        hata = c.execute("SELECT COUNT(*) FROM olay WHERE taraf=? AND ts>? AND (metin LIKE '%gerçek%başarısız%' OR metin LIKE"
                         " '%emir%red%' OR metin LIKE '%gönderilemedi%' OR metin LIKE '%dolmadı%')", (taraf, bas)).fetchone()[0]
        if hata:
            print(f"   !! pencerede yürütme sorunu olayı: {hata}")
            bayrak("SARI", f"{taraf}: {hata} yürütme sorunu olayı (başarısız/dolmayan emir)")


# ---------------------------------------------------------------- 5. risk
@bolum
def risk(saglik, an):
    baslik("5. RİSK: kanıt düzeyi + düşüş devre kesici")
    rk = saglik.get("risk") or {}
    o = subprocess.run([sys.executable, "-X", "utf8", str(KOK / "araclar" / "kontrol_risk.py"), "--json"],
                       capture_output=True, text=True, encoding="utf-8", timeout=120)
    d = json.loads(o.stdout)
    for taraf in ("spot", "kaldirac"):
        x, r = d.get(taraf) or {}, rk.get(taraf) or {}
        dk = x.get("devre_kesici") or {}
        kn = x.get("kanit") or {}
        oran = dk.get("oran") or {}
        print(f"  {taraf.upper()} ({x.get('mod')}): boy düzeyi {r.get('duzey')} ×{r.get('carpan')} · n {r.get('n')} · "
              f"kanıt {kn.get('karar')} · devre kesici {dk.get('karar')} (bugün {100 * (oran.get('bugun') or 0):+.2f}% · 7g "
              f"{100 * (oran.get('hafta') or 0):+.2f}% · 30g {100 * (oran.get('ay') or 0):+.2f}% · kayıp serisi {dk.get('seri')})")
        for k in dk.get("kurallar") or []:
            print(f"   kural: {k}")
        if dk.get("karar") and dk.get("karar") != "ISLEM_SERBEST":
            bayrak("KIRMIZI", f"{taraf} devre kesici {dk.get('karar')} diyor — ama motora BAĞLI DEĞİL, işlem sürüyor")
        an[f"{taraf}_devre"] = dk.get("karar")
    print("  NOT: devre kesici tavsiyedir; motoru durdurmaz (bağlamak kullanıcı kararı).")


# ---------------------------------------------------------------- 6. günlük
@bolum
def gunluk(c, bas):
    baslik("6. GÜNLÜK: WARNING/ERROR + uyarı olayları (pencere)")
    say, ilk = Counter(), {}
    dosyalar = sorted((VERI / "kayit").glob("motor.log*"), key=lambda p: p.stat().st_mtime)
    for f in dosyalar:
        if f.stat().st_mtime < bas:
            continue
        for s in f.read_text(encoding="utf-8", errors="replace").splitlines():
            m = re.match(r"(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) (WARNING|ERROR|CRITICAL) (.*)", s)
            if not m:
                continue
            ts = time.mktime(time.strptime(m.group(1), "%Y-%m-%d %H:%M:%S"))
            if ts < bas:
                continue
            anah = m.group(2) + " " + re.sub(r"0x[0-9a-fA-F]+|[1-9A-HJ-NP-Za-km-z]{32,44}|\d+([.,]\d+)?", "#", m.group(3))[:110]
            say[anah] += 1
            ilk.setdefault(anah, ts)
    hata = sum(v for k, v in say.items() if not k.startswith("WARNING"))
    print(f"  toplam WARNING {sum(say.values()) - hata} · ERROR/CRITICAL {hata} · farklı ileti {len(say)}")
    for k, v in sorted(say.items(), key=lambda kv: (not kv[0].startswith("ERR"), -kv[1]))[:14]:
        print(f"   {v:5d}× {k}")
    if hata:
        bayrak("SARI" if hata < 5 else "KIRMIZI", f"günlükte {hata} ERROR")
    uy = Counter()
    for (m,) in c.execute("SELECT metin FROM olay WHERE tur='uyari' AND ts>?", (bas,)):
        uy[re.sub(r"[\d.,]+", "#", m or "")[:80]] += 1
    if uy:
        print("  uyarı olayları:")
        for k, v in uy.most_common(8):
            print(f"   {v:4d}× {k}")


# ---------------------------------------------------------------- 7. sağlık
@bolum
def saglik_bolumu(saglik):
    baslik("7. SAĞLIK (veri akışları, kota, disk, yedek)")
    k = saglik.get("kalite") or {}
    rq = saglik.get("rpc2_kota") or {}
    hlb = saglik.get("hl") or {}
    fm = saglik.get("fomo") or {}
    print(f"  kalite uyarıları: {k.get('uyari') or 'yok'} · çöken görev: {k.get('coken') or 'yok'}")
    print(f"  RPC2 aylık kota %{100 * float(rq.get('oran') or 0):.1f} · Jupiter 429 {(saglik.get('jupiter') or {}).get('429')} · "
          f"HL ws {hlb.get('ws_bagli')} hata {hlb.get('hata')} · HL yoklama durdu {k.get('hl_poll_durdu')} · "
          f"FOMO bağlı {fm.get('bagli')} gecikme {fm.get('gecikme')} sn")
    print(f"  pump gecikme medyan {(k.get('pump') or {}).get('gecikme_medyan')} sn · lab giriş gecikmesi "
          f"{float(k.get('lab_gecikme_sn') or 0):.1f} sn · yetim sinyal %{float((k.get('yetim') or {}).get('pct') or 0):.1f}")
    print(f"  disk boş {float(k.get('disk_gb') or 0):.0f} GB · RAM boş {k.get('ram_bos_mb')} MB · son yedek "
          f"{float(k.get('yedek_saat') or 0):.1f} sa önce · DB arka kuyruk hata "
          f"{sum(int((v or {}).get('hata') or 0) for v in (saglik.get('db_arka') or {}).values())}")
    if k.get("uyari"):
        bayrak("SARI", f"kalite uyarısı: {k.get('uyari')}")
    if k.get("coken"):
        bayrak("KIRMIZI", f"çöken görev: {k.get('coken')}")
    if float(k.get("yedek_saat") or 0) > 30:
        bayrak("SARI", "DB yedeği 30 sa'ten eski")
    if float(k.get("disk_gb") or 999) < 20:
        bayrak("SARI", "disk 20 GB altında")
    if float(rq.get("oran") or 0) > 0.8:
        bayrak("SARI", "RPC2 aylık kotanın %80'i aşıldı")
    if not fm.get("bagli") or not hlb.get("ws_bagli"):
        bayrak("KIRMIZI", "sinyal akışı kopuk (FOMO ya da HL ws)")


# ---------------------------------------------------------------- 8. sim kalıntısı
@bolum
def deneyler(an):
    """19 Kas: ön kayıtlı deneyler (araclar/deney.py) — yalnız kayıttan sonraki gölgeler; GEÇTİ ise öneri kanıtıyla sunulur."""
    baslik("9. DENEYLER (ön kayıtlı hipotezler)")
    sys.path.insert(0, str(KOK / "araclar"))
    import deney
    sonuc = deney.degerlendir()
    deney.yaz(sonuc)
    an["deney"] = {r["ad"]: r["durum"] for r in sonuc}
    for r in sonuc:
        if r["durum"] == "GEÇTİ":
            bayrak("SARI", f"deney GEÇTİ: {r['ad']} -> öneri: {r['d']['oneri']} (kanıtla kullanıcıya sun)")


@bolum
def sim_kalinti(c):
    baslik("8. GEÇİŞTEN KALAN SİM POZİSYONLAR (ana defter, gercek=0; gerçek sonuca KARIŞMAZ)")
    for taraf, n, mal in c.execute("SELECT taraf, COUNT(*), SUM(maliyet) FROM pozisyon WHERE defter='ana' AND durum='acik'"
                                   " AND COALESCE(gercek,0)=0 GROUP BY taraf"):
        print(f"  {taraf}: {n} açık sim pozisyon (maliyet toplamı {mal or 0:.3f}) — kendi kurallarıyla kapanacak")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hepsi", action="store_true", help="tüm gerçek işlemleri listele + haftalık ölçüm hatırlatması")
    ap.add_argument("--kaydetme", action="store_true", help="anlık görüntü / son.json yazma")
    ap.add_argument("--saat", type=float, default=None, help="pencereyi elle ver (son N saat)")
    a = ap.parse_args()
    AKSAM.mkdir(parents=True, exist_ok=True)
    son_dosya = AKSAM / "son.json"
    onceki = json.loads(son_dosya.read_text(encoding="utf-8")) if son_dosya.exists() else {}
    c = sqlite3.connect(f"file:{VERI / 'etre2.db'}?mode=ro", uri=True, timeout=15)
    c.row_factory = sqlite3.Row
    gbas = {r[0]: r[1] for r in c.execute("SELECT taraf, MIN(ts) FROM kasa_hareket WHERE mod='gercek' GROUP BY taraf")}
    if a.saat:
        bas = time.time() - a.saat * 3600
    elif onceki.get("ts"):
        bas = float(onceki["ts"])
    else:
        bas = min(gbas.values()) if gbas else time.time() - 86400
    an: dict = {"ts": time.time()}
    print(f"AKŞAM KONTROLÜ {t(time.time())} · pencere {t(bas)} -> şimdi ({sure(time.time() - bas)})"
          f" · gerçek dönem başı spot {t(gbas.get('spot'))} / kaldıraç {t(gbas.get('kaldirac'))}")
    try:
        saglik = get("/api/saglik")
        cuzdan = get("/api/cuzdan", 30)
        durum = get("/api/durum", 30)
    except Exception as e:  # noqa: BLE001
        print(f"!! MOTOR / PANEL YANIT VERMİYOR: {e}")
        bayrak("KIRMIZI", "panel yanıt vermiyor: motor kapalı olabilir; açık gerçek pozisyonların stopları İZLENMİYOR")
        saglik, cuzdan, durum = {}, {}, {}
    if cuzdan:
        mutabakat(c, cuzdan, durum, an)
    sureklilik(c, saglik, bas, an)
    telegram(c, saglik, bas)
    islemler(c, bas, gbas, an, a.hepsi)
    risk(saglik, an)
    gunluk(c, bas)
    if saglik:
        saglik_bolumu(saglik)
    sim_kalinti(c)
    deneyler(an)

    baslik("FARK (önceki kontrole göre)")
    if onceki:
        for k in ("spot_zincir_sol", "kal_hl_usd", "spot_gercek_n", "spot_gercek_pnl", "kaldirac_gercek_n", "kaldirac_gercek_pnl",
                  "spot_defter_fark_sol", "kal_defter_fark_usd"):
            if k in onceki and k in an:
                print(f"  {k:22s} {onceki[k]:>12.4f} -> {an[k]:>12.4f} ({an[k] - onceki[k]:+.4f})")
    else:
        print("  ilk kontrol: karşılaştırma yarından itibaren")
    if a.hepsi or time.localtime().tm_wday == 6:
        print("  HAFTALIK: ölçüm araçları (kontrol_kal_masa, kontrol_kal_oruntu, olcum_*) bu akşam çalıştırılabilir;"
              " yeni KURAL yalnız kanıtla (çoklu test).")

    baslik("0. BAYRAKLAR")
    if not BAYRAK:
        print("  YEŞİL: bayrak yok")
    for sev, m in sorted(BAYRAK, key=lambda x: x[0] != "KIRMIZI"):
        print(f"  [{sev}] {m}")
    an["bayrak"] = BAYRAK
    if not a.kaydetme:
        f = AKSAM / time.strftime("%Y%m%d_%H%M.json")
        f.write_text(json.dumps(an, ensure_ascii=False, indent=1), encoding="utf-8")
        son_dosya.write_text(json.dumps(an, ensure_ascii=False), encoding="utf-8")
        print(f"\n(anlık görüntü: veri/aksam/{f.name})")


if __name__ == "__main__":
    main()
