"""KAPANAN İŞLEM EĞRİSİ (8 Ara, kullanıcı: "spotta SOL da grafiğe dahil olsun, geçmişten bu yana hesaplayarak; ikisinde de sadece
kapalı işlemlere göre hesaplasın, ana grafiği de buna uyarla").

Panel / Telegram kasa eğrileri artık canlı kasa değerini (açık pozisyonların anlık K/Z'si dahil) değil, YALNIZ GERÇEKLEŞENİ çizer;
hepsi dolar cinsinden:
  - Kaldıraç: yatırma / çekim (kasa_hareket.usd) + kapanan işlemlerin neti (gelen − maliyet − ücret − fonlama), kapanış anında.
  - Spot: defter hesap biriminde (SOL) aynı toplam; dolara o anın SOL fiyatıyla çevrilir -> SOL fiyat etkisi eğride. SOL koruması
    USDC'deyken çıkan SOL (s_out) yerine park USDC sayılır (zincirdeki tx_koruma takaslarından geçmişe dönük kurulur): USDC'de
    beklenen süre SOL fiyatından etkilenmez; dönüşteki sonuç kasa_hareket 'koruma' ile deftere girer.
  - Toplam: iki masanın aynı damgadaki toplamı.
Açık işlemler maliyetinden sayılır (K/Z'leri kapanınca eğriye girer). Zincir farkı (kira iadesi / gaz) eğride yoktur.
Örnekleme noktaları kasa_seri damgaları (fiyat da oradan); son nokta 'şimdi'."""
from __future__ import annotations

import bisect
import json


def _olaylar(db, taraf: str, mod: str, gercek: int) -> list[tuple[float, float]]:
    """(ts, hesap birimi tutarı) — yatırma / çekim / koruma sonucu ve kapanan işlemlerin neti."""
    ev = [(float(r["ts"]), float((r["usd"] if taraf == "kaldirac" else r["sol"]) or 0))
          for r in db.q("SELECT ts, sol, usd FROM kasa_hareket WHERE taraf=? AND mod=?", (taraf, mod))]
    for r in db.q("SELECT kapanis_ts, gelen, maliyet, ucret, funding, birim, sol_usd_kapanis FROM pozisyon WHERE taraf=?"
                  " AND defter='ana' AND durum='kapali' AND gercek=? AND kapanis_ts IS NOT NULL", (taraf, gercek)):
        net = (r["gelen"] or 0) - (r["maliyet"] or 0) - (r["ucret"] or 0) - (r["funding"] or 0)
        if taraf == "spot" and (r["birim"] or "SOL") == "USDC" and r["sol_usd_kapanis"]:
            net /= float(r["sol_usd_kapanis"])        # eski USDC birimli işlem, SOL defterine
        ev.append((float(r["kapanis_ts"]), float(net)))
    ev.sort()
    return ev


def _park(db, gercek: int) -> list[tuple[float, float, float]]:
    """SOL koruması: (ts, çıkan SOL, park USDC) — her takastan sonraki durum. Alım (SOL -> USDC) parkı büyütür; satış (USDC -> SOL)
    USDC'nin payı kadar küçültür (kısmi dönüş dahil)."""
    if not gercek:
        return []
    s_out = u = 0.0
    out = []
    for r in db.q("SELECT ts, ham FROM islem WHERE tur='tx_koruma' AND durum='tamam' AND gercek=1 ORDER BY ts"):
        try:
            s = (json.loads(r["ham"] or "{}") or {}).get("sonuc") or {}
        except (TypeError, ValueError):
            continue
        miktar, sol = float(s.get("miktar") or 0), float(s.get("sol") or 0)
        if s.get("yon") == "buy":
            s_out += -sol
            u += miktar
        elif s.get("yon") == "sell" and u > 0:
            pay = min(1.0, miktar / u)
            s_out *= 1 - pay
            u = max(0.0, u - miktar)
            if u < 1e-6:
                s_out = u = 0.0
        out.append((float(r["ts"]), s_out, u))
    return out


def hesapla(ornek: list[tuple[float, float]], olay: list[tuple[float, float]],
            park: list[tuple[float, float, float]] | None = None, spot: bool = False) -> list[list[float]]:
    """ornek: [(ts, birim $ fiyatı)] artan; olay: [(ts, tutar)] artan; park: [(ts, s_out, u)] artan. -> [[ts, $]]"""
    ots = [t for t, _ in olay]
    birikim, s = [], 0.0
    for _, v in olay:
        s += v
        birikim.append(s)
    park = park or []
    pts = [t for t, _, _ in park]
    out = []
    for ts, p in ornek:
        i = bisect.bisect_right(ots, ts)
        L = birikim[i - 1] if i else 0.0
        if not spot:
            out.append([ts, L])
            continue
        j = bisect.bisect_right(pts, ts)
        s_out, u = (park[j - 1][1], park[j - 1][2]) if j else (0.0, 0.0)
        out.append([ts, (L - s_out) * (p or 0) + u])
    return out


def ornekler(db, taraf: str, mod: str, nokta: int) -> list[tuple[float, float]]:
    """kasa_seri damgaları (ve o anki birim fiyatı), en çok `nokta` noktaya seyreltilmiş."""
    r = db.q("SELECT ts, sol_usd FROM kasa_seri WHERE taraf=? AND mod=? ORDER BY ts", (taraf, mod))
    if len(r) > nokta:
        adim = len(r) / nokta
        r = [r[int(i * adim)] for i in range(nokta)] + [r[-1]]
    return [(float(x["ts"]), float(x["sol_usd"] or 0)) for x in r]


def masa(db, taraf: str, mod: str, ornek: list[tuple[float, float]]) -> list[list[float]]:
    gercek = 1 if mod == "gercek" else 0
    return hesapla(ornek, _olaylar(db, taraf, mod, gercek), _park(db, gercek) if taraf == "spot" else None, taraf == "spot")
