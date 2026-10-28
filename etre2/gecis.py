"""v1 -> v2 GÖÇ (tek komut, tekrar çalıştırılabilir): `python -m etre2.gecis <v1_klasörü>`

v1 klasörü = tam yedek (EtreV1_Arsiv) ya da kapanış anındaki son yedek. Hiçbir v1 verisi kaybolmaz:
  1) HAM: v1'in iki veritabanındaki TÜM tablolar arşive birebir kopyalanır (v1_<tablo>, v1e_<tablo>).
     Mumlar (3,5 M satır) v2 mum arşivine, Hyperliquid dolumları hl_dolum'a.
  2) DÜZENLİ: v2'nin kullandıkları yerine yazılır —
     trader'lar (spot havuz + kaldıraç) · sinyaller (son 14 gün; parametreler ve 'ilk alım' sürekliliği için) ·
     gölge sonuçlar (spot: v1 lab 'cl' kolu = v2 kuralının ikizi, gap düzeltmesinden sonrası; kaldıraç: gölge + sim) ·
     cüzdan geçmişi getirisi (hist_swaps) · token bilgisi · kalibrasyon (353 gerçek işlemden) · anahtarlar · cüzdan.
"""
from __future__ import annotations

import json

import sqlite3
import statistics as st
import sys
import time
from collections import defaultdict
from pathlib import Path

from . import KOK, VERI
from .ayar import DOSYA as AYAR_DOSYA, yaz_json
from .db import ARSIV, ARSIV_SEMA, DB
from .sim import DOSYA as KAL_DOSYA, VARSAYILAN
from .zincir.cuzdan import EvmCuzdan, SolanaCuzdan

GAPFIX = 1792008175          # v1 lab boşluk düzeltmesi (14 Ekim 23:03): öncesi sonuçlar kazananları silmişti
SINYAL_GUN = 14


