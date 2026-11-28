"""v3 tam sıfırlama (14 Kas 2026, kullanıcı: "bakiyeyi, açık işlemleri hepsini sıfırla").

Silme YOK. Sim ana defterde:
  * AÇIK pozisyonlar son bilinen fiyattan kapatılmış sayılır (cikis_neden='sifirlama', ücret eklenmez) ve
  * bütün ana defter işlemleri defter='ana_arsiv' olur (panel, kasa, risk karnesi yalnız defter='ana' okur);
  * eski sim kasa hareketleri ve kasa serisi mod='sim_arsiv' olur;
  * iki masaya yeni başlangıç yazılır: spot HEDEF_USD USDC, kaldıraç HEDEF_USD USD; kasa_donem_ts yenilenir.
Lab / uzlaşı gölgeleri, sinyaller, trader'lar ve olaylar olduğu gibi kalır (ölçüm sürer).

Yalnız motor KAPALIYKEN çalışır (veri/motor_durdur.txt + 8803 kilidi boş). Önce veri/yedek/ altına tam yedek alır.
Kullanım:  python araclar/sifirla_v3.py            (kuru çalıştırma)
           python araclar/sifirla_v3.py --uygula [--taraf spot|kaldirac]   (15 Kas: tek masa)
"""
import json
import socket
import sqlite3
import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
DB = KOK / "veri" / "etre2.db"
HEDEF_USD = 200.0
ACIK = ("acik", "aciliyor", "belirsiz")


def motor_calisiyor() -> bool:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("127.0.0.1", 8803))
        return False
    except OSError:
        return True
    finally:
        s.close()


def kapanis_degeri(p: dict, su: float) -> tuple[float, float]:
    """(gelen, pnl): açık pozisyonun son fiyattan kapatılmış hali, pozisyonun kendi biriminde."""
    kalan, miktar = p["kalan"] or 0.0, p["miktar"] or 0.0
    px = p["son_fiyat"] or p["giris_fiyat"] or 0.0
    gelen0, maliyet, ucret = p["gelen"] or 0.0, p["maliyet"] or 0.0, p["ucret"] or 0.0
    if p["taraf"] == "spot":
        bu = 1.0 if (p["birim"] or "SOL") == "USDC" else su
        gelen = gelen0 + (kalan * px / bu if bu else 0.0)
        return gelen, gelen - maliyet - ucret
    yon = 1 if (p["yon"] or "long") == "long" else -1
    marj_pay = maliyet * (kalan / miktar) if miktar else 0.0
    gelen = gelen0 + marj_pay + (px - (p["giris_fiyat"] or px)) * kalan * yon
    return gelen, gelen - maliyet - ucret - (p["funding"] or 0.0)


def spot_birim() -> str:
    """15 Kas: spot kasası settings.json'daki spot.birim ile yazılır (SOL ya da USDC; yalnız bu anahtar okunur)."""
    try:
        d = json.loads((KOK / "settings.json").read_text(encoding="utf-8-sig"))
        return "USDC" if str((d.get("spot") or {}).get("birim") or "SOL").upper() == "USDC" else "SOL"
    except (OSError, ValueError):
        return "SOL"


