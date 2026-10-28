"""Kadro yöneticisi: izlenen havuzu araştırır, uygun cüzdanları ekler, kötüleri çıkarır, Telegram'a bildirir.

Havuza giriş-çıkışın TEK kapısı burasıdır. Kararlar saf fonksiyonlardadır (test edilebilir); Scout sınıfı zamanlar,
uygular ve bildirir. Havuzun işi BEYNE (brain.py) veri ve fırsat sağlamaktır; gerçek paraya kim girer sorusuna beyin
her sinyalde kendisi karar verir.

KARNE (brain_board): her trader için yeni token alımı (bölümün ilk alımı) / gün, bunların laboratuvara girebilen
  oranı, laboratuvar sonuçları (güvenilir ölçülen yöntemlerin ortalaması, büzülmüş skor) ve canlı defter işlemleri.
ÇIKARMA (maintain_hours'ta bir): boşta (idle_days gündür yeni token alımı yok; bot o sürenin ≥%70'inde çalışmış
  olmalı), beyin karnesi zayıf (≥weak_min_n sonuç, skor ≤ weak_score), kopyalanamıyor (≥untradable_min zamanında gelen
  yeni alımın < untradable_rate'i laboratuvara girebildi), bot / hızlı al-sat profili. Karnesi yeterli örnekle pozitif
  olan (guard) bot/kopyalanamaz nedeniyle çıkarılmaz. Bot hariç hiçbiri kalıcı değil: readd_days sonra yeniden aday.
EKLEME (research_hours'ta bir): kazanan token ortakları (takip ettiklerimizin aldığı ve ≥winner_mult kat yükselen
  token'ların FOMO sahipleri, ≥holder_min_cost_usd ile girmiş, kârda) ve FOMO liderlik tablosu (7g/30g/tümü dönüşümlü).
  Zincir geçmişinden profil (~90 RPC, ~20 sn) → kabul: bot / hızlı al-sat değil, günde ≥accept_buys_day alım,
  ≥accept_min_mints farklı token, son idle_days günde alımı var. Sıra: en çok alım yapan önce.
KORUMA: yeni eklenen protect_days, panelden eklenen manual_protect_days gün çıkarılmaz; kanıtlı (gerçek para alan)
  trader hiçbir kuralla çıkarılmaz (önce kanıtı düşmeli / askıya alınmalı).
ÖNCÜLER (11 Ekim): laboratuvarda ≥winner_mult kat yükselen token'larda bizim trader'ımızdan ÖNCEKİ lead_window_min
  dakikada ≥leader_min_usd ile alan cüzdanlar zincirden (Helius) okunur (token başına ≤leader_max_tx işlem); ≥leader_min_hits
  farklı kazananda öncü olan cüzdan aday olur. FOMO'da görünmezler = kalabalık kopyalanmıyorlar.
BIRDEYE (isteğe bağlı, keys.birdeye_api_key): aynı kazanan token'ların en çok işlem yapan trader'ları (bot etiketliler hariç).
DEĞİŞ-TOKUŞ: havuz doluyken uygun aday varsa karnesi negatif (≥swap_min_n sonuç) en kötü swap_per_run trader çıkarılır.
"""
from __future__ import annotations

import asyncio
import html
import json
import logging
import time
from collections import Counter

from . import brain as brainmod
from . import profile as prof
from .profile import get_tx_bg
from .solana import parse_swap, short, swap_usd

log = logging.getLogger("scout")

CODE_TR = {"idle": "yeni token alımı yok", "weak": "karnesi zayıf", "slow": "laboratuvarın ölçemeyeceği kadar az yeni token",
           "untradable": "alımları kopyalanamıyor (teklif / likidite yok)", "bot": "kopyalanamaz profil",
           # eski kayıtların etiketleri (roster_log'da görünebilir)
           "inactive": "pasif", "losing": "karnede tutarlı zararda", "small": "kopyalanabilir alımı az",
           "uncopyable": "alımları filtrede kalıyor", "swap": "yeni adaya yer açıldı (karnesi negatif)"}
SOURCE_GROUP = (("oto-ortak", "FOMO ortak"), ("oto-öncü", "öncü (zincir)"), ("oto-birdeye", "Birdeye"),
                ("oto-gt", "GeckoTerminal"),
                ("oto-", "FOMO liderlik"), ("liderlik", "FOMO liderlik"))
LEADER_SCHEMA = """
CREATE TABLE IF NOT EXISTS trader_followers (wallet TEXT PRIMARY KEY, handle TEXT, followers INTEGER, ts REAL, src TEXT);
CREATE TABLE IF NOT EXISTS leader_hits (wallet TEXT, mint TEXT, ts REAL, symbol TEXT, buy_ts REAL, usd REAL,
    lead_sec REAL, PRIMARY KEY (wallet, mint));
"""
PERMANENT = {"bot", "losing"}      # bu nedenle çıkarılan cüzdan yeniden aday olmaz
MANUAL_SOURCES = {"panel", "manual"}
TG_LIMIT = 3900


# --------------------------------------------------------------------------- saf kurallar
def pool_room(db, cfg) -> int:
    return int(cfg.scout.pool_max) - len(db.traders())


def protected(t, cfg, now: float) -> bool:
    """Yeni / elle eklenenler otomatik çıkarılmaz."""
    sc = cfg.scout
    days = float(sc.manual_protect_days) if (t["source"] or "") in MANUAL_SOURCES else float(sc.protect_days)
    return now - float(t["added_ts"] or 0) < days * 86400


FIRST_LEGS_SQL = ("SELECT s.trader_id, COUNT(*) c, SUM(COALESCE(s.lag, 0) <= ?) ontime FROM signals s "
                  "WHERE s.side='buy' AND s.ts>=? AND NOT EXISTS (SELECT 1 FROM signals p WHERE p.trader_id=s.trader_id "
                  "AND p.mint=s.mint AND p.side='buy' AND p.id<s.id AND p.ts>=s.ts-86400) GROUP BY s.trader_id")


def first_legs(db, since: float, max_lag: float) -> dict:
    """trader -> (yeni token alımı sayısı, zamanında gelenler). Laboratuvar ve beyin yalnız bunlardan öğrenir."""
    return {r["trader_id"]: (r["c"], r["ontime"] or 0) for r in db.q(FIRST_LEGS_SQL, (max_lag, since))}


