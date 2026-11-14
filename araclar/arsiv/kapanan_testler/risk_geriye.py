"""2 Kas: rug filtresi (fiyat.guvenlik) son ana spot işlemlerinden hangilerini elerdi ve onların sonucu ne idi."""
import asyncio, json, sqlite3, sys, httpx
sys.path.insert(0, ".")
URL = json.load(open("settings.json", encoding="utf-8"))["anahtar"]["rpc2_http"]

async def main():
    c = sqlite3.connect("veri/etre2.db")
    rows = c.execute("SELECT varlik, sembol, sonuc_pct, pnl, durum FROM pozisyon WHERE taraf='spot' AND defter IN ('ana','ana_arsiv')"
                     " AND acilis_ts > ? AND maliyet IS NOT NULL ORDER BY acilis_ts DESC", (float(sys.argv[1]) if len(sys.argv) > 1 else 0,)).fetchall()
    async with httpx.AsyncClient(timeout=20) as h:
        say = {}
        for mint, sem, s, pnl, d in rows:
            r = (await h.post(URL, json={"jsonrpc": "2.0", "id": 1, "method": "getAccountInfo",
                                         "params": [mint, {"encoding": "jsonParsed"}]})).json()
            info = ((((r.get("result") or {}).get("value") or {}).get("data") or {}).get("parsed") or {}).get("info") or {}
            bay = []
            if info.get("mintAuthority"): bay.append("mint")
            if info.get("freezeAuthority"): bay.append("freeze")
            for e in info.get("extensions") or []:
                if e.get("extension") in ("permanentDelegate", "transferHook", "nonTransferable", "pausableConfig"): bay.append(e["extension"])
            k = ",".join(bay) or "temiz"
            a = say.setdefault(k, [0, 0.0, []]); a[0] += 1; a[1] += pnl or 0; a[2].append(round((s or 0) * 100, 1))
        for k, (n, p, l) in say.items():
            print(f"{k:20s} n={n:3d} pnl={p:+.4f} SOL  sonuçlar%={l[:15]}")

asyncio.run(main())
