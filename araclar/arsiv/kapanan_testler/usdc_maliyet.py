"""2 Kas: USDC ile işlem ek maliyeti — son havuz tokenlarında aynı $ tutar için SOL->token ve USDC->token teklifleri
(+ geri dönüş) karşılaştırılır. Ayrıca /swap/v1/swap-instructions yolu (gerçek mod) hâlâ çalışıyor mu (gönderim yok)."""
import asyncio, json, sqlite3, time, httpx
A = json.load(open("settings.json", encoding="utf-8"))["anahtar"]
H = {"x-api-key": A["jupiter_api_key"]}
SOL, USDC = "So11111111111111111111111111111111111111112", "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
BOT = "CZ3Z" # yer tutucu değil: aşağıda cüzdan adresi DB'den
async def q(h, a, b, n):
    r = await h.get("https://api.jup.ag/swap/v1/quote", params={"inputMint": a, "outputMint": b, "amount": str(int(n)), "slippageBps": "800"}, headers=H)
    await asyncio.sleep(1.1)
    return r.json() if r.status_code == 200 else None
async def main():
    c = sqlite3.connect("veri/etre2.db")
    mints = [r[0] for r in c.execute("SELECT DISTINCT varlik FROM pozisyon WHERE taraf='spot' AND defter IN ('ana','ana_arsiv') AND acilis_ts>1793375820 ORDER BY acilis_ts DESC LIMIT 8")]
    async with httpx.AsyncClient(timeout=20) as h:
        qs = await q(h, SOL, USDC, 1e9); su = int(qs["outAmount"]) / 1e6
        sol_amt = 16 / su   # 200$ kasanın %8'i
        farklar = []
        for m in mints:
            a = await q(h, SOL, m, sol_amt * 1e9); b = await q(h, USDC, m, 16e6)
            if not a or not b: print(m[:6], "teklif yok"); continue
            ta, tb = int(a["outAmount"]), int(b["outAmount"])
            a2 = await q(h, m, SOL, ta); b2 = await q(h, m, USDC, tb)
            if not a2 or not b2: continue
            rt_sol = int(a2["outAmount"]) / 1e9 / sol_amt - 1; rt_usdc = int(b2["outAmount"]) / 1e6 / 16 - 1
            farklar.append(rt_usdc - rt_sol)
            print(f"{m[:6]} giriş token farkı {tb/ta-1:+.3%} · gidiş-dönüş SOL {rt_sol:+.2%} USDC {rt_usdc:+.2%} · rota {len(b['routePlan'])} adım")
        if farklar: print("ortalama ek maliyet (gidiş-dönüş, USDC - SOL):", f"{sum(farklar)/len(farklar):+.3%}", "n", len(farklar))
        # swap-instructions kuru deneme
        cuz = json.load(open("veri/cuzdan/spot_adres.json")) if False else None
        r = await h.post("https://api.jup.ag/swap/v1/swap-instructions", headers=H, json={"quoteResponse": qs,
             "userPublicKey": "CZ3ZwLrUxWNWJAnSQ7m6k1Dz3CjJ6tpxJdWBhSHzZ3mC", "wrapAndUnwrapSol": True, "dynamicComputeUnitLimit": True})
        j = r.json() if r.status_code == 200 else r.text[:200]
        print("swap-instructions:", r.status_code, "swapInstruction var" if isinstance(j, dict) and j.get("swapInstruction") else j)
asyncio.run(main())
