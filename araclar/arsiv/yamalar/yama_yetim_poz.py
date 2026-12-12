"""21 Eki denetim: izlemeden çıkarılan (cikarildi) trader'ın açık pozisyonu yetim kalıyordu.
_zincir/_akis/_kal_olay IZLENIR dışındaki trader'ın TÜM sinyalini atıyordu -> trader satsa da biz satmıyorduk,
pozisyon yalnız stop/süreli stopla kapanıyordu (o an: spot ana 1, spot lab 13 yetim).
- motor._izlenir: IZLENIR ya da açık pozisyonu varsa yalnız ÇIKIŞ sinyali (spot sell; kaldıraç close/reduce/flip) geçer.
- kadro._kapasite: açık (ana ya da lab) pozisyonu olan trader izlemeden çıkarılmaz."""
from pathlib import Path

KOK = Path(__file__).resolve().parents[1] / "etre2"


def yama(yol, ciftler):
    p = KOK / yol
    s = p.read_text(encoding="utf-8")
    for eski, yeni, adet in ciftler:
        assert s.count(eski) == adet, f"{yol}: {s.count(eski)} eşleşme: {eski[:70]}"
        s = s.replace(eski, yeni)
    p.write_text(s, encoding="utf-8")


yama("motor.py", [
    ('''    def _ilk_mi(self, tid: int, mint: str, ts: float, sid: int) -> bool:''',
     '''    def _izlenir(self, t: dict | None, cikis: bool) -> bool:
        """IZLENIR durumdaki trader'ın her sinyali; izlemeden çıkmış ama açık pozisyonu kalmış trader'ın
        yalnız çıkış sinyali (satış/kapatma) işlenir: pozisyon trader'la birlikte kapanır, yetim kalmaz."""
        if not t:
            return False
        if t["durum"] in IZLENIR:
            return True
        return cikis and bool(self.db.val("SELECT 1 FROM pozisyon WHERE trader_id=? AND durum IN ('acik','aciliyor')"
                                          " LIMIT 1", (t["id"],), 0))

    def _ilk_mi(self, tid: int, mint: str, ts: float, sid: int) -> bool:''', 1),
    ('''        t = self.kayit.cuzdanla(ev["cuzdan"])
        if not t or t["durum"] not in IZLENIR:
            return''', '''        t = self.kayit.cuzdanla(ev["cuzdan"])
        if not self._izlenir(t, ev["yon"] == "sell"):
            return''', 1),
    ('''        t = self.kesif.akis_trader(a)
        if not t or t["durum"] not in IZLENIR:
            return
        self.eslesme.akis(a, t)''', '''        t = self.kesif.akis_trader(a)
        if not self._izlenir(t, a.get("alertType") == "sell"):
            return
        if t["durum"] in IZLENIR:
            self.eslesme.akis(a, t)''', 1),
    ('''            (x for x in self.kayit.liste("kaldirac") if x["kimlik"] == e["adres"]), None)
        if not t or t["durum"] not in IZLENIR:
            return''', '''            (x for x in self.kayit.liste("kaldirac") if x["kimlik"] == e["adres"]), None)
        if not self._izlenir(t, e["eylem"] in ("close", "reduce", "flip")):
            return''', 1),
])

yama("kadro.py", [
    ('''        now = time.time()
        # uzun dönem keşif kohortu/kontrolü ölçüm süresince (14 gün) çıkarılmaz: önceden kayıtlı deney bozulmasın
        aday_olmayan = [t for t in izl if t["durum"] in ("izleniyor", "elendi")''',
     '''        now = time.time()
        # açık (ana/lab) pozisyonu olan çıkarılmaz: çıkış sinyali izlenmeli, pozisyon yetim kalmasın
        acik = {r["trader_id"] for r in self.m.db.q("SELECT DISTINCT trader_id FROM pozisyon WHERE taraf=? AND"
                                                     " durum IN ('acik','aciliyor')", (self.taraf,))}
        # uzun dönem keşif kohortu/kontrolü ölçüm süresince (14 gün) çıkarılmaz: önceden kayıtlı deney bozulmasın
        aday_olmayan = [t for t in izl if t["durum"] in ("izleniyor", "elendi") and t["id"] not in acik''', 1),
])
print("yetim pozisyon yaması tamam")
