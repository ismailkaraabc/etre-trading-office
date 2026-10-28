"""12 Ekim gece: anlık fiyat (poolwatch): havuz hesabı çözme, hareket eşiği, motorun dürtülmesi.
Çalıştırma: python tests/test_poolwatch.py   (proje kökünden)
"""
import asyncio
import base64
import struct
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from solders.pubkey import Pubkey  # noqa: E402

from fomokiller import poolwatch as pw  # noqa: E402
from test_brain import check, OK, FAIL, setup  # noqa: E402

MINT = str(Pubkey.new_unique())
VAULT = str(Pubkey.new_unique())


def curve(vt, vs, complete=0):
    return bytes(8) + struct.pack("<QQQQQ", vt, vs, 0, 0, 0) + bytes([complete]) + bytes(117)


def token_acc(amount):
    return bytes(64) + struct.pack("<Q", amount) + bytes(93)


def pswap(base, quote, qv):
    d = bytearray(301)
    d[43:75] = bytes(Pubkey.from_string(base))
    d[75:107] = bytes(Pubkey.from_string(quote))
    d[171:203] = bytes(Pubkey.from_string(qv))
    return bytes(d)


def test_decode():
    print("1) Havuz çözme")
    check("pump eğrisi: sanal SOL / sanal token", abs(pw.pump_level(curve(1_000_000, 30)) - 30 / 1_000_000) < 1e-15)
    check("eğri bitti (taşındı): yok", pw.pump_level(curve(1_000_000, 30, complete=1)) is None)
    check("boş eğri: yok", pw.pump_level(curve(0, 30)) is None and pw.pump_level(b"x") is None)
    check("kasa: miktar²", pw.vault_level(token_acc(1000)) == 1e6 and pw.vault_level(token_acc(0)) is None)
    check("PumpSwap: SOL kasası adresi", pw.pumpswap_vault(pswap(MINT, pw.WSOL, VAULT), MINT) == VAULT)
    check("PumpSwap: başka token / SOL değil -> yok", pw.pumpswap_vault(pswap(MINT, MINT, VAULT), MINT) is None
          and pw.pumpswap_vault(pswap(VAULT, pw.WSOL, VAULT), MINT) is None)


def test_moves():
    print("2) Hareket eşiği")
    cfg, db, eng, tid = setup()
    moves = []
    w = pw.PoolWatch(cfg, db, None, lambda: "", lambda m, mv: moves.append((m, round(mv, 3))))
    w.targets[MINT] = {"acc": "A", "kind": "pump", "ref": None, "poke": 0.0}
    t0 = 1000.0
    w.on_data(MINT, curve(1_000_000, 100), t0)
    check("ilk veri = referans, dürtme yok", moves == [] and w.targets[MINT]["ref"] is not None)
    w.on_data(MINT, curve(1_000_000, 104), t0 + 1)
    check("%4 hareket: dürtme yok (eşik %5)", moves == [])
    w.on_data(MINT, curve(1_000_000, 110), t0 + 2)
    check("%10 yükseliş: dürtüldü", moves == [(MINT, 0.1)])
    w.on_data(MINT, curve(1_000_000, 80), t0 + 3)
    check("1 sn sonra yine büyük hareket: en az 2 sn arayla", len(moves) == 1)
    w.on_data(MINT, curve(1_000_000, 80), t0 + 5)
    check("2 sn sonra: dürtüldü (düşüş, yeni referansa göre)", len(moves) == 2 and moves[1][1] < -0.25)
    w.on_data("BASKA", curve(1, 1), t0 + 9)
    check("izlenmeyen token yok sayılır", len(moves) == 2)
    cfg.update({"monitor": {"pool_ws": False}})
    check("ayarla kapatılır", not w.enabled())
    cfg.update({"monitor": {"pool_ws": True}})
    w.bytes_log = [(time.time(), 20_000_000)]
    check("1 saatlik veri sayılır (MB)", w.mb_last_hour() == 20.0)


async def test_resolve():
    print("3) İzleme listesi (havuz tablosu + hesap okuma)")
    cfg, db, eng, tid = setup()
    db.db.execute("CREATE TABLE IF NOT EXISTS token_pools (mint TEXT PRIMARY KEY, pool TEXT, dex TEXT, liq REAL, ts REAL)")
    pump_mint, ps_mint, other = "P" * 44, MINT, "O" * 44
    db.db.executemany("INSERT INTO token_pools VALUES (?,?,?,?,?)",
                      [(pump_mint, "CURVE", "pump-fun", 1, 1), (ps_mint, "PSPOOL", "pumpswap", 1, 1), (other, "RAY", "raydium", 1, 1)])
    db.db.commit()

    class R:
        calls = 0

        async def call(self, method, params, **k):
            R.calls += 1
            out = []
            for acc in params[0]:
                if acc == "CURVE":
                    out.append({"owner": pw.PUMP_PROGRAM, "data": [base64.b64encode(curve(10, 1)).decode(), "base64"]})
                elif acc == "PSPOOL":
                    out.append({"owner": pw.PUMPSWAP_PROGRAM,
                                "data": [base64.b64encode(pswap(ps_mint, pw.WSOL, VAULT)).decode(), "base64"]})
                elif acc == "RAY":
                    out.append({"owner": "RAYPROG", "data": [base64.b64encode(bytes(10)).decode(), "base64"]})
                else:
                    out.append(None)   # türetilmiş adresler bu sahte zincirde yok
            return {"value": out}
    w = pw.PoolWatch(cfg, db, R(), lambda: "", lambda m, mv: None)
    await w.set_mints({pump_mint, ps_mint, other, "N" * 44})
    check("pump.fun eğrisi doğrudan dinlenir", w.targets[pump_mint] == {"acc": "CURVE", "kind": "pump", "ref": None, "poke": 0.0})
    check("PumpSwap: SOL kasası dinlenir", w.targets[ps_mint]["acc"] == VAULT and w.targets[ps_mint]["kind"] == "vault")
    check("desteklenmeyen / havuzu bilinmeyen: listede yok, 60 sn tekrar denenmez",
          other not in w.targets and "N" * 44 not in w.targets and other in w.skip)
    n = R.calls
    await w.set_mints({pump_mint, ps_mint, other})
    check("bilinen token'lar için tekrar RPC yok", R.calls == n)
    await w.set_mints({pump_mint})
    check("kapanan pozisyonun token'ı çıkar", list(w.targets) == [pump_mint] and w._resub.is_set())


