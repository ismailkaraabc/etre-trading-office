"""Trader profili: bu trader'ı bizim gecikmemizle (1-5 sn) KOPYALAMAK mümkün mü?

Gözlem verisi (Ekim 2026): saniyeler içinde al-sat yapan, sığ ve yeni token'larda işlem yapan trader'ları
kopyalamak zararda; pozisyonu dakikalarca/saatlerce tutan, büyük ve eski token'larda işlem yapanlarda
fiyat bizim girişimizden sonra da yükselmeye devam ediyor. Profil bu özellikleri ölçer:
  - günde kaç alım (bot mu?), pozisyonun yarısını ne kadar sürede satıyor (tutma süresi),
  - aldığı token'ın o anki piyasa değeri ve yaşı, kaç farklı token, kendi al-sat sonucu.
İki kaynaktan aynı fonksiyonla hesaplanır: izlenen trader'lar için sinyal tablosu, aday cüzdanlar için zincir
geçmişi (getSignaturesForAddress + getTransaction). Profil terfi kararını DEĞİŞTİRMEZ (o backtest'in işi);
havuza kimin alınacağını (ve istenirse kimin çıkarılacağını) belirler.
"""
from __future__ import annotations

import json
import logging
import re
import statistics
import time
from datetime import datetime

from . import strategy
from .solana import Rpc, RpcError, parse_swap, sell_fraction, short, swap_usd

log = logging.getLogger("profile")

SCHEMA = """
CREATE TABLE IF NOT EXISTS trader_profile (trader_id INTEGER PRIMARY KEY, ts REAL, verdict TEXT, data TEXT);
CREATE TABLE IF NOT EXISTS wallet_screen (wallet TEXT PRIMARY KEY, ts REAL, source TEXT, handle TEXT, verdict TEXT,
    data TEXT);
CREATE TABLE IF NOT EXISTS token_meta (mint TEXT PRIMARY KEY, ts REAL, symbol TEXT, supply REAL, created REAL);
CREATE TABLE IF NOT EXISTS hist_swaps (wallet TEXT, ts REAL, side TEXT, mint TEXT, usd REAL, px REAL, fraction REAL,
    PRIMARY KEY (wallet, ts, mint, side));
"""

VERDICT_TR = {"ok": "uygun", "edge": "sınırda", "bad": "uygun değil", "thin": "veri az"}
STYLE_TR = {"bot": "bot", "scalp": "hızlı al-sat", "short": "kısa vade", "swing": "swing", "hold": "tutucu",
            "?": "-"}


def ensure_schema(db):
    db.db.executescript(SCHEMA)
    db.db.commit()


