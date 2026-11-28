"""Dışarıdan bakan göz (21 Kas, kullanıcı): akşam kontrolünü Antigravity CLI (agy) üstünden Gemini'ye de inceletir.

Ne yapar:
  1. veri/dis_goz/<tarih>/ altında bir PAKET hazırlar: akşam kontrolü çıktısı, bekçi karnesi, DURUM.md'nin son bölümleri,
     DEVIR_NOTLARI.md, proje CLAUDE.md ve (verilirse) Claude'un o akşamki yorumu.
  2. agy'yi BAŞSIZ (--print) ve --sandbox ile çalıştırır. Çalışma alanı = paket klasörü + etre2/, araclar/, tests/ (yalnız kod).
     settings.json (API anahtarları), veri/ (DB, anahtar dosyaları) çalışma alanında DEĞİL: başsız modda alan dışı okuma ve her türlü
     yazma / komut izni sorulamadığı için otomatik reddedilir (21 Kas'ta denendi). Gemini hiçbir dosyayı değiştiremez.
  3. Gemini'nin yorumunu paket içine gemini_yorum.md olarak yazar ve ekrana basar.

Kullanım:
  .venv\\Scripts\\python.exe -X utf8 araclar\\dis_goz.py [--claude yorum.md] [--model gemini-4-neon-high] [--sure 1200]
  --aksam <dosya>: hazır akşam kontrolü çıktısını kullan (verilmezse aksam_kontrol.py --kaydetme çalıştırılır).
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
PY = KOK / ".venv" / "Scripts" / "python.exe"
AGY = shutil.which("agy") or str(Path(os.environ.get("LOCALAPPDATA", "")) / "agy" / "bin" / "agy.exe")
KOD_KLASOR = ("etre2", "araclar", "tests")

GOREV = """# Görev: EtreV2 akşam incelemesi — dışarıdan bakan göz

