"""GÖZETMEN — motoru ayakta tutar, kod değişince güvenle yeniden başlatır.

  * Tek örnek (127.0.0.1:8801 kilidi). Motor çökerse 5 sn sonra yeniden başlatır (art arda çöküşte bekleme artar).
  * etre2/**/*.py değişirse önce AYRI süreçte içe aktarma testi yapar; geçerse motoru düzgünce kapatıp açar,
    geçmezse eski motor çalışmaya devam eder ve hata kayda yazılır (yarım kod motoru düşürmez).
  * veri/motor_durdur.txt varsa motor başlatılmaz (bakım).
Ayar değişiklikleri (settings.json) yeniden başlatma gerektirmez; motor 2 sn içinde uygular.
"""
from __future__ import annotations

import logging
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent
VERI = KOK / "veri"
PY = KOK / ".venv" / "Scripts" / ("pythonw.exe" if Path(KOK / ".venv/Scripts/pythonw.exe").exists() else "python.exe")
PY_TEST = KOK / ".venv" / "Scripts" / "python.exe"
DURDUR = VERI / "motor_durdur.txt"
TEST = ("import etre2.motor, etre2.telegram.bot, etre2.sunucu, etre2.ajanlar, etre2.odalar, etre2.gercek, "
        "etre2.sozler, etre2.gorsel.ofis, etre2.gorsel.kart, etre2.gorsel.bulten, etre2.gorsel.izo, etre2.gorsel.pui")
YOK = getattr(subprocess, "CREATE_NO_WINDOW", 0)

(VERI / "kayit").mkdir(parents=True, exist_ok=True)
logging.basicConfig(filename=VERI / "kayit" / "gozetmen.log", level=logging.INFO, encoding="utf-8",
                    format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("gozetmen")


def kilit(port: int = 8801):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("127.0.0.1", port))
        s.listen(1)
        return s
    except OSError:
        return None


def imza() -> dict:
    out = {}
    for p in (KOK / "etre2").rglob("*.py"):
        try:
            out[str(p)] = p.stat().st_mtime
        except OSError:
            pass
    return out


def import_testi() -> tuple[bool, str]:
    r = subprocess.run([str(PY_TEST), "-X", "utf8", "-c", TEST], cwd=str(KOK), capture_output=True, text=True,
                       timeout=90, creationflags=YOK)
    return r.returncode == 0, (r.stderr or "")[-1500:]


