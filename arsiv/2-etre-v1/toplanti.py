"""Toplantı komut satırı (Claude / patron için).

    ..\\fomokiller\\.venv\\Scripts\\python.exe -X utf8 toplanti.py            toplantı yap, tutanağı yazdır (data/toplanti/*.md)
    ..\\fomokiller\\.venv\\Scripts\\python.exe -X utf8 toplanti.py son        son tutanak
    ..\\fomokiller\\.venv\\Scripts\\python.exe -X utf8 toplanti.py oneriler   bekleyen öneriler
    ..\\fomokiller\\.venv\\Scripts\\python.exe -X utf8 toplanti.py onayla 12  öneriyi onayla (uygulanır)
    ..\\fomokiller\\.venv\\Scripts\\python.exe -X utf8 toplanti.py reddet 12  öneriyi reddet
    ..\\fomokiller\\.venv\\Scripts\\python.exe -X utf8 toplanti.py kural lab1_mudur "metin"   bir ajanın kural defterine satır ekle

Ofis çekirdeğinin yerel API'sini kullanır (http://127.0.0.1:8790). Patron "toplantı yap" dediğinde Claude bunu çalıştırır,
tutanağı okur, patronla tartışır, kararları onayla/reddet ile deftere yazar; gerekirse kural ekler.
"""
from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def port() -> int:
    try:
        return int(json.loads((ROOT / "settings.json").read_text(encoding="utf-8"))["web"]["port"])
    except Exception:  # noqa: BLE001
        return 8790


def api(path: str, body: dict | None = None, method: str | None = None) -> dict:
    url = f"http://127.0.0.1:{port()}{path}"
    data = json.dumps(body or {}).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method or ("POST" if body is not None else "GET"),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.loads(r.read().decode("utf-8"))


def main(argv: list[str]) -> int:
    cmd = argv[1] if len(argv) > 1 else "yap"
    if cmd == "yap":
        r = api("/api/toplanti", {})
        print(r.get("metin") or r.get("error"))
        if r.get("dosya"):
            print(f"\n[tutanak: {r['dosya']}]")
        return 0 if r.get("ok") else 1
    if cmd == "son":
        r = api("/api/toplanti")
        rs = r.get("raporlar") or []
        print(rs[0]["metin"] if rs else "henüz toplantı yok")
        return 0
    if cmd == "oneriler":
        r = api("/api/state")
        for o in r.get("oneriler") or []:
            print(f"#{o['id']} [{(o.get('uygula') or {}).get('tur')}] {o['baslik']} ({o['ajan']})\n    {o['metin']}")
        if not r.get("oneriler"):
            print("bekleyen öneri yok")
        return 0
    if cmd in ("onayla", "reddet") and len(argv) > 2:
        r = api(f"/api/oneri/{int(argv[2])}/{cmd}", {})
        print(r.get("message") or r.get("error"))
        return 0 if r.get("ok") else 1
    if cmd == "kural" and len(argv) > 3:
        r = api(f"/api/ajan/{argv[2]}/kural", {"satir": " ".join(argv[3:])})
        print("eklendi" if r.get("ok") else r.get("error"))
        return 0 if r.get("ok") else 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