def main(uygula: bool, taraflar: tuple = ("spot", "kaldirac")) -> int:
    if uygula and (motor_calisiyor() or not (KOK / "veri" / "motor_durdur.txt").exists()):
        print("DUR: motor çalışıyor ya da veri/motor_durdur.txt yok. Önce motoru durdurun.")
        return 2
    c = sqlite3.connect(str(DB), timeout=60)
    c.row_factory = sqlite3.Row
    su = float(json.loads(c.execute("SELECT v FROM meta WHERE k='son_sol_usd'").fetchone()[0]))
    birim = spot_birim()
    print(f"SOL {su:.2f} $ · yeni spot kasası birimi {birim}"
          + (f" ({HEDEF_USD / su:.4f} SOL)" if birim == "SOL" else f" ({HEDEF_USD:g} USDC)"))
    now = time.time()
    plan = []
    for taraf in taraflar:
        acik = [dict(r) for r in c.execute(
            f"SELECT * FROM pozisyon WHERE taraf=? AND defter='ana' AND gercek=0 AND durum IN {ACIK}", (taraf,))]
        kapali_n = c.execute("SELECT COUNT(*) FROM pozisyon WHERE taraf=? AND defter='ana' AND gercek=0 AND durum NOT IN"
                             f" {ACIK}", (taraf,)).fetchone()[0]
        gercek_n = c.execute("SELECT COUNT(*) FROM pozisyon WHERE taraf=? AND defter='ana' AND gercek=1", (taraf,)).fetchone()[0]
        top = 0.0
        for p in acik:
            g, pnl = kapanis_degeri(p, su)
            top += pnl
            plan.append((p, g, pnl))
            print(f"  {taraf:8s} #{p['id']} {str(p['sembol'])[:10]:10s} {p['durum']:8s} kalan/miktar "
                  f"{(p['kalan'] or 0) / (p['miktar'] or 1):.2f} -> K/Z {pnl:+.4f} {p['birim']}")
        print(f"{taraf}: {len(acik)} açık işlem kapatılacak (toplam {top:+.4f}), {kapali_n} kapanmış işlem arşive, "
              f"gerçek işlem {gercek_n} (dokunulmaz) · yeni kasa {HEDEF_USD:g} $")
    if not uygula:
        print("kuru çalıştırma — uygulamak için --uygula")
        return 0
    yedek = KOK / "veri" / "yedek" / f"etre2_{time.strftime('%Y%m%d_%H%M')}_v3_sifirlama_oncesi.db"
    h = sqlite3.connect(str(yedek))
    c.backup(h)
    h.close()
    print("yedek:", yedek.name, f"{yedek.stat().st_size / 1e9:.2f} GB")
    with c:
        for p, g, pnl in plan:
            c.execute("UPDATE pozisyon SET durum='kapali', kapanis_ts=?, kalan=0, gelen=?, pnl=?, sonuc_pct=?,"
                      " cikis_neden='sifirlama', sol_usd_kapanis=? WHERE id=?",
                      (now, g, pnl, pnl / (p["maliyet"] or 1), 1.0 if (p["birim"] or "") == "USDC" else su, p["id"]))
            c.execute("INSERT INTO islem(pozisyon_id, ts, tur, miktar, fiyat, tutar, ucret, neden, gercek) VALUES (?,?,?,?,?,?,0,?,0)",
                      (p["id"], now, "satim" if p["taraf"] == "spot" else "kapanis", p["kalan"] or 0,
                       p["son_fiyat"] or p["giris_fiyat"], g - (p["gelen"] or 0), "sifirlama"))
        for taraf in taraflar:
            c.execute("UPDATE pozisyon SET defter='ana_arsiv' WHERE taraf=? AND defter='ana' AND gercek=0", (taraf,))
            c.execute("UPDATE kasa_hareket SET mod='sim_arsiv' WHERE taraf=? AND mod='sim'", (taraf,))
            c.execute("UPDATE kasa_seri SET mod='sim_arsiv' WHERE taraf=? AND mod='sim'", (taraf,))
            # spot: 'sol' sütunu hesap birimi tutarıdır (USDC kasada USDC, SOL kasada SOL)
            sol = (HEDEF_USD if birim == "USDC" else HEDEF_USD / su) if taraf == "spot" else HEDEF_USD / su
            c.execute("INSERT INTO kasa_hareket(ts, taraf, tur, sol, usd, mod, notlar) VALUES (?,?,?,?,?,?,?)",
                      (now, taraf, "yatirma", sol, HEDEF_USD, "sim",
                       f"dönem başı: {HEDEF_USD:g} $ ({(birim if birim == 'USDC' else f'{sol:.4f} SOL') if taraf == 'spot' else 'USD'})"))
            c.execute("INSERT OR REPLACE INTO meta(k, v) VALUES (?, ?)", (f"kasa_donem_ts:{taraf}", json.dumps(now)))
        c.execute("INSERT OR REPLACE INTO meta(k, v) VALUES ('kasa_donem_ts', ?)", (json.dumps(now),))
        c.execute("INSERT INTO olay(ts, tur, taraf, kim, metin, veri, onem, tg) VALUES (?,?,?,?,?,?,?,0)",
                  (now, "sistem", None, None, f"Sistem sıfırlandı: iki masa {HEDEF_USD:g} $ ile yeniden başladı; spot kasası "
                   f"{birim}, işlem boyu kanıta bağlı (pilot). Eski işlemler arşivde.", "{}", 3))
    for taraf in taraflar:
        n = c.execute("SELECT COUNT(*) FROM pozisyon WHERE taraf=? AND defter='ana'", (taraf,)).fetchone()[0]
        hr = c.execute("SELECT SUM(sol), SUM(usd) FROM kasa_hareket WHERE taraf=? AND mod='sim'", (taraf,)).fetchone()
        print(f"{taraf}: ana defterde {n} işlem · kasa hareketi toplamı {hr[0]:.4f} birim / {hr[1]:.2f} $")
    c.close()
    print("tamam")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    _t = sys.argv[sys.argv.index("--taraf") + 1] if "--taraf" in sys.argv else None
    sys.exit(main("--uygula" in sys.argv, (_t,) if _t in ("spot", "kaldirac") else ("spot", "kaldirac")))
