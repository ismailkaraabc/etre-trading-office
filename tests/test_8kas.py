"""9 Kas: 8 Kas'ta belgesiz eklenen spot kuralları — erken kâr satış mantığı, varsayılanların kapalı olması, lab 'erken35' kolu,
saatlik arşiv görevinde sinyal silme olmaması."""
from __future__ import annotations

import inspect
import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from etre2 import kurallar as KR  # noqa: E402
from etre2 import arkaplan  # noqa: E402
from etre2.ayar import DEFAULTS  # noqa: E402
from etre2.kurallar import Durum  # noqa: E402

S = {"ok": 0, "hata": 0}


def ok(k, ad):
    S["ok" if k else "hata"] += 1
    if not k:
        print("BAŞARISIZ:", ad)


def main() -> int:
    sp = DEFAULTS["spot"]
    ok(not sp["hacim_bosalma"], "hacim_bosalma varsayılan kapalı")
    ok(not sp["engel_yogun_arz"], "yoğun arz engeli varsayılan kapalı")
    ok(float(sp["erken_kar_x"]) == 0.0, "erken kâr varsayılan kapalı")
    ok(float(sp["kasa_pct_a"]) == 0.0, "A+ boy varsayılan kapalı")

    K = KR.SpotKural()
    ok(K.erken_kar_x == 0.0, "SpotKural erken kâr kapalı")
    # erken kâr kapalıyken 1,4x'te satış yok
    D = Durum()
    ok(KR.spot_adim(D, 1.4, 0.5, K) == [], "erken kapalı: 1,4x satış yok")

    E = replace(K, erken_kar_x=1.35, erken_kar_oran=0.30)
    D = Durum()
    e = KR.spot_adim(D, 1.36, 0.5, E)
    ok([x[0] for x in e] == ["erken_kar"] and abs(D.kalan - 0.7) < 1e-9, "1,36x: %30 erken kâr")
    ok(KR.spot_adim(D, 1.40, 0.6, E) == [], "erken kâr bir kez")
    e = KR.spot_adim(D, 1.5, 0.7, E)
    ok([x[0] for x in e] == ["ana_para"] and abs(D.gelen - 1.0) < 1e-6, "1,5x: ana para tamamlanır (gelen = 1)")
    # tek okumada 1,6x: önce erken, sonra ana para; toplam gelen yine 1
    D = Durum()
    e = KR.spot_adim(D, 1.6, 0.5, E)
    ok([x[0] for x in e] == ["erken_kar", "ana_para"] and abs(D.gelen - 1.0) < 1e-6 and D.kalan > 0, "sıçramada erken + ana para")
    # stop önceliği
    D = Durum()
    e = KR.spot_adim(D, 0.69, 0.5, E)
    ok(e and e[0][0] == "stop" and D.bitti, "stop önce")

    kol = KR.spot_kollar(K)
    ok("erken35" in kol and kol["erken35"].erken_kar_x == 1.35 and kol["ana"].erken_kar_x == 0.0, "lab erken35 kolu")

    src = inspect.getsource(arkaplan.Arkaplan.mum_arsivle)
    ok("DELETE FROM sinyal" not in src, "saatlik arşivde sinyal silme yok")

    print(f"{S['ok']} geçti, {S['hata']} başarısız")
    return S["hata"]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
