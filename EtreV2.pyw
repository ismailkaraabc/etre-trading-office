"""ETRE v2 · Trading Office — Windows uygulaması: kendi penceresi (WebView2) + sistem tepsisi.

Açılışta gözetmeni (calistir.py) ve dolayısıyla motoru ayağa kaldırır, panel hazır olunca gösterir.
Pencereyi kapatmak tepsiye indirir; ofis ve motor arka planda çalışmaya devam eder (Telegram mesajları sürer).
Tepsi menüsü: Ofisi göster · Tarayıcıda aç · Kayıt klasörü · Motoru yeniden başlat · Uygulamayı kapat · Her şeyi durdur.
Not (v1 dersi): pywebview'e js_api nesnesi VERİLMEZ (pencere nesnesini tarayan iş parçacığı kilitlenmeye yol açıyordu).
"""
from __future__ import annotations

import ctypes
import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

KOK = Path(__file__).resolve().parent
PORT = 8800
URL = f"http://127.0.0.1:{PORT}/"
PYW = KOK / ".venv" / "Scripts" / "pythonw.exe"
YOK = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)
YUKLENIYOR = """<html><body style="margin:0;background:#0E1420;color:#8FA0B8;font:15px Segoe UI;display:flex;align-items:center;
justify-content:center;height:100vh"><div style="text-align:center"><div style="font:700 42px Consolas;color:#F2B544;letter-spacing:.12em">
ETRE <span style="color:#2CC6A8">v2</span></div><div style="letter-spacing:.3em;margin:6px 0 24px">TRADING OFFICE</div>
<div id="d">Ofis açılıyor…</div></div><script>
async function b(){try{const r=await fetch('%s'+'api/ping',{cache:'no-store'});if(r.ok){location.href='%s';return}}catch(e){}
setTimeout(b,1000)}b();</script></body></html>""" % (URL, URL)


def tek_ornek():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("127.0.0.1", 8802))
        s.listen(1)
        return s
    except OSError:
        return None


def calisiyor(port: int) -> bool:
    """Tek-örnek kilidi tutuluyor mu: bağlamayı dener. 24 Eki: bağlantı denemesi (connect_ex) gözetmeni ölü sanıyordu —
    kilit soketi bağlantı kabul etmez, kuyruk dolunca deneme reddedilir; bekçi her dakika yeni gözetmen başlatıyordu."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(("127.0.0.1", port))
            return False
        except OSError:
            return True


def gozetmen_baslat():
    if not calisiyor(8801):
        subprocess.Popen([str(PYW), str(KOK / "calistir.py")], cwd=str(KOK), creationflags=YOK, close_fds=True)


def gozetmen_bekcisi(durum: dict):
    """24 Eki: gözetmen yalnız uygulama açılışında başlatılıyordu; çökerse ya da kapatılırsa motor da (kod değişikliği
    sonrası) hiç kalkmıyor, kimse fark etmiyordu. Uygulama açıkken 60 sn'de bir bakılır; bakım dosyası yoksa yeniden
    başlatılır (veri/kayit/pencere.log)."""
    gunluk = KOK / "veri" / "kayit" / "pencere.log"
    time.sleep(90)
    while not durum.get("cik"):
        if not (KOK / "veri" / "motor_durdur.txt").exists() and not calisiyor(8801):
            try:
                with gunluk.open("a", encoding="utf-8") as f:
                    f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + "gözetmen çalışmıyor: yeniden başlatılıyor\n")
            except OSError:
                pass
            gozetmen_baslat()
        time.sleep(60)


def panel_hazir(sn: float = 90) -> bool:
    t0 = time.time()
    while time.time() - t0 < sn:
        try:
            with urllib.request.urlopen(URL + "api/ping", timeout=2) as r:
                if r.status == 200:
                    return True
        except Exception:  # noqa: BLE001
            time.sleep(1)
    return False


def sayfa_bekcisi(pencere, durum: dict):
    """24 Eki: pencere 'siyah ekranda' kalıyordu (sayfa canlı değil: motor yeniden başlarken yenilenip bağlantı hatasında kalan
    sayfa, çöken WebView çizim süreci ya da panel 90 sn'de hazır olmayınca açılış ekranı). 15 sn'de bir sayfaya sorar; iki kez
    üst üste canlı değilse ve panel ayaktaysa sayfayı yeniden yükler. Olanlar veri/kayit/pencere.log'a."""
    gunluk = KOK / "veri" / "kayit" / "pencere.log"

    def yaz(m: str):
        try:
            with gunluk.open("a", encoding="utf-8") as f:
                f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + m + "\n")
        except OSError:
            pass
    ardisik = 0
    time.sleep(45)
    while not durum.get("cik"):
        time.sleep(15)
        if durum.get("tepside") or durum.get("gizli"):
            continue
        sonuc: dict = {}

        def sor():
            try:
                sonuc["v"] = pencere.evaluate_js(
                    "(typeof Uygulama === 'object' && !!document.getElementById('ofis')) ? 'ok' : (location.href + ' | ' + document.title)")
            except Exception as e:  # noqa: BLE001
                sonuc["h"] = repr(e)[:200]
        t = threading.Thread(target=sor, daemon=True)
        t.start()
        t.join(8)                                    # çöken çizim sürecinde evaluate_js hiç dönmeyebilir
        if sonuc.get("v") == "ok":
            ardisik = 0
            continue
        ardisik += 1
        yaz(f"sayfa canlı değil ({ardisik}): {sonuc.get('v') or sonuc.get('h') or 'yanıt yok (8 sn)'}")
        if ardisik >= 2 and panel_hazir(5):
            yaz("sayfa yeniden yükleniyor")
            try:
                pencere.load_url(URL)
            except Exception as e:  # noqa: BLE001
                yaz(f"load_url hata: {e!r}"[:200])
            ardisik = 0


