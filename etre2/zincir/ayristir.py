"""Zincir işlemlerini ayrıştırma: trader alım/satımı, kendi dolumlarımız, alım-satım olmayan işlem süzgeci."""
from __future__ import annotations

import re

from . import ATA, TOKEN, TOKEN_2022, USDC, USDT, WSOL

ALIM_SOL_ESIK = 0.003      # alım sayılması için en az bu kadar SOL ya da 0,5 $ stabil çıkmalı
SATIS_SOL_ESIK = 0.0005


def miktar(b: dict) -> float:
    ui = b.get("uiTokenAmount") or {}
    try:
        return float(ui.get("uiAmountString") or ui.get("uiAmount") or 0)
    except (TypeError, ValueError):
        try:
            return int(ui.get("amount") or 0) / 10 ** int(ui.get("decimals") or 0)
        except (TypeError, ValueError):
            return 0.0


def _anahtarlar(tx: dict) -> list[str]:
    keys = ((tx.get("transaction") or {}).get("message") or {}).get("accountKeys") or []
    return [k.get("pubkey") if isinstance(k, dict) else k for k in keys]


def _sol_degisim(tx: dict, cuzdan: str) -> float:
    meta = tx.get("meta") or {}
    keys = _anahtarlar(tx)
    if cuzdan not in keys:
        return 0.0
    i = keys.index(cuzdan)
    pre, post = meta.get("preBalances") or [], meta.get("postBalances") or []
    return (post[i] - pre[i]) / 1e9 if i < len(pre) and i < len(post) else 0.0


def trader_takas(tx: dict, cuzdan: str) -> dict | None:
    """Cüzdanın bu işlemdeki alım/satımı. Alım: token arttı VE SOL/stabil azaldı; satım tersi.
    Karşılıksız token hareketleri (hediye, spam, aktarım) sayılmaz."""
    if not isinstance(tx, dict):
        return None
    meta = tx.get("meta") or {}
    if meta.get("err"):
        return None
    sol = _sol_degisim(tx, cuzdan)
    d: dict[str, float] = {}
    for isaret, bals in ((-1, meta.get("preTokenBalances") or []), (1, meta.get("postTokenBalances") or [])):
        for b in bals:
            if b.get("owner") == cuzdan and b.get("mint"):
                d[b["mint"]] = d.get(b["mint"], 0.0) + isaret * miktar(b)
    sol += d.pop(WSOL, 0.0)
    stabil = d.pop(USDC, 0.0) + d.pop(USDT, 0.0)
    adaylar = {m: v for m, v in d.items() if abs(v) > 0}
    if not adaylar:
        return None
    mint, delta = max(adaylar.items(), key=lambda kv: abs(kv[1]))
    yon = "buy" if delta > 0 else "sell"
    if yon == "buy" and not (sol < -ALIM_SOL_ESIK or stabil < -0.5):
        return None
    if yon == "sell" and not (sol > SATIS_SOL_ESIK or stabil > 0.5):
        return None
    kalan = sum(miktar(b) for b in meta.get("postTokenBalances") or []
                if b.get("owner") == cuzdan and b.get("mint") == mint)
    return {"yon": yon, "mint": mint, "miktar": abs(delta), "sol": sol, "stabil": stabil,
            "ts": tx.get("blockTime"), "kalan": kalan}


def takas_usd(p: dict, sol_usd: float | None) -> float | None:
    isaret = -1 if p["yon"] == "buy" else 1
    stabil = max(0.0, isaret * p["stabil"])
    s = max(0.0, isaret * p["sol"])
    if s and not sol_usd:
        return stabil or None
    return stabil + s * (sol_usd or 0)


def satis_orani(satilan: float, kalan: float | None) -> float | None:
    if kalan is None or satilan <= 0 or kalan < 0:
        return None
    return round(min(1.0, satilan / (satilan + kalan)), 4)