def motor_portu_dolu(port: int = 8803) -> bool:
    """Motor tek-örnek kilidi tutuluyor mu: motorun kendisi gibi bağlamayı dener (bağlantı denemesi güvenilmez: motorun
    kilit soketi bağlantı kabul etmez, kuyruk dolunca deneme zaman aşımına düşüp 'boş' görünüyordu — 24 Eki canlı deneme)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("127.0.0.1", port))
        return False
    except OSError:
        return True
    finally:
        s.close()


def sahipsiz_motoru_kapat(bekle: float = 25) -> bool:
    """24 Eki: gözetmen öldürülünce (Windows'ta çocuk süreç yaşar) eski motor sahipsiz kalır: yeni gözetmenin motoru 8803
    kilidi yüzünden çıkar, gözetmen bunu çöküş sayıp sonsuza dek dener; sahipsiz motor eski kodla çalışmayı sürdürür, kod
    güncellemesi ve 'Her şeyi durdur' ona ulaşmaz. Başlatmadan önce kilit tutuluyorsa düzgün kapanış istenir.
    Döner: port boş (başlatılabilir) mi."""
    if not motor_portu_dolu():
        return True
    log.warning("sahipsiz motor bulundu (8803 dolu): düzgün kapanış isteniyor")
    try:
        KAPAT_ISTEK.write_text("1", encoding="utf-8")
        t0 = time.time()
        while time.time() - t0 < bekle and motor_portu_dolu():
            time.sleep(0.5)
    finally:
        try:
            KAPAT_ISTEK.unlink()
        except OSError:
            pass
    bos = not motor_portu_dolu()
    if not bos:
        log.error("sahipsiz motor kapanmadı; ikinci motor başlatılmıyor, sonra yeniden denenecek")
    return bos


def baslat() -> subprocess.Popen | None:
    if not sahipsiz_motoru_kapat():
        return None
    log.info("motor başlatılıyor")
    return subprocess.Popen([str(PY), "-X", "utf8", "-m", "etre2.motor"], cwd=str(KOK), creationflags=YOK,
                            stdout=subprocess.DEVNULL, stderr=open(VERI / "kayit" / "motor_stderr.log", "ab"))


KAPAT_ISTEK = VERI / "motor_kapat.istek"
SESSIZ_SN = 8           # kod değişikliğinden sonra bu kadar yeni değişiklik olmayınca yeniden başlatılır
MIN_ARALIK_SN = 600     # 25 Eki: iki kod-değişikliği yeniden başlatması arasında en az bu kadar (akış belleği/birikimi kaybı)
ERTELE = VERI / "yeniden_baslat_ertele.txt"   # 25 Eki: varken kod değişikliği uygulanmaz (bakım penceresi)


def durdur(p: subprocess.Popen | None):
    """Önce düzgün kapanış isteği (motor görevleri iptal eder, kapat() mumları/bağlantıları kapatır); 20 sn içinde
    kapanmazsa sert sonlandırma. 24 Eki: Windows'ta terminate() doğrudan TerminateProcess'ti, motor hiç düzgün kapanmıyordu."""
    if not p or p.poll() is not None:
        return
    try:
        KAPAT_ISTEK.write_text("1", encoding="utf-8")
        p.wait(20)
        return
    except subprocess.TimeoutExpired:
        log.warning("motor 20 sn içinde düzgün kapanmadı, sonlandırılıyor")
    except OSError:
        pass
    finally:
        try:
            KAPAT_ISTEK.unlink()
        except OSError:
            pass
    p.terminate()
    try:
        p.wait(25)
    except subprocess.TimeoutExpired:
        p.kill()
        p.wait(5)


def sakinlesmesini_bekle(son: dict) -> dict:
    """Çok dosyalı düzenlemede her dosya ayrı yeniden başlatma tetiklemesin (24 Eki: günde 40–80 başlatma, arada
    dosyalar birbirine uymayan yarım hal): SESSIZ_SN boyunca değişiklik olmayana dek (en çok 60 sn) bekler."""
    t0 = time.time()
    while time.time() - t0 < 60:
        time.sleep(SESSIZ_SN)
        yeni = imza()
        if yeni == son:
            return yeni
        son = yeni
    return son


def ana():
    k = kilit()
    if not k:
        print("gözetmen zaten çalışıyor")
        return
    log.info("gözetmen başladı (pid %d)", os.getpid())
    motor = None
    son = imza()
    cokme = 0
    son_cokme = 0.0
    son_baslatma = 0.0
    bekliyor = False
    while True:
        try:
            if DURDUR.exists():
                if motor and motor.poll() is None:
                    log.info("bakım dosyası var: motor durduruluyor")
                    durdur(motor)
                motor = None
                time.sleep(3)
                continue
            if motor is None or motor.poll() is not None:
                if motor is not None:
                    cokme = cokme + 1 if time.time() - son_cokme < 300 else 1
                    son_cokme = time.time()
                    log.warning("motor durdu (kod %s), %d. yeniden başlatma", motor.returncode, cokme)
                    time.sleep(min(60, 5 * cokme))
                motor = baslat()
                son_baslatma = time.time()      # 25 Eki: ilk/çökme başlatması da aralık sayacını başlatır
            yeni = imza()
            if yeni != son:
                # 25 Eki: toplu uygulama — son yeniden başlatmadan MIN_ARALIK_SN geçmeden ya da erteleme dosyası varken
                # beklenir; biriken değişiklikler tek yeniden başlatmada uygulanır
                kalan = MIN_ARALIK_SN - (time.time() - son_baslatma)
                if ERTELE.exists() or kalan > 0:
                    if not bekliyor:
                        log.info("kod değişti: %s", "erteleme dosyası var, bekleniyor" if ERTELE.exists()
                                 else f"son başlatmadan {MIN_ARALIK_SN - kalan:.0f} sn geçti, {kalan:.0f} sn sonra uygulanacak")
                        bekliyor = True
                    time.sleep(3)
                    continue
                bekliyor = False
                yeni = sakinlesmesini_bekle(yeni)   # dosya yazımı ve çok dosyalı düzenleme bitsin
                ok, hata = import_testi()
                if ok:
                    log.info("kod değişti: içe aktarma testi geçti, motor yeniden başlatılıyor")
                    durdur(motor)
                    motor = baslat()
                    son_baslatma = time.time()
                else:
                    log.error("kod değişti ama içe aktarma testi GEÇMEDİ; eski motor çalışmaya devam ediyor:\n%s", hata)
                son = yeni
            time.sleep(3)
        except KeyboardInterrupt:
            break
        except Exception:  # noqa: BLE001
            log.exception("gözetmen döngüsü")
            time.sleep(5)
    durdur(motor)


if __name__ == "__main__":
    sys.exit(ana())
