"""25 Eki öneri 4 (gözetmen): kod değişikliğinde yeniden başlatma en az MIN_ARALIK_SN (10 dk) arayla; veri/yeniden_baslat_ertele.txt
varken hiç yeniden başlatılmaz (bakım penceresi: dosya silinince biriken değişiklik tek seferde uygulanır).
Not: calistir.py ayrı süreç; bu yama ancak gözetmen yeniden başlatılınca etkili olur (EtreV2.pyw bekçisi 60 sn içinde yeniden başlatır)."""
from __future__ import annotations

import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
C = KOK / "calistir.py"
m = C.read_text(encoding="utf-8")


def degistir(eski: str, yeni: str):
    global m
    if m.count(eski) != 1:
        sys.exit(f"beklenen metin 1 kez bulunmalıydı, {m.count(eski)}:\n{eski[:160]}")
    m = m.replace(eski, yeni)


degistir('SESSIZ_SN = 8           # kod değişikliğinden sonra bu kadar yeni değişiklik olmayınca yeniden başlatılır\n',
         'SESSIZ_SN = 8           # kod değişikliğinden sonra bu kadar yeni değişiklik olmayınca yeniden başlatılır\n'
         'MIN_ARALIK_SN = 600     # 25 Eki: iki kod-değişikliği yeniden başlatması arasında en az bu kadar (akış belleği/birikimi kaybı)\n'
         'ERTELE = VERI / "yeniden_baslat_ertele.txt"   # 25 Eki: varken kod değişikliği uygulanmaz (bakım penceresi)\n')
degistir('    motor = None\n'
         '    son = imza()\n'
         '    cokme = 0\n'
         '    son_cokme = 0.0\n',
         '    motor = None\n'
         '    son = imza()\n'
         '    cokme = 0\n'
         '    son_cokme = 0.0\n'
         '    son_baslatma = 0.0\n'
         '    bekliyor = False\n')
degistir('            yeni = imza()\n'
         '            if yeni != son:\n'
         '                yeni = sakinlesmesini_bekle(yeni)   # dosya yazımı ve çok dosyalı düzenleme bitsin\n'
         '                ok, hata = import_testi()\n'
         '                if ok:\n'
         '                    log.info("kod değişti: içe aktarma testi geçti, motor yeniden başlatılıyor")\n'
         '                    durdur(motor)\n'
         '                    motor = baslat()\n',
         '            yeni = imza()\n'
         '            if yeni != son:\n'
         '                # 25 Eki: toplu uygulama — son yeniden başlatmadan MIN_ARALIK_SN geçmeden ya da erteleme dosyası varken\n'
         '                # beklenir; biriken değişiklikler tek yeniden başlatmada uygulanır\n'
         '                kalan = MIN_ARALIK_SN - (time.time() - son_baslatma)\n'
         '                if ERTELE.exists() or kalan > 0:\n'
         '                    if not bekliyor:\n'
         '                        log.info("kod değişti: %s", "erteleme dosyası var, bekleniyor" if ERTELE.exists()\n'
         '                                 else f"son başlatmadan {MIN_ARALIK_SN - kalan:.0f} sn geçti, {kalan:.0f} sn sonra uygulanacak")\n'
         '                        bekliyor = True\n'
         '                    time.sleep(3)\n'
         '                    continue\n'
         '                bekliyor = False\n'
         '                yeni = sakinlesmesini_bekle(yeni)   # dosya yazımı ve çok dosyalı düzenleme bitsin\n'
         '                ok, hata = import_testi()\n'
         '                if ok:\n'
         '                    log.info("kod değişti: içe aktarma testi geçti, motor yeniden başlatılıyor")\n'
         '                    durdur(motor)\n'
         '                    motor = baslat()\n'
         '                    son_baslatma = time.time()\n')
C.write_text(m, encoding="utf-8")
print("gözetmen yaması tamam")
