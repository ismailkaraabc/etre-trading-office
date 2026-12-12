"""9 Kas: bekçiler — kural fonksiyonu, ayar farkı, dip girişi kolu, sinyal arşivi (taşır, silmez; bağlı ve büyük alımları korur),
kural karnesi (sentetik lab verisi) ve metin."""
from __future__ import annotations

import json
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from etre2 import bekci  # noqa: E402
from etre2 import kurallar as KR  # noqa: E402
from etre2.db import ARSIV_SEMA, SEMA  # noqa: E402
from etre2.kurallar import Durum  # noqa: E402
from etre2.spot.lab import SONRADAN, _kx, dip_karar  # noqa: E402

S = {"ok": 0, "hata": 0}


def ok(k, ad):
    S["ok" if k else "hata"] += 1
    if not k:
        print("BAŞARISIZ:", ad)


def _db(yol: Path, sema: str) -> sqlite3.Connection:
    c = sqlite3.connect(yol)
    c.executescript(sema)
    return c


def main() -> int:
    f = bekci.kural_fn({"kopya_min_usd": 3000, "kopya_min_lik": 30000, "ek_bantlar": [[1000, 3000, 100000]]})
    ok(f(3000, 30000) and not f(2999, 30000) and f(1500, 100000) and not f(1500, 99000), "kural_fn eşikleri")
    ok(not bekci.kural_fn({"kopya_min_usd": 3000, "kopya_min_lik": 30000, "ek_bantlar": []})(1500, 500000), "bant kapalı")

    fark = bekci.ayar_farki({"anahtar": {"x": 1}, "spot": {"a": 1, "b": [1]}}, {"anahtar": {"x": 2}, "spot": {"a": 2, "b": [1]}})
    ok(fark == ["spot.a: 1 → 2"], f"ayar farkı anahtarı gizler: {fark}")

    # dip girişi
    ok("dip3" in SONRADAN and "dip3" in KR.spot_kollar(KR.SpotKural()), "dip3 kolu sonradan eklenir")
    dj = {"kollar": {"ana": Durum().js()}}
    dip_karar(dj, 0.99, 30)
    ok("dip3" not in dj["kollar"] and "dipn" not in dj, "dip yok: bekler")
    dip_karar(dj, 0.965, 90)
    ok("dip3" in dj["kollar"] and dj["dx"] == 0.965, "dip: %3 altında girer")
    ok(abs(_kx(dj, "dip3", 0.965 * 1.5) - 1.5) < 1e-9 and _kx(dj, "ana", 1.2) == 1.2, "dip3 x kendi girişine göre")
    dj = {"kollar": {}}
    dip_karar(dj, 0.95, 400)
    ok(dj.get("dipn") == "girmedi" and "dip3" not in dj["kollar"], "5 dk sonra girmez")
    dj = {"kollar": {}, "satis_n": 1}
    dip_karar(dj, 0.9, 10)
    ok(dj.get("dipn") == "satis_once", "trader önce sattı")

    with tempfile.TemporaryDirectory() as d:
        dbp, arp = Path(d) / "e.db", Path(d) / "a.db"
        c = _db(dbp, SEMA)
        _db(arp, ARSIV_SEMA).close()
        now = time.time()
        eski = now - 20 * 86400
        rows = [
            (1, "u1", "kaldirac", 5, eski, eski, "increase", "BTC", "BTC", 10.0),       # taşınır
            (2, "u2", "spot", 5, eski, eski, "buy", "M1", "M1", 50.0),                  # küçük alım: taşınır
            (3, "u3", "spot", 5, eski, eski, "buy", "M2", "M2", 5000.0),                # büyük alım: kalır
            (4, "u4", "spot", 5, eski, eski, "sell", "M3", "M3", 10.0),                 # pozisyon bağlı: kalır
            (5, "u5", "kaldirac", 5, now, now, "increase", "ETH", "ETH", 10.0),         # yeni: kalır
        ]
        c.executemany("INSERT INTO sinyal (id, uid, taraf, trader_id, ts, alinan_ts, yon, varlik, sembol, usd) VALUES (?,?,?,?,?,?,?,?,?,?)", rows)
        c.execute("INSERT INTO pozisyon (taraf, defter, varlik, durum, acilis_ts, sinyal_id) VALUES ('spot','lab','M3','kapali',?,4)", (eski,))
        c.commit()
        n = bekci.sinyal_arsivle(dbp, arp, parca=1)
        kalan = sorted(r[0] for r in c.execute("SELECT id FROM sinyal"))
        ar = sqlite3.connect(arp)
        tas = sorted(r[0] for r in ar.execute("SELECT id FROM sinyal"))
        ok(n == 2 and kalan == [3, 4, 5] and tas == [1, 2], f"arşiv: taşınan {tas}, kalan {kalan}")
        ok(bekci.sinyal_arsivle(dbp, arp) == 0, "ikinci tur boş")
        ar.close()

        # kural karnesi: 30 kural gölgesi (yarısı kopyalı), 10 kural dışı
        t0 = now - 5 * 86400
        for i in range(40):
            ts = t0 + i * 3600
            usd = 4000.0 if i < 30 else 500.0
            c.execute("INSERT INTO sinyal (id, uid, taraf, trader_id, ts, yon, varlik, usd, kaynak) VALUES (?,?,?,?,?,?,?,?,?)",
                      (100 + i, f"k{i}", "spot", 1000 + i, ts, "buy", f"T{i}", usd, "zincir-ws"))
            dj = {"lik": 50000, "kollar": {}}
            pid = c.execute("INSERT INTO pozisyon (taraf, defter, varlik, durum, acilis_ts, sinyal_id, kayma_pct, gecikme_sn, durum_json)"
                            " VALUES ('spot','lab',?,'kapali',?,?,0.0,2.0,?)", (f"T{i}", ts, 100 + i, json.dumps(dj))).lastrowid
            y = 0.10 if i % 2 == 0 else -0.02
            c.execute("INSERT INTO lab_sonuc (pozisyon_id, taraf, trader_id, kol, sonuc, acilis_ts, cikis_ts) VALUES (?,?,?,?,?,?,?)",
                      (pid, "spot", 1000 + i, "ana", y, ts, ts + 60))
            if i % 2 == 0:
                c.execute("INSERT INTO lab_sonuc (pozisyon_id, taraf, trader_id, kol, sonuc, acilis_ts, cikis_ts) VALUES (?,?,?,?,?,?,?)",
                          (pid, "spot", 1000 + i, "kopya", y - 0.01, ts, ts + 60))
        c.commit()
        k = bekci.kural_karnesi(dbp, {"kopya_min_usd": 3000, "kopya_min_lik": 30000, "ek_bantlar": []}, gun=7, simdi=now)
        a = k["kol"]["ana"]
        ok(a and a["n"] == 30 and abs(a["ort"] - 0.04) < 1e-9, f"karne lab n/ort {a and (a['n'], a['ort'])}")
        ok(k["kol"]["kopya"]["n"] == 15 and abs(k["kayip"]["kural_fiyat"] + 0.01) < 1e-9, "kopya ve aynı gölge fiyat farkı")
        ok(k["kol"]["ana_kopyali"]["ort"] > k["kol"]["ana_kopyasiz"]["ort"], "kopyalı/kopyasız ayrımı")
        ok(k["durum"] == "saglam" and not k["sorun"], "sağlam")
        c.execute("UPDATE lab_sonuc SET sonuc=-0.2 WHERE kol='kopya'")
        c.commit()
        k = bekci.kural_karnesi(dbp, {"kopya_min_usd": 3000, "kopya_min_lik": 30000, "ek_bantlar": []}, gun=7, simdi=now)
        ok(k["durum"] == "bozuk" and any("teklif" in s for s in k["sorun"]), "kopya eksi -> bozuk")
        m = bekci.karne_metni(k, {"n": 3, "long": 1, "short": 2, "pnl_usd": 1.5, "olculen": 3, "ham_ort": 0.01,
                                  "arin_ort": 0.005, "arin_se": 0.002})
        ok("BOZUK" in m and "arındırılmış" in m, "karne metni")
        c.close()

    print(f"{S['ok']} geçti, {S['hata']} başarısız")
    return S["hata"]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
