"""v3 (14 Kas): sahipsiz abonelik kaçağı. İzleme listesinden çıkan cüzdanın aboneliği bırakılır; sunucu bırakma isteğini
uygulamazsa o abonelik bildirim göndermeye devam eder ve hiçbir cüzdana yazılamadığı için gürültü süzgeci / bütçe onu göremez.
İzleyici bunu sayar: SAHIPSIZ_TEKRAR'da bırakma isteğini yineler, SAHIPSIZ_KOPAR'da bağlantıyı yeniler. Yerel sahte WS sunucusu."""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import websockets

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2.zincir.izleyici import Izleyici  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


def bildirim(sid, i):
    return json.dumps({"jsonrpc": "2.0", "method": "logsNotification", "params": {"subscription": sid, "result": {
        "value": {"signature": f"imza{sid}-{i}", "err": None, "logs": ["Program 11111111111111111111111111111111 invoke [1]"]}}}})


async def senaryo(birakmayi_uygula_n: int | None, tolerans: float = 0.2, yalan_onay: bool = False):
    """Sunucu 'GUR' cüzdanının aboneliği için bırakma isteğini ilk (birakmayi_uygula_n − 1) kez yok sayar ve o aboneliğe
    bildirim yağdırır. None = hiç uygulamaz (yalnız yeni bağlantı kurtarır)."""
    durum = {"baglanti": 0, "birak_istek": 0, "gur_sid": None, "abone": []}

    async def sunucu(ws):
        durum["baglanti"] += 1
        bag = durum["baglanti"]
        sidler, canli, n = {}, set(), [0]

        async def yagdir(sid):
            i = 0
            while sid in canli:
                i += 1
                try:
                    await ws.send(bildirim(sid, f"{bag}-{i}"))
                except Exception:  # noqa: BLE001
                    return
                await asyncio.sleep(0.005)

        async for ham in ws:
            m = json.loads(ham)
            if m.get("method") == "logsSubscribe":
                n[0] += 1
                sid = bag * 1000 + n[0]
                a = m["params"][0]["mentions"][0]
                sidler[sid] = a
                durum["abone"].append((bag, a))
                await ws.send(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": sid}))
            elif m.get("method") == "logsUnsubscribe":
                sid = m["params"][0]
                if sidler.get(sid) == "GUR":
                    durum["birak_istek"] += 1
                    durum["gur_sid"] = sid
                    uygula = birakmayi_uygula_n is not None and durum["birak_istek"] >= birakmayi_uygula_n
                    if durum["birak_istek"] == 1 and not uygula:
                        canli.add(sid)                               # bırakılmadı: bildirim seli başlar
                        asyncio.ensure_future(yagdir(sid))
                    if uygula:
                        canli.discard(sid)
                    # 15 Kas: yalan_onay = sunucu "bırakıldı" der ama bildirim göndermeyi sürdürür (gerçek sızıntı)
                    await ws.send(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": bool(uygula) or yalan_onay}))
                else:
                    await ws.send(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": True}))

    s = await websockets.serve(sunucu, "127.0.0.1", 0)
    url = f"ws://127.0.0.1:{s.sockets[0].getsockname()[1]}"
    iz = Izleyici("aday", lambda: url, None, None, None, abone_paket=50, abone_ara=0.01)
    iz.SAHIPSIZ_TOLERANS_SN = tolerans                    # 15 Kas: bırakmadan sonraki yolda-bildirim toleransı (testte kısa)
    iz.ayarla({"A": "x", "B": "x", "GUR": "x"})
    g = asyncio.create_task(iz.calis())
    for _ in range(100):
        await asyncio.sleep(0.05)
        if iz.bagli and iz.abone == 3:
            break
    ilk = iz.bagli and iz.abone == 3
    iz.ayarla({"A": "x", "B": "x"})                      # GUR izleme listesinden çıktı -> aboneliği bırakılır
    for _ in range(200):
        await asyncio.sleep(0.05)
        if birakmayi_uygula_n is None and durum["baglanti"] >= 2 and iz.bagli and iz.abone == 2:
            break
        if birakmayi_uygula_n is not None and durum["birak_istek"] >= birakmayi_uygula_n:
            break
    await asyncio.sleep(0.6)
    sonuc = dict(ilk=ilk, baglanti=durum["baglanti"], birak=durum["birak_istek"], sahipsiz=iz.sahipsiz, kopma=iz.sahipsiz_kopma,
                 abone=iz.abone, bagli=iz.bagli, ikinci=[a for b, a in durum["abone"] if b == 2])
    s0 = iz.sahipsiz
    await asyncio.sleep(0.5)
    sonuc["sonra_artti"] = iz.sahipsiz - s0
    g.cancel()
    try:
        await g
    except (asyncio.CancelledError, Exception):  # noqa: BLE001
        pass
    s.close()
    await s.wait_closed()
    return sonuc, iz


async def rps_senaryo():
    """15 Kas: sunucu ilk bırakma isteğini istek sınırıyla (-32005) reddeder; izleyici kendisi yinelemeli, bağlantı korunmalı.
    Ayrıca çok cüzdan aynı anda bırakılınca istekler aralıklı gitmeli (abone_ara)."""
    durum = {"birak": [], "red": 0}

    async def sunucu(ws):
        n = [0]
        sidler = {}
        async for ham in ws:
            m = json.loads(ham)
            if m.get("method") == "logsSubscribe":
                n[0] += 1
                sidler[n[0]] = m["params"][0]["mentions"][0]
                await ws.send(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": n[0]}))
            elif m.get("method") == "logsUnsubscribe":
                sid = m["params"][0]
                durum["birak"].append((asyncio.get_running_loop().time(), sidler.get(sid)))
                if sidler.get(sid) == "GUR" and not durum["red"]:
                    durum["red"] += 1
                    await ws.send(json.dumps({"jsonrpc": "2.0", "id": m["id"], "error": {
                        "code": -32005, "message": "You've exceeded the RPS limit"}}))
                else:
                    await ws.send(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": True}))

    s = await websockets.serve(sunucu, "127.0.0.1", 0)
    url = f"ws://127.0.0.1:{s.sockets[0].getsockname()[1]}"
    iz = Izleyici("aday", lambda: url, None, None, None, abone_paket=1, abone_ara=0.05)
    cz = {f"C{i}": "x" for i in range(6)}
    iz.ayarla({**cz, "GUR": "x"})
    g = asyncio.create_task(iz.calis())
    for _ in range(100):
        await asyncio.sleep(0.05)
        if iz.bagli and iz.abone == 7:
            break
    iz.ayarla({"C0": "x"})                                  # 6 cüzdan birden çıktı
    for _ in range(160):
        await asyncio.sleep(0.05)
        if sum(1 for _, a in durum["birak"] if a == "GUR") >= 2:
            break
    await asyncio.sleep(0.2)
    zam = sorted(t for t, a in durum["birak"])
    araliklar = [b - a for a, b in zip(zam, zam[1:])][:4]
    sonuc = dict(gur=sum(1 for _, a in durum["birak"] if a == "GUR"), toplam=len(durum["birak"]), kopma=iz.kopma,
                 bagli=iz.bagli, abone=iz.abone, aralik_min=min(araliklar) if araliklar else 0)
    g.cancel()
    try:
        await g
    except (asyncio.CancelledError, Exception):  # noqa: BLE001
        pass
    s.close()
    await s.wait_closed()
    return sonuc


async def aclik_senaryo():
    """15 Kas: liste sürekli değişirken (canlıda aday/lab sırası) izleyici sunucu yanıtlarını okuyabilmeli. Önceden her
    değişiklikte eşitleme yapılıp `continue` edildiği için yanıtlar okunmuyor, abonelik sayısı 0 kalıyordu."""
    async def sunucu(ws):
        n = [0]
        async for ham in ws:
            m = json.loads(ham)
            if m.get("method") == "logsSubscribe":
                n[0] += 1
                await ws.send(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": n[0]}))
            elif m.get("method") == "logsUnsubscribe":
                await ws.send(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": True}))

    s = await websockets.serve(sunucu, "127.0.0.1", 0)
    url = f"ws://127.0.0.1:{s.sockets[0].getsockname()[1]}"
    iz = Izleyici("aday", lambda: url, None, None, None, abone_paket=1, abone_ara=0.1)
    taban = {f"C{i}": "x" for i in range(20)}
    iz.ayarla(dict(taban))
    g = asyncio.create_task(iz.calis())
    en_cok = 0
    for i in range(80):                                     # 8 sn boyunca listeyi her 0,1 sn'de değiştir (5 cüzdan girer/çıkar)
        iz.ayarla({**taban, **{f"X{i % 2}-{k}": "x" for k in range(5)}})
        await asyncio.sleep(0.1)
        en_cok = max(en_cok, iz.abone)
    g.cancel()
    try:
        await g
    except (asyncio.CancelledError, Exception):  # noqa: BLE001
        pass
    s.close()
    await s.wait_closed()
    return en_cok


async def ana():
    # ---- 5) 15 Kas: liste sürekli değişirken yanıtlar okunur (abonelik sayısı gerçekten artar)
    en_cok = await aclik_senaryo()
    ok(en_cok >= 20, f"sürekli liste değişiminde abonelik yanıtları okundu (en çok {en_cok} abonelik)")
    # ---- 4) 15 Kas: istek sınırıyla reddedilen bırakma yinelenir; toplu bırakma aralıklı gider
    r = await rps_senaryo()
    ok(r["gur"] == 2, f"sınırla reddedilen bırakma yinelendi ({r})")
    ok(r["kopma"] == 0 and r["bagli"] and r["abone"] == 1, f"bağlantı korundu, tek abonelik kaldı ({r})")
    ok(r["aralik_min"] >= 0.04, f"toplu bırakma aralıklı gönderildi (en kısa aralık {r['aralik_min']:.3f} sn)")

    # ---- 1) sunucu bırakmayı HİÇ uygulamıyor: eşikte bağlantı yenilenir, yeni bağlantıda GUR yok, sel durur
    r, iz = await senaryo(None)
    ok(r["ilk"], "üç cüzdana abone olundu")
    ok(r["birak"] == 2, f"bırakma isteği bir kez yinelendi ({r['birak']})")
    ok(r["kopma"] == 1 and r["baglanti"] == 2, f"sahipsiz selinde bağlantı yenilendi (kopma {r['kopma']}, bağlantı {r['baglanti']})")
    ok(sorted(r["ikinci"]) == ["A", "B"], f"yeni bağlantıda yalnız istenen cüzdanlar ({r['ikinci']})")
    # 15 Kas: toplam sahipsiz sayısı tolerans süresindeki (yolda) bildirimleri de içerir; eşik yalnız tolerans sonrasını sayar
    # 28 Kas: üst sınır sahte sunucunun tolerans süresinde gönderebildiği bildirim sayısına (makine hızına) bağlı; 3000 hızlı
    # makinede kıl payı aşılıyordu (3014–3071). Anlamlı sınır bağlantı başı toplam tavandır (SAHIPSIZ_TOPLAM).
    ok(iz.SAHIPSIZ_KOPAR <= r["sahipsiz"] <= 6000, f"kaçak eşikte kesildi ({r['sahipsiz']} bildirim, tolerans dahil)")
    ok(r["sonra_artti"] == 0 and r["bagli"] and r["abone"] == 2, f"sel durdu, izleyici bağlı ({r['sonra_artti']})")
    ok(iz.durum().get("sahipsiz_kopma") == 1, "sayaç durum çıktısında")

    # ---- 2) ilk bırakma isteği kaybolmuş, yinelenen uygulanıyor: bağlantı yenilenmeden durur
    r, iz = await senaryo(2)
    ok(r["birak"] == 2 and r["baglanti"] == 1 and r["kopma"] == 0, f"yinelenen bırakma yetti, bağlantı korundu ({r})")
    ok(iz.SAHIPSIZ_TEKRAR <= r["sahipsiz"] <= 6000 and r["sonra_artti"] == 0, f"sel yinelemede durdu ({r['sahipsiz']}, tolerans dahil)")

    # ---- 3b) 15 Kas: bırakmadan hemen sonra gelen bildirimler (tolerans içinde) bağlantıyı koparmaz
    # (28 Kas: toplam sahipsiz tavanı bu senaryoda devre dışı — sahte sunucu saniyede binlerce bildirim yağdırıyor; tavan 3b2'de sınanır)
    eski_tavan = Izleyici.SAHIPSIZ_TOPLAM
    Izleyici.SAHIPSIZ_TOPLAM = 10 ** 9
    try:
        r, iz = await senaryo(None, tolerans=60.0)
    finally:
        Izleyici.SAHIPSIZ_TOPLAM = eski_tavan
    ok(r["kopma"] == 0 and r["baglanti"] == 1 and r["birak"] == 1, f"tolerans içinde sel bağlantıyı koparmadı ({r['kopma']}, {r['baglanti']})")

    # ---- 3b2) 28 Kas: tolerans içinde bile olsa bağlantı başına TOPLAM sahipsiz tavanı aşılırsa bağlantı yenilenir ve seli
    # gönderen cüzdan izleme dışına alınır (her motor başlatmasında ~60 bin bildirimlik kota kaçağı)
    eski_tavan = Izleyici.SAHIPSIZ_TOPLAM
    Izleyici.SAHIPSIZ_TOPLAM = 300
    try:
        r, iz = await senaryo(None, tolerans=60.0)
    finally:
        Izleyici.SAHIPSIZ_TOPLAM = eski_tavan
    ok(r["kopma"] == 1 and r["baglanti"] == 2, f"toplam sahipsiz tavanı bağlantıyı yeniledi ({r['kopma']}, {r['baglanti']})")
    ok(300 <= r["sahipsiz"] <= 1500 and r["sonra_artti"] == 0, f"sel tavanda kesildi ({r['sahipsiz']})")
    ok("GUR" in iz.gurultu, "seli gönderen cüzdan izleme dışına alındı")

    # ---- 3c) 15 Kas: sunucu bırakmayı ONAYLAYIP bildirim göndermeyi sürdürürse tolerans beklenmez, bağlantı yenilenir
    r, iz = await senaryo(None, tolerans=60.0, yalan_onay=True)
    ok(r["kopma"] == 1 and r["baglanti"] == 2, f"onaylı bırakmadan sonra gelen sel bağlantıyı yeniledi ({r['kopma']}, {r['baglanti']})")

    # ---- 3) sunucu bırakmayı hemen uyguluyor (olağan durum): sahipsiz yok, yineleme yok
    r, iz = await senaryo(1)
    ok(r["birak"] == 1 and r["sahipsiz"] == 0 and r["baglanti"] == 1 and r["kopma"] == 0, f"olağan bırakmada ek iş yok ({r})")


def main():
    asyncio.run(ana())
    print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
    return 1 if KALAN else 0


if __name__ == "__main__":
    sys.exit(main())
