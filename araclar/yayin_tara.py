"""Yayın öncesi gizli veri taraması (28 Kas; aynı gün bir test dosyasındaki kendi cüzdan adreslerimiz yayına çıkmak üzereydi).

Bir git deposundaki (varsayılan: ../etre-acik-kaynak) izlenen + eklenecek bütün metin dosyalarında şunları arar:
  1. settings.json ve yedeklerindeki bütün dizgi değerleri (API anahtarları, RPC adresleri, Telegram token/kimlikleri)
  2. kendi cüzdan adreslerimiz (panel /api/cuzdan `adres` alanları) — tam ve kısaltılmış biçimleriyle (ilk/son 6, "Abcd…")
  3. DB'deki bütün işlem imzaları ve çekim hedefleri (imza cüzdanı ele verir)
  4. kişisel yollar / e-posta (çalışan kullanıcıdan ve git ayarından türetilir; bu dosyaya yazılmaz)
  5. genel anahtar desenleri (api-key=…, bot token, PEM, 64 hex, uzun base58, sayı dizisi anahtar)

Gizli değerleri ASLA yazdırmaz: yalnız dosya:satır, tür ve maske. Bulgu varsa çıkış kodu 1 (git pre-push kancası bunu kullanır).

    .venv\\Scripts\\python.exe -X utf8 araclar\\yayin_tara.py [depo_yolu] [--kanca-kur]
"""
from __future__ import annotations

import glob
import json
import os
import re
import sqlite3
import subprocess
import sys
import urllib.request

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KOK)
ADR = r"0x[0-9a-fA-F]{40}|[1-9A-HJ-NP-Za-km-z]{32,90}"
IKILI = (".jpg", ".jpeg", ".png", ".ico", ".zip", ".gif", ".woff", ".woff2", ".ttf", ".otf", ".pyc", ".db")
# herkese açık sabitler (USDC / sarılı SOL mint'i): adres gibi görünür ama gizli değildir
ACIK = ("EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v", "So11111111111111111111111111111111111111112")
GENEL = [(r"api[-_]?key=[A-Za-z0-9\-]{12,}", "api-key"), (r"(?<!\d)\d{8,10}:AA[A-Za-z0-9_\-]{30,}", "telegram-token"),
         (r"-----BEGIN [A-Z ]*PRIVATE KEY", "pem"), (r"(?<![0-9a-fA-Fx])(?:0x)?[0-9a-fA-F]{64}(?![0-9a-fA-F])", "64-hex"),
         (r"(?<![A-Za-z0-9])[1-9A-HJ-NP-Za-km-z]{80,}(?![A-Za-z0-9])", "uzun-base58"), (r"(?:\b\d{1,3},\s*){48,}", "sayi-dizisi")]


def _duz(d, on=""):
    if isinstance(d, dict):
        for k, v in d.items():
            yield from _duz(v, f"{on}.{k}" if on else str(k))
    elif isinstance(d, list):
        for v in d:
            yield from _duz(v, on)
    else:
        yield on, d


def gizli_topla() -> tuple[dict, list[str]]:
    """({değer: etiket}, [kendi adresleri])"""
    from etre2.ayar import DEFAULTS
    varsayilan = {str(v) for _, v in _duz(DEFAULTS)}
    G: dict[str, str] = {}
    dosyalar = set(glob.glob(os.path.join(KOK, "settings*.json*")) + glob.glob(os.path.join(KOK, "veri", "**", "settings*.json*"), recursive=True))
    for f in dosyalar:
        try:
            d = json.load(open(f, encoding="utf-8"))
        except Exception:  # noqa: BLE001 — bozuk yedek: atla
            continue
        for y, v in _duz(d):
            s = str(v)
            if isinstance(v, bool) or s in varsayilan:
                continue
            if isinstance(v, str) and len(s) >= 8:
                G[s] = "ayar:" + y
                for p in re.findall(r"[A-Za-z0-9_\-]{16,}", s):
                    G.setdefault(p, "ayar-parca:" + y)
            elif isinstance(v, int) and abs(v) >= 10 ** 6 and re.search(r"chat|id|yonetici|admin|kullanici", y, re.I):
                G[s.lstrip("-")] = "ayar-kimlik:" + y
    try:
        db = sqlite3.connect("file:" + os.path.join(KOK, "veri", "etre2.db").replace("\\", "/") + "?mode=ro", uri=True, timeout=20)
        for t, c in (("cekim", "hedef"), ("cekim", "imzalar"), ("cekim", "notlar"), ("kasa_hareket", "imza"), ("kasa_hareket", "notlar"), ("islem", "imza")):
            for (v,) in db.execute(f"SELECT DISTINCT {c} FROM {t} WHERE {c} IS NOT NULL AND {c} != ''"):
                for x in re.findall(ADR, str(v)):
                    if len(x) >= 32 and x not in ACIK:
                        G[x] = f"db:{t}.{c}"
        db.close()
    except sqlite3.Error as e:
        print("UYARI: DB okunamadı, imzalar taranmadı:", type(e).__name__)
    kendi: list[str] = []
    try:
        d = json.loads(urllib.request.urlopen("http://127.0.0.1:8800/api/cuzdan", timeout=10).read().decode("utf-8", "ignore"))
        for y, v in _duz(d):
            if y.split(".")[-1] == "adres" and isinstance(v, str) and re.fullmatch(ADR, v) and v not in ACIK:
                kendi.append(v)
                G[v] = "cuzdan:" + y
    except Exception as e:  # noqa: BLE001
        print("UYARI: panel kapalı, kendi cüzdan adresleri taranmadı:", type(e).__name__)
    return G, kendi


