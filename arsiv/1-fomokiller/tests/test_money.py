"""Kasa, risk ve kumbara testleri (para kullanılmaz). Çalıştırma: python tests/test_money.py"""
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fomokiller.config import DEFAULTS  # noqa: E402
from fomokiller.db import DB  # noqa: E402
from fomokiller.ledger import SYSTEM_PROGRAM, Ledger, classify_flow  # noqa: E402
from fomokiller.risk import RiskInputs, evaluate, sweep_decision  # noqa: E402

OK, FAIL = [], []
W = "BotWallet111111111111111111111111111111111"
R = NS(**DEFAULTS["risk"])
V = NS(**DEFAULTS["vault"])
SOL = 121.0  # $/SOL (senaryolar için)


def check(name, cond, info=""):
    (OK if cond else FAIL).append(name)
    print(("  ✓ " if cond else "  ✗ ") + name + (f"  [{info}]" if info else ""))


def tx(pre, post, instrs, fee=5000, token_owner=None, err=None, keys=(W, "Other1111111111111111111111111111111111111")):
    meta = {"err": err, "fee": fee, "preBalances": pre, "postBalances": post,
            "preTokenBalances": [], "postTokenBalances": []}
    if token_owner:
        meta["postTokenBalances"] = [{"owner": token_owner, "mint": "M", "uiTokenAmount": {"uiAmountString": "5"}}]
    return {"meta": meta, "transaction": {"message": {"accountKeys": [{"pubkey": k} for k in keys],
                                                       "instructions": instrs}}}


def sys_transfer():
    return {"programId": SYSTEM_PROGRAM, "parsed": {"type": "transfer"}}


def risk(nav, npu=1.0, hwm=1.0, day=1.0, week=1.0, **kw):
    return evaluate(RiskInputs(nav=nav, npu=npu, hwm=hwm, day_start_npu=day, week_start_npu=week,
                               open_cost=kw.pop("open_cost", 0.0), open_count=kw.pop("open_count", 0), **kw), R, 8)


print("1) Para yatırma/çekme tanıma")
check("dışarıdan yatırma (+1.65 SOL)", classify_flow(tx([0, 0], [1_650_000_000, 0], [sys_transfer()]), W) == 1.65)
check("kendi cüzdanına çekme (-0.5 SOL, ücret hariç)",
      classify_flow(tx([2_000_000_000, 0], [1_499_995_000, 500_000_000], [sys_transfer()]), W) == -0.5)
check("toz gönderim (0.001 SOL) sayılmaz", classify_flow(tx([1, 0], [1_000_001, 0], [sys_transfer()]), W) is None)
check("token hesabı kapatma (kira iadesi) sayılmaz",
      classify_flow(tx([0, 2_039_280], [2_039_280, 0], [{"programId": "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
                                                           "parsed": {"type": "closeAccount"}}]), W) is None)
check("alım-satım (token hareketi) sayılmaz",
      classify_flow(tx([1_000_000_000, 0], [500_000_000, 0], [sys_transfer()], token_owner=W), W) is None)
check("başarısız işlem sayılmaz", classify_flow(tx([0, 0], [1_000_000_000, 0], [sys_transfer()], err={"x": 1}), W) is None)
check("öncelik ücretli transfer de sayılır",
      classify_flow(tx([0, 0], [300_000_000, 0], [{"programId": "ComputeBudget111111111111111111111111111111"},
                                                  sys_transfer()]), W) == 0.3)

print("2) Pay sistemi: yatırma/çekme kâr ya da zarar sayılmaz")
db = DB(Path(tempfile.mkdtemp()) / "t.db")
L = Ledger(db)
L.reset("live", 1.65, "ilk")
check("başlangıç: birim değeri 1.0", abs(L.npu(1.65, "live") - 1.0) < 1e-9)
nav = 2.0  # işlemlerle kâr
npu1 = L.npu(nav, "live")
check("işlem kârı birim değerini artırır (+%21)", abs(npu1 - 2.0 / 1.65) < 1e-9, f"{(npu1 - 1) * 100:.1f}%")
L.record("live", "deposit", 1.0, nav, "s1")
nav += 1.0
check("1 SOL yatırınca birim değeri değişmez", abs(L.npu(nav, "live") - npu1) < 1e-9)
check("net yatırılan 2.65", abs(L.net_invested("live") - 2.65) < 1e-9)
L.record("live", "withdraw", 0.5, nav, "s2")
nav -= 0.5
check("0.5 SOL çekince birim değeri değişmez (zarar sayılmaz)", abs(L.npu(nav, "live") - npu1) < 1e-9)
check("gerçek kâr = kasa - net yatırılan = 0.35 SOL", abs((nav - L.net_invested("live")) - 0.35) < 1e-9)
check("aynı işlem iki kez kaydedilmez", L.record("live", "deposit", 1.0, nav, "s1") is False)

print("3) 200$ ile başladık (1.65 SOL)")
d = risk(1.65)
check("işlem tutarı 0.099 SOL (~12$)", abs(d.size - 0.099) < 1e-9, f"{d.size} SOL = ${d.size * SOL:.0f}")

