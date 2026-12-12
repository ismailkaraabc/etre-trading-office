"""ANLIK FİYAT (12 Ekim gece): açık GERÇEK pozisyonların havuz hesabı WebSocket'ten dinlenir (accountSubscribe).

Neden: fiyat Jupiter'den 10 sn'de bir (stop yakınında 4 sn) soruluyor; stop'lar eşiğin 7-10 puan altında doluyordu ve
1,5x gibi kısa tepeler iki tur arasında kaçıyor. Havuz her işlemde değişir -> değişim bildirimi ~yarım saniyede gelir.

Yalnız HAREKETİ ölçer, kararı vermez: havuz fiyatı son dürtmeden bu yana monitor.pool_poke_pct kadar oynadıysa motor
"dürtülür" -> o pozisyon için hemen GERÇEK satış teklifi alınır ve mevcut kurallar (stop / merdiven) aynen uygulanır.
(PumpSwap'ta kasa bakiyesinden hesaplanan mutlak fiyat Jupiter'den %10-45 farklı çıktı - başka havuz/ücret kasası; göreli
hareket yine de doğru: sabit çarpım havuzunda fiyat ∝ SOL kasası².)

Desteklenen havuzlar (gerçek işlemlerin %82'si): pump.fun bağlanma eğrisi (eğri hesabı: sanal SOL / sanal token) ve
PumpSwap (yalnız SOL kasası dinlenir: veri yarıya iner). Diğerleri eskisi gibi Jupiter turuyla izlenir.

Maliyet: Helius WebSocket verisi kredi olarak ölçülür (0,1 MB = 2 kredi). Alınan bayt sayılır; son 1 saatte
monitor.pool_ws_max_mb_h aşılırsa dinleme 1 saat ara verir (bildirim log'a), sonra kendiliğinden döner.

14 Ekim: havuz adresi önce ZİNCİRDEN türetilir (pump.fun eğrisi PDA'sı; eğri bittiyse PumpSwap'ın asıl havuzu PDA'sı),
token_pools (GeckoTerminal) yalnız yedek. Önceden yalnız tabloya bakılıyordu: kayıt girişten sonra yazılınca ya da
tablodaki eğri taşınmış (bitmiş) olunca pozisyon 1 saat hiç izlenmiyordu (14 Ekim: bugünkü gerçek işlemlerin pump.fun
olanlarının hiçbiri, PumpSwap'ların yarısı dürtülmedi; DCaA stop'u 0,70 yerine 0,54'te doldu). Çözülemeyen token
60 sn sonra yeniden denenir; tutulan sırada eğri biterse (taşınma) hemen PumpSwap havuzuna geçilir.
"""
from __future__ import annotations

import asyncio
import base64
import json
import logging
import struct
import time

log = logging.getLogger("poolwatch")

PUMP_PROGRAM = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
PUMPSWAP_PROGRAM = "pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA"
WSOL = "So11111111111111111111111111111111111111112"
POKE_MIN_GAP = 2.0           # aynı token için en sık dürtme (sn)
RETRY_SEC = 300.0            # havuzu çözülemeyen token bu kadar sn sonra yeniden denenir (15 Ekim: 60 -> 300, Helius kredisi)
CAP_PAUSE_SEC = 3600.0       # veri bütçesi aşılınca dinlemeye verilen ara


def pump_level(data: bytes) -> float | None:
    """pump.fun eğrisi: sanal SOL / sanal token (ham birim; yalnız göreli kullanılır). Eğri bittiyse None."""
    if len(data) < 49:
        return None
    vt, vs = struct.unpack_from("<QQ", data, 8)
    if vt <= 0 or data[48]:
        return None
    return vs / vt


def vault_level(data: bytes) -> float | None:
    """SPL token hesabı (SOL kasası): miktar² (sabit çarpım havuzunda fiyat ∝ SOL rezervi²)."""
    if len(data) < 72:
        return None
    amt = struct.unpack_from("<Q", data, 64)[0]
    return float(amt) ** 2 if amt > 0 else None


