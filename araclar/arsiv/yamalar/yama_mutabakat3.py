"""21 Eki denetim 3: spot bakiye mutabakatı rpc2'de sessizce çalışmıyordu (Chainstack ücretsiz plan
getTokenAccountsByOwner'ı reddediyor: 'Method requires plan upgrade'). Yeni yol: trader'ın iki token programındaki
ATA adresi hesaplanır, getMultipleAccounts (rpc2, 100'lük toplu; Helius kredisi yok) ile okunur. Hesap yoksa/kapalıysa
bakiye 0. Okuma başarısızsa o tur atlanır (yanlışlıkla satış yok)."""
from pathlib import Path

KOK = Path(__file__).resolve().parents[1] / "etre2"
p = KOK / "spot" / "masa.py"
s = p.read_text(encoding="utf-8")
a = s.index("    async def _trader_bakiye(self, cuzdan: str, mint: str) -> float | None:")
b = s.index("    async def _sat(self, p: dict, oran: float, neden: str")
s = s[:a] + '''    async def _trader_bakiyeler(self, ciftler: list[tuple[str, str]]) -> dict[tuple[str, str], float]:
        """[(cüzdan, mint)] -> {(cüzdan, mint): bakiye}. Trader'ın iki token programındaki ATA'sı getMultipleAccounts ile
        (rpc2'ye gider, 100'lük toplu) okunur; hesap yoksa 0. Okunamayan çift sonuçta yer almaz."""
        from ..zincir import TOKEN, TOKEN_2022
        from ..zincir.ayristir import ata_adresi
        adres = []
        for w, mint in ciftler:
            try:
                adres += [((w, mint), ata_adresi(w, mint, TOKEN)), ((w, mint), ata_adresi(w, mint, TOKEN_2022))]
            except Exception:  # noqa: BLE001
                continue
        out: dict = {}
        for i in range(0, len(adres), 100):
            parca = adres[i:i + 100]
            try:
                r = await self.m.rpc.call("getMultipleAccounts", [[x[1] for x in parca], {"encoding": "jsonParsed"}])
            except Exception:  # noqa: BLE001
                continue
            vals = (r or {}).get("value") if isinstance(r, dict) else None
            if not isinstance(vals, list) or len(vals) != len(parca):
                continue
            for (k, _), v in zip(parca, vals):
                miktar = 0.0
                if v:
                    try:
                        miktar = float(v["data"]["parsed"]["info"]["tokenAmount"]["uiAmount"] or 0)
                    except (KeyError, TypeError, ValueError):
                        miktar = 0.0
                out[k] = out.get(k, 0.0) + miktar
        return out

    async def bakiye_mutabakat(self):
        """Güvenlik ağı: açık pozisyonun (ana her turda, lab 30 dk'da bir) trader'ı o tokeni artık tutmuyorsa
        (art arda 2 okuma, pozisyon 5 dk+) satışı kaçırmışız demektir -> ayna tam satış."""
        now = time.time()
        bak = []
        for p in self.m.db.q("SELECT * FROM pozisyon WHERE taraf='spot' AND defter IN ('ana','lab') AND durum='acik'"
                             " AND acilis_ts<? ORDER BY defter", (now - 300,)):
            t = self.m.kayit.get(p["trader_id"])
            if not t or not t.get("cuzdan"):
                continue
            dj = json.loads(p["durum_json"] or "{}")
            if p["defter"] == "lab" and now - float(dj.get("bk_ts") or 0) < 1800 and not dj.get("bakiye0"):
                continue
            bak.append((p, t))
        if not bak:
            return
        bakiye = await self._trader_bakiyeler(list({(t["cuzdan"], p["varlik"]) for p, t in bak}))
        for p, t in bak:
            miktar = bakiye.get((t["cuzdan"], p["varlik"]))
            if miktar is None:
                continue
            dj = json.loads((self.m.db.one("SELECT durum_json FROM pozisyon WHERE id=?", (p["id"],)) or {})
                            .get("durum_json") or "{}")
            dj["bk_ts"] = now
            if miktar > 0:
                dj.pop("bakiye0", None)
                self.m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
                continue
            if not dj.get("bakiye0"):
                dj["bakiye0"] = now
                self.m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
                continue
            self.m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
            log.info("bakiye mutabakatı (%s): %s %s tokenı artık tutmuyor -> ayna satış (#%d)", p["defter"], ad(t),
                     kisa(p["varlik"]), p["id"])
            if p["defter"] == "lab":
                self.m.spot_lab._ayna({"varlik": p["varlik"], "oran": 1.0, "fiyat_usd": None}, t)
                continue
            self.m.db.olay("uyari", f"{ad(t)} · {p['sembol'] or kisa(p['varlik'])}: trader'ın satışı kaçmış (bakiyesi 0), "
                                    "pozisyon trader'la eşitlendi", taraf="spot", kim=str(t["id"]), onem=1)
            su = await self.m.fiyat.sol_usd()
            await self._sat(p, 1.0, "trader_satti", p["son_fiyat"], su)

''' + s[b:]
p.write_text(s, encoding="utf-8")
print("mutabakat 3 yaması tamam")