def brain_board(db, cfg, now: float | None = None) -> dict:
    """Trader karnesi: {trader_id: {legs, legs_day, ontime, lab, rate, n, mean, score, exp_n, exp_pnl, days}}."""
    now = now or time.time()
    sc = cfg.scout
    since = max(float(db.get_meta("brain_since") or 0), now - float(sc.board_days) * 86400)
    db.db.executescript(brainmod.SCHEMA)
    comp = {r["arm"]: (r["v"] or 0) / r["d"] for r in db.q(
        "SELECT a.arm, COUNT(*) d, SUM(a.ret IS NOT NULL) v FROM lab_arms a JOIN positions p ON p.id=a.pid "
        "WHERE a.done=1 AND p.book='lab' AND p.opened_ts>=? GROUP BY a.arm", (since,)) if r["d"]}
    robust = {a for a, x in comp.items() if x >= brainmod.EXP_MIN_COMPLETE}
    per: dict = {}
    for r in db.q("SELECT p.id pid, p.trader_id tid, a.arm, a.ret FROM lab_arms a JOIN positions p ON p.id=a.pid "
                  "WHERE p.book='lab' AND a.done=1 AND a.ret IS NOT NULL AND p.opened_ts>=?", (since,)):
        if r["arm"] in robust:
            per.setdefault(r["tid"], {}).setdefault(r["pid"], []).append(min(brainmod.EXP_CAP, r["ret"]))
    lab = {r["trader_id"]: r["c"] for r in db.q(
        "SELECT trader_id, COUNT(*) c FROM positions WHERE book='lab' AND opened_ts>=? GROUP BY trader_id", (since,))}
    legs = first_legs(db, since, float(cfg.trade.max_entry_delay_sec))
    exp = {r["trader_id"]: (r["n"], r["pnl"] or 0.0) for r in db.q(
        "SELECT trader_id, COUNT(*) n, SUM(pnl_sol) pnl FROM positions WHERE book='live' AND status='closed' AND "
        "(policy LIKE 'exp:%' OR policy LIKE 'arm:%' OR policy LIKE 'prv:%') AND opened_ts>=? GROUP BY trader_id", (since,))}
    k = float(sc.board_k)
    out = {}
    for t in db.traders():
        tid = t["id"]
        vals = [sum(v) / len(v) for v in (per.get(tid) or {}).values()]
        n = len(vals)
        mean = sum(vals) / n if n else None
        c, ontime = legs.get(tid, (0, 0))
        days = max(0.25, (now - max(since, float(t["added_ts"] or 0))) / 86400)
        out[tid] = {"legs": c, "legs_day": c / days, "ontime": ontime, "lab": lab.get(tid, 0),
                    "rate": (lab.get(tid, 0) / ontime) if ontime else None, "n": n, "mean": mean,
                    "score": (mean * n / (n + k)) if n else None, "exp_n": exp.get(tid, (0, 0))[0],
                    "exp_pnl": exp.get(tid, (0, 0.0))[1], "days": days}
    return out


def _covered(db, now: float, days: float) -> bool:
    """Bot son `days` günün saatlerinin en az %70'inde sinyal gördü mü (bilgisayar kapalıyken kimse boşta sayılmaz)."""
    h = db.one("SELECT COUNT(DISTINCT CAST(ts / 3600 AS INTEGER)) h FROM signals WHERE ts>=?", (now - days * 86400,))["h"]
    return h >= 0.7 * days * 24


def own_board(db) -> dict:
    """Kopya sistemi (v7) karnesi: trader'ın KENDİ işlemlerinden puan (kopya.py, kopya_score) {tid: {n, roi, ...}}."""
    try:
        return {r["trader_id"]: dict(r) for r in db.q("SELECT * FROM kopya_score")}
    except Exception:  # noqa: BLE001  (tablo yok: kopya hiç çalışmadı)
        return {}


def own_label(cfg) -> str:
    """kopya_score'un kaynağı: copy.select 'lab' = bizim lab kopyamız, değilse trader'ın kendi işlemleri."""
    try:
        return "lab kopyamız" if str(cfg.copy.select) == "lab" else "kendi işlemleri"
    except AttributeError:
        return "kendi işlemleri"


def copy_on(cfg) -> bool:
    try:
        return bool(cfg.copy.enabled)
    except AttributeError:
        return False


def removal_candidates(db, cfg, now: float | None = None) -> list[dict]:
    """Bakımda çıkarılacaklar: [{id, handle, code, reason}] (bir trader bir kez, ilk eşleşen kural)."""
    now = now or time.time()
    sc, pc = cfg.scout, cfg.profile
    by_id = {t["id"]: t for t in db.traders()}
    board = brain_board(db, cfg, now)
    out: dict[int, dict] = {}

    own = own_board(db) if copy_on(cfg) else None

    def good(tid) -> bool:
        if own is not None:   # v7: kendi işlemlerinde kârlı olan bot/kopyalanamaz diye çıkarılmaz
            o = own.get(tid) or {}
            return (o.get("n") or 0) >= int(sc.guard_min_n) and (o.get("roi") or 0) > 0
        b = board.get(tid) or {}
        return (b.get("n") or 0) >= int(sc.guard_min_n) and (b.get("score") or 0) > 0

    proven = proven_ids(db)

    def put(tid, code, reason):
        t = by_id.get(tid)
        if t is None or tid in out or protected(t, cfg, now) or tid in proven:
            return
        if code in ("bot", "untradable") and good(tid):
            return
        out[tid] = {"id": tid, "handle": t["handle"] or short(t["wallet"]), "code": code, "reason": reason}

    idle_d = float(sc.idle_days)
    if idle_d > 0 and _covered(db, now, idle_d):
        recent = first_legs(db, now - idle_d * 86400, float(cfg.trade.max_entry_delay_sec))
        for tid in by_id:
            if not recent.get(tid, (0, 0))[0]:
                put(tid, "idle", f"{idle_d:g} gündür yeni token alımı yok")
    if own is not None and str(getattr(cfg.copy, "select", "own")) == "lab":
        # yavaş: lab seçimi pencerede lab_min_n sonuç ister; bu hızın altında yeni token alan hiç onaylanamaz
        need = int(cfg.copy.lab_min_n) / max(float(cfg.copy.window_days), 1.0)
        sd = float(getattr(sc, "slow_days", 0) or 0)
        if sd > 0 and _covered(db, now, sd):
            legs = first_legs(db, now - sd * 86400, float(cfg.trade.max_entry_delay_sec))
            for tid in by_id:
                n = legs.get(tid, (0, 0))[1]
                if n / sd < need:
                    put(tid, "slow", f"son {sd:g} günde {n} yeni token (laboratuvar {float(cfg.copy.window_days):g} günde "
                                     f"{int(cfg.copy.lab_min_n)} sonuç toplayamaz; günde ≥{need:.1f} gerekir)")
    if own is not None:   # v7: zayıf = KENDİ işlemlerinde (son copy.window_days gün) zararda
        for tid, o in own.items():
            if (o.get("n") or 0) >= int(sc.weak_min_n) and o.get("roi") is not None and o["roi"] <= float(sc.weak_score):
                put(tid, "weak", f"{own_label(cfg)}: {o['n']} işlem, işlem başı {o['roi'] * 100:+.0f}%")
    else:
        for tid, b in board.items():
            if b["n"] >= int(sc.weak_min_n) and b["score"] is not None and b["score"] <= float(sc.weak_score):
                put(tid, "weak", f"laboratuvarda {b['n']} sonuç, ort {b['mean'] * 100:+.1f}%, skor {b['score'] * 100:+.1f}%")
    for tid, b in board.items():
        if b["ontime"] >= int(sc.untradable_min) and b["rate"] is not None and b["rate"] < float(sc.untradable_rate):
            put(tid, "untradable", f"{b['ontime']} yeni alımın yalnız {b['lab']}'i laboratuvara girebildi")
    if pc.prune:
        for c in prof.prune_candidates(db, cfg):
            put(c["id"], "bot", f"{c['style']}: {'; '.join(c['reasons'][:2])}")
    return list(out.values())