def pencere_duzeni(pencere, durum: dict):
    """24 Eki (kullanıcı): ofis kapalıyken pencere İNCE UZUN olur — genişlik sol panelin ofis açıkken ölçülen genişliği
    (panel boyutu değişmez), yükseklik ekranın çalışma alanı, sol kenara yaslı. Ofis açılınca pencere ekranı kaplar.
    Ofis düğmesi sayfayı yeniler; sayfanın durumuna 1.5 sn'de bir bakılır, yalnız durum DEĞİŞİNCE pencereye dokunulur
    (kullanıcı arada pencereyi elle boyutlarsa ezilmez)."""
    time.sleep(3)
    while not durum.get("cik"):
        time.sleep(1.5)
        if durum.get("tepside") or durum.get("gizli"):
            continue
        sonuc: dict = {}

        def sor():
            try:
                sonuc["v"] = pencere.evaluate_js(
                    "document.body && typeof Uygulama === 'object' ? JSON.stringify([document.body.classList.contains('ofis-kapali'),"
                    " +(localStorage.getItem('etre_sol_gen') || 0), screen.availWidth, screen.availHeight,"
                    " screen.availLeft || 0, screen.availTop || 0]) : ''")
            except Exception:  # noqa: BLE001
                pass
        t = threading.Thread(target=sor, daemon=True)
        t.start()
        t.join(5)
        try:
            kapali, sol, gen, yuk, x, y = json.loads(sonuc.get("v") or "null")
        except (TypeError, ValueError):
            continue                                  # sayfa yükleniyor / yanıt yok
        mod = "dar" if kapali else "genis"
        if mod == durum.get("mod"):
            continue
        durum["mod"] = mod
        try:
            if kapali:
                sol = int(sol) if 300 <= (sol or 0) <= gen * 0.6 else 480
                pencere.restore()
                pencere.resize(sol + 16, int(yuk))      # +16: pencere çerçevesi
                pencere.move(int(x), int(y))
            else:
                pencere.maximize()
        except Exception:  # noqa: BLE001
            durum["mod"] = None


def simge_ayarla(deneme: int = 40) -> bool:
    """24 Eki: görev çubuğunda Python/boş simge çıkıyordu (pencereye simge verilmiyordu; WinForms pythonw.exe'ninkini alır).
    Bu sürecin 'ETRE v2' başlıklı penceresine simge.ico'yu WM_SETICON ile (büyük + küçük) verir. Pencere çıkana dek dener."""
    ico = KOK / "simge.ico"
    if not ico.exists():
        return False
    u = ctypes.windll.user32
    u.LoadImageW.restype = ctypes.c_void_p
    u.SendMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_void_p]
    buyuk = u.LoadImageW(None, str(ico), 1, 48, 48, 0x10)           # IMAGE_ICON, LR_LOADFROMFILE
    kucuk = u.LoadImageW(None, str(ico), 1, 16, 16, 0x10)
    if not buyuk:
        return False
    pid = os.getpid()
    for _ in range(deneme):
        bulunan = []

        @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
        def gez(hwnd, _):
            p = ctypes.c_ulong()
            u.GetWindowThreadProcessId(ctypes.c_void_p(hwnd), ctypes.byref(p))
            if p.value == pid:
                b = ctypes.create_unicode_buffer(256)
                u.GetWindowTextW(ctypes.c_void_p(hwnd), b, 256)
                if b.value.startswith("ETRE v2"):
                    bulunan.append(hwnd)
            return True
        u.EnumWindows(gez, None)
        for h in bulunan:
            u.SendMessageW(h, 0x80, 1, buyuk)                          # WM_SETICON, ICON_BIG
            u.SendMessageW(h, 0x80, 0, kucuk or buyuk)                 # ICON_SMALL
        if bulunan:
            return True
        time.sleep(0.5)
    return False


