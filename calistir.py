"""GÖZETMEN — motoru ayakta tutar, kod değişince güvenle yeniden başlatır.

  * Tek örnek (127.0.0.1:8801 kilidi). Motor çökerse 5 sn sonra yeniden başlatır (art arda çöküşte bekleme artar).
  * etre2/**/*.py değişirse önce AYRI süreçte içe aktarma testi yapar; geçerse motoru düzgünce kapatıp açar,
    geçmezse eski motor çalışmaya devam eder ve hata kayda yazılır (yarım kod motoru düşürmez).
  * veri/motor_durdur.txt varsa motor başlatılmaz (bakım).
  * 11 Kas: motor 20 sn'de bir veri/kalp.json yazar; 10 dk'dan eskiyse (donmuş olay döngüsü) motor süreç ağacıyla öldürülür,
    Telegram'a yazılır ve yeniden başlatılır. Sert sonlandırma taskkill /T ile (venv başlatıcısının altındaki asıl motor da).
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
# 10 Kas: önceden sabit bir modül listesiydi; motorun işlev içinde içe aktardığı modüller (bekci, uzun, zincir.eslesme,
# islem_detay, esik_takip, ileri_test, kal_olcum ...) kapsam dışıydı: onlardaki sözdizimi hatası testten geçer, sağlam motor
# durdurulur, yenisi açılışta çöker ve gözetmen sonsuza dek yeniden başlatırdı. Artık etre2 altındaki HER modül içe aktarılır.
TEST = ("import importlib, pkgutil, etre2\n"
        "for _m in pkgutil.walk_packages(etre2.__path__, 'etre2.'):\n"
        "    importlib.import_module(_m.name)\n")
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


SAHIP = VERI / "gozetmen_pid.txt"
SAHIP_DENETIM_SN = 30


def kilit_denetle(k, port: int = 8801, pid: int | None = None, sahip: Path | None = None):
    """17 Kas: iki gözetmen 8 saat birbirinin motorunu "sahipsiz" sayıp her dakika kapattı (00:35–18:31, 1052 başlatma;
    kaldıraç bütün gün işlem açamadı). Eski gözetmen 8801 kilidini kaybetmişti, uygulama bekçisi boş görüp yenisini başlattı.
    Döner (kilit, devam): kilit sahibi dosyasında başka pid varsa o gözetmen kilidi almıştır -> devam=False (motora
    dokunmadan çekil); port bağlanabiliyorsa kendi kilidimiz kaybolmuştur -> yeniden alınır."""
    pid = pid or os.getpid()
    sahip = sahip or SAHIP
    try:
        kayitli = int(sahip.read_text(encoding="utf-8").strip() or 0)
    except (OSError, ValueError):
        kayitli = 0
    if kayitli and kayitli != pid:
        return k, False
    yeni = kilit(port)
    if yeni is not None:
        log.error("gözetmen kilidi (%d) kaybolmuştu: yeniden alındı", port)
        try:
            if k is not None:
                k.close()
        except OSError:
            pass
        k = yeni
    try:
        sahip.write_text(str(pid), encoding="utf-8")
    except OSError:
        pass
    return k, True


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
    global SAHIPSIZ_SAY
    SAHIPSIZ_SAY += 1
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
        # 11 Kas: donmuş sahipsiz motor kapanış isteğini okuyamaz -> kalp dosyasındaki pid (python ise) ağaçla öldürülür
        k = kalp_oku()
        if k and k.get("pid") and python_sureci_mi(int(k["pid"])):
            log.error("sahipsiz motor (pid %s) düzgün kapanmadı: sert sonlandırılıyor", k["pid"])
            agac_oldur(int(k["pid"]))
            time.sleep(3)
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
KALP = VERI / "kalp.json"
KALP_SN = 600           # 11 Kas: motor kalbi bu kadar eskiyse donmuş sayılır (en uzun gerçek döngü kilidi ~15 sn)
KALP_ILK_SN = 600       # başlatmadan sonra bu süre dolmadan donma kararı verilmez (açılış ağır)
DONMA_TEYIT = 3         # 19 Kas: donma kararı için art arda bu kadar eski-kalp gözlemi (aralarında en az DONMA_ARA_SN)
DONMA_ARA_SN = 10


def agac_oldur(pid: int | None):
    """11 Kas: süreç ve tüm çocukları. Popen venv başlatıcısını açar, asıl motor onun çocuğudur; p.terminate() yalnız
    başlatıcıyı öldürüyor, motor sahipsiz kalıyordu."""
    if not pid:
        return
    try:
        subprocess.run(["taskkill", "/PID", str(int(pid)), "/T", "/F"], capture_output=True, timeout=30, creationflags=YOK)
    except Exception:  # noqa: BLE001
        pass


def python_sureci_mi(pid: int) -> bool:
    """pid hâlâ bir python süreci mi (kalp dosyasındaki pid yeniden kullanılmış olabilir; yanlış süreç öldürülmesin)."""
    try:
        r = subprocess.run(["tasklist", "/FI", f"PID eq {int(pid)}", "/FO", "CSV", "/NH"], capture_output=True, text=True,
                           timeout=20, creationflags=YOK)
        return "python" in (r.stdout or "").lower()
    except Exception:  # noqa: BLE001
        return False


def kalp_oku(deneme: int = 4) -> dict | None:
    """19 Kas: okuma hatası (Windows'ta motor dosyayı os.replace ile değiştirirken açma -> PermissionError) yeniden denenir.
    Önceden tek okuma hatası None dönüyor, kalp_yasi bunu "bu başlatmadan beri hiç kalp yok" sayıyordu (17 Kas 00:34 ve
    19 Kas 16:04: 95.607 / 142.448 sn "kalp atmıyor", sağlam motor öldürüldü; 17 Kas'ta iki gözetmen döngüsünü bu başlattı)."""
    import json
    for i in range(max(1, deneme)):
        try:
            k = json.loads(KALP.read_text(encoding="utf-8"))
            return k if isinstance(k, dict) and k.get("ts") else None
        except (OSError, ValueError):
            if i < deneme - 1:
                time.sleep(0.25)
    return None


def kalp_yasi(son_baslatma: float, simdi: float | None = None) -> float:
    """Bu başlatmadan sonra yazılmış son kalbin yaşı (hiç yazılmadıysa başlatmadan beri geçen süre)."""
    simdi = simdi or time.time()
    k = kalp_oku()
    ts = float(k["ts"]) if k and float(k["ts"]) >= son_baslatma - 5 else son_baslatma
    return simdi - ts
KAPANIS_SN = 40         # 10 Kas: 20 sn yetmiyordu (iş parçacığındaki kadro turu / yedek bitmeden 7 kez sert sonlandırıldı)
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
        p.wait(KAPANIS_SN)
        return
    except subprocess.TimeoutExpired:
        log.warning("motor %d sn içinde düzgün kapanmadı, sonlandırılıyor", KAPANIS_SN)
    except OSError:
        pass
    finally:
        try:
            KAPAT_ISTEK.unlink()
        except OSError:
            pass
    agac_oldur(getattr(p, "pid", None))           # 11 Kas: başlatıcı + altındaki asıl motor
    try:
        p.terminate()
    except OSError:
        pass
    try:
        p.wait(25)
    except subprocess.TimeoutExpired:
        p.kill()
        p.wait(5)


SAHIPSIZ_SAY = 0              # 17 Kas: arıza dönemi teşhisi (sahipsiz motor her dakika = iki gözetmen çakışması)
UYARI_ARALIK_SN = 7200        # 17 Kas (kullanıcı: "seyrelt"): aynı arıza döneminde en çok 2 saatte bir hatırlatma
DUZELDI_SN = 900              # motor bu kadar kesintisiz çalışınca "düzeldi" tek mesajı


class ArizaUyari:
    """17 Kas: çökme döngüsü uyarıları. Önce: 3/10/her 50. çöküşte mesaj (iki gözetmen ayrı ayrı -> 18 saatte 25 mesaj, nedeni
    yok). Şimdi: dönemin ilk uyarısı (3. çöküş) hemen, sonra en çok UYARI_ARALIK_SN'de bir; olası neden yazılır; motor
    DUZELDI_SN kesintisiz çalışınca tek 'düzeldi' mesajı. gonder: test için değiştirilebilir."""

    def __init__(self, gonder=None):
        self.gonder = gonder or telegram_uyar
        self.bas = 0.0          # dönem başı (0 = arıza yok)
        self.son = 0.0          # son gönderilen uyarı
        self.sahipsiz0 = 0

    def cokme(self, n: int, simdi: float | None = None, ek: str = "") -> bool:
        simdi = simdi or time.time()
        if not self.bas:
            self.bas, self.sahipsiz0 = simdi, SAHIPSIZ_SAY
        if n < 3 or (self.son and simdi - self.son < UYARI_ARALIK_SN):
            return False
        sahipsiz = SAHIPSIZ_SAY - self.sahipsiz0
        neden = (" Olası neden: iki gözetmen çakışıyor (her başlatmada 'sahipsiz motor' kapatılıyor)." if sahipsiz >= 3
                 else "")
        sure = (simdi - self.bas) / 60
        self.son = simdi
        self.gonder(f"etre gözetmeni: motor {sure:.0f} dk'dır çalışamıyor, {n}. kez durdu.{neden}{ek} Açık pozisyonlar bu sürede "
                    f"yönetilmiyor olabilir (kayıt: veri/kayit/gozetmen.log). Sonraki hatırlatma en erken "
                    f"{UYARI_ARALIK_SN // 3600} sa sonra.")
        return True

    def calisiyor(self, ayakta_sn: float, simdi: float | None = None) -> bool:
        simdi = simdi or time.time()
        if self.bas and ayakta_sn >= DUZELDI_SN:
            uyarildi = bool(self.son)
            sure = (simdi - ayakta_sn - self.bas) / 60
            self.bas, self.son = 0.0, 0.0
            if uyarildi:
                self.gonder(f"etre gözetmeni: düzeldi — motor {ayakta_sn / 60:.0f} dk'dır kesintisiz çalışıyor "
                            f"(arıza ~{max(sure, 0):.0f} dk sürdü).")
                return True
        return False


def telegram_uyar(metin: str) -> bool:
    """10 Kas: motor çökme döngüsündeyken haber verecek kimse yoktu (Telegram'ı motor gönderir). Gözetmen yalnız bu durumda,
    settings.json'daki bot ve sohbetle DOĞRUDAN tek mesaj yollar. Hata sessizce yutulur (gözetmen asla bu yüzden durmaz)."""
    try:
        import json
        import urllib.parse
        import urllib.request
        if not (KOK / "settings.json").exists():
            return False
        a = (json.loads((KOK / "settings.json").read_text(encoding="utf-8")).get("anahtar") or {})
        jeton, sohbet = (a.get("telegram_token") or "").strip(), str(a.get("telegram_chat_id") or "").strip()
        if not jeton or not sohbet:
            return False
        veri = urllib.parse.urlencode({"chat_id": sohbet, "text": metin[:900], "disable_notification": "false"}).encode()
        with urllib.request.urlopen(f"https://api.telegram.org/bot{jeton}/sendMessage", data=veri, timeout=15) as r:
            return r.status == 200
    except Exception:  # noqa: BLE001
        log.warning("gözetmen Telegram uyarısı gönderilemedi")
        return False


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
    try:
        SAHIP.write_text(str(os.getpid()), encoding="utf-8")
    except OSError:
        pass
    son_denetim = time.time()
    motor = None
    son = imza()
    cokme = 0
    son_cokme = 0.0
    ariza = ArizaUyari()
    son_baslatma = 0.0
    bekliyor = False
    donma_gozlem: list[float] = []                 # 19 Kas: art arda eski-kalp gözlemlerinin zamanları
    while True:
        try:
            if time.time() - son_denetim >= SAHIP_DENETIM_SN:
                son_denetim = time.time()
                k, devam = kilit_denetle(k)
                if not devam:
                    log.error("başka gözetmen kilidi aldı (%s): bu gözetmen çekiliyor, motor ona bırakılıyor",
                              SAHIP.read_text(encoding="utf-8").strip() if SAHIP.exists() else "?")
                    return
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
                    ariza.cokme(cokme)                   # 17 Kas: seyreltilmiş Telegram uyarısı (dönem başı + 2 sa'te bir)
                    if cokme in (3, 10) or cokme % 50 == 0:
                        try:                            # 10 Kas: çökme döngüsünde nedeni kayda geçir (motor Telegram'a yazamaz)
                            ok_, hata_ = import_testi()
                            log.error("motor art arda %d kez durdu; içe aktarma testi: %s\n%s", cokme, "geçti" if ok_ else "GEÇMEDİ", hata_)
                            (VERI / "motor_cokuyor.txt").write_text(f"{time.strftime('%Y-%m-%d %H:%M:%S')} art arda {cokme} çöküş\n{hata_}",
                                                                    encoding="utf-8")
                        except Exception:  # noqa: BLE001
                            pass
                    time.sleep(min(60, 5 * cokme))
                motor = baslat()
                son_baslatma = time.time()      # 25 Eki: ilk/çökme başlatması da aralık sayacını başlatır
                donma_gozlem.clear()
            if motor is not None and motor.poll() is None:
                ariza.calisiyor(time.time() - son_baslatma)
            # 11 Kas: donma denetimi (olay döngüsü kalp dosyasını yazmıyor)
            if motor is not None and motor.poll() is None and time.time() - son_baslatma > KALP_ILK_SN:
                yas = kalp_yasi(son_baslatma)
                if yas <= KALP_SN:
                    donma_gozlem.clear()
                elif not donma_gozlem or time.time() - donma_gozlem[-1] >= DONMA_ARA_SN:
                    donma_gozlem.append(time.time())
                    if len(donma_gozlem) < DONMA_TEYIT:
                        log.warning("motor kalbi %.0f sn eski görünüyor (%d/%d teyit; kalp dosyası %s)", yas, len(donma_gozlem),
                                    DONMA_TEYIT, "okunamadı" if kalp_oku() is None else "okundu")
                if len(donma_gozlem) >= DONMA_TEYIT:
                    donma_gozlem.clear()
                    log.error("motor %.0f sn'dir kalp atmıyor (donmuş): süreç ağacıyla sonlandırılıp yeniden başlatılıyor", yas)
                    telegram_uyar(f"etre gözetmeni: motor {yas / 60:.0f} dk'dır yanıt vermiyordu (donmuş). Sonlandırılıp yeniden "
                                  "başlatılıyor; açık pozisyonlar bu sürede yönetilmedi.")
                    k = kalp_oku()
                    agac_oldur(motor.pid)
                    if k and k.get("pid") and python_sureci_mi(int(k["pid"])):
                        agac_oldur(int(k["pid"]))
                    try:
                        motor.wait(15)
                    except subprocess.TimeoutExpired:
                        pass
                    time.sleep(3)
                    continue                       # bir sonraki tur motor.poll() != None -> yeniden başlatma yolu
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
