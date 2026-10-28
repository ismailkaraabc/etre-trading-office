"""Jupiter tek kapı testleri (ağ yok; sahte HTTP): API anahtarı, api.jup.ag geçişi, istemci tarafı istek sınırı,
öncelik (gerçek giriş/çıkış önce, ölçümler yedeği kullanmaz), sunucu limit başlıklarına uyum, SOL fiyatı paylaşımı.
Çalıştırma: python tests/test_jupiter.py   (proje kökünden)
"""
import asyncio
import sys
import tempfile
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fomokiller.config import Settings  # noqa: E402
from fomokiller.pricing import Jupiter, QuoteError  # noqa: E402
from fomokiller.solana import WSOL  # noqa: E402

OK, FAIL = [], []


def check(name, cond):
    (OK if cond else FAIL).append(name)
    print(("  ✓ " if cond else "  ✗ ") + name)


def jup(handler, limits=(10, 10.0, 3), headers=None):
    j = Jupiter(lambda: "https://api.jup.ag", None, min_interval=0, headers_fn=lambda: headers or {},
                limits_fn=lambda: limits)
    j.client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return j


def test_config():
    print("1) Anahtar varsa api.jup.ag + x-api-key; yoksa eski ayar")
    d = Path(tempfile.mkdtemp())
    cfg = Settings(d / "settings.json")
    check("anahtarsız: api.jup.ag, başlık yok", "api.jup.ag" in cfg.jup_base and cfg.jup_headers == {})
    cfg.update({"keys": {"jupiter_api_key": "jup_test"}})
    check("anahtarlı: api.jup.ag", cfg.jup_base == "https://api.jup.ag")
    check("anahtarlı: x-api-key başlığı", cfg.jup_headers == {"x-api-key": "jup_test"})
    cfg.update({"endpoints": {"jupiter": "https://ozel.example/"}})
    check("elle verilmiş başka adres korunur", cfg.jup_base == "https://ozel.example")


async def test_limiter():
    print("2) İstemci tarafı istek sınırı ve öncelik")
    seen = []

    def ok(req):
        seen.append(req)
        return httpx.Response(200, json={"outAmount": "1000"})
    j = jup(ok, limits=(4, 1.0, 1), headers={"x-api-key": "k"})
    await j.quote("A", "B", 10)
    check("isteğe x-api-key eklendi", seen[0].headers.get("x-api-key") == "k")
    t0 = time.monotonic()
    for _ in range(4):
        await j.quote("A", "B", 10)
    took = time.monotonic() - t0
    check(f"pencere dolunca (4/1 sn) bekledi ({took:.2f} sn)", took >= 0.9)

    j2 = jup(ok, limits=(4, 1.0, 1))
    for _ in range(3):
        await j2.quote("A", "B", 10)
    t0 = time.monotonic()
    low = asyncio.create_task(j2.quote("A", "B", 10, low=True))
    hi = asyncio.create_task(j2.quote("A", "B", 10))
    await hi
    hi_t = time.monotonic() - t0
    await low
    low_t = time.monotonic() - t0
    check(f"son hak gerçek işleme ayrıldı: öncelikli hemen ({hi_t:.2f} sn), ölçüm pencere boşalınca ({low_t:.2f} sn)",
          hi_t < 0.2 and low_t >= 0.8)

    j3 = jup(ok, limits=(2, 5.0, 1))
    j3.LOW_GIVE_UP = 0.3
    await j3.quote("A", "B", 10)
    try:
        await j3.quote("A", "B", 10, low=True)
        skipped = False
    except QuoteError:
        skipped = True
    check("ölçüm sırası gelmezse atlanır (gerçek işlemi bekletmez)", skipped and j3.skipped == 1)
    for c in (j.client, j2.client, j3.client):
        await c.aclose()


async def test_headers():
    print("3) Sunucunun limit başlıklarına uyum")
    state = {"n": 0}

    def h429(req):
        state["n"] += 1
        if state["n"] == 1:
            return httpx.Response(429, headers={"x-ratelimit-remaining": "0",
                                                "x-ratelimit-reset": str(int(time.time()) + 1)})
        return httpx.Response(200, json={"outAmount": "5"})
    j = jup(h429)
    t0 = time.monotonic()
    q = await j.quote("A", "B", 10)
    check(f"429 -> sıfırlanma anına kadar bekleyip tekrar denedi ({time.monotonic() - t0:.1f} sn)",
          q["outAmount"] == "5" and j.limited == 1 and time.monotonic() - t0 >= 0.4)

    def low_left(req):
        return httpx.Response(200, json={"outAmount": "5"}, headers={"x-ratelimit-remaining": "2",
                                                                    "x-ratelimit-reset": str(int(time.time()) + 2)})
    j2 = jup(low_left, limits=(10, 10.0, 3))
    await j2.quote("A", "B", 10)
    j2.LOW_GIVE_UP = 0.3
    try:
        await j2.quote("A", "B", 10, low=True)
        waited = False
    except QuoteError:
        waited = True
    t0 = time.monotonic()
    await j2.quote("A", "B", 10)
    check("sunucuda hak yedeğe inince ölçüm bekler, gerçek işlem beklemez", waited and time.monotonic() - t0 < 0.2)
    await j.client.aclose()
    await j2.client.aclose()


async def test_prices():
    print("4) Fiyat isteği SOL fiyatını da tazeler (ayrı istek harcanmaz)")
    calls = []

    def price(req):
        calls.append(str(req.url))
        return httpx.Response(200, json={WSOL: {"usdPrice": 150.0}, "M": {"usdPrice": 0.5}})
    j = jup(price)
    out = await j.prices_usd(["M", WSOL])
    n = len(calls)
    s = await j.sol_usd()
    check("fiyatlar okundu", out == {"M": 0.5, WSOL: 150.0})
    check("sol_usd önbellekten (yeni istek yok)", s == 150.0 and len(calls) == n)
    r = await j.get("https://api.jup.ag/tokens/v2/search", params={"query": "M"})
    check("token araması aynı kapıdan (düşük öncelik)", r.status_code == 200 and "tokens/v2/search" in calls[-1])
    await j.client.aclose()


async def main():
    test_config()
    await test_limiter()
    await test_headers()
    await test_prices()
    print(f"\nSONUÇ: {len(OK)} geçti, {len(FAIL)} kaldı")
    if FAIL:
        print("KALANLAR:", FAIL)
        sys.exit(1)


asyncio.run(main())
