"""25 Eki: 'Helius kotası doldu' uyarısı motorun her yeniden başlamasında tekrarlandı (30 dk'da 8 Telegram uyarısı): günde-bir
sınırı süreç belleğindeydi. Kota anı ve son uyarı veritabanında (meta) saklanır; açılışta kota durumu meta'dan yüklenir
(Helius'a boşuna 429 denemesi de yapılmaz)."""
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


yama("etre2/zincir/rpc.py", [
    ('''            if self.kota_bildir and time.time() - self._son_bildirim >= 86400:   # kota ay sonuna dek dolu kalır: günde bir uyarı
                self._son_bildirim = time.time()
                try:''',
     '''            if self.kota_bildir:               # günde-bir sınırı çağıranda (motor: veritabanında, yeniden başlatmaya dayanıklı)
                try:'''),
    ('''        self.kota_bildir = None              # kota ilk dolduğunda çağrılır (motor: olay/Telegram uyarısı)
        self._son_bildirim = 0.0''',
     '''        self.kota_bildir = None              # kota ilk dolduğunda çağrılır (motor: olay/Telegram uyarısı)'''),
])
yama("etre2/motor.py", [
    ('''        self.helius.kota_bildir = lambda neden: self.db.olay(
            "uyari", f"Helius kotası doldu ({neden}): ana oda izleme ve RPC 1 saat yedek sağlayıcıda", onem=3)''',
     '''        def kota_bildir(neden):
            now = time.time()
            self.db.meta_yaz("helius_kota_ts", now)
            if now - float(self.db.meta("helius_kota_uyari") or 0) >= 86400:   # kota ay sonuna dek dolu kalır: günde bir
                self.db.meta_yaz("helius_kota_uyari", now)
                self.db.olay("uyari", f"Helius kotası doldu ({neden}): ana oda izleme ve RPC yedek sağlayıcıda", onem=3)
        self.helius.kota_bildir = kota_bildir
        self.helius.kota_ts = float(self.db.meta("helius_kota_ts") or 0)'''),
])
yama("tests/test_rpc_kota.py", [
    ('''    h.kota_isaretle("tekrar")
    ok(len(bildirim) == 1, "kota süresi içinde ikinci bildirim yok")''',
     '''    h.kota_isaretle("tekrar")
    ok(len(bildirim) == 1, "kota süresi içinde ikinci bildirim yok")
    h.kota_ts = 0
    h.kota_isaretle("süre bitti, yine dolu")
    ok(len(bildirim) == 2, "kota yeniden dolunca çağırana bildirilir (günde-bir sınırı motorda)")'''),
])
print("tamam")