def proven_ids(db) -> set:
    """Otomatik çıkarılmayanlar: beyinde kanıtlı ya da kopya kadrosunda onaylı (v7)."""
    out = set()
    for q in ("SELECT trader_id FROM trader_life WHERE state='proven'",
              "SELECT trader_id FROM kopya_life WHERE state='onayli'"):
        try:
            out |= {r["trader_id"] for r in db.q(q)}
        except Exception:  # noqa: BLE001  (tablo yok: o sistem hiç çalışmadı)
            pass
    return out


def source_group(src: str | None) -> str:
    s = (src or "").lower()
    for pre, name in SOURCE_GROUP:
        if s.startswith(pre):
            return name
    return "elle / liste"


def source_stats(db, board: dict, life: dict) -> dict:
    """Kaynak kalitesi: {grup: {n, proven, lab_n, mean}} - aktif havuz; mean = laboratuvar sonucu ağırlıklı ortalama."""
    out: dict = {}
    for t in db.traders():
        g = out.setdefault(source_group(t["source"]), {"n": 0, "proven": 0, "lab_n": 0, "_s": 0.0})
        g["n"] += 1
        if (life.get(t["id"]) or {}).get("state") == "proven":
            g["proven"] += 1
        b = board.get(t["id"]) or {}
        if b.get("n"):
            g["lab_n"] += b["n"]
            g["_s"] += b["n"] * b["mean"]
    for g in out.values():
        g["mean"] = g.pop("_s") / g["lab_n"] if g["lab_n"] else None
    return out


def swap_out(db, cfg, k: int, now: float | None = None) -> list[dict]:
    """Havuz dolu, yeni aday var: karnesi negatif en kötü k trader (korumalı / kanıtlı hariç)."""
    if k <= 0:
        return []
    now = now or time.time()
    sc = cfg.scout
    proven = proven_ids(db)
    rows = []
    if copy_on(cfg):   # v7: kendi işlemlerinde en çok zararda olanlar yer açar
        own = own_board(db)
        for t in db.traders():
            o = own.get(t["id"]) or {}
            if t["id"] in proven or protected(t, cfg, now):
                continue
            if (o.get("n") or 0) >= int(sc.swap_min_n) and o.get("roi") is not None and o["roi"] < 0:
                rows.append((o["roi"], t, o))
        rows.sort(key=lambda r: r[0])
        return [{"id": t["id"], "handle": t["handle"] or short(t["wallet"]), "code": "swap",
                 "reason": f"{own_label(cfg)}: {o['n']} işlem, işlem başı {o['roi'] * 100:+.0f}%"} for _, t, o in rows[:k]]
    board = brain_board(db, cfg, now)
    for t in db.traders():
        b = board.get(t["id"]) or {}
        if t["id"] in proven or protected(t, cfg, now):
            continue
        if (b.get("n") or 0) >= int(sc.swap_min_n) and b.get("score") is not None and b["score"] < 0:
            rows.append((b["score"], t, b))
    rows.sort(key=lambda r: r[0])
    return [{"id": t["id"], "handle": t["handle"] or short(t["wallet"]), "code": "swap",
             "reason": f"{b['n']} sonuç, ort {b['mean'] * 100:+.1f}%, skor {b['score'] * 100:+.1f}%"} for _, t, b in rows[:k]]


# ------------------------------------------------------------------ öncü cüzdanlar (zincirden)
def leader_tokens(db, cfg, now: float | None = None) -> list[dict]:
    """Laboratuvar kazananları + bizim ilk alım sinyalimiz (imza, an): öncüler bu imzadan geriye okunur."""
    now = now or time.time()
    sc = cfg.scout
    done = queried_tokens(db, "scout_leader_tokens")
    out = []
    for r in db.q("SELECT mint, MAX(symbol) symbol, MAX(max_ratio) m FROM positions WHERE book='lab' AND opened_ts>=? "
                  "GROUP BY mint HAVING m>=? ORDER BY m DESC", (now - float(sc.leader_hours) * 3600, float(sc.winner_mult))):
        if now - done.get(r["mint"], 0) < float(sc.holder_requery_days) * 86400:
            continue
        s = db.one("SELECT uid, ts FROM signals WHERE mint=? AND side='buy' AND uid LIKE 'sol:%' ORDER BY ts LIMIT 1",
                   (r["mint"],))
        if not s:
            continue
        parts = str(s["uid"]).split(":")
        if len(parts) < 3:
            continue
        out.append({"mint": r["mint"], "symbol": r["symbol"], "m": r["m"], "sig": parts[1], "ts": float(s["ts"])})
    return out


