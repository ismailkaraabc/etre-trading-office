"""25 Eki: pump akışı ilk canlı 10 dk'da 695 sinyalin 680'i tek bot cüzdandan (Mayhem Bot·ks) geldi: cüzdan başı izleyici
onu gürültü diye dışlamıştı, akış ise dışlananı 'izleyicide değil' sayıp alıyordu. Düzeltme: izleyicilerin gürültü listesindeki
cüzdanlar atlanır + akışın kendi oran sınırı (dakikada GURULTU_DK'den çok işlem -> 6 saat dışarıda)."""
import io
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]


def yama(ad, pairs):
    p = KOK / ad
    s = io.open(p, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (ad, a[:60], s.count(a))
        s = s.replace(a, b)
    io.open(p, "w", encoding="utf-8").write(s)


yama("etre2/zincir/pumpakis.py", [
    ('''    GURULTU_SAAT = 30            # saatte bundan çok işlem yapan cüzdan bot sayılır (keşfe alınmaz)''',
     '''    GURULTU_SAAT = 30            # saatte bundan çok işlem yapan cüzdan bot sayılır (keşfe alınmaz)
    GURULTU_DK = 6               # izlenen cüzdan dakikada bundan çok işlem yaparsa GURULTU_SN dışarıda (bot)
    GURULTU_SN = 6 * 3600'''),
    ('''        self._son_temiz = time.time()''',
     '''        self._son_temiz = time.time()
        self._dk: dict[str, deque] = {}                    # izlenen cüzdan -> son 60 sn işlem anları
        self.gurultu: dict[str, float] = {}                # cüzdan -> dışarı alındığı an'''),
    ('''        if w in self.m.izleyici_oda.cuzdanlar or w in self.m.izleyici_aday.cuzdanlar:
            self.say["atla_izleyici"] += 1                 # cüzdan başı izleyici kesin çözer (çift sinyal olmasın)
            return''',
     '''        if w in self.m.izleyici_oda.cuzdanlar or w in self.m.izleyici_aday.cuzdanlar:
            self.say["atla_izleyici"] += 1                 # cüzdan başı izleyici kesin çözer (çift sinyal olmasın)
            return
        if self._gurultulu(w):
            self.say["gurultu"] = self.say.get("gurultu", 0) + 1
            return'''),
    ('''    async def _havuz_bilgi(self, pool: str):''',
     '''    def _gurultulu(self, w: str) -> bool:
        now = time.time()
        g = self.gurultu.get(w)
        if g and now - g < self.GURULTU_SN:
            return True
        for iz in (self.m.izleyici_oda, self.m.izleyici_aday):          # izleyicinin dışladığı bot burada da dışarıda
            t = getattr(iz, "gurultu", {}).get(w)
            if t and now - t < iz.gurultu_suresi(w):
                return True
        q = self._dk.setdefault(w, deque())
        q.append(now)
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) > self.GURULTU_DK:
            self.gurultu[w] = now
            self._dk.pop(w, None)
            log.warning("pump akış: %s… dakikada %d+ işlem (bot) -> 6 saat dışarıda", w[:6], self.GURULTU_DK)
            return True
        if len(self._dk) > 20_000:
            self._dk = {a: d for a, d in self._dk.items() if d and now - d[-1] < 60}
        return False

    async def _havuz_bilgi(self, pool: str):'''),
])
yama("tests/test_pumpakis.py", [
    ('''    ok(P.b58(pk(23)) in m.kayit.eklenen and P.b58(pk(24)) not in m.kayit.eklenen, "saatlik keşif sınırı (2) uygulandı")''',
     '''    ok(P.b58(pk(23)) in m.kayit.eklenen and P.b58(pk(24)) not in m.kayit.eklenen, "saatlik keşif sınırı (2) uygulandı")
    # izlenen bot: dakikada 6'dan çok işlem -> dışarıda; izleyicinin gürültü listesindeki cüzdan da atlanır
    b = P.b58(pk(40))
    m.kayit.t[b] = {"id": 99, "cuzdan": b, "durum": "izleniyor"}
    n = len(m.sinyal)
    for i in range(12):
        await pa._olay(P.olay_coz(trade(50 + i, 40, 1_000_000_000, 1_000_000, True)), f"G{i}")
    ok(len(m.sinyal) - n == 6 and b in pa.gurultu, f"izlenen bot dakikada 6 işlemden sonra kesildi ({len(m.sinyal) - n})")
    c = P.b58(pk(41))
    m.kayit.t[c] = {"id": 100, "cuzdan": c, "durum": "izleniyor"}
    m.izleyici_aday.gurultu = {c: __import__("time").time()}
    m.izleyici_aday.gurultu_suresi = lambda a: 3600
    n = len(m.sinyal)
    await pa._olay(P.olay_coz(trade(60, 41, 1_000_000_000, 1_000_000, True)), "H1")
    ok(len(m.sinyal) == n, "izleyicinin dışladığı bot akıştan da alınmadı")'''),
])
print("tamam")
