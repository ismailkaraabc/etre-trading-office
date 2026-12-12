"""14 Ekim gece denetim düzeltmeleri: lab boşluk oynatması (mumlarla), boş token hesabı temizliği.
Ağ yok, para yok. Çalıştırma: python tests/test_fix_1014.py   (proje kökünden)
"""
import asyncio
import json
import sys
import time
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fomokiller import brain, executor as exmod  # noqa: E402
from test_brain import check, OK, FAIL, setup  # noqa: E402

M = "G" * 44


def lab_pos(db, eng, t0):
    db.db.execute("CREATE TABLE IF NOT EXISTS candles (mint TEXT, ts INTEGER, o REAL, h REAL, l REAL, c REAL, v REAL)")
    pid = db.insert_position(book="lab", real=0, trader_id=1, mint=M, symbol="GAP", status="open", opened_ts=t0,
                             entry_price_sol=0.0001, cost_sol=0.05, tokens=500.0, sol_usd_open=100.0,
                             trader_price_usd=0.01, policy="lab")
    eng.lab.open(pid)
    eng.lab._hc_ts = time.time()          # satış farkı: test için 0
    eng.lab._hc = {}
    eng.lab.haircut = lambda liq: 0.0
    return pid


def put_candles(db, t0, rows):
    """rows: (dakika, o, h, l, c) fiyat katı (giriş = 0,01 USD)."""
    db.db.executemany("INSERT INTO candles(mint, ts, o, h, l, c, v) VALUES (?,?,?,?,?,?,1)",
                      [(M, int(t0 + m * 60), o * 0.01, h * 0.01, l * 0.01, c * 0.01) for m, o, h, l, c in rows])
    db.db.commit()


def run_replay(db, eng, pid, arm, t0, gap_min):
    r = db.one("SELECT * FROM lab_arms WHERE pid=? AND arm=?", (pid, arm))
    st = json.loads(r["st"] or "{}")
    st["gap"] = [t0 + 60, t0 + gap_min * 60]
    db.db.execute("UPDATE lab_arms SET st=? WHERE pid=? AND arm=?", (json.dumps(st), pid, arm))
    r = db.one("SELECT * FROM lab_arms WHERE pid=? AND arm=?", (pid, arm))
    return eng.lab._replay_gap(db.position(pid), r, st, t0 + gap_min * 60 + 60, 100.0)


def test_replay():
    print("1) Lab boşluğu mumlarla oynatılır")
    t0 = time.time() - 3600
    cfg, db, eng, tid = setup()
    pid = lab_pos(db, eng, t0)
    check("cl ve kopya kolları oynatılır (eski: cl her boşlukta geçersiz)", "cl" in brain.REPLAY_ARMS
          and "copy15s30" in brain.REPLAY_ARMS and "t10" not in brain.REPLAY_ARMS)
    put_candles(db, t0, [(1, 1.00, 1.05, 0.98, 1.02), (2, 1.02, 1.62, 1.01, 1.55), (3, 1.55, 1.60, 1.40, 1.45)])
    res = run_replay(db, eng, pid, "copy15s30", t0, 4)
    a = db.one("SELECT * FROM lab_arms WHERE pid=? AND arm='copy15s30'", (pid,))
    st = json.loads(a["st"])
    exp = 500 * 0.6667 * 1.5 / 0.99 * 0.0001            # kalanın 2/3'ü, 1,5x tetik eşiğinde (orta = eşik / 0,99)
    check("1,5x boşlukta geçildi: kademe satışı eşik fiyatından, pozisyon sürüyor", res == "keep"
          and int(st.get("ladder") or 0) == 1 and "gap" not in st and abs(a["held"] - 0.3333) < 1e-3
          and abs(a["realized"] - (exp - eng.lab.fee_fn())) < 1e-6)

    cfg, db, eng, tid = setup()
    pid = lab_pos(db, eng, t0)
    put_candles(db, t0, [(1, 1.00, 1.02, 0.90, 0.92), (2, 0.92, 0.93, 0.60, 0.62)])
    res = run_replay(db, eng, pid, "copy15s30", t0, 3)
    a = db.one("SELECT * FROM lab_arms WHERE pid=? AND arm='copy15s30'", (pid,))
    exp_ret = (500 * 0.7 / 0.99 * 0.0001 - eng.lab.fee_fn() + eng.lab.rent_back_fn()) / 0.05 - 1
    check("stop boşlukta: eşik fiyatından (0,7) kapandı, sonuç geçerli", res == "done" and a["done"] == 1
          and a["reason"] == "stop_loss" and a["ret"] is not None and abs(a["ret"] - exp_ret) < 1e-6)

    cfg, db, eng, tid = setup()
    pid = lab_pos(db, eng, t0)
    put_candles(db, t0, [(1, 1.00, 1.70, 0.60, 1.00)])
    res = run_replay(db, eng, pid, "copy15s30", t0, 2)
    check("aynı mumda hem stop hem kademe: sıra bilinmez -> geçersiz", res == "void")

    cfg, db, eng, tid = setup()
    pid = lab_pos(db, eng, t0)
    put_candles(db, t0, [(1, 0.95, 0.99, 0.94, 0.96), (2, 0.96, 0.98, 0.95, 0.97)])
    res = run_replay(db, eng, pid, "cl", t0, 3)
    a = db.one("SELECT * FROM lab_arms WHERE pid=? AND arm='cl'", (pid,))
    check("cl: eşik geçilmedi -> sürüyor (eski: geçersiz)", res == "keep" and a["done"] == 0
          and "gap" not in json.loads(a["st"]))


