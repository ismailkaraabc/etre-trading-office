"""Ajan çerçevesi: not/mesaj/öneri, tick hatası izolasyonu, kural defteri, akşam toplantısı, öneri uygulama (sahte çekirdek)."""
import asyncio
import tempfile
import time
from pathlib import Path

from _ortak import check, bitir
from etre import ajan as ajanmod
from etre.arsiv import Arsiv
from etre.ayar import Ayar

d = tempfile.mkdtemp()
ajanmod.AJANLAR_DIR = Path(d) / "ajanlar"


class A1(ajanmod.Ajan):
    ad, unvan, oda, aralik = "a1", "Birinci", "kasa", 10.0

    async def tick(self):
        self.not_yaz("x", "merhaba", onem=2)
        self.mesaj("a2", "selam", "veri geldi", {"n": 1})

    def rapor(self, since):
        r = super().rapor(since)
        r["oneriler"].append({"baslik": "ayar", "metin": "lab2 kaldıraç 2", "uygula": {"tur": "etre_ayar", "patch": {"lab2": {"max_leverage": 2}}}})
        r["oneriler"].append({"baslik": "canlı", "metin": "pool_max", "uygula": {"tur": "canli_ayar", "patch": {"scout": {"pool_max": 100}}}})
        return r


class A2(ajanmod.Ajan):
    ad, unvan, oda, aralik = "a2", "İkinci", "lab1", 10.0

    async def tick(self):
        raise RuntimeError("bozuk")

    def yorum(self, raporlar):
        return ["a1'in ayar önerisi makul"] if raporlar.get("a1") else []


class Core:
    def __init__(self):
        self.cfg = Ayar(Path(d) / "s.json", Path(d) / "nofomo.json")
        self.ar = Arsiv(Path(d) / "a.db")
        self.ajanlar = {}
        self.son_toplanti = None
        self.canli_calls = []

    async def in_thread(self, fn, *args):
        return fn(*args)

    async def canli_istek(self, method, path, body):
        self.canli_calls.append((method, path, body))
        return "canlı sistem 200: ok"


core = Core()
a1, a2 = A1(core), A2(core)
core.ajanlar = {"a1": a1, "a2": a2}
ajanmod.kural_defteri_olustur("a1", "Birinci", "kural 1")
check("kural defteri", a1.kurallar().startswith("# Birinci") and "kural 1" in a1.kurallar())
a1.kural_ekle("yeni")
check("kural ekle", "yeni" in a1.kurallar())
asyncio.run(a1.calis())
asyncio.run(a2.calis())
check("tick hatası izole", a2.errors == 1 and "bozuk" in a2.last_error and a1.errors == 0 and a2.last_tick > 0)
check("not yazıldı", core.ar.notlar("a1")[0]["metin"] == "merhaba")
inbox = a2.gelen()
check("mesaj a2'ye ulaştı ve okundu", inbox and inbox[0]["veri"]["n"] == 1 and not a2.gelen())
a1.not_yaz("tekrar", "bir", en_az_sn=3600)
a1.not_yaz("tekrar", "iki", en_az_sn=3600)
check("en_az_sn tekrarı engeller", len([n for n in core.ar.notlar("a1") if n["tur"] == "tekrar"]) == 1)
r = a1.rapor(0)
check("varsayılan rapor önemli notları alır", r["bulgular"] and r["bulgular"][0]["metin"] == "merhaba")
# toplantı
t = asyncio.run(ajanmod.toplanti(core, "test"))
check("toplantı metni", "AKŞAM TOPLANTISI" in t["metin"] and "[BİRİNCİ]" in t["metin"] and "ÖNERİLER" in t["metin"])
check("yorumlar mesaj oldu", t["yorumlar"].get("a2") and core.ar.gelen_kutusu("a1")[0]["konu"] == "toplantı yorumu")
bk = core.ar.oneriler("bekliyor")
check("2 öneri bekliyor", len(bk) == 2 and len(t["oneri_ids"]) == 2)
check("rapor kaydı", core.ar.raporlar("toplanti")[0]["metin"] == t["metin"])
check("son_toplanti meta", float(core.ar.get_meta("son_toplanti")) > time.time() - 10)

# öneri uygulama (app.Core.oneri_uygula mantığı sahte çekirdekle)
from etre.app import Core as RealCore  # noqa: E402
RealCore.oneri_uygula  # var olduğunu doğrula


async def uygula(core, oid, karar):
    return await RealCore.oneri_uygula(core, oid, karar, "test")

etre_oid = next(o["id"] for o in bk if o["uygula"]["tur"] == "etre_ayar")
canli_oid = next(o["id"] for o in bk if o["uygula"]["tur"] == "canli_ayar")
msg = asyncio.run(uygula(core, etre_oid, "onaylandi"))
check("etre ayarı uygulandı", "onaylandı" in msg and core.cfg.lab2.max_leverage == 2)
check("kural defterine işlendi", "Müdür onayladı" in a1.kurallar())
msg = asyncio.run(uygula(core, canli_oid, "reddedildi"))
check("ret", "reddedildi" in msg and core.ar.oneri(canli_oid)["durum"] == "reddedildi" and not core.canli_calls)
msg = asyncio.run(uygula(core, canli_oid, "onaylandi"))
check("karar verilmişe tekrar uygulanmaz", "zaten" in msg)
oid2 = core.ar.oneri_ekle("a1", "c", "m", {"tur": "canli_api", "method": "POST", "path": "/api/traders/5", "body": {"action": "remove"}})
msg = asyncio.run(uygula(core, oid2, "onaylandi"))
check("canlı istek yalnız onayla", core.canli_calls == [("POST", "/api/traders/5", {"action": "remove"})] and "200" in msg)
check("karar defteri", core.ar.kararlar()[0]["oneri_id"] == oid2)
# canlı istek güvenliği: cüzdan yolları yasak
rc = RealCore.__new__(RealCore)
rc.cfg, rc.ar = core.cfg, core.ar
try:
    asyncio.run(RealCore.canli_istek(rc, "POST", "/api/wallet/export", {}))
    check("cüzdan yolu engellendi", False)
except ValueError:
    check("cüzdan yolu engellendi", True)
core.ar.close()
bitir()