Sen bu kopya-işlem botuna DIŞARIDAN bakan bağımsız bir incelemecisin. Bot GERÇEK PARAYLA çalışıyor (15 Kas 20:53'ten beri):
Solana spot (birim SOL) + Hyperliquid kaldıraç (USDC). Aynı akşam Claude (geliştirici yapay zekâ) da sistemi inceledi; onun yorumu
`claude_yorum.md` dosyasında (varsa). Senin işin onunla aynı şeyi tekrarlamak değil: ondan BAĞIMSIZ bakmak, katılmadığın yeri
gerekçesiyle söylemek, kaçırdığını bulmak.

## Elindekiler (bu klasör)
- `aksam.txt` — akşam kontrol aracının çıktısı (para mutabakatı, motor sürekliliği, Telegram, gerçek işlemler, risk, günlük, sağlık,
  ön kayıtlı deneyler, önceki kontrole göre fark, bayraklar).
- `bekci.txt` — spot kural bekçisinin karnesi (yürürlükteki kural + süzgeçler, gerçek Jupiter teklifiyle gölge sonuçları) ve
  kaldıraç seçimli kopya karnesi (gerçek defter, long/short, BTC'den arındırılmış).
- `DURUM_son.md` — proje günlüğünün son bölümleri (yapılan her değişiklik ve ölçüm). `DEVIR_NOTLARI.md`, `CLAUDE.md` — kurallar.
- Kod: çalışma alanına eklenen `etre2/` (canlı motor), `araclar/` (ölçüm araçları), `tests/` klasörleri. Gerekirse oku.

## Kurallar (kullanıcının kararları — bunlara uy)
- Hiçbir dosyayı değiştirme, yeni dosya oluşturma, komut çalıştırma. Yalnız oku ve yaz (yanıtın ekrana gider).
- Sistemi DURDURMAYI, işlemleri askıya almayı önerme ("hiçbir şeyi durdurmak istemiyorum, sürekli geliştirmek istiyorum").
- Ücretli servis önerme. Borsada stop emri / motor kapalıyken koruma konusunu yeniden açma (kullanıcı reddetti).
- Kâr/zararı yönünü değiştiren kural önerisini KANITLA sun: ortalama (medyan değil) + zaman ikiye bölünmüş iki yarıda aynı yön +
  mümkünse token kümeli güven aralığı. Veri yetmiyorsa açıkça "yetmiyor" de; aşırı temkinli olma, abartma da.
- Sayıları paketten al; uydurma. Emin olmadığın şeyi "doğrulanmalı" diye işaretle.

## Yanıt biçimi (Türkçe, en çok ~900 kelime, başlıklarla)
1. **Kısa hüküm** (2–3 cümle): sistem sağlıklı mı, para nerede kazanılıyor / kaybediliyor.
2. **Sistem sağlığı**: bayrakları tek tek değerlendir (gerçek sorun mu, gürültü mü).
3. **İşlemler**: spot ve kaldıraç ayrı; hangi işlem türü / çıkış nedeni zarar yazıyor.
4. **Claude'un yorumuna katıldığın / katılmadığın yerler** (claude_yorum.md varsa), gerekçesiyle.
5. **Somut öneriler** (en çok 5, önem sırasıyla): her biri için kanıt, beklenen etki, nasıl ölçüleceği.
6. **Koddan şüpheli hata** (varsa): `dosya:satır` + neden.
"""


def _son_bolumler(metin: str, n: int = 3) -> str:
    """DURUM.md'nin son n '## ' bölümü."""
    idx = [m.start() for m in re.finditer(r"(?m)^## ", metin)]
    return metin[idx[-n]:] if len(idx) >= n else metin[-30000:]


def paket_hazirla(hedef: Path, aksam: Path | None, claude: Path | None) -> None:
    hedef.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    if aksam and aksam.exists():
        shutil.copyfile(aksam, hedef / "aksam.txt")
    else:
        r = subprocess.run([str(PY), "-X", "utf8", str(KOK / "araclar" / "aksam_kontrol.py"), "--kaydetme"], cwd=KOK,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=900)
        (hedef / "aksam.txt").write_text(r.stdout + ("\n[stderr]\n" + r.stderr[-3000:] if r.returncode else ""), encoding="utf-8")
    kod = ("import sys; sys.path.insert(0, r'%s')\nfrom pathlib import Path\nfrom etre2 import bekci as B\nfrom etre2.ayar import Ayar\n"
           "A = Ayar(Path(r'%s'))\nk = B.kural_karnesi(Path(r'%s'), A['spot'], gun=10)\n"
           # 21 Kas (Gemini'nin ilk incelemesi): kaldıraç seçim karnesi de (gerçek defter, long/short, BTC'den arındırılmış)
           "try:\n    s = B.secim_karnesi(Path(r'%s'), None, None, 1)\nexcept Exception as e:\n    s = None; print('seçim karnesi:', e)\n"
           # yalnız bilinen etiketler silinir (ham '<' içeren metin kesilmesin), sonra &lt; vb. açılır
           "import re, html; print(html.unescape(re.sub(r'</?(b|i|u|s|code|pre)>', '', B.karne_metni(k, s))))\n") % (KOK, KOK / "settings.json", KOK / "veri" / "etre2.db",
                                                                                KOK / "veri" / "etre2.db")
    r = subprocess.run([str(PY), "-X", "utf8", "-c", kod], cwd=KOK, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env, timeout=600)
    (hedef / "bekci.txt").write_text(r.stdout or r.stderr[-2000:], encoding="utf-8")
    (hedef / "DURUM_son.md").write_text(_son_bolumler((KOK / "DURUM.md").read_text(encoding="utf-8")), encoding="utf-8")
    shutil.copyfile(KOK / "DEVIR_NOTLARI.md", hedef / "DEVIR_NOTLARI.md")
    proje_claude = KOK.parent / "CLAUDE.md"
    if proje_claude.exists():
        shutil.copyfile(proje_claude, hedef / "CLAUDE.md")
    if claude and claude.exists():
        shutil.copyfile(claude, hedef / "claude_yorum.md")
    (hedef / "GOREV.md").write_text(GOREV, encoding="utf-8")


def gemini_calistir(hedef: Path, model: str, sure: int) -> tuple[int, str]:
    if not Path(AGY).exists() and not shutil.which("agy"):
        return 1, "agy bulunamadı (Antigravity CLI kurulu mu?)"
    komut = [AGY, "--print", "GOREV.md dosyasını oku ve oradaki görevi yap. Önce paketteki dosyaları, gerekirse kodu oku.",
             "--model", model, "--sandbox", "--print-timeout", f"{sure}s"]
    for k in KOD_KLASOR:
        komut += ["--add-dir", str(KOK / k)]
    t0 = time.time()
    r = subprocess.run(komut, cwd=hedef, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=sure + 120)
    cikti = (r.stdout or "").strip()
    if r.returncode or not cikti:
        cikti += f"\n\n[agy çıkış kodu {r.returncode}]\n{(r.stderr or '')[-2000:]}"
    cikti += f"\n\n_(Gemini · {model} · {time.time() - t0:.0f} sn)_\n"
    return r.returncode, cikti


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--claude", type=Path, help="Claude'un o akşamki yorumu (md)")
    ap.add_argument("--aksam", type=Path, help="hazır akşam kontrolü çıktısı (yoksa çalıştırılır)")
    ap.add_argument("--model", default="gemini-4-neon-high")
    ap.add_argument("--sure", type=int, default=1200, help="Gemini için en uzun süre (sn)")
    ap.add_argument("--yalniz-paket", action="store_true", help="Gemini'yi çalıştırma, yalnız paketi hazırla")
    a = ap.parse_args()
    hedef = KOK / "veri" / "dis_goz" / datetime.now().strftime("%Y%m%d_%H%M")
    paket_hazirla(hedef, a.aksam, a.claude)
    print(f"paket: {hedef}")
    if a.yalniz_paket:
        return 0
    kod, yorum = gemini_calistir(hedef, a.model, a.sure)
    (hedef / "gemini_yorum.md").write_text(yorum, encoding="utf-8")
    print(yorum)
    return kod


if __name__ == "__main__":
    sys.exit(main())
