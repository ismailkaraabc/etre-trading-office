"""Telegram sadeleştirme + kasa görseli (10 Ekim 2026 akşam): komut seti, resimli gönderim, (metin, png) işleyici,
uzun altyazı, grafik çizimi, kısa giriş/çıkış mesajları. Ağ yok.
Çalıştırma: python tests/test_telegram_v2.py   (proje kökünden)
"""
import asyncio
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fomokiller import chart, telegram  # noqa: E402
from fomokiller.config import Settings  # noqa: E402
from test_brain import check, OK, FAIL, setup  # noqa: E402


def make_tg():
    cfg = Settings(Path(tempfile.mkdtemp()) / "s.json")
    cfg.update({"notify": {"enabled": True}, "keys": {"telegram_token": "123456:" + "a" * 30, "telegram_chat_id": "-100"}})
    tg = telegram.Telegram(cfg)
    calls = []

    async def fake_api(method, **p):
        calls.append((method, p))
        return 200, {"ok": True, "result": {}}

    async def fake_files(method, data, files):
        calls.append((method, {**data, "_files": list(files)}))
        return 200, {"ok": True, "result": {}}
    tg._api, tg._api_files = fake_api, fake_files
    return tg, calls


async def test_commands():
    print("1) Komut seti ve işleyici sonuçları")
    names = [c for c, _ in telegram.COMMANDS]
    check("sade komut seti (14 Ekim: durum = kasa + işlemler görseli; /kasa ve /islemler aynı işleyiciye bağlı)",
          names == ["durum", "kadro", "rapor", "arastir", "dur", "devam", "yardim"])
    check("eski komutlar takma ad (pozisyonlar→islemler, ozet→rapor)",
          telegram.ALIASES["pozisyonlar"] == "islemler" and telegram.ALIASES["ozet"] == "rapor")
    tg, calls = make_tg()

    async def h_text():
        return "metin"

    async def h_img():
        return "altyazı", b"\x89PNG"

    async def h_noimg():
        return "altyazı2", None
    tg.handlers.update({"durum": h_img, "kadro": h_text, "kasa": h_noimg})
    msg = lambda t: {"message": {"chat": {"id": -100}, "text": t}}  # noqa: E731
    await tg._dispatch(msg("/durum"))
    check("(metin, png) → sendPhoto, altyazı metin", calls[-1][0] == "sendPhoto" and calls[-1][1]["caption"] == "altyazı"
          and calls[-1][1]["_files"] == ["photo"])
    await tg._dispatch(msg("/kadro@folo_killer_bot"))
    check("metin → sendMessage", calls[-1][0] == "sendMessage" and calls[-1][1]["text"] == "metin")
    tg.handlers["kadro"] = lambda: "sync metin"      # v6: /kadro eşzamanlı işleyici (10 Ekim gece hatası)
    await tg._dispatch(msg("/kadro"))
    check("eşzamanlı (sync) işleyici de çalışır", calls[-1][0] == "sendMessage" and calls[-1][1]["text"] == "sync metin")
    tg.handlers["kadro"] = h_text
    await tg._dispatch(msg("/kasa"))
    check("png yoksa metin gider", calls[-1][0] == "sendMessage" and calls[-1][1]["text"] == "altyazı2")
    await tg._dispatch(msg("/pozisyonlar"))
    check("takma ad: bilinmeyen değil, işleyici yoksa /yardim'e yönlendirir", calls[-1][0] == "sendMessage"
          and "yardim" in calls[-1][1]["text"])
    await tg._dispatch({"message": {"chat": {"id": -999}, "text": "/durum"}})
    check("başka sohbetten komut yok sayılır", calls[-1][1].get("text") and "yardim" in calls[-1][1]["text"])
    n = len(calls)
    await tg.send_photo(b"\x89PNG", "x" * 1500, silent=True)
    check("uzun altyazı: önce metin, sonra resim kısa başlıkla; sessiz", calls[n][0] == "sendMessage"
          and calls[n][1]["disable_notification"] is True and calls[n + 1][0] == "sendPhoto"
          and len(calls[n + 1][1]["caption"]) <= 100 and calls[n + 1][1]["disable_notification"] == "true")
    check("gönderilenler sayacına tek kayıt", tg.sent_stats(1)["n"] >= 1)

    async def bad_files(method, data, files):
        return 400, {"description": "Bad Request: can't parse entities"}
    tg._api_files = bad_files
    n = len(calls)
    ok = await tg.send_photo(b"\x89PNG", "<b>a</b>")
    check("resim gönderilemezse metin yedeği", ok and calls[-1][0] == "sendMessage")
    await tg.send_photo(b"\x89PNG", "")
    check("altyazısız resim gönderilemezse boş değil, kısa uyarı metni", calls[-1][0] == "sendMessage"
          and "Görsel gönderilemedi" in calls[-1][1]["text"])
    await tg.client.aclose()


