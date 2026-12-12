"""Bir kerelik yama: gerçek modda belirsiz alım/satımların mutabakatla uygulanması (spot masa)."""
from pathlib import Path

p = Path(__file__).resolve().parent.parent / "etre2" / "spot" / "masa.py"
s = p.read_text(encoding="utf-8")


def degistir(eski: str, yeni: str):
    global s
    assert eski in s, eski[:80]
    s = s.replace(eski, yeni)


degistir('''                r = await self.m.yurutucu.alim(mint, sol, pid)
                if r["durum"] != "tamam":''', '''                r = await self.m.yurutucu.alim(mint, sol, pid)
                if r["durum"] == "belirsiz":
                    self.m.db.guncelle("pozisyon", pid, {"durum": "belirsiz", "durum_json": {
                        "tx": r.get("islem_id"), "sol": sol, "su": su, "fark": fark, "teklif": token_q}})
                    self._karar(s["id"], "belirsiz", "onay bekleniyor")
                    self.m.db.olay("uyari", f"Gerçek alım sonucu belirsiz · {sembol} · mutabakat bekleniyor", taraf="spot",
                                   onem=3)
                    return
                if r["durum"] != "tamam":''')

degistir('''        giris = maliyet * su / token
        kayma = (giris / s["fiyat_usd"] - 1) if s.get("fiyat_usd") else None''', '''        self._acilis_yaz(pid, s, t, mint, sembol, token, maliyet, ucret, kira, imza, su, fark, token_q, now)

    def _acilis_yaz(self, pid, s, t, mint, sembol, token, maliyet, ucret, kira, imza, su, fark, token_q, now, gercek=None):
        gercek = self.gercek if gercek is None else gercek
        giris = maliyet * su / token
        kayma = (giris / s["fiyat_usd"] - 1) if s.get("fiyat_usd") else None''')

degistir('''ucret=ucret, gercek=1 if self.gercek else 0, imza=imza, neden="kopya",''',
         '''ucret=ucret, gercek=1 if gercek else 0, imza=imza, neden="kopya",''')
degistir('''"kaynak": s.get("kaynak"), "gercek": self.gercek, "ucret": ucret, "kira": kira})''',
         '''"kaynak": s.get("kaynak"), "gercek": gercek, "ucret": ucret, "kira": kira})''')

degistir('''                    if r["durum"] != "tamam":
                        self.m.db.olay("uyari", f"Gerçek satış {r['durum']} · {p['sembol']} · tekrar denenecek",''',
         '''                    if r["durum"] == "belirsiz":
                        dj = json.loads(p["durum_json"] or "{}")
                        dj["bekleyen_satis"] = {"tx": r.get("islem_id"), "neden": neden, "son": son, "sinyal": sinyal_id}
                        self.m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
                        self.m.db.olay("uyari", f"Gerçek satış sonucu belirsiz · {p['sembol']} · mutabakat bekleniyor",
                                       taraf="spot", onem=3)
                        return
                    if r["durum"] != "tamam":
                        self.m.db.olay("uyari", f"Gerçek satış {r['durum']} · {p['sembol']} · tekrar denenecek",''')

degistir('''            except Exception as e:  # noqa: BLE001
                log.warning("spot satış hatası %s: %s", p["sembol"], e)
                return
            now = time.time()
            kalan = 0.0 if son else p["kalan"] - miktar''', '''            except Exception as e:  # noqa: BLE001
                if getattr(e, "kod", None) == "token_yok" and gercek:
                    self._satis_yaz(p, p["kalan"], 0.0, 0.0, "cuzdanda_yok", su, None, sinyal_id, True, px_usd, gercek)
                    self.m.db.olay("uyari", f"{p['sembol']}: cüzdanda token kalmamış, pozisyon kapatıldı", taraf="spot",
                                   onem=3)
                    return
                log.warning("spot satış hatası %s: %s", p["sembol"], e)
                return
            self._satis_yaz(p, miktar, gelen, ucret, neden, su, imza, sinyal_id, son, px_usd, gercek, oran)

    def _satis_yaz(self, p, miktar, gelen, ucret, neden, su, imza, sinyal_id, son, px_usd, gercek, oran=1.0):
        """Satışı defterlere işler (sim dolumu, gerçek dolum ya da mutabakatla sonradan onaylanan dolum)."""
        if p:
            now = time.time()
            kalan = 0.0 if son else p["kalan"] - miktar''')

degistir('''    async def _ayna(self, s: dict, t: dict):''', '''    async def belirsiz_coz(self):
        """Sonucu belirsiz kalan gerçek alım/satımları, mutabakatın zincirden okuduğu sonuçla uygular."""
        for p in self.m.db.q("SELECT * FROM pozisyon WHERE taraf='spot' AND defter='ana' AND gercek=1 AND"
                             " (durum='belirsiz' OR (durum='acik' AND durum_json LIKE '%bekleyen_satis%'))"):
            dj = json.loads(p["durum_json"] or "{}")
            if p["durum"] == "belirsiz":
                tx = self.m.db.one("SELECT * FROM islem WHERE id=?", (dj.get("tx"),))
                if not tx or tx["durum"] in ("gonderiliyor", "belirsiz"):
                    continue
                if tx["durum"] != "tamam":
                    self.m.db.guncelle("pozisyon", p["id"], {"durum": "iptal", "cikis_neden": f"alım {tx['durum']}"})
                    continue
                d = json.loads(tx["ham"] or "{}").get("sonuc") or {}
                if not d.get("miktar"):
                    continue
                harcanan = max(0.0, -(d.get("sol") or 0))
                ucret = d.get("ucret") or 0
                kira = min(0.0021, max(0.0, harcanan - (dj.get("sol") or 0) - ucret))
                s = self.m.db.one("SELECT * FROM sinyal WHERE id=?", (p["sinyal_id"],)) or {}
                t = self.m.kayit.get(p["trader_id"]) or {"id": p["trader_id"], "durum": "oda"}
                self._acilis_yaz(p["id"], s, t, p["varlik"], p["sembol"], d["miktar"], harcanan - kira - ucret, ucret,
                                 kira, d.get("imza"), dj.get("su") or self.m.fiyat.sol_usd_hizli(), dj.get("fark"),
                                 dj.get("teklif"), time.time(), gercek=True)
                self.m.db.olay("sistem", f"Belirsiz alım onaylandı, pozisyon açıldı · {p['sembol']}", "spot", onem=2)
                continue
            b = dj.get("bekleyen_satis") or {}
            tx = self.m.db.one("SELECT * FROM islem WHERE id=?", (b.get("tx"),))
            if not tx or tx["durum"] in ("gonderiliyor", "belirsiz"):
                continue
            dj.pop("bekleyen_satis", None)
            self.m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
            if tx["durum"] == "tamam":
                d = json.loads(tx["ham"] or "{}").get("sonuc") or {}
                p = self.m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],))
                self._satis_yaz(p, d.get("miktar") or 0, max(0.0, d.get("sol") or 0), d.get("ucret") or 0, b.get("neden"),
                                self.m.fiyat.sol_usd_hizli(), d.get("imza"), b.get("sinyal"),
                                bool(b.get("son")) or (d.get("kalan") or 0) <= 0, p["son_fiyat"], True)

    async def _ayna(self, s: dict, t: dict):''')
p.write_text(s, encoding="utf-8")
print("yama uygulandı")