def leader_candidates(db, cfg, skip: set, now: float | None = None) -> list[dict]:
    """≥leader_min_hits farklı kazananda öncü olan cüzdanlar (son board_days gün)."""
    now = now or time.time()
    sc = cfg.scout
    db.db.executescript(LEADER_SCHEMA)
    out = []
    for r in db.q("SELECT wallet, COUNT(DISTINCT mint) hits, GROUP_CONCAT(symbol, ', ') syms, AVG(lead_sec) lead, "
                  "SUM(usd) usd FROM leader_hits WHERE ts>=? GROUP BY wallet HAVING hits>=? ORDER BY hits DESC, usd DESC",
                  (now - float(sc.board_days) * 86400, int(sc.leader_min_hits))):
        if r["wallet"] in skip:
            continue
        out.append({"handle": short(r["wallet"]), "wallet": r["wallet"], "hits": r["hits"], "pnl": 0.0,
                    "tokens": (r["syms"] or "").split(", "), "lead": r["lead"]})
    return out


def birdeye_items(j) -> list[dict]:
    """Birdeye top_traders cevabı -> [{wallet, tags}] (alan adlarına toleranslı; bot etiketliler elenir)."""
    data = (j or {}).get("data") if isinstance(j, dict) else None
    items = (data or {}).get("items") if isinstance(data, dict) else data
    out = []
    for it in items or []:
        if not isinstance(it, dict):
            continue
        w = it.get("owner") or it.get("address") or it.get("wallet")
        tags = [str(x).lower() for x in (it.get("tags") or [])]
        if not w or any("bot" in x or "sniper" in x or "arbitrage" in x for x in tags):
            continue
        out.append({"wallet": w, "tags": tags})
    return out


GT_API = "https://api.geckoterminal.com/api/v2/networks/solana"
GT_GAP = 5.0       # GT istekleri arası sn (Etre Lab 1 mum arşivi ~2,4 sn aralıkla aynı ücretsiz sınırı paylaşır)
# işlemi gönderen ama trader olmayan adresler: FOMO'nun aktarıcısı (FOMO kullanıcılarının işlemlerini imzalar)
GT_IGNORE = {"AgmLJBMDCqWynYnQiPCuj9ewsNNsBJXyzoUhD9LJzN51"}


def gt_items(j) -> list[dict]:
    """GeckoTerminal işlem listesi -> [{wallet, side, usd, ts}] (bozuk satırlar atlanır)."""
    out = []
    data = j.get("data") if isinstance(j, dict) else None
    for d in data or []:
        a = (d or {}).get("attributes") or {}
        try:
            out.append({"wallet": a["tx_from_address"], "side": a["kind"], "usd": float(a.get("volume_in_usd") or 0)})
        except (KeyError, TypeError, ValueError):
            continue
    return out


def gt_candidates(pools: list[tuple[str, list[dict]]], cfg, skip: set) -> list[dict]:
    """Saf kural: her havuzda en az gt_min_usd alan, gt_max_trades'ten az işlem yapan (bot değil) cüzdanlar.
    Sıra: kaç havuzda göründüğü, sonra gözlenen (satış - alış) $. Kâr şartı burada yok: ön eleme (zincir geçmişi) ve
    kopya onayı (kendi işlemleri) zaten ayrı."""
    sc = cfg.scout
    agg: dict = {}
    for sym, items in pools:
        per: dict = {}
        for it in items:
            w = it["wallet"]
            if not w or w in skip or w in GT_IGNORE:
                continue
            x = per.setdefault(w, {"buy": 0.0, "sell": 0.0, "n": 0})
            x["n"] += 1
            x["buy" if it["side"] == "buy" else "sell"] += it["usd"]
        for w, x in per.items():
            if x["n"] > int(sc.gt_max_trades) or x["buy"] < float(sc.gt_min_usd):
                continue
            c = agg.setdefault(w, {"handle": short(w), "wallet": w, "hits": 0, "pnl": 0.0, "tokens": []})
            c["hits"] += 1
            c["pnl"] += x["sell"] - x["buy"]
            c["tokens"].append(sym)
    return sorted(agg.values(), key=lambda c: (-c["hits"], -c["pnl"]))


def excluded_wallets(db, cfg, now: float | None = None, own: str | None = None) -> set:
    """Aday sayılmayacak cüzdanlar: havuzdakiler + kalıcı çıkarılanlar + yakında çıkarılanlar (+ botun kendi cüzdanı)."""
    now = now or time.time()
    keep_out = set()
    for r in db.q("SELECT wallet, active, removed_ts, removed_code FROM traders"):
        if r["active"] or not r["removed_ts"] or (r["removed_code"] or "") in PERMANENT \
                or now - r["removed_ts"] < float(cfg.scout.readd_days) * 86400:
            keep_out.add(r["wallet"])
    if own:
        keep_out.add(own)
    return keep_out


def accept(p: dict, cfg, now: float | None = None) -> tuple[bool, str]:
    """Ön eleme kararı: sadece kopyalamayı fiziksel olarak imkânsız kılan yapı (bot, hızlı al-sat) ve hacim. Küçük /
    yeni token, kendi PF gibi yumuşak şartlar yok: beyin her durumu (alım büyüklüğü x token yaşı) ayrı öğrenir."""
    sc = cfg.scout
    now = now or time.time()
    if p["verdict"] == "thin":
        return False, prof.VERDICT_TR["thin"]
    if p.get("style") in ("bot", "scalp"):
        return False, prof.STYLE_TR.get(p["style"], p["style"])
    if (p.get("buys_per_day") or 0) < float(sc.accept_buys_day):
        return False, "az alım yapıyor"
    if (p.get("mints") or 0) < int(sc.accept_min_mints):
        return False, "az çeşit token"
    nt = float(getattr(sc, "accept_new_tokens_day", 0) or 0)
    if nt > 0 and p.get("span_days") and (p.get("mints") or 0) / max(float(p["span_days"]), 0.25) < nt:
        return False, "az yeni token alıyor (laboratuvar ölçemez)"
    if p.get("last_buy_ts") and now - p["last_buy_ts"] > float(sc.idle_days) * 86400:
        return False, "son günlerde Solana alımı yok"
    return True, ""