print("4) Kasa 100$'a düştü (0.83 SOL, zirveden -%50)")
d = risk(0.825, npu=0.5, hwm=1.0)
check("düşüş kilidi: yeni giriş durur", d.block == "drawdown_pause" and d.state == "locked", f"%{d.drawdown_pct:.0f}")
d = risk(0.9, npu=0.82, hwm=1.0, day=0.82, week=0.82)
check("-%18'de tutar küçülür ama küçük kasada asgari tutarda devam eder", d.multiplier == 0.5 and d.state == "reduced"
      and d.size == 0.05 and d.block is None, f"{d.size} SOL")
d = risk(4.0, npu=0.82, hwm=1.0, day=0.82, week=0.82)
check("büyük kasada -%18'de tutar gerçekten yarıya iner", abs(d.size - 0.12) < 1e-9, f"{d.size} SOL")
d = risk(0.825)  # kilit açılıp kasa sıfırlansa bile
check("0.83 SOL kasada tutar asgarinin altında -> giriş yok, uyarı", d.block == "below_min_size", f"{0.825 * 0.06:.3f} < 0.05")

print("5) Kasa büyüdü")
d = risk(8.26)  # ~1000$
check("1000$: tutar ~0.5 SOL (60$)", abs(d.size - 0.4956) < 1e-4, f"{d.size} SOL = ${d.size * SOL:.0f}")
d = risk(41.3)  # ~5000$
check("5000$: tutar 0.5 SOL tavanında (kasanın %1.2'si)", d.size == 0.5, f"{d.size} SOL = ${d.size * SOL:.0f}")

print("6) Tek işlem / toplu kayıp sınırları")
check("tek işlemin en kötü kaybı kasanın %6'sı (rug = tutarın tamamı)", abs(risk(1.65).size / 1.65 - 0.06) < 1e-9)
check("varsayılan: toplam açık tavanı yok (%100, 13 Ekim)", R.max_exposure_pct == 100)
check("tavan yokken açık tutar kasayı doldurana kadar girilir", risk(8.26, open_cost=3.4, open_count=6).block is None)
_exp = R.max_exposure_pct
R.max_exposure_pct = 45
d = risk(8.26, open_cost=3.4, open_count=6)
check("tavan %45 verilirse aşan giriş yok", d.block == "max_exposure", f"{(3.4 + d.raw) / 8.26 * 100:.0f}%")
R.max_exposure_pct = _exp
check("günde -%10 -> o gün giriş yok", risk(1.65, npu=0.89, hwm=1.0, day=1.0).block == "daily_loss_limit")
check("haftada -%20 -> hafta boyu giriş yok", risk(1.65, npu=0.86, hwm=0.86, day=0.86, week=1.08).block == "weekly_loss_limit")
check("bir trader'dan 2'den fazla açık yok", risk(1.65, trader_open=2).block == "trader_limit")
check("saatte 6'dan fazla giriş yok", risk(1.65, entries_hour=6).block == "entries_hour")
check("günde 30'dan fazla giriş yok", risk(1.65, entries_day=30).block == "entries_day")
check("elle durdurma (/dur) her şeyden önce", risk(1.65, manual_pause=True).block == "paused")

print("7) Kumbara (kilometre taşları + fazla sermaye)")
dec = sweep_decision(16.5, 1.65, [], 10.0, 0.05, V, R)
check("kasa yatırılanın 10 katı -> kasanın %20'si aktarılır", dec == (3.3, "m0"), str(dec))
check("aynı taş ikinci kez çalışmaz, sonraki taş (20x) bekler", sweep_decision(16.5, 1.65, ["m0"], 10.0, 0.05, V, R) is None
      or sweep_decision(16.5, 1.65, ["m0"], 10.0, 0.05, V, R)[1] == "excess")
dec = sweep_decision(33.0, 1.65, ["m0"], 20.0, 0.05, V, R)
check("20x -> ikinci taş", dec and dec[1] == "m1", str(dec))
dec = sweep_decision(5.0, 1.65, [], 5.0, 0.05, V, R)
check("3x'te aktarım yok (büyümeye öncelik)", dec is None, str(dec))
wc = 0.5 / 0.06
dec = sweep_decision(12.0, 4.0, [], 12.0, 0.05, V, R)
check("kasa çalışma sermayesinin 1.25 katını aşarsa fazlası aktarılır", dec and dec[1] == "excess" and abs(dec[0] - (12.0 - wc)) < 1e-6,
      f"{dec} çalışma sermayesi {wc:.2f} SOL")
dec = sweep_decision(16.5, 1.65, [], 1.0, 0.05, V, R)
check("serbest SOL azsa açık pozisyon bozulmaz", dec and dec[0] <= 1.0 - 0.05, str(dec))

print(f"\nSONUÇ: {len(OK)} geçti, {len(FAIL)} kaldı")
if FAIL:
    print("KALANLAR:", FAIL)
    sys.exit(1)