def ro(yol: Path) -> sqlite3.Connection:
    c = sqlite3.connect(f"file:{yol}?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    return c


def ham_kopya(arsiv_yol: Path, kaynak: Path, onek: str, atla=()):
    """Kaynaktaki her tabloyu arşive onek+ad olarak birebir kopyalar (varsa silinip yeniden)."""
    c = sqlite3.connect(arsiv_yol.as_uri(), uri=True)
    c.execute(f"ATTACH DATABASE '{kaynak.as_uri()}?mode=ro' AS v1")
    adlar = [r[0] for r in c.execute("SELECT name FROM v1.sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
    out = {}
    for ad in adlar:
        if ad in atla:
            continue
        hedef = f"{onek}{ad}"
        c.execute(f'DROP TABLE IF EXISTS "{hedef}"')
        c.execute(f'CREATE TABLE "{hedef}" AS SELECT * FROM v1."{ad}"')
        out[hedef] = c.execute(f'SELECT COUNT(*) FROM "{hedef}"').fetchone()[0]
        c.commit()
    c.execute("DETACH DATABASE v1")
    c.close()
    return out


def mum_kopya(arsiv_yol: Path, kaynak: Path, tablo: str = "candles") -> int:
    c = sqlite3.connect(arsiv_yol.as_uri(), uri=True)
    c.execute(f"ATTACH DATABASE '{kaynak.as_uri()}?mode=ro' AS v1")
    c.execute(f"INSERT OR IGNORE INTO mum(varlik, ts, o, h, l, c, v) SELECT mint, ts, o, h, l, c, v FROM v1.{tablo}")
    c.commit()
    n = c.execute("SELECT COUNT(*) FROM mum").fetchone()[0]
    c.execute("DETACH DATABASE v1")
    c.close()
    return n


def anahtarlar(v1: Path):
    ham = json.loads((v1 / "fomokiller" / "settings.json").read_text(encoding="utf-8"))
    k = ham.get("keys") or {}
    var = json.loads(AYAR_DOSYA.read_text(encoding="utf-8")) if AYAR_DOSYA.exists() else {}
    a = var.setdefault("anahtar", {})
    for v1k, v2k in (("helius_rpc", "helius_rpc"), ("rpc2_http", "rpc2_http"), ("rpc2_ws", "rpc2_ws"),
                     ("fomo_api_key", "fomo_api_key"), ("jupiter_api_key", "jupiter_api_key"),
                     ("telegram_token", "telegram_token"), ("telegram_chat_id", "telegram_chat_id")):
        if k.get(v1k) and not a.get(v2k):
            a[v2k] = k[v1k]
    var.setdefault("telegram", {}).setdefault("aktif", False)
    yaz_json(AYAR_DOSYA, var)
    return sorted(x for x in a if a[x])


def kalibrasyon(fk: sqlite3.Connection, et: sqlite3.Connection | None) -> dict:
    d = dict(VARSAYILAN)
    alim = []
    # 14 Eki 22:02 öncesi entry_price_sol ATA kirasını içeriyordu (≈ +%2,6); kira simde ayrıca eklenir -> yalnız sonrası
    for r in fk.execute("SELECT trader_price_usd, entry_price_sol, sol_usd_open, chase_pct FROM positions"
                        " WHERE real=1 AND opened_ts >= 1792000260"):
        if r[0] and r[1] and r[2]:
            f = (r[1] * r[2] / r[0] - 1) * 100
            ch = r[3] or 0
            if -20 < f < 30:
                alim.append(round(f - ch, 3))
    satis, satis_stop, ucret = [], [], []
    for ctx, res, fee in fk.execute("SELECT ctx, result, fee_sol FROM txs WHERE status='confirmed' AND kind IN ('buy','sell')"):
        if fee:
            ucret.append(float(fee))
        try:
            cx, rs = json.loads(ctx or "{}"), json.loads(res or "{}")
        except ValueError:
            continue
        est, got = cx.get("est_sol"), rs.get("sol_received")
        if est and got and est > 0:
            satis.append(round(max(-10.0, min(5.0, (got / est - 1) * 100)), 3))
            if cx.get("reason") == "stop_loss":
                satis_stop.append(round(max(-25.0, min(8.0, (got / est - 1) * 100)), 3))
    if len(alim) >= 30:
        d["alim_sapma"] = alim
    if len(satis) >= 30:
        d["satis_sapma"] = satis
    if len(satis_stop) >= 30:
        d["satis_sapma_stop"] = satis_stop
    if len(ucret) >= 30:
        d["ucret_sol"] = ucret
    if et is not None:
        try:
            mk = defaultdict(list)
            for coin, bps in et.execute("SELECT coin, spread_bps FROM hl_book WHERE spread_bps > 0"):
                mk[coin].append(bps)
            tablo = {c: round(st.median(v), 2) for c, v in mk.items() if len(v) >= 5}
            tablo["varsayilan"] = round(st.median([x for v in mk.values() for x in v]), 2) if mk else 2.0
            d["hl_makas_bps"] = tablo
        except sqlite3.Error:
            pass
    d["kaynak"] = f"v1 göçü {time.strftime('%Y-%m-%d %H:%M')}: {len(alim)} alım, {len(satis)} satış, {len(ucret)} ücret"
    KAL_DOSYA.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    return {"alim": len(alim), "satis": len(satis), "ucret": len(ucret)}


def gecir(v1: Path) -> dict:
    t0 = time.time()
    fk_yol = v1 / "fomokiller" / "data" / "fomokiller.db"
    et_yol = v1 / "etre" / "data" / "arsiv.db"
    assert fk_yol.exists(), fk_yol
    rapor: dict = {"kaynak": str(v1)}
    rapor["anahtar"] = anahtarlar(v1)
    # cüzdanlar
    sc = SolanaCuzdan()
    w1 = v1 / "fomokiller" / "data" / "wallet.dat"
    if w1.exists():
        rapor["spot_cuzdan"] = sc.ice_aktar_dosya(w1)
    ec = EvmCuzdan()
    rapor["kaldirac_cuzdan"] = ec.olustur()
    # ham kopyalar
    arsiv = DB(ARSIV, ARSIV_SEMA)
    arsiv.kapat()
    rapor["ham_fk"] = ham_kopya(ARSIV, fk_yol, "v1_", atla=("candles",))
    rapor["mum"] = mum_kopya(ARSIV, fk_yol)
    if et_yol.exists():
        rapor["ham_etre"] = ham_kopya(ARSIV, et_yol, "v1e_", atla=("lab1_mum",))
        rapor["mum"] = mum_kopya(ARSIV, et_yol, "lab1_mum")
        c = sqlite3.connect(ARSIV.as_uri(), uri=True)
        c.execute(f"ATTACH DATABASE '{et_yol.as_uri()}?mode=ro' AS v1")
        c.execute("INSERT OR IGNORE INTO hl_dolum SELECT tid, addr, time_ms, coin, px, sz, side, dir, closed_pnl, fee,"
                  " start_pos FROM v1.hl_fills")
        c.commit()
        rapor["hl_dolum"] = c.execute("SELECT COUNT(*) FROM hl_dolum").fetchone()[0]
        c.execute("DETACH DATABASE v1")
        c.close()
    fk = ro(fk_yol)
    et = ro(et_yol) if et_yol.exists() else None
    rapor["kalibrasyon"] = kalibrasyon(fk, et)
    db = DB()
    # ---- spot trader'lar
    harita: dict[int, int] = {}
    now = time.time()
    hist = defaultdict(lambda: defaultdict(lambda: [0.0, 0.0]))
    for w, side, mint, usd in fk.execute("SELECT wallet, side, mint, usd FROM hist_swaps"):
        hist[w][mint][0 if side == "buy" else 1] += usd or 0
    n_t = 0
    for r in fk.execute("SELECT * FROM traders"):
        if not r["wallet"]:
            continue
        durum = "izleniyor" if r["active"] else "cikarildi"
        if r["removed_code"] == "bot":
            durum = "yasakli"
        var = db.one("SELECT id FROM trader WHERE taraf='spot' AND kimlik=?", (r["wallet"],))
        if var:
            harita[r["id"]] = var["id"]
            continue
        prm = {"v1_id": r["id"], "v1_kaynak": r["source"], "v1_not": r["note"]}
        turlar = [(a, b) for a, b in hist.get(r["wallet"], {}).values() if a > 0 and b > 0]
        if len(turlar) >= 3:
            top = sum(a for a, _ in turlar)
            prm.update(gecmis_roi=(sum(b for _, b in turlar) - top) / top, gecmis_n=len(turlar), gecmis_ts=now)
        tid = db.ekle("trader", dict(taraf="spot", kimlik=r["wallet"], ad=r["handle"], cuzdan=r["wallet"],
                                     kaynak=f"v1:{r['source'] or '?'}", eklenme_ts=r["added_ts"] or now, durum=durum,
                                     durum_ts=now, durum_neden="v1'den aktarıldı", lab_giris_ts=GAPFIX,
                                     takip="zincir", param=prm))
        db.ekle("trader_log", dict(ts=now, trader_id=tid, eski=None, yeni=durum, neden="v1'den aktarıldı"))
        harita[r["id"]] = tid
        n_t += 1
    rapor["spot_trader"] = n_t
    # ---- kaldıraç trader'lar
    hharita: dict[str, int] = {}
    n_h = 0
    if et is not None:
        for r in et.execute("SELECT * FROM hl_traders"):
            a = (r["addr"] or "").lower()
            if not a:
                continue
            var = db.one("SELECT id FROM trader WHERE taraf='kaldirac' AND kimlik=?", (a,))
            if var:
                hharita[a] = var["id"]
                continue
            durum = "cikarildi" if r["state"] == "red" else "izleniyor"
            prm = {"v1_durum": r["state"], "v1_neden": r["reason"], "hesap": r["acct"], "hafta_roi": r["week_roi"],
                   "ay_roi": r["month_roi"], "dusus": r["dd_month"],
                   "islem_gunluk": (r["fills_7d"] or 0) / 7.0 if r["fills_7d"] is not None else None}
            tid = db.ekle("trader", dict(taraf="kaldirac", kimlik=a, ad=r["name"] or a[:10], cuzdan=a, kaynak="v1:hl",
                                         eklenme_ts=r["added_ts"] or now, durum=durum, durum_ts=now,
                                         durum_neden="v1'den aktarıldı", lab_giris_ts=0, takip="hl", param=prm))
            hharita[a] = tid
            n_h += 1
    rapor["kaldirac_trader"] = n_h
    # ---- sinyaller (son SINYAL_GUN gün)
    bas = now - SINYAL_GUN * 86400
    rows = []
    for r in fk.execute("SELECT uid, ts, received_ts, trader_id, side, mint, symbol, usd, trader_price_usd, fraction,"
                        " source FROM signals WHERE ts>=?", (bas,)):
        tid = harita.get(r["trader_id"])
        if not tid:
            continue
        rows.append((f"v1:{r['uid']}", "spot", tid, r["ts"], r["received_ts"], r["side"], r["mint"], r["symbol"],
                     r["usd"], r["trader_price_usd"], r["fraction"], f"v1-{r['source']}", "v1"))
    db.xmany("INSERT OR IGNORE INTO sinyal(uid,taraf,trader_id,ts,alinan_ts,yon,varlik,sembol,usd,fiyat_usd,oran,kaynak,"
             "karar) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    rapor["sinyal"] = len(rows)
    # ---- spot gölge sonuçları (v1 lab 'cl' kolu)
    rows = []
    for r in fk.execute("""SELECT p.id, p.trader_id, p.opened_ts, a.exit_ts, a.ret, a.reason, p.chase_pct FROM lab_arms a
        JOIN positions p ON p.id=a.pid WHERE a.arm='cl' AND a.done=1 AND a.ret IS NOT NULL AND p.opened_ts>?""", (GAPFIX,)):
        tid = harita.get(r["trader_id"])
        if not tid:
            continue
        ch = r["chase_pct"]
        bant = None if ch is None else int(-2.0 <= ch <= 1.0)
        rows.append((-r["id"], "spot", tid, "ana", float(r["ret"]), r["opened_ts"], r["exit_ts"] or r["opened_ts"],
                     f"v1:{r['reason']}", bant, 0, "v1-cl"))
    db.xmany("INSERT OR IGNORE INTO lab_sonuc(pozisyon_id,taraf,trader_id,kol,sonuc,acilis_ts,cikis_ts,neden,bant,bosluk,"
             "kaynak) VALUES (?,?,?,?,?,?,?,?,?,?,?)", rows)
    rapor["spot_golge"] = len(rows)
    # ---- kaldıraç gölge sonuçları
    rows = []
    if et is not None:
        for r in et.execute("SELECT id, addr, opened_ts, closed_ts, ret, reason, lev FROM hl_golge_pos WHERE status='closed'"
                            " AND ret IS NOT NULL"):
            tid = hharita.get((r["addr"] or "").lower())
            if tid:
                lev = min(float(r["lev"] or 1), 5.0)
                rows.append((-1_000_000 - r["id"], "kaldirac", tid, "ana", float(r["ret"]) * lev / max(1.0, float(r["lev"] or 1)),
                             r["opened_ts"], r["closed_ts"] or r["opened_ts"], f"v1:{r['reason']}", None, 0, "v1-golge"))
        for r in et.execute("SELECT id, addr, opened_ts, closed_ts, realized, fees, funding, margin, reason FROM hl_sim_pos"
                            " WHERE status='closed' AND margin > 0"):
            tid = hharita.get((r["addr"] or "").lower())
            if tid:
                rr = ((r["realized"] or 0) - (r["fees"] or 0) - (r["funding"] or 0)) / r["margin"]
                rows.append((-2_000_000 - r["id"], "kaldirac", tid, "ana", rr, r["opened_ts"], r["closed_ts"] or r["opened_ts"],
                             f"v1:{r['reason']}", None, 0, "v1-sim"))
    db.xmany("INSERT OR IGNORE INTO lab_sonuc(pozisyon_id,taraf,trader_id,kol,sonuc,acilis_ts,cikis_ts,neden,bant,bosluk,"
             "kaynak) VALUES (?,?,?,?,?,?,?,?,?,?,?)", rows)
    rapor["kaldirac_golge"] = len(rows)
    # ---- token bilgisi
    rows = []
    for r in fk.execute("SELECT m.mint, m.symbol, m.created, p.pool, p.dex, p.liq FROM token_meta m LEFT JOIN token_pools p"
                        " ON p.mint=m.mint"):
        rows.append((r["mint"], r["symbol"], r["created"], r["pool"], r["dex"], r["liq"], now))
    db.xmany("INSERT OR IGNORE INTO token(mint, sembol, olusma, havuz, dex, likidite, ts) VALUES (?,?,?,?,?,?,?)", rows)
    rapor["token"] = len(rows)
    db.meta_yaz("gecis", {"ts": now, "kaynak": str(v1), "rapor": {k: v for k, v in rapor.items() if not k.startswith("ham")}})
    db.olay("sistem", f"v1 verileri aktarıldı: {n_t} spot + {n_h} kaldıraç trader, {rapor['spot_golge']} spot ve "
                      f"{rapor['kaldirac_golge']} kaldıraç gölge sonucu, {rapor['sinyal']} sinyal", onem=2)
    db.kapat()
    fk.close()
    if et is not None:
        et.close()
    rapor["sure_sn"] = round(time.time() - t0)
    (VERI / "gecis_rapor.json").write_text(json.dumps(rapor, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    return rapor


if __name__ == "__main__":
    kaynak = Path(sys.argv[1]) if len(sys.argv) > 1 else KOK.parent / "EtreV1_Arsiv"
    r = gecir(kaynak)
    print(json.dumps({k: v for k, v in r.items() if not k.startswith("ham")}, ensure_ascii=False, indent=1, default=str))
    print("ham tablolar:", sum(len(v) for k, v in r.items() if k.startswith("ham")))