def winner_tokens(db, cfg, now: float | None = None) -> list[dict]:
    """Kazanan token'lar: son winner_hours saatte takip ettiklerimizin aldığı ve değeri en az winner_mult kat olan
    token'lar; önce en çok trader'ımızın aldığı (FOMO'da popüler = çok FOMO sahibi)."""
    now = now or time.time()
    sc = cfg.scout
    done = queried_tokens(db)
    rows = db.q("SELECT mint, MAX(symbol) symbol, MAX(max_ratio) m, COUNT(DISTINCT trader_id) t FROM positions WHERE "
                "opened_ts>=? AND book IN ('live','lab','archive_shadow','shadow') GROUP BY mint HAVING m>=? "
                "ORDER BY t DESC, m DESC", (now - float(sc.winner_hours) * 3600, float(sc.winner_mult)))
    keep = float(sc.holder_requery_days) * 86400
    return [dict(r) for r in rows if now - done.get(r["mint"], 0) >= keep]


def queried_tokens(db, key: str = "scout_holder_tokens") -> dict:
    try:
        return {k: float(v) for k, v in json.loads(db.get_meta(key) or "{}").items()}
    except (ValueError, TypeError, AttributeError):
        return {}


def mark_queried(db, mint: str, now: float | None = None, key: str = "scout_holder_tokens"):
    now = now or time.time()
    d = {k: v for k, v in queried_tokens(db, key).items() if now - v < 30 * 86400}
    d[mint] = now
    db.set_meta(key, json.dumps(d))


def holder_candidates(holders_by_token: list[tuple[dict, list[dict]]], cfg, skip: set) -> list[dict]:
    """Kazanan token sahiplerinden aday: Solana cüzdanı var, geliştirici değil, en az holder_min_cost_usd ile girmiş
    ve o token'da kârda. Birden çok kazananda görünen önce (hits), sonra toplam kâr."""
    min_cost = float(cfg.scout.holder_min_cost_usd)
    out: dict[str, dict] = {}
    for tok, holders in holders_by_token:
        for h in holders:
            w = ((h.get("wallet") or {}).get("solana") or "").strip()
            if not w or w in skip or h.get("isDev"):
                continue
            if float(h.get("costBasisUsd") or 0) < min_cost or float(h.get("pnlUsd") or 0) <= 0:
                continue
            c = out.setdefault(w, {"handle": h.get("handle") or short(w), "wallet": w, "hits": 0, "pnl": 0.0,
                                   "tokens": []})
            c["hits"] += 1
            c["pnl"] += float(h.get("pnlUsd") or 0)
            c["tokens"].append(tok.get("symbol") or short(tok["mint"]))
    return sorted(out.values(), key=lambda c: (-c["hits"], -c["pnl"]))


def remove(db, tid: int, code: str, reason: str, now: float | None = None):
    """Takipten çıkar (geri alınabilir): not, neden kodu ve roster_log kaydı."""
    t = db.trader(tid)
    db.x("UPDATE traders SET active=0, note=?, removed_ts=?, removed_code=? WHERE id=?",
         (f"otomatik çıkarıldı ({CODE_TR.get(code, code)}): {reason}", now or time.time(), code, tid))
    db.x("INSERT INTO roster_log(ts, trader_id, old, new, reason) VALUES (?,?,?,?,?)",
         (now or time.time(), tid, t["tier"] if t else "bench", "çıkarıldı", f"{CODE_TR.get(code, code)}: {reason}"))


def add(db, handle: str, wallet: str, source: str, why: str, now: float | None = None) -> int:
    """Havuza ekle; daha önce çıkarılmış cüzdansa yeniden etkinleştir."""
    now = now or time.time()
    old = db.trader_by_wallet(wallet)
    if old:
        db.x("UPDATE traders SET active=1, tier='bench', source=?, added_ts=?, note=NULL, removed_ts=NULL, "
             "removed_code=NULL, handle=COALESCE(?, handle) WHERE id=?", (source, now, handle, old["id"]))
        tid = old["id"]
    else:
        tid = db.add_trader(handle, wallet, source=source)
    db.x("INSERT INTO roster_log(ts, trader_id, old, new, reason) VALUES (?,?,?,?,?)",
         (now, tid, "yok", "gözlem", why))
    return tid


def report_text(rep: dict, cfg) -> str:
    """Tek Telegram mesajı (14 Ekim, sade: 2-3 satır; tüm dış metinler kaçışlı). Ayrıntı panelde (Havuz sekmesi)."""
    e = html.escape
    n_max = min(6, int(cfg.scout.report_max_names))
    dry = " · deneme" if rep.get("dry") else ""
    added, rem = rep.get("added") or [], rep.get("removed") or []
    head = f"<b>Havuz güncellendi</b> · +{len(added)} / −{len(rem)}{dry}"
    if rep.get("screened") is not None:
        head += f" · {rep['screened']} cüzdan incelendi"
    L = [head]
    if added:
        L.append("Eklenen: " + ", ".join(e(a["handle"]) for a in added[:n_max]) + ("…" if len(added) > n_max else ""))
    if rem:
        by = Counter(CODE_TR.get(r["code"], r["code"]) for r in rem)
        L.append("Çıkarılan: " + ", ".join(f"{e(k)} {v}" for k, v in by.most_common(4)))
    if rep.get("error"):
        L.append(f"<b>Hata</b>: {e(rep['error'])[:200]}")
    return "\n".join(L)

def store_followers(db, lb: list[dict], src: str, now: float | None = None) -> int:
    """12 Ekim akşam (kalabalık hipotezi): liderlik tablosu cevabındaki FOMO takipçi sayısını sakla (ek kredi yok).
    Ölçüm: python -m fomokiller.analysis --crowd (giriş farkı takipçi grubuna göre)."""
    now = now or time.time()
    rows = []
    for t in lb or []:
        w = (t.get("wallets") or {}).get("solana")
        f = t.get("followers")
        if w and isinstance(f, (int, float)) and not isinstance(f, bool):
            rows.append((w, t.get("handle"), int(f), now, src))
    if rows:
        db.db.executemany("INSERT OR REPLACE INTO trader_followers(wallet, handle, followers, ts, src) VALUES (?,?,?,?,?)",
                          rows)
        db.db.commit()
    return len(rows)