async def test_derive():
    print("3b) Zincirden türetme (14 Ekim): tablo yok / eğri taşınmış")
    cfg, db, eng, tid = setup()
    db.db.execute("CREATE TABLE IF NOT EXISTS token_pools (mint TEXT PRIMARY KEY, pool TEXT, dex TEXT, liq REAL, ts REAL)")
    db.db.commit()
    # canlı zincirde doğrulanmış örnek: 5jUJ… -> PumpSwap FQDN…, DRRZ… eğrisi B5oA…
    check("PumpSwap PDA (gerçek örnek)", pw.derive_pools("5jUJnMDAhx7afz5yehdoSbG3eKqQEu3tb5fJref8pump")[1]
          == "FQDNZmaf5PWxSVMCrVRPD9Fxfh9bkWPeQ7bnpsZ2RaJs")
    check("eğri PDA (gerçek örnek)", pw.derive_pools("DRRZANWTRbwYyX1LynGgFoRPEy6XGxY768ppMBFopump")[0]
          == "B5oA7PevhC8ttmzLJE6kEHz4g1U1LwWbzgL7ibDrkjXL")
    check("geçersiz adres: aday yok", pw.derive_pools("X" * 3) == [])
    mint = str(Pubkey.new_unique())
    cv, ps = pw.derive_pools(mint)
    state = {"complete": 0}

    class R:
        calls = []

        async def call(self, method, params, **k):
            R.calls.append(method)
            out = []
            for acc in params[0]:
                if acc == cv:
                    out.append({"owner": pw.PUMP_PROGRAM,
                                "data": [base64.b64encode(curve(1000, 10, state["complete"])).decode(), "base64"]})
                elif acc == ps and state["complete"]:
                    out.append({"owner": pw.PUMPSWAP_PROGRAM,
                                "data": [base64.b64encode(pswap(mint, pw.WSOL, VAULT)).decode(), "base64"]})
                else:
                    out.append(None)
            return {"value": out}
    moves = []
    w = pw.PoolWatch(cfg, db, R(), lambda: "", lambda m, mv: moves.append((m, mv)))
    await w.set_mints({mint})
    check("tablo kaydı olmadan eğri bulundu (tek getMultipleAccounts)",
          w.targets.get(mint, {}).get("acc") == cv and R.calls == ["getMultipleAccounts"])
    w.on_data(mint, curve(1000, 10), 100.0)
    state["complete"] = 1
    w.on_data(mint, curve(1000, 10, 1), 101.0)
    check("tutarken eğri bitti: listeden çıktı, bir kez dürtüldü, yeniden abonelik",
          mint not in w.targets and moves == [(mint, 0.0)] and w._resub.is_set())
    await w.set_mints({mint})
    check("taşınmış token: PumpSwap SOL kasası dinleniyor", w.targets.get(mint, {}).get("acc") == VAULT
          and w.targets[mint]["kind"] == "vault")
    m2 = str(Pubkey.new_unique())
    await w.set_mints({mint, m2})
    check("bulunamayan token atlandı", m2 in w.skip and m2 not in w.targets)
    w.skip[m2] = time.time() - pw.RETRY_SEC - 1
    n = len(R.calls)
    await w.set_mints({mint, m2})
    check("60 sn sonra yeniden denendi", len(R.calls) == n + 1)
    w.off, w.off_until = "bütçe", time.time() - 1
    check("bütçe arası bitince dinleme kendiliğinden açılır", w.enabled() and w.off is None)
    w.off, w.off_until = "bütçe", time.time() + 100
    check("bütçe arası sürerken kapalı", not w.enabled())


async def test_engine_poke():
    print("4) Motor dürtülür")
    cfg, db, eng, tid = setup()
    pid = db.insert_position(book="live", real=1, policy="copy", trader_id=tid, mint=MINT, symbol="X", status="open",
                             opened_ts=time.time(), entry_price_sol=0.001, cost_sol=0.05, tokens=50.0, last_mark_sol=0.05)
    db.insert_position(book="live", real=0, policy="copy", trader_id=tid, mint=MINT, symbol="X", status="open",
                       opened_ts=time.time(), entry_price_sol=0.001, cost_sol=0.05, tokens=50.0, last_mark_sol=0.05)
    eng.poke(MINT, -0.12)
    check("yalnız gerçek pozisyon dürtüldü, tur uyandırıldı", eng._poked == {pid} and eng._wake.is_set())
    eng.poke("YOK" * 10, 0.2)
    check("pozisyonu olmayan token: etkisiz", eng._poked == {pid})


async def main():
    test_decode()
    test_moves()
    await test_resolve()
    await test_derive()
    await test_engine_poke()
    print(f"\n{len(OK)} geçti, {len(FAIL)} kaldı")
    if FAIL:
        print("KALAN:", FAIL)
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