def test_chart():
    print("2) Kasa görseli")
    now = time.time()
    data = {"mode": "live", "now": now, "started": now - 5 * 3600, "sol_usd": 110.0, "nav": 192.0, "nav_sol": 1.748,
            "profit": -9.18, "profit_pct": -4.6, "invested": 201.4, "withdrawn": 0.0, "dd_pct": 5.0, "day_pct": -4.6,
            "week_pct": -4.6, "curve": [[now - 5 * 3600 + i * 600, (i % 7 - 3) * 1.1] for i in range(30)],
            "daily": [("09.10", 12.5), ("10.10", -9.6)], "trades": {"n": 16, "win": 0.38, "pnl_usd": -9.57, "best": 64.0,
                                                                     "worst": -97.0},
            "open": [("58BQ", 17.0), ("QC", -10.0)], "size_usd": 11.7}
    t0 = time.time()
    png = chart.kasa_png(data)
    check("PNG üretildi (< 2 sn)", png[:8] == b"\x89PNG\r\n\x1a\n" and len(png) > 10000 and time.time() - t0 < 2)
    empty = chart.kasa_png({"mode": "sim", "now": now, "started": None, "curve": [], "daily": [], "trades": {}, "open": []})
    check("boş veriyle de çizer", empty[:4] == b"\x89PNG")
    Path(tempfile.gettempdir(), "fomokiller_kasa_test.png").write_bytes(png)
    print("2b) Birleşik görsel (14 Ekim)")
    combo = {**data, "open": [{"sym": "AAA", "trader": "t1", "age_s": 600, "pct": 12.0, "pnl": 1.2,
                               "legs": [{"kind": "tp", "mult": 1.5, "money": 1.0}]}],
             "open_pnl": 1.2, "blocked": "durduruldu",
             "today": {"n": 120, "wins": 50, "pnl": -3.5, "cost": 1200.0, "back": 1196.5, "hours": 24, "rows": [
                 {"sym": f"T{i}", "trader": "t2", "dur_s": 3600, "pct": (-1) ** i * 7.0, "pnl": (-1) ** i * 0.7,
                  "cost": 10.0, "back": 10 + (-1) ** i * 0.7, "opened": now - 7200, "closed": now - 60 * i,
                  "reason": "Trader sattı", "legs": []} for i in range(120)]}}
    t0 = time.time()
    png = chart.combo_png(combo)
    check("birleşik PNG üretildi (120 satır verildi, < 8 sn)", png[:8] == b"\x89PNG\r\n\x1a\n" and len(png) > 10000
          and time.time() - t0 < 8)
    import struct as _st
    w_, h_ = _st.unpack(">II", png[16:24])
    check("genişlik 1440, son 10 işlem + 5 açık: kısa (≤ 2560 px, Telegram küçültmez)",
          w_ == 1440 and 1500 < h_ <= 2560)
    empty = chart.combo_png({"mode": "sim", "now": now, "started": None, "curve": [], "today": {}, "open": []})
    check("birleşik: boş veriyle de çizer", empty[:4] == b"\x89PNG")
    check("kısmi satış özeti", chart._legs_short({"legs": [{"kind": "tp", "mult": 1.5}, {"kind": "tp", "mult": 3.0},
                                                          {"kind": "partial"}]}) == "1,5x·3x kâr · kısmi")
    Path(tempfile.gettempdir(), "fomokiller_combo_test.png").write_bytes(png)