class Scout:
    def __init__(self, cfg, db, api, feed, screen_fn, notify, sync_fn, own_fn, rpc=None, sol_usd_fn=None, http_get=None):
        self.cfg, self.db, self.api, self.feed = cfg, db, api, feed
        self.screen_fn, self.notify, self.sync_fn, self.own_fn = screen_fn, notify, sync_fn, own_fn
        self.rpc, self.sol_usd_fn, self.http_get = rpc, sol_usd_fn, http_get
        self.db.db.executescript(LEADER_SCHEMA)
        self.running = False
        self.last: dict | None = None

    def _due(self, key: str, hours: float) -> bool:
        return time.time() - float(self.db.get_meta(key) or 0) >= hours * 3600

    def maintain(self, rep: dict, dry: bool = False, cands: list | None = None):
        rep.setdefault("removed", [])
        for c in (cands if cands is not None else removal_candidates(self.db, self.cfg)):
            if not dry:
                remove(self.db, c["id"], c["code"], c["reason"])
            rep["removed"].append(c)

    async def research(self, rep: dict, dry: bool = False):
        sc, pc = self.cfg.scout, self.cfg.profile
        wins = [str(w) for w in (sc.lb_windows or ["7d", "30d"])]
        last = self.db.get_meta("scout_lb_window")
        win = wins[(wins.index(last) + 1) % len(wins)] if last in wins else wins[0]
        rep.update(window=win, screened=0, candidates=0, passed=[], rejected=[], added=rep.get("added", []))
        lb = await self.api.leaderboard(win, 150)
        if not dry:
            self.db.set_meta("scout_lb_window", win)
            store_followers(self.db, lb, f"liderlik-{win}")
        act = {h.lower(): n for h, n, _ in self.feed.solana_activity(24)} if self.feed else {}
        skip = excluded_wallets(self.db, self.cfg, own=self.own_fn())
        cands, seen = [], set()
        for c in await self._holder_candidates(rep, skip, dry):   # 1) kazanan token ortakları (öncelikli)
            seen.add(c["wallet"])
            cands.append({"handle": c["handle"], "wallet": c["wallet"], "pnl": c["pnl"],
                          "act": act.get((c["handle"] or "").lower(), 0), "src": "ortak", "hits": c["hits"],
                          "why": f"kazanan token ortağı ({', '.join(c['tokens'][:3])})"})
        extra = []                                                     # 1b) öncüler (zincir) + Birdeye
        try:
            for c in await self._leader_candidates(rep, skip, dry):
                if c["wallet"] not in seen:
                    seen.add(c["wallet"])
                    extra.append({**c, "act": 0, "src": "öncü", "why": f"{c['hits']} kazananda erken alıcı "
                                  f"({', '.join(c['tokens'][:3])}; trader'ımızdan ort {float(c['lead'] or 0) / 60:.0f} dk önce)"})
        except Exception as e:  # noqa: BLE001
            rep["leader_note"] = f"hata: {str(e)[:80]}"
            log.exception("öncü taraması hatası")
        try:
            for c in await self._gt_candidates(rep, skip):
                if c["wallet"] not in seen:
                    seen.add(c["wallet"])
                    extra.append({**c, "act": 0, "src": "gt", "why": f"GeckoTerminal: {c['hits']} öne çıkan havuzda alıcı "
                                  f"({', '.join(c['tokens'][:3])})"})
        except Exception as e:  # noqa: BLE001
            rep["gt_note"] = f"hata: {str(e)[:80]}"
            log.exception("GeckoTerminal taraması hatası")
        try:
            for c in await self._birdeye_candidates(rep, skip, dry):
                if c["wallet"] not in seen:
                    seen.add(c["wallet"])
                    extra.append({**c, "act": 0, "src": "birdeye", "why": f"Birdeye en iyi trader ({', '.join(c['tokens'][:3])})"})
        except Exception as e:  # noqa: BLE001
            rep["birdeye_note"] = f"hata: {str(e)[:80]}"
        # 16 Ekim: GT adayları önce (lab'de en iyi kaynak), sonra ortak/öncü/Birdeye karışık, liderlik tablosu en sonda
        gt_first = [x for x in extra if x.get("src") == "gt"]
        extra = [x for x in extra if x.get("src") != "gt"]
        cands = gt_first + [x for pair in zip(cands, extra) for x in pair] + cands[len(extra):] + extra[len(cands):]
        lbc = []                                                       # 2) liderlik tablosu
        for t in lb:
            w = (t.get("wallets") or {}).get("solana")
            if not w or w in skip or w in seen:
                continue
            seen.add(w)
            lbc.append({"handle": t.get("handle") or short(w), "wallet": w, "pnl": t.get("pnlUsd") or 0,
                        "act": act.get((t.get("handle") or "").lower(), 0), "src": f"liderlik-{win}", "hits": 0,
                        "why": f"liderlik {win}"})
        lbc.sort(key=lambda c: (-c["act"], -c["pnl"]))
        cands = cands + lbc
        rep["credits"] = self.api.credits_left
        rep["candidates"] = len(cands)
        n_screen = 0
        for c in cands:
            p = prof.screened(self.db, c["wallet"], float(pc.rescreen_days))
            if p is None:
                if n_screen >= int(sc.screen_per_run):
                    break
                n_screen += 1
                try:
                    p = await self.screen_fn(c["wallet"], c["src"], c["handle"])
                except Exception as e:  # noqa: BLE001
                    rep["rejected"].append("tarama hatası")
                    log.info("ön eleme hatası %s: %s", c["handle"], e)
                    continue
            ok, why = accept(p, self.cfg)
            if ok:
                rep["passed"].append({**c, "verdict": p["verdict"], "line": f"{c['why']} · "
                                      + (f"Solana'da 24 sa {c['act']} işlem · " if c["act"] else "")
                                      + prof.summary_line(p),
                                      "rank": (-(p.get("buys_per_day") or 0), -c["hits"], -c["act"])})
            else:
                rep["rejected"].append(why)
        rep["screened"] = n_screen
        passed = sorted(rep["passed"], key=lambda c: c["rank"])[:int(sc.add_per_run)]
        room = pool_room(self.db, self.cfg) + (len(rep.get("removed") or []) if dry else 0)
        if len(passed) > max(room, 0) and int(sc.swap_per_run) > 0:   # havuz dolu: en kötü negatifleri değiştir
            # havuz sınırın üstündeyse fazlalık da kapanır (yoksa çıkarılanın yeri kimseye gitmez)
            for c in swap_out(self.db, self.cfg, min(int(sc.swap_per_run) + max(0, -room), len(passed) - room)):
                if not dry:
                    remove(self.db, c["id"], c["code"], c["reason"])
                rep.setdefault("removed", []).append(c)
                room += 1
        if len(passed) > max(room, 0):
            rep["note"] = f"Havuz dolu: uygun {len(passed) - max(room, 0)} aday eklenemedi (scout.pool_max {int(sc.pool_max)})."
        for c in passed[:max(room, 0)]:
            if not dry:
                add(self.db, c["handle"], c["wallet"], {"ortak": "oto-ortak", "öncü": "oto-öncü",
                                                        "birdeye": "oto-birdeye", "gt": "oto-gt"}.get(c["src"], f"oto-{win}"),
                    f"kadro yöneticisi: {c['line']}")
            rep["added"].append({"handle": c["handle"], "line": c["line"]})

    async def _holder_candidates(self, rep: dict, skip: set, dry: bool) -> list[dict]:
        sc = self.cfg.scout
        rep.update(holder_tokens=0, holder_syms=[], holder_cands=0)
        n_tok = int(sc.holder_tokens or 0)
        if n_tok <= 0:
            return []
        left = self.api.credits_left
        if left is not None and left < float(sc.min_credits):
            rep["holder_note"] = f"FOMO kredisi az ({left:,}), atlandı"
            return []
        got = []
        for tok in winner_tokens(self.db, self.cfg)[:n_tok]:
            try:
                hs = await self.api.holders(tok["mint"])
            except Exception as e:  # noqa: BLE001
                log.info("token sahipleri okunamadı %s: %s", tok["symbol"], e)
                continue
            if not dry:
                mark_queried(self.db, tok["mint"])
            got.append((tok, hs))
            rep["holder_syms"].append(f"{tok['symbol'] or short(tok['mint'])} {tok['m']:.1f}x")
        rep["holder_tokens"] = len(got)
        out = holder_candidates(got, self.cfg, skip)
        rep["holder_cands"] = len(out)
        return out

    async def _leader_candidates(self, rep: dict, skip: set, dry: bool) -> list[dict]:
        """Kazanan token'larda trader'ımızdan önce alanları zincirden oku (RPC bütçeli), leader_hits'e yaz, aday döndür."""
        sc = self.cfg.scout
        rep.update(leader_tokens=0, leader_tx=0, leader_hits=0, leader_cands=0)
        if not self.rpc or int(sc.leader_tokens or 0) <= 0:
            return []
        budget = int(sc.leader_rpc_per_run)
        sol_usd = (await self.sol_usd_fn()) if self.sol_usd_fn else None
        mine = {t["wallet"] for t in self.db.q("SELECT wallet FROM traders")}
        for tok in leader_tokens(self.db, self.cfg)[:int(sc.leader_tokens)]:
            if budget <= 1:
                rep["leader_note"] = "RPC bütçesi doldu"
                break
            budget -= 1
            sigs = await self.rpc.call("getSignaturesForAddress", [tok["mint"], {"limit": 1000, "before": tok["sig"]}],
                                       bg=True) or []
            lo = tok["ts"] - float(sc.lead_window_min) * 60
            win = [s for s in sigs if not s.get("err") and lo <= float(s.get("blockTime") or 0) < tok["ts"]]
            win = win[:min(int(sc.leader_max_tx), budget)]
            budget -= len(win)
            rep["leader_tokens"] += 1
            if not dry:
                mark_queried(self.db, tok["mint"], key="scout_leader_tokens")
            for s in win:
                tx = await get_tx_bg(self.rpc, s["signature"])
                rep["leader_tx"] += 1
                if not tx:
                    continue
                keys = ((tx.get("transaction") or {}).get("message") or {}).get("accountKeys") or []
                for w in [k.get("pubkey") for k in keys if isinstance(k, dict) and k.get("signer")][:2]:
                    if not w or w in mine:
                        continue
                    p = parse_swap(tx, w)
                    if not p or p["side"] != "buy" or p["mint"] != tok["mint"]:
                        continue
                    usd = swap_usd(p, sol_usd) or 0
                    if usd < float(sc.leader_min_usd):
                        continue
                    bt = float(p["ts"] or s.get("blockTime") or 0)
                    if tok["ts"] - bt < float(sc.leader_min_lead_sec):
                        continue   # trader'ımızla aynı anda alan = onu kopyalayan bot, öncü değil
                    if not dry:
                        self.db.x("INSERT OR IGNORE INTO leader_hits(wallet, mint, ts, symbol, buy_ts, usd, lead_sec) "
                                  "VALUES (?,?,?,?,?,?,?)", (w, tok["mint"], time.time(), tok["symbol"], bt, usd, tok["ts"] - bt))
                    rep["leader_hits"] += 1
                    break
        out = leader_candidates(self.db, self.cfg, skip)
        rep["leader_cands"] = len(out)
        return out

    async def _gt_candidates(self, rep: dict, skip: set) -> list[dict]:
        """GeckoTerminal: öne çıkan Solana havuzlarının son işlemlerinden aday cüzdanlar (FOMO dışı kaynak)."""
        sc = self.cfg.scout
        n = int(getattr(sc, "gt_pools", 0) or 0)
        if n <= 0 or not self.http_get:
            return []
        hdr = {"accept": "application/json"}
        # 16 Ekim (kullanıcı: "lab kadrosunu genişlet"): GT kaynağı lab'de en iyi sonuç veren kaynak (son 3 gün, aynı
        # dönemde havuzda olanlar: GT medyan -6,3 / FOMO ortak -18,7) -> tek liste yerine birkaç pencere + hacim sırası.
        lists = [("trending_pools", {"page": 1}), ("trending_pools", {"page": 1, "duration": "1h"}),
                 ("trending_pools", {"page": 1, "duration": "6h"}), ("trending_pools", {"page": 2}),
                 ("pools", {"page": 1, "sort": "h24_tx_count_desc"})][:max(1, int(getattr(sc, "gt_lists", 5) or 1))]
        pools, seen_pool = [], set()
        for i, (path, params) in enumerate(lists):
            if i:
                await asyncio.sleep(GT_GAP)
            j = await self.http_get(f"{GT_API}/{path}", params, hdr)
            if isinstance(j, dict) and j.get("success") is False and "429" in str(j.get("message")):
                await asyncio.sleep(30)
                j = await self.http_get(f"{GT_API}/{path}", params, hdr)
            if isinstance(j, dict) and j.get("success") is False:
                rep["gt_note"] = str(j.get("message") or "erişim yok")[:80]
                continue
            for d in (j or {}).get("data") or []:
                a = (d or {}).get("attributes") or {}
                try:
                    if a["address"] not in seen_pool and float(a.get("reserve_in_usd") or 0) >= float(sc.gt_min_liq_usd):
                        seen_pool.add(a["address"])
                        pools.append((a["address"], str(a.get("name") or "?").split(" / ")[0]))
                except (TypeError, ValueError, KeyError):
                    continue
        got = []
        for addr, sym in pools[:n]:
            await asyncio.sleep(GT_GAP)   # ücretsiz sınır ~30 istek/dk; Etre mum arşivi de GT kullanıyor -> geniş aralık
            t = await self.http_get(f"{GT_API}/pools/{addr}/trades", {"trade_volume_in_usd_greater_than": 100}, hdr)
            if isinstance(t, dict) and t.get("success") is False and "429" in str(t.get("message")):
                await asyncio.sleep(30)    # 16 Ekim: ücretsiz sınır (Etre mum arşiviyle paylaşılıyor) -> bekle, bir kez daha dene
                t = await self.http_get(f"{GT_API}/pools/{addr}/trades", {"trade_volume_in_usd_greater_than": 100}, hdr)
            if isinstance(t, dict) and t.get("success") is False:
                rep["gt_note"] = str(t.get("message") or "erişim yok")[:80]
                continue
            got.append((sym, gt_items(t)))
        out = gt_candidates(got, self.cfg, skip)
        rep.update(gt_pools=len(got), gt_cands=len(out))
        return out

    async def _birdeye_candidates(self, rep: dict, skip: set, dry: bool) -> list[dict]:
        sc = self.cfg.scout
        key = str(getattr(self.cfg.keys, "birdeye_api_key", "") or "").strip()
        if not key or int(sc.birdeye_tokens or 0) <= 0 or not self.http_get:
            return []
        rep.update(birdeye_tokens=0, birdeye_cands=0)
        done = queried_tokens(self.db, "scout_birdeye_tokens")
        toks = [t for t in winner_tokens(self.db, self.cfg) if time.time() - done.get(t["mint"], 0) >=
                float(sc.holder_requery_days) * 86400][:int(sc.birdeye_tokens)]
        found: dict = {}
        for tok in toks:
            j = await self.http_get("https://public-api.birdeye.so/defi/v2/tokens/top_traders",
                                    {"address": tok["mint"], "time_frame": "24h", "sort_by": "volume",
                                     "sort_type": "desc", "offset": 0, "limit": 10},
                                    {"X-API-KEY": key, "x-chain": "solana", "accept": "application/json"})
            if isinstance(j, dict) and j.get("success") is False:
                rep["birdeye_note"] = str(j.get("message") or "erişim yok")[:80]
                break
            rep["birdeye_tokens"] += 1
            if not dry:
                mark_queried(self.db, tok["mint"], key="scout_birdeye_tokens")
            for it in birdeye_items(j):
                if it["wallet"] in skip:
                    continue
                c = found.setdefault(it["wallet"], {"handle": short(it["wallet"]), "wallet": it["wallet"], "hits": 0,
                                                    "pnl": 0.0, "tokens": []})
                c["hits"] += 1
                c["tokens"].append(tok.get("symbol") or short(tok["mint"]))
        out = sorted(found.values(), key=lambda c: -c["hits"])
        rep["birdeye_cands"] = len(out)
        return out

    async def run(self, why: str = "zamanlı", force: bool = False, dry: bool | None = None) -> dict:
        """Bir döngü: zamanı gelen bakım ve araştırma; değişiklik varsa tek Telegram mesajı."""
        if self.running:
            return {"error": "zaten çalışıyor"}
        sc = self.cfg.scout
        dry = bool(sc.dry_run) if dry is None else dry
        self.running = True
        rep: dict = {"ts": time.time(), "why": why, "dry": dry, "removed": [], "added": []}
        try:
            if force or self._due("last_scout_maintain", float(sc.maintain_hours)):
                def _rc():               # 15 Ekim: ağır tarama kendi bağlantısıyla iş parçacığında (döngü kilitlenmesin)
                    with self.db.thread_conn():
                        return removal_candidates(self.db, self.cfg)
                self.maintain(rep, dry, await asyncio.to_thread(_rc))
                if not dry:
                    self.db.set_meta("last_scout_maintain", time.time())
            research = force or self._due("last_scout_research", float(sc.research_hours))
            if research and (sc.auto_research or force):
                if not dry:
                    self.db.set_meta("last_scout_research", time.time())
                try:
                    await self.research(rep, dry)
                except Exception as e:  # noqa: BLE001
                    rep["error"] = f"araştırma yapılamadı: {str(e)[:150]}"
                    log.exception("kadro araştırması hatası")
            if not dry and (rep["removed"] or rep["added"]):
                self.sync_fn()
            rep["pool_after"] = len(self.db.traders())
            if rep["removed"] or rep["added"] or rep.get("screened") is not None or rep.get("error"):
                log.info("Kadro yöneticisi (%s%s): +%d −%d, %s incelendi", why, ", deneme" if dry else "",
                         len(rep["added"]), len(rep["removed"]), rep.get("screened", "-"))
                if self.cfg.notify.enabled and (rep["removed"] or rep["added"] or rep.get("screened") or rep.get("error")
                                                or why != "zamanlı"):
                    await self.notify(report_text(rep, self.cfg))
            self.last = rep
            return rep
        finally:
            self.running = False

    async def loop(self):
        await asyncio.sleep(900)
        while True:
            try:
                if self.cfg.scout.enabled:
                    await self.run()
            except Exception:  # noqa: BLE001
                log.exception("kadro yöneticisi hatası")
            await asyncio.sleep(900)
