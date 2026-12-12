"""KOPYA YASAĞI (3 Ara, kullanıcı: "büyük zarar etmiş kişileri engelleyelim, yeni işlemlerini açıp risk almaya gerek yok" +
"yine de takip edelim; 3 işlem üst üste güzel kâr ederse tekrar gruba almayı düşünebiliriz").

Engelli trader'ın YENİ girişi gerçek / ana masaya alınmaz (karar 'trader_engelli'); açık pozisyonunun kapanışı / azaltması aynalanır;
trader izlemede ve gölgede (lab) kalır, kadro durumu değişmez. Engel iki yoldan gelir:
  * elle: genel.trader_yasak listesi (kimlik / cüzdan) — masa listeyi doğrudan da okur, turu beklemez;
  * kendiliğinden: gerçek dönemde bu trader'dan kapanan işlemlerin neti −yasak.<taraf>_zarar ya da altı (en az yasak.min_islem işlem).
    Kanıt (15 Kas–3 Ara, kaldıraç, ileriye dönük): −2 $'ı geçen 5 trader'ın SONRAKİ 17 işlemi −6,53 $.
Geri alma kendiliğinden DEĞİL: engelden sonraki son yasak.geri_n gölge sonucu üst üste kârlıysa önemli olay yazılır (Telegram);
kullanıcı kimliği genel.trader_yasak_af listesine ekletirse engel kalkar (af listesi iki yolu da geçersiz kılar).
Durum meta 'kopya_yasak' içinde: {trader_id: {ts, taraf, ad, neden, net, n, golge_n, son, hazir}}."""
from __future__ import annotations

import asyncio
import logging
import threading
import time

from .trader import ad as trader_ad
from .trader import yasak_kume, yasakli_mi

log = logging.getLogger("yasak")
META = "kopya_yasak"
ESKI_NEDEN = "kullanıcı engelledi"       # 3 Ara 19:46 ilk sürüm trader'ı kalıcı 'yasakli' yapıyordu -> izlemeye geri alınır