async def test_sweep():
    print("2) Boş token hesabı temizliği")
    own = "O" * 44
    from solders.pubkey import Pubkey
    PK = {}

    def pk(name):
        return PK.setdefault(name, str(Pubkey.new_unique()))

    class R:
        def __init__(self):
            self.sim_err = False

        async def call(self, method, params, **k):
            if method == "getTokenAccountsByOwner":
                if params[1]["programId"] != exmod.TOKEN_PROGRAM:
                    return {"value": []}

                def acc(i, mint, amount="0", **extra):
                    return {"pubkey": pk(f"A{i}"), "account": {"lamports": 2039280, "data": {"parsed": {"info": dict(
                        {"mint": mint, "tokenAmount": {"amount": amount}}, **extra)}}}}
                v = [acc(i, pk(f"M{i}")) for i in range(17)]
                v += [acc(90, pk("FULL"), amount="5"), acc(91, pk("FRZ"), state="frozen"),
                      acc(92, pk("CA"), closeAuthority="X" * 44), acc(93, exmod.WSOL), acc(94, pk("OPEN"))]
                return {"value": v}
            if method == "getLatestBlockhash":
                return {"value": {"blockhash": "11111111111111111111111111111111", "lastValidBlockHeight": 1}}
            if method == "simulateTransaction":
                return {"value": {"err": "x" if self.sim_err else None}}
            return None
    from solders.keypair import Keypair
    x = exmod.Executor.__new__(exmod.Executor)
    x.rpc, kp = R(), Keypair()
    x.wallet = NS(pubkey=str(kp.pubkey()), keypair=kp)
    sent = []

    async def send_simple(kind, ixs, mint, ctx):
        sent.append((kind, len(ixs), ctx))
        return {"status": "confirmed"}
    x._send_simple = send_simple
    accs = await x.empty_accounts({pk("OPEN")})
    check("yalnız boş, dondurulmamış, kapatma yetkisi bizde, WSOL / açık pozisyon değil: 17",
          len(accs) == 17 and not {a["mint"] for a in accs} & {pk("FULL"), pk("FRZ"), pk("CA"), exmod.WSOL, pk("OPEN")})
    got = await x.sweep_empty({pk("OPEN")})
    check("8'erli toplu: 3 işlem, 'close' defter türü", [s[0] for s in sent] == ["close"] * 3
          and [s[1] for s in sent] == [8, 8, 1] and all(s[2].get("sweep") for s in sent))
    check("geri alınan kira ≈ 17 x 0,00204 SOL", abs(got - (17 * 0.00203928 - 3 * 0.000005)) < 1e-6)
    sent.clear()
    x.rpc.sim_err = True
    got = await x.sweep_empty({pk("OPEN")})
    check("simülasyon reddederse gönderilmez", not sent and got == 0)
    _ = own


async def main():
    test_replay()
    await test_sweep()
    print(f"\n{len(OK)} geçti, {len(FAIL)} kaldı")
    if FAIL:
        print("KALAN:", FAIL)
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