def main():
    kilit = tek_ornek()
    if not kilit:
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Etre.TradingOffice.v2")
    except Exception:  # noqa: BLE001
        pass
    gozetmen_baslat()
    if (KOK / "veri" / "pencere_hata_ayikla.txt").exists():      # geçici tanı: WebView2 DevTools portu (yalnız yerel)
        os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = "--remote-debugging-port=9229 --remote-debugging-address=127.0.0.1"
    import webview
    pencere = webview.create_window("ETRE v2 · Trading Office", html=YUKLENIYOR, width=1680, height=980,
                                    min_size=(380, 480), background_color="#0E1420")
    durum = {"cik": False}

    # 23 Eki: tepsiye gizlenen (ve eski çalışmada küçültülen) pencerede WebView2 document.hidden'ı değiştirmiyordu -> 24 fps
    # ofis ve 4 sn yenilemeler günlerce arka planda çalışıp pencereyi şişiriyordu (uzun açık kalınca donma). Sayfaya kendimiz
    # bildiririz (ölçüm: tepside sayfa document.hidden=false görüyordu).
    def gorunurluk(gizli: bool):
        durum["gizli"] = gizli
        # run_js arayüz iş parçacığında sonucu bekler: olay işleyicisinin (closing arayüz iş parçacığında, eşzamanlı)
        # içinden çağrılınca pencere KİLİTLENİYORDU (23 Eki test: tepsiye gizle -> ShowWindow asılı). Ayrı iş parçacığından gönder.
        def gonder():
            try:
                pencere.run_js(f"window.Gorunurluk && Gorunurluk.ayarla({'true' if gizli else 'false'})")
            except Exception:  # noqa: BLE001
                pass
        threading.Thread(target=gonder, daemon=True).start()

    def kapaniyor():
        if durum["cik"]:
            return True
        durum["tepside"] = True
        pencere.hide()
        gorunurluk(True)
        return False

    def acildi(*_):
        # tepsideyken pencere olayları (boyut/gösterim) sayfayı görünür yapmasın; tepsiden dönüş tepsi menüsü (goster) ile
        if not durum.get("tepside"):
            gorunurluk(False)
    pencere.events.closing += kapaniyor
    pencere.events.minimized += lambda *_: gorunurluk(True)
    pencere.events.restored += acildi
    pencere.events.maximized += acildi
    pencere.events.shown += acildi
    # panel kod değişince kendini yeniler; yeni sayfa son durumu bilmez -> yüklenince yeniden bildir
    pencere.events.loaded += lambda *_: gorunurluk(durum.get("gizli", False))

    def tepsi():
        import pystray
        from PIL import Image
        try:
            simge = Image.open(KOK / "etre2" / "web" / "simge.png")
        except OSError:
            simge = Image.new("RGBA", (64, 64), (242, 181, 68, 255))

        def goster(*_):
            durum["tepside"] = False
            durum["mod"] = None                     # pencere_duzeni dar/geniş düzeni yeniden uygular
            pencere.show()
            pencere.restore()
            gorunurluk(False)

        def tarayici(*_):
            os.startfile(URL)

        def klasor(*_):
            os.startfile(str(KOK / "veri" / "kayit"))

        def yeniden(*_):
            (KOK / "etre2" / "__init__.py").touch()

        def kapat(*_):
            durum["cik"] = True
            ikon.stop()
            pencere.destroy()

        def hepsini_durdur(*_):
            (KOK / "veri" / "motor_durdur.txt").write_text("tepsiden durduruldu", encoding="utf-8")
            kapat()
        ikon = pystray.Icon("etre2", simge, "ETRE v2 · Trading Office", pystray.Menu(
            pystray.MenuItem("Ofisi göster", goster, default=True), pystray.MenuItem("Tarayıcıda aç", tarayici),
            pystray.MenuItem("Kayıt klasörü", klasor), pystray.MenuItem("Motoru yeniden başlat", yeniden),
            pystray.Menu.SEPARATOR, pystray.MenuItem("Uygulamayı kapat (motor çalışır)", kapat),
            pystray.MenuItem("Her şeyi durdur (bakım)", hepsini_durdur)))
        ikon.run()

    def baslangic():
        dur = KOK / "veri" / "motor_durdur.txt"
        if dur.exists():
            dur.unlink()
        threading.Thread(target=tepsi, daemon=True).start()
        threading.Thread(target=simge_ayarla, daemon=True).start()
        threading.Thread(target=sayfa_bekcisi, args=(pencere, durum), daemon=True).start()
        threading.Thread(target=gozetmen_bekcisi, args=(durum,), daemon=True).start()
        threading.Thread(target=pencere_duzeni, args=(pencere, durum), daemon=True).start()
        if panel_hazir():
            pencere.load_url(URL)
        pencere.maximize()
    webview.start(baslangic, private_mode=False, storage_path=str(KOK / "veri" / "pencere"))


if __name__ == "__main__":
    sys.exit(main())
