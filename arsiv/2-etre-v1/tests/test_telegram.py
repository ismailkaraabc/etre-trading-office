"""Telegram: token/sohbet çözümü, kapalıyken gönderim yok, komut dağıtımı (sahte API), düğme geri çağrısı, eşzamanlı cevap."""
import asyncio
import time

from _ortak import check, bitir
from etre import telegram as tgmod


class FakeTg(tgmod.Tg):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.calls = []

    async def _api(self, method, **params):
        self.calls.append((method, params))
        return 200, {"ok": True, "result": []}


tg = FakeTg(lambda: "", lambda: "-100", lambda: True)
check("token yok -> kapalı", not tg.enabled)
check("kapalıyken send False", asyncio.run(tg.send("x")) is False and not tg.calls)
tg = FakeTg(lambda: "bot 123456789:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdef", lambda: "-100", lambda: True)
check("token temizlendi", tg.token == "123456789:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdef" and tg.enabled)
check("send", asyncio.run(tg.send("<b>a</b>", silent=True)) and tg.calls[-1][0] == "sendMessage" and tg.calls[-1][1]["disable_notification"])
check("düğmeler", asyncio.run(tg.send("a", buttons=[[("Onayla", "onay:1")]])) and tg.calls[-1][1]["reply_markup"]["inline_keyboard"][0][0]["callback_data"] == "onay:1")
order = []


async def slow(args):
    await asyncio.sleep(0.3)
    order.append("slow")
    return "yavaş"


async def fast(args):
    order.append("fast " + args)
    return "hızlı"

tg.handlers.update({"durum": slow, "oda": fast})
tg.callbacks["onay"] = lambda arg: _cb(arg)


async def _cb(arg):
    order.append("cb " + arg)
    return f"#{arg} onaylandı"


async def run():
    u1 = {"update_id": 1, "message": {"chat": {"id": -100}, "text": "/durum"}}
    u2 = {"update_id": 2, "message": {"chat": {"id": -100}, "text": "/oda 5"}}
    u3 = {"update_id": 3, "message": {"chat": {"id": -999}, "text": "/oda"}}         # başka sohbet: yok sayılır
    u4 = {"update_id": 4, "message": {"chat": {"id": -100}, "text": "/islemler"}}    # takma ad -> durum
    u5 = {"update_id": 5, "callback_query": {"id": "cq1", "data": "onay:7", "message": {"chat": {"id": -100}, "message_id": 3}}}
    u6 = {"update_id": 6, "message": {"chat": {"id": -100}, "text": "/bilinmeyen"}}
    t0 = time.monotonic()
    await asyncio.gather(tg._dispatch(u1), tg._dispatch(u2), tg._dispatch(u3), tg._dispatch(u4), tg._dispatch(u5), tg._dispatch(u6))
    return time.monotonic() - t0

dt = asyncio.run(run())
check("hızlı komut yavaşı beklemedi", order[0] == "fast 5")
check("eşzamanlı: toplam süre ~0.3 sn", dt < 0.6)
check("takma ad islemler -> durum", order.count("slow") == 2)
check("başka sohbet yok sayıldı", order.count("fast 5") == 1)
check("düğme geri çağrısı", "cb 7" in order and any(c[0] == "answerCallbackQuery" for c in tg.calls))
check("bilinmeyen komut cevabı", any(c[0] == "sendMessage" and "Bilinmeyen" in c[1]["text"] for c in tg.calls))
check("komut sayacı", tg.n_commands == 4)
st = tg.stats()
check("istatistik", st["commands"] == 4 and st["avg_reply_ms"] >= 0 and st["enabled"])
check("plain", tgmod.plain("<b>a</b> &lt;x&gt;") == "a <x>")
bitir()