def kendi_dolum(tx: dict, cuzdan: str, mint: str, kote: str | None = None) -> dict | None:
    """Botun kendi onaylı işleminin dolumu (eşik yok: toz satışlar da okunur). sol = SOL+WSOL değişimi (ücret dahil).
    kote (v3): karşı para SOL değilse (USDC) onun mint'i; sonuçta 'kote' = cüzdanın o paradaki net değişimi (alımda eksi,
    satışta artı). Bu durumda 'sol' yalnız ağ ücreti + bahşiş + hesap kirasıdır."""
    if not isinstance(tx, dict):
        return None
    meta = tx.get("meta") or {}
    if meta.get("err"):
        return None
    sol = _sol_degisim(tx, cuzdan)
    delta = kalan = kd = 0.0
    for isaret, bals in ((-1, meta.get("preTokenBalances") or []), (1, meta.get("postTokenBalances") or [])):
        for b in bals:
            if b.get("owner") != cuzdan:
                continue
            if b.get("mint") == WSOL:
                sol += isaret * miktar(b)
            elif kote and b.get("mint") == kote and kote != mint:
                kd += isaret * miktar(b)
            elif b.get("mint") == mint:
                delta += isaret * miktar(b)
                if isaret > 0:
                    kalan += miktar(b)
    if delta == 0:
        return None
    out = {"yon": "buy" if delta > 0 else "sell", "miktar": abs(delta), "sol": sol, "kalan": kalan,
           "ucret": (meta.get("fee") or 0) / 1e9}
    if kote and kote != mint:
        out["kote"] = kd
        out["kote_mint"] = kote
    # 30 Kas: Jupiter rotası ARA token için cüzdanımızda yeni token hesabı açıp boş bırakabiliyor (ör. TTWof…; satışta
    # 0,00156 SOL). Kira bizden çıkar ve 'sol'u düşürür, ama kira_iade hesabı kapatınca geri gelir -> maliyet/gelir değildir.
    # Defter bunu işlem zararı yazıyordu, iade ise hiç yazılmıyordu: 15–30 Kas zincir ↔ defter farkı +0,0306 SOL bundandı.
    # USDC hariç: boş USDC hesabını kira_iade kapatmaz (kasa hesabı), kirası kilitli kalır.
    ara = _ara_kira(meta, cuzdan, {mint, WSOL, USDC, kote})
    if ara > 0:
        out["ara_kira"] = ara
    return out


def _ara_kira(meta: dict, cuzdan: str, haric: set) -> float:
    """Bu işlemde açılıp (önce 0 lamport) boş kalan, cüzdana ait, haric dışı mint'li token hesaplarının kirası (SOL)."""
    pre, post = meta.get("preBalances") or [], meta.get("postBalances") or []
    top = 0.0
    for b in meta.get("postTokenBalances") or []:
        j = b.get("accountIndex")
        if b.get("owner") != cuzdan or b.get("mint") in haric or not isinstance(j, int) or j >= len(pre) or j >= len(post):
            continue
        if pre[j] == 0 and post[j] > 0 and miktar(b) == 0:
            top += post[j] / 1e9
    return top


TAKAS_DISI = frozenset({
    "11111111111111111111111111111111", "ComputeBudget111111111111111111111111111111", TOKEN, TOKEN_2022, ATA,
    "MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr", "Memo1UhkJRfHyvLMcVucJwxXeuD728EqVDDwQDxFMNo"})
_CAGRI = re.compile(r"Program (\w{32,44}) invoke")


def kesin_takas_degil(loglar) -> bool:
    """Log listesi yalnız transfer/hesap/not programları çağırıyorsa True (getTransaction gereksiz)."""
    if not loglar or not isinstance(loglar, list):
        return False
    progs = set()
    for s in loglar:
        s = str(s)
        if "truncated" in s.lower():
            return False
        m = _CAGRI.search(s)
        if m:
            progs.add(m.group(1))
    return bool(progs) and progs <= TAKAS_DISI


def ata_adresi(sahip: str, mint: str, program: str = TOKEN) -> str:
    from solders.pubkey import Pubkey
    pda, _ = Pubkey.find_program_address(
        [bytes(Pubkey.from_string(sahip)), bytes(Pubkey.from_string(program)), bytes(Pubkey.from_string(mint))],
        Pubkey.from_string(ATA))
    return str(pda)