def derive_pools(mint: str) -> list[str]:
    """Zincirden türetilen adaylar: [pump.fun eğrisi, PumpSwap asıl havuzu (index 0, yaratıcı = pump.fun havuz yetkilisi)].
    Geçersiz adres -> []. (14 Ekim: canlı tablodaki 5jUJ / GU5N / DRRZ havuzlarıyla birebir doğrulandı.)"""
    from solders.pubkey import Pubkey
    try:
        m = Pubkey.from_string(mint)
    except Exception:  # noqa: BLE001
        return []
    pump, amm = Pubkey.from_string(PUMP_PROGRAM), Pubkey.from_string(PUMPSWAP_PROGRAM)
    curve, _ = Pubkey.find_program_address([b"bonding-curve", bytes(m)], pump)
    auth, _ = Pubkey.find_program_address([b"pool-authority", bytes(m)], pump)
    pool, _ = Pubkey.find_program_address([b"pool", (0).to_bytes(2, "little"), bytes(auth), bytes(m),
                                           bytes(Pubkey.from_string(WSOL))], amm)
    return [str(curve), str(pool)]


def pumpswap_vault(data: bytes, mint: str) -> str | None:
    """PumpSwap havuz hesabı -> SOL kasasının adresi (taban token = mint, karşı token = WSOL değilse None)."""
    from solders.pubkey import Pubkey
    if len(data) < 203:
        return None
    base, quote = str(Pubkey(data[43:75])), str(Pubkey(data[75:107]))
    if base != mint or quote != WSOL:
        return None
    return str(Pubkey(data[171:203]))


