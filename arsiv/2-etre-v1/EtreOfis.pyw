"""Etre Trading-Bot Office - masaüstü uygulaması (ana program).

Kısayolun açtığı pencere: tarayıcı değil, WebView2 üzerinde kendi penceresi (başlık, simge, görev çubuğu, sistem tepsisi).
Açılışta sırayla:
  1. Alım-satım motoru (fomokiller gözetmeni, port 8766 kilidi) çalışmıyorsa arka planda başlatılır - aynı cüzdan, aynı ayarlar.
  2. Ofis çekirdeği (calistir.py gözetmeni, port 8791 kilidi) çalışmıyorsa arka planda başlatılır.
  3. Panel (http://127.0.0.1:8790) hazırsa pencere doğrudan onunla açılır; değilse açılış sayfası gösterilir ve panel
     hazır olunca (açılış sayfası tamamen yüklendikten sonra - iki gezinme yarışmasın) ona geçilir.
Pencereyi kapatmak uygulamayı tepsiye indirir; ofis ve motor arka planda sürer. Tepsi menüsünden "Uygulamayı kapat"
yalnız pencereyi kapatır (arka plan süreçlerine dokunmaz). İkinci kez tıklanırsa açık pencere öne gelir (port 8792).
Günlük: data/uygulama.log (adımlar, UI takılma izleme).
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
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FOMO = ROOT.parent / "fomokiller"
VENV = FOMO / ".venv" / "Scripts"
PYW = VENV / "pythonw.exe" if (VENV / "pythonw.exe").exists() else Path(sys.executable)
DATA = ROOT / "data"
SIMGE = ROOT / "simge"
ICO, PNG = SIMGE / "etre_ofis.ico", SIMGE / "etre_ofis.png"
LOG = DATA / "uygulama.log"
FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)
BREAKAWAY = 0x01000000          # başlatan pencere kapansa da arka plan süreçleri yaşasın
LOCK_PORT, MOTOR_LOCK, OFIS_LOCK = 8792, 8766, 8791
MOTOR_DURDUR = DATA / "motor_durdur.txt"   # bu dosya varsa motor otomatik başlatılmaz (bakım anahtarı)
APP_ID = "Etre.TradingBotOffice"
BASLIK = "Etre Trading-Bot Office"

LOADING = """<!doctype html><html lang="tr"><head><meta charset="utf-8"><title>Etre Ofis</title>
<style>
html,body{height:100%;margin:0;background:#0b0d12;color:#e6e2d6;font:15px/1.5 Consolas,"Cascadia Mono",monospace}
.w{height:100%;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:18px}
.t{font-size:34px;letter-spacing:6px;color:#d9b24a}
.s{color:#8a8f9c}
.bar{width:360px;height:14px;border:2px solid #2a3140;background:#141a26;image-rendering:pixelated}
.bar i{display:block;height:100%;width:0;background:#d9b24a;animation:g 45s linear forwards}
@keyframes g{to{width:100%}}
.err{display:none;max-width:560px;text-align:center;color:#c9663a}
button{font:inherit;background:#141a26;color:#e6e2d6;border:2px solid #2a3140;padding:8px 18px;cursor:pointer}
</style></head><body><div class="w">
<div class="t">ETRE TRADING-BOT OFFICE</div><div class="s" id="m">Ofis açılıyor…</div>
<div class="bar"><i></i></div>
<div class="err" id="e">Ofis 45 saniyedir açılmadı; denemeye devam ediliyor. data/gozetmen.log ve data/etre.log dosyalarına bakın.</div>
</div>
<script>
const URL_ = "__PANEL__"; let n = 0;
async function bak() {
  try { await fetch(URL_ + "/api/ping", {mode: "no-cors", cache: "no-store"}); location.href = URL_; }
  catch (e) { n++; if (n === 45) { document.getElementById("m").textContent = "Açılamadı"; document.getElementById("e").style.display = "block"; } }
}
setInterval(bak, 1000); bak();
</script></body></html>"""


def _log(msg: str):
    try:
        DATA.mkdir(parents=True, exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except Exception:  # noqa: BLE001
        pass


def port() -> int:
    try:
        return int(json.loads((ROOT / "settings.json").read_text(encoding="utf-8"))["web"]["port"])
    except Exception:  # noqa: BLE001
        return 8790


def panel_url() -> str:
    return f"http://127.0.0.1:{port()}"


def alive(url: str) -> bool:
    try:
        urllib.request.urlopen(url + "/api/ping", timeout=2)
        return True
    except Exception:  # noqa: BLE001
        return False


def kilit_bos(p: int) -> bool:
    """Port bağlanabiliyorsa o gözetmen çalışmıyor demektir."""
    s = socket.socket()
    try:
        s.bind(("127.0.0.1", p))
        return True
    except OSError:
        return False
    finally:
        s.close()


def arka_plan(cmd: list[str], cwd: Path):
    try:
        subprocess.Popen(cmd, cwd=str(cwd), creationflags=FLAGS | BREAKAWAY, close_fds=True)
    except OSError:
        subprocess.Popen(cmd, cwd=str(cwd), creationflags=FLAGS, close_fds=True)


def motor_sagla() -> str:
    """Alım-satım motoru (fomokiller gözetmeni) çalışmıyorsa başlat. Dönüş: durum metni."""
    if not kilit_bos(MOTOR_LOCK):
        return "motor çalışıyor"
    if MOTOR_DURDUR.exists():
        return "motor durdurulmuş (data/motor_durdur.txt)"
    if not (FOMO / "supervisor.py").exists():
        return "motor bulunamadı"
    arka_plan([str(PYW), str(FOMO / "supervisor.py")], FOMO)
    return "motor başlatıldı"


def ofis_sagla() -> str:
    if not kilit_bos(OFIS_LOCK):
        return "ofis çalışıyor"
    arka_plan([str(PYW), str(ROOT / "calistir.py")], ROOT)
    return "ofis başlatıldı"


def mesaj(text: str, icon: int = 0x30):
    try:
        ctypes.windll.user32.MessageBoxW(None, text, BASLIK, icon | 0x40000)
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------- pencere yardımcıları
def hwnd_of(window) -> int:
    try:
        return int(window.native.Handle.ToInt64())
    except Exception:  # noqa: BLE001
        return 0


def one_getir(window):
    """Pencereyi göster, simge durumundaysa eski boyutuna getir, öne al (ekran durumunu bozmadan)."""
    try:
        window.show()
    except Exception:  # noqa: BLE001
        pass
    h = hwnd_of(window)
    if h:
        u = ctypes.windll.user32
        if u.IsIconic(h):
            u.ShowWindow(h, 9)          # SW_RESTORE
        u.SetForegroundWindow(h)


def takilma_izle(window):
    """UI iş parçacığı 1 sn içinde mesaj işlemiyorsa günlüğe yaz (yalnız geçişlerde)."""
    u = ctypes.windll.user32
    res = ctypes.c_ulong()
    hung = None
    while True:
        time.sleep(1)
        h = hwnd_of(window)
        if not h:
            continue
        ok = u.SendMessageTimeoutW(h, 0, 0, 0, 0x2, 1000, ctypes.byref(res))
        now_hung = not ok
        if now_hung != hung:
            _log("UI takıldı" if now_hung else "UI yanıt veriyor")
            hung = now_hung


def loaded_bekle(window, sn: float = 15.0) -> bool:
    """O anki sayfanın yüklenmesini bekle (ardışık gezinmeler yarışmasın)."""
    try:
        return bool(window.events.loaded.wait(sn))
    except Exception:  # noqa: BLE001
        time.sleep(1.0)
        return True


def simge_ayarla(window):
    """Pencere + görev çubuğu simgesi (WinForms Icon; olmazsa WM_SETICON)."""
    if not ICO.exists():
        return
    try:
        import clr  # noqa: F401  (pythonnet)
        clr.AddReference("System.Drawing")
        from System import Action
        from System.Drawing import Icon
        form = window.native
        form.Invoke(Action(lambda: setattr(form, "Icon", Icon(str(ICO)))))
        return
    except Exception as e:  # noqa: BLE001
        _log(f"simge (WinForms) olmadı: {e!r}")
    try:
        h = hwnd_of(window)
        if h:
            u = ctypes.windll.user32
            hicon = u.LoadImageW(None, str(ICO), 1, 0, 0, 0x10)
            u.SendMessageW(h, 0x80, 1, hicon)
            u.SendMessageW(h, 0x80, 0, hicon)
    except Exception:  # noqa: BLE001
        pass


def tepsi(window):
    """Sistem tepsisi simgesi ve menüsü."""
    try:
        import pystray
        from PIL import Image
        im = Image.open(PNG) if PNG.exists() else Image.new("RGB", (64, 64), "#d9b24a")

        def goster(*_):
            one_getir(window)

        def eski_panel(*_):
            webbrowser.open("http://127.0.0.1:8765")

        def kayitlar(*_):
            os.startfile(str(DATA))  # noqa: S606

        def cik(icon, *_):
            icon.stop()
            window.destroy()

        menu = pystray.Menu(pystray.MenuItem("Ofisi göster", goster, default=True),
                            pystray.MenuItem("Eski panel (cüzdan işlemleri)", eski_panel),
                            pystray.MenuItem("Kayıt klasörü", kayitlar),
                            pystray.Menu.SEPARATOR,
                            pystray.MenuItem("Uygulamayı kapat (ofis ve motor arka planda sürer)", cik))
        icon = pystray.Icon(BASLIK, im, BASLIK, menu)
        icon.run_detached()
        return icon
    except Exception as e:  # noqa: BLE001
        _log(f"tepsi kurulamadı: {e!r}")
        return None


def tek_kopya_dinle(srv, window):
    """İkinci kopya bağlanınca pencereyi öne getir."""
    while True:
        try:
            c, _ = srv.accept()
            c.close()
            _log("ikinci tıklama: pencere öne")
            one_getir(window)
        except OSError:
            return


def baslat(window, srv):
    """webview.start sonrası ayrı iş parçacığında: simge, tepsi, tek kopya dinleyicisi. (js_api KULLANILMAZ: pywebview api
    nesnesini özyinelemeli tarar; pencere nesnesine ulaşırsa GUI iş parçacığıyla kilitlenir.)"""
    threading.Thread(target=takilma_izle, args=(window,), daemon=True).start()
    threading.Thread(target=tek_kopya_dinle, args=(srv, window), daemon=True).start()
    for _ in range(100):            # pencere nesnesi (window.native) GUI iş parçacığında biraz sonra hazır olur
        if getattr(window, "native", None) is not None:
            break
        time.sleep(0.1)
    _log("pencere gösterildi" + ("" if window.native is not None else " (native yok)"))
    if os.environ.get("ETRE_SIMGE", "1") != "0":
        simge_ayarla(window)
        _log("simge ayarlandı")
    if os.environ.get("ETRE_TEPSI", "1") != "0":
        tepsi(window)
        _log("tepsi kuruldu")
    _log("panel doğrudan açıldı" if window._dogrudan else "açılış sayfası panel hazır olunca kendisi geçer")


def main():
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    except Exception:  # noqa: BLE001
        pass
    srv = socket.socket()
    try:
        srv.bind(("127.0.0.1", LOCK_PORT))
    except OSError:                      # zaten açık: arka planı sağla, pencereyi öne getirt
        motor_sagla()
        ofis_sagla()
        try:
            c = socket.create_connection(("127.0.0.1", LOCK_PORT), timeout=2)
            c.sendall(b"goster")
            c.close()
        except OSError:
            pass
        return
    srv.listen(2)
    DATA.mkdir(parents=True, exist_ok=True)
    _log(f"başlıyor (pid {os.getpid()}) · {motor_sagla()} · {ofis_sagla()}")
    try:
        import webview
    except ImportError:
        mesaj("pywebview kurulu değil: fomokiller\\.venv içine `pip install pywebview pystray` çalıştırın. Şimdilik tarayıcıda açılıyor.")
        webbrowser.open(panel_url())
        return
    url = panel_url()
    dogrudan = alive(url)
    kw = dict(url=url) if dogrudan else dict(html=LOADING.replace("__PANEL__", url))
    window = webview.create_window(BASLIK, width=1600, height=960, min_size=(1100, 680), maximized=True,
                                   background_color="#0b0d12", text_select=False, **kw)
    window._dogrudan = dogrudan

    def kapanis(*_):
        window.hide()
        return False          # kapatma iptal: tepsiye in

    window.events.closing += kapanis
    webview.start(baslat, (window, srv), gui="edgechromium", private_mode=False, storage_path=str(DATA / "pencere"))
    _log("pencere kapandı")


if __name__ == "__main__":
    main()