class KopyaYasak:
    def __init__(self, m):
        self.m = m
        d = m.db.meta(META)
        self.durum: dict = d if isinstance(d, dict) else {}
        self._kilit = threading.Lock()
        self._gbas: dict = {}

    @property
    def C(self) -> dict:
        return self.m.ayar.get("yasak") or {}

    def _af(self, t: dict) -> bool:
        af = yasak_kume(self.m.ayar, "genel.trader_yasak_af")
        return bool(af) and yasakli_mi(af, {"kimlik": t.get("kimlik"), "cuzdan": t.get("cuzdan")})

    def engelli(self, t: dict | None) -> bool:
        """Bu trader'ın yeni girişi gerçek / ana masaya alınmaz mı (olay döngüsünde çağrılır: yalnız bellek)."""
        if not t or self._af(t):
            return False
        return str(t["id"]) in self.durum or yasakli_mi(yasak_kume(self.m.ayar), t)

    # ------------------------------------------------------------------ tur
    async def tur(self):
        await asyncio.to_thread(self.tur_es)

    def tur_es(self):
        if not self._kilit.acquire(blocking=False):
            return
        try:
            self._tur()
        except Exception:  # noqa: BLE001
            log.exception("kopya yasağı turu")
        finally:
            self._kilit.release()

    def _gercek_bas(self, taraf: str) -> float | None:
        if taraf not in self._gbas:
            v = self.m.db.val("SELECT MIN(ts) FROM kasa_hareket WHERE mod='gercek' AND taraf=?", (taraf,))
            if v is None:
                return None
            self._gbas[taraf] = float(v)
        return self._gbas[taraf]

    def _ekle(self, yeni: dict, t: dict, neden: str, **ek):
        yeni[str(t["id"])] = {"ts": time.time(), "taraf": t["taraf"], "ad": trader_ad(t), "kimlik": t.get("kimlik"), "neden": neden, **ek}

    def _tur(self):
        A, K, C = self.m.ayar, self.m.kayit, self.C
        yeni = {k: dict(v) for k, v in self.durum.items()}
        elle = yasak_kume(A)
        for taraf in ("spot", "kaldirac"):
            birim = "SOL" if taraf == "spot" else "$"
            for t in K.liste(taraf):
                k = str(t["id"])
                if t["durum"] == "yasakli" and str(t.get("durum_neden") or "").startswith(ESKI_NEDEN):
                    K.durum(t["id"], "izleniyor", "engelli (gerçek kopya yok); gölgede izlenmeye devam", olay=False)
                if self._af(t):
                    if yeni.pop(k, None):
                        self.m.db.olay("kadro", f"{trader_ad(t)}: kopya engeli kaldırıldı (af listesi)", taraf=taraf, kim=k, onem=2)
                    continue
                if k not in yeni and elle and yasakli_mi(elle, {"kimlik": t.get("kimlik"), "cuzdan": t.get("cuzdan")}):
                    self._ekle(yeni, t, "elle")
                    self.m.db.olay("kadro", f"{trader_ad(t)}: kopya engellendi (elle); gölgede izleniyor", taraf=taraf, kim=k, onem=2)
            esik, bas = float(C.get(f"{taraf}_zarar") or 0), self._gercek_bas(taraf)
            if not C.get("aktif") or esik <= 0 or bas is None:
                continue
            mn = int(C.get("min_islem") or 2)
            # 5 Ara: eşik yükseltilirse, ENGEL ANINDAKİ neti yeni eşiğin içinde kalan 'zarar' engelleri kalkar (kullanıcı onayı:
            # "kârlıysa çıkar"). Engel anındaki kayıtlı net kullanılır: sonradan kapanan bir pozisyon engeli kendiliğinden açıp kapatmaz.
            for k, d in list(yeni.items()):
                if d.get("taraf") == taraf and d.get("neden") == "zarar" and d.get("net") is not None and float(d["net"]) > -esik:
                    yeni.pop(k)
                    self.m.db.olay("kadro", f"{d.get('ad')}: kopya engeli kalktı · engel anındaki net {float(d['net']):+.4f} {birim} "
                                            f"yeni sınırın (−{esik:g}) içinde", taraf=taraf, kim=k, onem=2)
                    log.info("kopya yasağı kalktı (eşik −%g): %s %s net %+.4f", esik, taraf, d.get("ad"), float(d["net"]))
            # dizin zorlanır: planlayıcı (taraf, durum, trader_id) dizinini seçip bütün gölge satırlarını tarıyordu (canlıda 1–23 sn);
            # (taraf, defter, durum, acilis_ts) ile ~1 ms. Toplama Python'da.
            top: dict = {}
            for r in self.m.db.q("SELECT trader_id tid, pnl FROM pozisyon INDEXED BY ix_poz_acik_acilis WHERE taraf=? AND defter='ana'"
                                 " AND durum='kapali' AND acilis_ts>=? AND gercek=1", (taraf, bas - 60)):
                if (r["tid"] or 0) > 0:
                    x = top.setdefault(int(r["tid"]), [0, 0.0])
                    x[0] += 1
                    x[1] += float(r["pnl"] or 0)
            for r in ({"tid": i, "n": x[0], "net": x[1]} for i, x in top.items()):
                k, net = str(r["tid"]), float(r["net"] or 0)
                if k in yeni or int(r["n"]) < mn or net > -esik:
                    continue
                t = K.get(int(r["tid"]))
                if not t or t["taraf"] != taraf or self._af(t):
                    continue
                self._ekle(yeni, t, "zarar", net=round(net, 4), n=int(r["n"]))
                self.m.db.olay("kadro", f"{trader_ad(t)}: kopya engellendi · {r['n']} gerçek işlemde net {net:+.4f} {birim} (sınır −{esik:g});"
                                        f" gölgede izleniyor", taraf=taraf, kim=k, onem=3)
                log.info("kopya yasağı: %s %s net %+.4f (n%d)", taraf, trader_ad(t), net, r["n"])
        gn = max(1, int(C.get("geri_n") or 3))
        for k, d in yeni.items():
            lab = self.m.spot_lab if d.get("taraf") == "spot" else self.m.kal_lab
            rs = sorted(lab.sonuclar(int(k), gun=3650, bas_ts=float(d.get("ts") or 0), canli=True), key=lambda r: r.get("cikis_ts") or 0)
            son = [float(r["sonuc"]) for r in rs][-gn:]
            d["golge_n"], d["son"] = len(rs), [round(x, 4) for x in son]
            hazir = len(son) >= gn and all(x > 0 for x in son)
            if hazir and not d.get("hazir"):
                d["hazir"] = time.time()
                self.m.db.olay("kadro", f"{d.get('ad')}: engelli trader son {gn} gölge işlemde üst üste kârlı ("
                                        + ", ".join(f"{x * 100:+.1f}%" for x in son) + ") · geri almayı düşün",
                               taraf=d.get("taraf"), kim=k, onem=3)
            elif not hazir:
                d["hazir"] = 0
        if yeni != self.durum:
            self.durum = yeni
            self.m.db.meta_yaz(META, yeni)

    def ozet(self) -> dict:
        return {"n": len(self.durum), "hazir": sum(1 for d in self.durum.values() if d.get("hazir")),
                "liste": [{"id": int(k), **{a: d.get(a) for a in ("taraf", "ad", "neden", "net", "n", "ts", "golge_n", "son", "hazir")}}
                          for k, d in self.durum.items()]}