def kisisel_desenler() -> list[str]:
    out = [r"claude\.ai/(?:artifact|chat|share)", r"[A-Za-z0-9._%+\-]+@(?:gmail|hotmail|outlook|yahoo)\.com"]
    kul = os.path.basename(os.path.expanduser("~"))
    if len(kul) >= 4:
        out.append(re.escape(kul))
    try:
        ep = subprocess.run(["git", "config", "user.email"], cwd=KOK, capture_output=True, text=True, timeout=10).stdout.strip()
        if "@" in ep and "noreply" not in ep:
            out.append(re.escape(ep.split("@")[0]))
    except Exception:  # noqa: BLE001
        pass
    return out


def tara(depo: str) -> int:
    G, kendi = gizli_topla()
    K = kisisel_desenler()
    fs = subprocess.run(["git", "-c", "core.quotepath=off", "ls-files", "-co", "--exclude-standard"], cwd=depo, capture_output=True, text=True,
                        encoding="utf-8").stdout.splitlines()
    print(f"aranan gizli değer: {len(G)} (ayar {sum(e.startswith('ayar') for e in G.values())}, imza/çekim {sum(e.startswith('db:') for e in G.values())},"
          f" kendi adres {len(kendi)}) · dosya: {len(fs)}")
    n = 0
    for f in fs:
        if f.lower().endswith(IKILI):
            continue
        try:
            t = open(os.path.join(depo, f), "rb").read().decode("utf-8", "ignore")
        except OSError:
            continue
        satir_no = lambda i: t.count("\n", 0, i) + 1  # noqa: E731
        for g, et in G.items():
            i = t.find(g)
            if i >= 0:
                n += 1
                print(f"GİZLİ    {f}:{satir_no(i)}  [{et}] {g[:3]}…({len(g)})")
        for a in kendi:
            for parca in (a[:6], a[-6:], a[:4] + "…", a[:4] + "..", "…" + a[-4:], ".." + a[-4:]):
                i = t.find(parca)
                if i >= 0 and a not in t:
                    n += 1
                    print(f"KISALTMA {f}:{satir_no(i)}  kendi adresin {len(parca)} karakterlik parçası")
        genel = not (f.startswith("arsiv/") or f.startswith("araclar/arsiv/eski_"))     # eski kuşak kodu/verisi: genel desen aranmaz
        for i, s in enumerate(t.split("\n"), 1):
            for k in K:
                if re.search(k, s):
                    n += 1
                    print(f"KİŞİSEL  {f}:{i}  /{k[:14]}…/")
                    break
            for k, ad in (GENEL if genel else ()):
                m = re.search(k, s)
                if m and m.group(0) not in ACIK and not (f.startswith("tests/") and ad in ("64-hex", "uzun-base58", "telegram-token", "sayi-dizisi")):
                    n += 1
                    print(f"DESEN    {f}:{i}  [{ad}] {m.group(0)[:4]}…({len(m.group(0))})")
    print("BULGU YOK — yayına uygun" if not n else f"{n} BULGU — gönderme, önce temizle")
    return 1 if n else 0


KANCA = """#!/bin/sh
# etre: gönderim öncesi gizli veri taraması (araclar/yayin_tara.py --kanca-kur ile kuruldu)
PY="{py}"
"$PY" -X utf8 "{betik}" "$(git rev-parse --show-toplevel)" || {{ echo "pre-push: gizli veri bulgusu var, gönderim durduruldu"; exit 1; }}
GL="{gitleaks}"
if [ -x "$GL" ]; then
  "$GL" git --no-banner --redact --log-opts="origin/main..HEAD" . || {{ echo "pre-push: gitleaks bulgusu var, gönderim durduruldu"; exit 1; }}
fi
"""


def kanca_kur(depo: str) -> None:
    p = os.path.join(depo, ".git", "hooks", "pre-push")
    u = lambda x: x.replace("\\", "/")  # noqa: E731
    gl = os.path.join(os.path.dirname(KOK), "araclar-dis", "gitleaks", "gitleaks.exe")
    open(p, "w", encoding="utf-8", newline="\n").write(KANCA.format(py=u(os.path.join(KOK, ".venv", "Scripts", "python.exe")),
                                                                    betik=u(os.path.abspath(__file__)), gitleaks=u(gl)))
    print("kanca kuruldu:", p, "· gitleaks", "var" if os.path.exists(gl) else "yok (yalnız yayin_tara çalışır)")


if __name__ == "__main__":
    arg = [a for a in sys.argv[1:] if not a.startswith("--")]
    depo = os.path.abspath(arg[0]) if arg else os.path.join(os.path.dirname(KOK), "etre-acik-kaynak")
    if "--kanca-kur" in sys.argv:
        kanca_kur(depo)
        sys.exit(0)
    sys.exit(tara(depo))