class PoolWatch:
    def __init__(self, cfg, db, rpc, ws_url_fn, on_move):
        self.cfg, self.db, self.rpc, self.ws_url_fn, self.on_move = cfg, db, rpc, ws_url_fn, on_move
        self.targets: dict[str, dict] = {}     # mint -> {acc, kind, ref, poke}
        self.skip: dict[str, float] = {}       # çözülemeyen token: tekrar denenmez (ts)
        self._resub = asyncio.Event()
        self.bytes_log: list[tuple[float, int]] = []
        self.off: str | None = None
        self.off_until = 0.0
        self.notes = {"msgs": 0, "pokes": 0, "subs": 0}

    def enabled(self) -> bool:
        if self.off is not None and time.time() >= self.off_until:
            log.info("Anlık fiyat dinleme yeniden açıldı (bütçe arası bitti)")
            self.off = None
        return bool(getattr(self.cfg.monitor, "pool_ws", False)) and self.off is None

    def mb_last_hour(self, now: float | None = None) -> float:
        now = now or time.time()
        self.bytes_log = [x for x in self.bytes_log if now - x[0] < 3600]
        return sum(b for _, b in self.bytes_log) / 1e6

    async def _resolve(self, mint: str) -> dict | None:
        """Adaylar sırayla: türetilmiş eğri (bitmediyse), türetilmiş PumpSwap havuzu, token_pools kaydı. Tek RPC çağrısı."""
        cands = derive_pools(mint)
        r = self.db.one("SELECT pool FROM token_pools WHERE mint=?", (mint,))
        if r and r["pool"] and r["pool"] not in cands:
            cands.append(r["pool"])
        if not cands:
            return None
        res = await self.rpc.call("getMultipleAccounts", [cands, {"encoding": "base64"}])
        for acc, v in zip(cands, (res or {}).get("value") or []):
            if not v or not v.get("data"):
                continue
            data = base64.b64decode(v["data"][0])
            if v.get("owner") == PUMP_PROGRAM and pump_level(data) is not None:
                return {"acc": acc, "kind": "pump"}
            if v.get("owner") == PUMPSWAP_PROGRAM:
                qv = pumpswap_vault(data, mint)
                if qv:
                    return {"acc": qv, "kind": "vault"}
        return None

    async def set_mints(self, mints: set[str]):
        """İzlenecek token'lar (açık gerçek pozisyonlar). Değişirse abonelik yenilenir."""
        if not self.enabled():
            return
        changed = False
        for m in list(self.targets):
            if m not in mints:
                self.targets.pop(m)
                changed = True
        for m in mints:
            if m in self.targets or time.time() - self.skip.get(m, 0) < RETRY_SEC:
                continue
            try:
                t = await self._resolve(m)
            except Exception as e:  # noqa: BLE001
                log.debug("havuz çözülemedi %s: %s", m[:6], e)
                t = None
            if t is None:
                self.skip[m] = time.time()
                continue
            self.targets[m] = {**t, "ref": None, "poke": 0.0}
            changed = True
        if changed:
            self._resub.set()

    def on_data(self, mint: str, data: bytes, now: float | None = None):
        t = self.targets.get(mint)
        if t is None:
            return
        lvl = pump_level(data) if t["kind"] == "pump" else vault_level(data)
        now = now or time.time()
        if lvl is None:
            if t["kind"] == "pump" and len(data) >= 49 and data[48]:
                # eğri bitti = token PumpSwap'a taşınıyor: bir sonraki turda yeni havuz çözülür, bu arada gerçek teklif
                self.targets.pop(mint, None)
                self.skip.pop(mint, None)
                self._resub.set()
                log.info("havuz taşındı (%s…): PumpSwap havuzuna geçiliyor", mint[:6])
                self.on_move(mint, 0.0)
            return
        if t["ref"] is None:
            t["ref"] = lvl
            return
        move = lvl / t["ref"] - 1
        if abs(move) * 100 >= float(getattr(self.cfg.monitor, "pool_poke_pct", 5)) and now - t["poke"] >= POKE_MIN_GAP:
            t["ref"], t["poke"] = lvl, now
            self.notes["pokes"] += 1
            self.on_move(mint, move)

    async def run(self):
        import websockets
        while True:
            if not self.enabled() or not self.targets:
                await asyncio.sleep(2)
                continue
            try:
                async with websockets.connect(self.ws_url_fn(), ping_interval=20, ping_timeout=30, max_size=None) as ws:
                    self._resub.clear()
                    subs, pending = {}, {}
                    for i, (m, t) in enumerate(list(self.targets.items()), start=1):
                        pending[i] = m
                        await ws.send(json.dumps({"jsonrpc": "2.0", "id": i, "method": "accountSubscribe",
                                                  "params": [t["acc"], {"encoding": "base64", "commitment": "processed"}]}))
                    while not self._resub.is_set() and self.enabled():
                        try:
                            raw = await asyncio.wait_for(ws.recv(), timeout=2)
                        except asyncio.TimeoutError:
                            continue
                        now = time.time()
                        self.bytes_log.append((now, len(raw)))
                        msg = json.loads(raw)
                        if msg.get("id") in pending:
                            m = pending.pop(msg["id"])
                            if "result" in msg:
                                subs[msg["result"]] = m
                                self.notes["subs"] = len(subs)
                            continue
                        if msg.get("method") != "accountNotification":
                            continue
                        p = msg.get("params") or {}
                        m = subs.get(p.get("subscription"))
                        val = ((p.get("result") or {}).get("value")) or {}
                        if m and val.get("data"):
                            self.notes["msgs"] += 1
                            self.on_data(m, base64.b64decode(val["data"][0]), now)
                        cap = float(getattr(self.cfg.monitor, "pool_ws_max_mb_h", 15) or 0)
                        if cap > 0 and len(self.bytes_log) % 50 == 0 and self.mb_last_hour(now) > cap:
                            self.off = f"son 1 saatte {self.mb_last_hour(now):.1f} MB > {cap:g} MB (kredi bütçesi)"
                            self.off_until = now + CAP_PAUSE_SEC
                            log.warning("Anlık fiyat dinleme 1 saat ara verdi: %s", self.off)
            except asyncio.CancelledError:
                raise
            except Exception as e:  # noqa: BLE001
                log.info("havuz dinleme bağlantısı koptu (%s), 3 sn sonra yeniden", type(e).__name__)
                await asyncio.sleep(3)