def _med(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


def _iso_ts(s) -> float | None:
    if not s:
        return None
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


# --------------------------------------------------------------------------- hesap (saf, test edilebilir)
def build_profile(swaps: list[dict], meta: dict | None = None, now: float | None = None,
                  span_days: float | None = None, quick_min: float = 5.0, young_min: float = 60.0) -> dict:
    """swaps: [{ts, side, mint, usd, price_usd, fraction, mcap?, age_min?}] (sırasız olabilir).
    meta: mint -> {supply, created}; satırda mcap/yaş yoksa fiyat x dolaşımdaki arz ve alım zamanı - oluşturulma
    zamanından türetilir. Tutma süresi = alımdan pozisyonun yarısının satıldığı ana kadar geçen süre."""
    now = now or time.time()
    meta = meta or {}
    sw = sorted((s for s in swaps if s.get("ts") and s.get("side") in ("buy", "sell")), key=lambda s: s["ts"])
    buys = [s for s in sw if s["side"] == "buy"]
    if span_days is None:
        span_days = (now - sw[0]["ts"]) / 86400 if sw else 0.0
    span_days = max(span_days, 0.25)

    rounds, open_r = [], {}
    for s in sw:
        m, usd = s["mint"], float(s.get("usd") or 0)
        r = open_r.get(m)
        if s["side"] == "buy":
            if r is None:
                open_r[m] = {"start": s["ts"], "buy": usd, "sell": 0.0, "rem": 1.0, "half": None}
            else:
                r["buy"] += usd
                r["rem"] = 1.0  # pozisyona ekleme: kalan yeniden "tam" sayılır (yaklaşık)
            continue
        if r is None:
            continue  # pencere öncesi alınmış token'ın satışı
        f = s.get("fraction")
        f = 1.0 if f is None else max(0.0, min(1.0, float(f)))
        r["rem"] *= 1 - f
        r["sell"] += usd
        if r["half"] is None and r["rem"] <= 0.5:
            r["half"] = s["ts"]
        if r["rem"] <= 0.02:
            rounds.append({**r, "end": s["ts"], "closed": True})
            del open_r[m]
    rounds += [{**r, "end": None, "closed": False} for r in open_r.values()]

    holds = [(r["half"] - r["start"]) / 60 for r in rounds if r["half"] is not None]
    mcaps, ages, sizes = [], [], []
    for b in buys:
        mi = meta.get(b["mint"]) or {}
        mc = b.get("mcap")
        if mc is None and b.get("price_usd") and mi.get("supply"):
            mc = b["price_usd"] * mi["supply"]
        age = b.get("age_min")
        if age is None and mi.get("created"):
            age = max(0.0, (b["ts"] - mi["created"]) / 60)
        mcaps.append(mc)
        ages.append(age)
        sizes.append(b.get("usd"))
    per_mint: dict[str, int] = {}
    for b in buys:
        per_mint[b["mint"]] = per_mint.get(b["mint"], 0) + 1

    closed = [r for r in rounds if r["closed"] and r["buy"] > 0]
    pnls = [r["sell"] - r["buy"] for r in closed]
    rets = [r["sell"] / r["buy"] - 1 for r in closed]
    gp, gl = sum(p for p in pnls if p > 0), -sum(p for p in pnls if p < 0)
    return {
        "n_buys": len(buys), "n_sells": len(sw) - len(buys), "span_days": span_days,
        "last_buy_ts": buys[-1]["ts"] if buys else None,
        "buys_per_day": len(buys) / span_days, "mints": len(per_mint),
        "top_mint_share": max(per_mint.values()) / len(buys) if buys else None,
        "rounds": len(rounds), "med_hold_min": _med(holds), "n_holds": len(holds),
        "quick_share": sum(1 for h in holds if h < quick_min) / len(holds) if holds else None,
        "open_share": sum(1 for r in rounds if r["half"] is None) / len(rounds) if rounds else None,
        "med_mcap": _med(mcaps), "n_mcap": sum(1 for x in mcaps if x is not None),
        "med_age_min": _med(ages), "n_age": sum(1 for x in ages if x is not None),
        # alımlarının ne kadarı young_min dk'dan genç token'da (bu alımlar kötü bölge filtresine takılır, kopyalanmaz)
        "young_share": (sum(1 for x in ages if x is not None and x < young_min)
                        / max(1, sum(1 for x in ages if x is not None))) if any(x is not None for x in ages) else None,
        "med_buy_usd": _med(sizes),
        # strateji v3 sadece trader'ın ≥$1.000'lık emirlerini kopyalıyor: günde kaç tane veriyor
        "copyable_per_day": strategy.count_copyable([(b["mint"], b["ts"], b.get("usd")) for b in buys]) / span_days,
        "rt_n": len(closed), "rt_win": sum(1 for p in pnls if p > 0) / len(pnls) if pnls else None,
        "rt_pf": (gp / gl) if gl else (99.0 if gp else None), "rt_med": _med(rets),
        "rt_pnl_usd": sum(pnls), "rt_ex_top_usd": sum(pnls) - max(pnls) if pnls else None,
    }


def style_of(p: dict, pc) -> str:
    if p["buys_per_day"] > float(pc.max_buys_day):
        return "bot"
    h = p.get("med_hold_min")
    if h is None:
        return "hold" if (p.get("open_share") or 0) >= 0.5 and p["n_buys"] else "?"
    if h < float(pc.min_hold_min):
        return "scalp"
    return "short" if h < 30 else ("swing" if h < 24 * 60 else "hold")


def verdict(p: dict, pc) -> tuple[str, list[str]]:
    """(ok | edge | bad | thin, nedenler). Sert şartlar: bot değil, hızlı al-sat değil. Yumuşak şartlar: token
    büyüklüğü, token yaşı, çeşitlilik, kendi sonucu. Sert şart bozuksa ya da 2+ yumuşak şart bozuksa 'bad'."""
    if p["n_buys"] < int(pc.min_buys):
        return "thin", [f"{p['n_buys']} alım (en az {int(pc.min_buys)})"]
    hard, soft = [], []
    if p["buys_per_day"] > float(pc.max_buys_day):
        hard.append(f"bot gibi: günde {p['buys_per_day']:.0f} alım")
    h = p.get("med_hold_min")
    if h is not None and p.get("n_holds", 0) >= 3 and h < float(pc.min_hold_min):
        hard.append(f"hızlı al-sat: yarısını medyan {h:.1f} dk'da satıyor")
    if p.get("med_mcap") is not None and p["med_mcap"] < float(pc.min_mcap_usd):
        soft.append(f"küçük token: medyan ${p['med_mcap'] / 1000:,.0f}K")
    if p.get("med_age_min") is not None and p["med_age_min"] < float(pc.min_age_min):
        soft.append(f"yeni token: medyan {p['med_age_min']:.0f} dk'lık")
    if p["mints"] < int(pc.min_distinct):
        soft.append(f"az çeşit: {p['mints']} token")
    if p["rt_n"] >= 5 and p["rt_pf"] is not None and p["rt_pf"] < 1:
        soft.append(f"kendisi de zararda: PF {p['rt_pf']:.2f}")
    if hard or len(soft) >= 2:
        return "bad", hard + soft
    if soft:
        return "edge", soft
    return "ok", []


def evaluate(p: dict, pc) -> dict:
    v, why = verdict(p, pc)
    return {**p, "verdict": v, "verdict_tr": VERDICT_TR[v], "reasons": why, "style": style_of(p, pc),
            "style_tr": STYLE_TR[style_of(p, pc)]}


# --------------------------------------------------------------------------- token bilgisi (Jupiter, önbellekli)
def meta_map(db, mints) -> dict:
    out = {}
    mints = list(set(mints))
    for i in range(0, len(mints), 500):
        part = mints[i:i + 500]
        for r in db.q(f"SELECT * FROM token_meta WHERE mint IN ({','.join('?' * len(part))})", part):
            out[r["mint"]] = {"supply": r["supply"], "created": r["created"], "symbol": r["symbol"]}
    return out


async def ensure_meta(db, http, jup_base: str, mints) -> dict:
    """Eksik token'ların dolaşımdaki arzını ve oluşturulma zamanını Jupiter'den al (100'er token tek istekte).
    Bulunamayanlar boş kaydedilir, 1 gün sonra tekrar sorulur."""
    mints = [m for m in set(mints) if m]
    have = {r["mint"]: r for r in db.q("SELECT mint, ts, supply FROM token_meta")} if mints else {}
    now = time.time()
    need = [m for m in mints if m not in have or (have[m]["supply"] is None and now - have[m]["ts"] > 86400)]
    for i in range(0, len(need), 100):
        part = need[i:i + 100]
        found = {}
        try:
            r = await http.get(f"{jup_base}/tokens/v2/search", params={"query": ",".join(part)}, timeout=15)
            for t in r.json() if r.status_code == 200 else []:
                if t.get("id") in part:
                    found[t["id"]] = t
        except Exception as e:  # noqa: BLE001
            log.debug("token bilgisi: %s", e)
            continue
        for m in part:
            t = found.get(m) or {}
            supply = t.get("circSupply") or t.get("totalSupply")
            if not supply and t.get("mcap") and t.get("usdPrice"):
                supply = t["mcap"] / t["usdPrice"]
            created = _iso_ts(t.get("createdAt") or (t.get("firstPool") or {}).get("createdAt"))
            db.x("INSERT OR REPLACE INTO token_meta(mint, ts, symbol, supply, created) VALUES (?,?,?,?,?)",
                 (m, now, t.get("symbol"), float(supply) if supply else None, created))
    return meta_map(db, mints)


# --------------------------------------------------------------------------- izlenen trader'lar (sinyal tablosu)
def signal_swaps(db, tid: int, since: float) -> list[dict]:
    rows = db.q("SELECT ts, side, mint, usd, trader_price_usd, fraction, mcap, age_min FROM signals WHERE "
                "trader_id=? AND ts>=? AND side IN ('buy','sell') ORDER BY ts", (tid, since))
    return [{"ts": r["ts"], "side": r["side"], "mint": r["mint"], "usd": r["usd"], "price_usd": r["trader_price_usd"],
             "fraction": r["fraction"], "mcap": r["mcap"], "age_min": r["age_min"]} for r in rows]


def window_mints(db, days: float) -> list[str]:
    return [r["mint"] for r in db.q("SELECT DISTINCT mint FROM signals WHERE ts>=? AND side='buy'",
                                    (time.time() - days * 86400,))]


def compute_profiles(db, cfg) -> dict:
    """Tüm izlenen trader'ların profilini sinyal tablosundan hesapla ve trader_profile'a yaz (iş parçacığında)."""
    ensure_schema(db)
    pc = cfg.profile
    days = float(pc.window_days)
    now = time.time()
    since = now - days * 86400
    meta = meta_map(db, window_mints(db, days))
    # gözlem başlangıcı: pencere, trader'ın eklenmesi ve botun ilk sinyalinden en geç olanı (günlük alım hızı için)
    obs = db.one("SELECT MIN(ts) t FROM signals WHERE ts>=?", (since,))["t"] or now
    out = {}
    for t in db.traders():
        sw = signal_swaps(db, t["id"], since)
        first = max(since, float(t["added_ts"] or since), obs)
        p = evaluate(build_profile(sw, meta, now, span_days=max(1.0, (now - first) / 86400),
                                   quick_min=float(pc.min_hold_min)), pc)   # young_min: fonksiyon varsayılanı (60 dk;
        # v6'da trade.zone_* ayarları kaldırıldı, young_share yalnız bilgi amaçlı)
        out[t["id"]] = p
        db.x("INSERT OR REPLACE INTO trader_profile(trader_id, ts, verdict, data) VALUES (?,?,?,?)",
             (t["id"], now, p["verdict"], json.dumps(p)))
    return out


def profiles(db) -> dict:
    return {r["trader_id"]: {**json.loads(r["data"]), "ts": r["ts"]} for r in db.q("SELECT * FROM trader_profile")}


def prune_candidates(db, cfg) -> list[dict]:
    """Profil kuralına göre havuzdan çıkarılacaklar: yeterli veri + sert şart bozuk (bot / hızlı al-sat) + karnesi
    pozitif DEĞİL (en az prune_bt_min_n sinyalle pozitif olan tutulur). 6 Ekim 2026: karne tekrar alımlar çıkarılınca
    küçüldü (en büyük n 10), eski "en az 20 sinyal ve zararda" şartı artık hiç sağlanmıyordu. Canlı kadroya dokunulmaz."""
    pc = cfg.profile
    prof = profiles(db)
    out = []
    for t in db.traders():
        p = prof.get(t["id"])
        if t["tier"] == "live" or not p or p["n_buys"] < int(pc.prune_min_buys):
            continue
        if p["style"] not in ("bot", "scalp"):
            continue
        bt = db.one("SELECT n, avg FROM trader_bt WHERE trader_id=?", (t["id"],))
        if bt and bt["n"] >= int(pc.prune_bt_min_n) and (bt["avg"] or 0) > 0:
            continue  # yapı kötü görünse de karnesi yeterli örnekle pozitif: tutulur
        out.append({"id": t["id"], "handle": t["handle"] or short(t["wallet"]), "style": p["style_tr"],
                    "reasons": p["reasons"], "bt_n": bt["n"] if bt else 0, "bt_avg": bt["avg"] if bt else None})
    return out


def inactive_candidates(db, cfg, now: float | None = None) -> list[dict]:
    """inactive_days gündür hiç alım sinyali olmayan gözlemdeki trader'lar (havuzda boşuna yer tutuyorlar).
    Bot bu sürenin büyük kısmında çalışmadıysa (bilgisayar kapalıydı) kimse pasif sayılmaz: saatlerin en az %70'inde
    herhangi bir sinyal görülmüş olmalı."""
    now = now or time.time()
    days = float(cfg.profile.inactive_days)
    cutoff = now - days * 86400
    hours = db.one("SELECT COUNT(DISTINCT CAST(ts / 3600 AS INTEGER)) h FROM signals WHERE ts>=?", (cutoff,))["h"]
    if hours < 0.7 * days * 24:
        return []
    out = []
    for t in db.traders():
        if t["tier"] == "live" or (t["added_ts"] or 0) > cutoff:
            continue
        if not db.one("SELECT 1 FROM signals WHERE trader_id=? AND side='buy' AND ts>=? LIMIT 1", (t["id"], cutoff)):
            out.append({"id": t["id"], "handle": t["handle"] or short(t["wallet"])})
    return out


# --------------------------------------------------------------------------- aday cüzdanlar (zincir geçmişi)
async def get_tx_bg(rpc: Rpc, sig: str) -> dict | None:
    """getTransaction, arka plan hız sınırıyla (keşif/ön eleme canlı sinyal okumayı yavaşlatmasın)."""
    for _ in range(3):
        try:
            return await rpc.call("getTransaction", [sig, {
                "encoding": "jsonParsed", "commitment": "confirmed",
                "maxSupportedTransactionVersion": Rpc.tx_version}], tries=2, bg=True)
        except RpcError as e:
            m = re.search(r"version \((\d+)\) is not supported", str(e))
            if m and int(m.group(1)) > Rpc.tx_version:
                Rpc.tx_version = int(m.group(1))
                continue
            return None
    return None


async def wallet_swaps(rpc: Rpc, wallet: str, sol_usd: float | None, max_sigs: int = 150,
                       max_tx: int = 80) -> tuple[list[dict], dict]:
    sigs = await rpc.call("getSignaturesForAddress", [wallet, {"limit": max_sigs}], bg=True) or []
    good = [s for s in sigs if not s.get("err")][:max_tx]
    swaps, oldest = [], None
    for s in good:
        tx = await get_tx_bg(rpc, s["signature"])
        bt = s.get("blockTime")
        if bt:
            oldest = bt if oldest is None else min(oldest, bt)
        p = parse_swap(tx, wallet) if tx else None
        if not p:
            continue
        usd = swap_usd(p, sol_usd)
        swaps.append({"ts": p["ts"] or bt, "side": p["side"], "mint": p["mint"], "usd": usd,
                      "price_usd": (usd / p["amount"]) if usd and p["amount"] else None,
                      "fraction": sell_fraction(p["amount"], p["remaining"]) if p["side"] == "sell" else None})
    return swaps, {"sigs": len(sigs), "tx": len(good), "oldest": oldest}


async def screen_wallet(db, rpc: Rpc, http, jup_base: str, cfg, wallet: str, sol_usd: float | None,
                        source: str, handle: str | None = None, extra: dict | None = None) -> dict:
    """Bir cüzdanın zincir geçmişinden profil çıkar, wallet_screen'e yaz. ~1 + screen_max_tx RPC isteği."""
    ensure_schema(db)
    pc = cfg.profile
    swaps, info = await wallet_swaps(rpc, wallet, sol_usd, max_tx=int(pc.screen_max_tx))
    meta = await ensure_meta(db, http, jup_base, [s["mint"] for s in swaps if s["side"] == "buy"])
    now = time.time()
    span = (now - info["oldest"]) / 86400 if info["oldest"] else None
    p = evaluate(build_profile(swaps, meta, now, span_days=span, quick_min=float(pc.min_hold_min)), pc)
    p.update({"scan": info, **(extra or {})})
    store_hist(db, wallet, swaps)
    db.x("INSERT OR REPLACE INTO wallet_screen(wallet, ts, source, handle, verdict, data) VALUES (?,?,?,?,?,?)",
         (wallet, now, source, handle, p["verdict"], json.dumps(p)))
    return p


def store_hist(db, wallet: str, swaps: list[dict]) -> int:
    """12 Ekim akşam: ön elemede okunan zincir geçmişi saklanır; havuza eklenen cüzdanın kopya puanı (kopya.load_episodes)
    eklenmeden ÖNCEKİ işlemlerini de sayar -> onay için günlerce gözlem beklenmez. Laboratuvar / ölçüm bunu kullanmaz."""
    rows = [(wallet, float(s["ts"]), s["side"], s["mint"], s.get("usd"), s.get("price_usd"), s.get("fraction"))
            for s in swaps if s.get("ts") and s.get("mint") and s.get("side") in ("buy", "sell")]
    if rows:
        db.db.executemany("INSERT OR IGNORE INTO hist_swaps(wallet, ts, side, mint, usd, px, fraction) "
                          "VALUES (?,?,?,?,?,?,?)", rows)
        db.db.commit()
    return len(rows)


def screened(db, wallet: str, max_age_days: float | None = None) -> dict | None:
    r = db.one("SELECT * FROM wallet_screen WHERE wallet=?", (wallet,))
    if not r or (max_age_days is not None and time.time() - r["ts"] > max_age_days * 86400):
        return None
    return {**json.loads(r["data"]), "ts": r["ts"], "source": r["source"], "handle": r["handle"]}


def summary_line(p: dict) -> str:
    """Telegram/log için tek satır profil özeti."""
    parts = [p.get("style_tr") or "-"]
    if p.get("med_hold_min") is not None:
        parts.append(f"tutma {p['med_hold_min']:.0f} dk")
    parts.append(f"günde {p['buys_per_day']:.0f} alım")
    if p.get("med_mcap") is not None:
        parts.append(f"token ${p['med_mcap'] / 1000:,.0f}K")
    if p.get("rt_pf") is not None and p.get("rt_n"):
        parts.append(f"kendi PF {p['rt_pf']:.2f} ({p['rt_n']})")
    return " · ".join(parts)
