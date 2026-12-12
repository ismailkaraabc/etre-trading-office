"""21 Eki denetim: spot ana pozisyon güvenlik ağı. Trader'ın satışı kaçarsa (izlemeden çıkma, WS kopması, akışta
olmayan satış) pozisyon trader'sız kalıyordu (DOPE: trader bakiyesi 0, bizde açık). 10 dk'da bir: açık spot ana
pozisyonu olan trader'ın o tokendaki bakiyesi zincirden okunur; art arda 2 okumada 0 ise ayna tam satış."""
from pathlib import Path

KOK = Path(__file__).resolve().parents[1] / "etre2"


def yama(yol, ciftler):
    p = KOK / yol
    s = p.read_text(encoding="utf-8")
    for eski, yeni in ciftler:
        assert s.count(eski) == 1, f"{yol}: {s.count(eski)} eşleşme: {eski[:70]}"
        s = s.replace(eski, yeni, 1)
    p.write_text(s, encoding="utf-8")


yama("spot/masa.py", [
    ('''    async def _sat(self, p: dict, oran: float, neden: str, px_usd: float, su: float, sinyal_id: int | None = None):''',
     '''    async def bakiye_mutabakat(self):
        """Güvenlik ağı: açık ana pozisyonun trader'ı o tokeni artık tutmuyorsa (art arda 2 okuma, pozisyon 5 dk+)
        satışı kaçırmışız demektir -> ayna tam satış (neden trader_satti, ayrıntı bakiye_0)."""
        for p in self.m.db.q("SELECT * FROM pozisyon WHERE taraf='spot' AND defter='ana' AND durum='acik' AND acilis_ts<?",
                             (time.time() - 300,)):
            t = self.m.kayit.get(p["trader_id"])
            if not t or not t.get("cuzdan"):
                continue
            try:
                r = await self.m.helius.call("getTokenAccountsByOwner", [t["cuzdan"], {"mint": p["varlik"]},
                                                                         {"encoding": "jsonParsed"}])
            except Exception:  # noqa: BLE001
                continue
            if not isinstance(r, dict) or "value" not in r:
                continue
            miktar = sum(float(((a.get("account") or {}).get("data") or {}).get("parsed", {}).get("info", {})
                               .get("tokenAmount", {}).get("uiAmount") or 0) for a in r["value"])
            dj = json.loads(p["durum_json"] or "{}")
            if miktar > 0:
                if dj.get("bakiye0"):
                    dj.pop("bakiye0")
                    self.m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
                continue
            if not dj.get("bakiye0"):
                dj["bakiye0"] = time.time()
                self.m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
                continue
            log.info("bakiye mutabakatı: %s %s tokenı artık tutmuyor -> ayna satış (#%d)", ad(t), kisa(p["varlik"]), p["id"])
            self.m.db.olay("uyari", f"{ad(t)} · {p['sembol'] or kisa(p['varlik'])}: trader'ın satışı kaçmış (bakiyesi 0), "
                                    "pozisyon trader'la eşitlendi", taraf="spot", kim=str(t["id"]), onem=1)
            su = await self.m.fiyat.sol_usd()
            await self._sat(p, 1.0, "trader_satti", p["son_fiyat"], su)

    async def _sat(self, p: dict, oran: float, neden: str, px_usd: float, su: float, sinyal_id: int | None = None):'''),
])
yama("motor.py", [
    ('''        g(dongu("belirsiz", self.spot_masa.belirsiz_coz, 30, ilk=20), "belirsiz")''',
     '''        g(dongu("belirsiz", self.spot_masa.belirsiz_coz, 30, ilk=20), "belirsiz")
        g(dongu("bakiye_mutabakat", self.spot_masa.bakiye_mutabakat, 600, ilk=180), "bakiye_mutabakat")'''),
])
print("bakiye mutabakatı yaması tamam")