async def test_engine_messages():
    print("3) Kısa giriş/çıkış mesajları")
    cfg, db, eng, tid = setup()
    await eng._notify_entry("glabuz", "PATCH", 0.058, 110.0, 6.9, True, "t10", {"explore": True, "mult": 0.5}, 1774)
    txt, silent = eng.tg.sent[-1]
    check("gerçek keşif girişi: 2 satır, sesli, token + tutar + trader + yöntem", not silent and txt.count("\n") == 1
          and txt.startswith("<b>Alım · keşif</b>") and "PATCH" in txt and "$6,38" in txt and "glabuz $1.774 aldı" in txt
          and "10 dk'da sat" in txt and "+6,9%" in txt)
    await eng._notify_entry("glabuz", "PATCH", 0.058, 110.0, None, False, "t2", {"explore": True, "mult": 0.5}, 500)
    txt, silent = eng.tg.sent[-1]
    check("SİM keşif girişi: sessiz, 'keşif (SİM)'", silent and "keşif (SİM)" in txt and "fiyat farkı" not in txt)
    await eng._notify_entry("x<y>", "T&K", 0.1, 110.0, 1.0, True, "t30", {"explore": False, "mult": 1.5, "n": 40,
                                                                             "mean": 0.02, "lcb": 0.01}, 2000)
    txt, silent = eng.tg.sent[-1]
    check("katı giriş: kaçışlı, güven çarpanı", not silent and "x&lt;y&gt;" in txt and "T&amp;K" in txt and "güven 1,5x" in txt)
    await eng._notify_entry("t1", "TST", 0.09, 100.0, 1.0, False, None, None, 500)
    check("eski yol girişi: kısa, SİM, sessiz", eng.tg.sent[-1][1] is True and "(SİM)" in eng.tg.sent[-1][0]
          and "Plan" not in eng.tg.sent[-1][0])
    pid = db.insert_position(book="live", real=1, policy="exp:t10", trader_id=tid, mint="Z" * 44, symbol="ZZZ",
                             opened_ts=time.time() - 600, entry_price_sol=0.0001, cost_sol=0.05, tokens=500.0,
                             arm_state="{}", status="closed", closed_ts=time.time(), pnl_sol=0.0085, sol_usd_close=100.0)
    await eng._after_close(db.position(pid), "max_hold_time")
    txt, silent = eng.tg.sent[-1]
    check("gerçek çıkış: sesli, 2 satır, token + $ + % + süre + neden + trader", not silent and txt.count("\n") <= 3
          and txt.startswith("<b>Satış</b>") and "ZZZ" in txt and "+$0,85" in txt and "+17,0%" in txt
          and "10 dk tutuldu" in txt and "Süre doldu" in txt and "t1" in txt and "$5,00 → $5,85" in txt and "🎯" not in txt)
    p2 = db.insert_position(book="live", real=1, policy="exp:runner", trader_id=tid, mint="Q" * 44, symbol="QQ",
                            opened_ts=time.time(), entry_price_sol=0.0001, cost_sol=0.05, tokens=500.0, arm_state="{}",
                            realized_sol=0.05, last_mark_sol=0.03)
    await eng._notify_partial(db.position(p2), 0.05, "initial", 0.5, 2.0)
    check("ana para mesajı: başlık + tek açıklama satırı", eng.tg.sent[-1][0].startswith("<b>Ana para çıkarıldı</b>")
          and eng.tg.sent[-1][0].count("\n") == 1)


async def main():
    await test_commands()
    test_chart()
    await test_engine_messages()
    print(f"\n{len(OK)} geçti, {len(FAIL)} kaldı")
    if FAIL:
        print("KALAN:", FAIL)
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
