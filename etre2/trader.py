"""Trader kaydı (iki taraf): kimlik, durum, durum geçişleri (gerekçeli, kayıtlı, olay üretir).

Durumlar: izleniyor (lab, ≤500) -> aday (≤100) -> oda (ana kadro, 10–20) | deneme (oda eksikse, yarım tutar)
          elendi (bot/scalper/HFT: izlenir ama kadroya alınmaz) | cikarildi (izlemeden düştü) | yasakli (kalıcı)
Kopyalama yalnız 'oda' ve 'deneme' için yapılır. Odadan çıkan trader'ın açık işlemleri kurala göre kapanır.
"""
from __future__ import annotations

import json
import logging
import time

log = logging.getLogger("trader")
KOPYALANIR = ("oda", "deneme")
IZLENIR = ("izleniyor", "aday", "oda", "deneme", "elendi")
DURUM_TR = {"izleniyor": "lab'da izleniyor", "aday": "aday kadro", "oda": "ana oda", "deneme": "ana oda (deneme)",
            "elendi": "elendi", "cikarildi": "izlemeden çıkarıldı", "yasakli": "yasaklı"}


class Kayit:
    def __init__(self, db):
        import threading
        self.db = db
        self._kilit = threading.RLock()                # param yazımı: kadro turu ayrı iş parçacığında
        self._onbellek: dict[tuple, dict] = {}
        self._ad: dict[tuple, int] = {}
        self._cuzdan: dict[str, int] = {}
        # 3 Ara: taraf+durum kovaları ve kimlik dizini. liste() her çağrıda 33 bin satırlık önbelleğin tamamını tarıyordu
        # (27 bini 'cikarildi'); her kaldıraç olayı da kimlik için aynı taramayı yapıyordu (bekçi yığınlarında 25 takılma).
        self._kova: dict[tuple, dict[int, dict]] = {}
        self._kovada: dict[tuple, str] = {}
        self._kimlik: dict[tuple, int] = {}
        self.yenile()

    def yenile(self):
        """Önbelleği veritabanından yeniden kurar. 24 Eki: yeni sözlükler kurulup TEK atamayla değiştirilir; önceden
        temizle-doldur arasında kadro turu (ayrı iş parçacığı) get() ile None alıp çökebiliyordu."""
        ob, ad_, cz, kv, kd, km = {}, {}, {}, {}, {}, {}
        for r in self.db.q("SELECT * FROM trader"):
            self._ekle_bellek(r, ob, ad_, cz, (kv, kd, km))
        with self._kilit:
            self._onbellek, self._ad, self._cuzdan, self._kova, self._kovada, self._kimlik = ob, ad_, cz, kv, kd, km

    def yenile_tek(self, tid: int):
        """10 Kas: tek satırı veritabanından tazeler (cüzdan bağlama/çözme). yenile() 17 bin satırı olay döngüsünde okuyordu
        (178 yavaş çağrı, 3,5 sn'ye kadar). Eski cüzdan/ad eşlemesi de temizlenir."""
        r = self.db.one("SELECT * FROM trader WHERE id=?", (tid,))
        if not r:
            return
        with self._kilit:
            eski = self._onbellek.get((r["taraf"], tid))
            if eski:
                if eski.get("cuzdan") and self._cuzdan.get(eski["cuzdan"]) == tid:
                    self._cuzdan.pop(eski["cuzdan"], None)
                if eski.get("ad") and self._ad.get((eski["taraf"], eski["ad"].lower())) == tid:
                    self._ad.pop((eski["taraf"], eski["ad"].lower()), None)
            self._ekle_bellek(r)

    def _ekle_bellek(self, r: dict, ob: dict | None = None, ad_: dict | None = None, cz: dict | None = None,
                     dizin: tuple | None = None):
        ob = self._onbellek if ob is None else ob
        ad_ = self._ad if ad_ is None else ad_
        cz = self._cuzdan if cz is None else cz
        kv, kd, km = dizin or (self._kova, self._kovada, self._kimlik)
        a = (r["taraf"], r["id"])
        ob[a] = r
        eski = kd.get(a)
        if eski is not None and eski != r["durum"]:
            kv.get((r["taraf"], eski), {}).pop(r["id"], None)
        kv.setdefault((r["taraf"], r["durum"]), {})[r["id"]] = r
        kd[a] = r["durum"]
        if r.get("kimlik"):
            km[(r["taraf"], r["kimlik"])] = r["id"]
        if r.get("ad"):
            ad_[(r["taraf"], r["ad"].lower())] = r["id"]
        if r.get("cuzdan"):
            cz[r["cuzdan"]] = r["id"]

    def get(self, tid: int) -> dict | None:
        for t in ("spot", "kaldirac"):
            r = self._onbellek.get((t, tid))
            if r:
                return r
        return None

    def adla(self, taraf: str, ad: str) -> dict | None:
        i = self._ad.get((taraf, (ad or "").lower()))
        return self._onbellek.get((taraf, i)) if i else None

    def cuzdanla(self, cuzdan: str) -> dict | None:
        i = self._cuzdan.get(cuzdan)
        return self.get(i) if i else None

    def liste(self, taraf: str, durumlar=None) -> list[dict]:
        """Sıra eskisi gibi id sırası (önbellek veritabanı sırasıyla kurulur, yeni trader sona eklenir)."""
        kv = self._kova
        secili = [d for (t, d) in list(kv) if t == taraf and (not durumlar or d in durumlar)]
        out = [r for d in secili for r in list(kv.get((taraf, d), {}).values())]
        out.sort(key=lambda r: r["id"])
        return out

    def kimlikle(self, taraf: str, kimlik: str) -> dict | None:
        i = self._kimlik.get((taraf, kimlik))
        return self._onbellek.get((taraf, i)) if i else None

    def ekle(self, taraf: str, kimlik: str, ad: str | None, cuzdan: str | None, kaynak: str,
             durum: str = "izleniyor", takip: str = "akis") -> dict:
        var = self.db.one("SELECT * FROM trader WHERE taraf=? AND kimlik=?", (taraf, kimlik))
        if var:
            # kapasite yüzünden çıkarılan 3 gün geri alınmaz (yoksa liderlik turu her seferinde geri ekliyor,
            # kapasite turu yine çıkarıyordu: 21 Eki'de bir trader 26 kez gidip geldi)
            kapasite = "kapasite" in (var.get("durum_neden") or "") and time.time() - (var.get("durum_ts") or 0) < 3 * 86400
            if var["durum"] == "cikarildi" and not kapasite:
                self.durum(var["id"], "izleniyor", f"yeniden izlemeye alındı ({kaynak})")
            if cuzdan and not var.get("cuzdan"):
                self.db.x("UPDATE trader SET cuzdan=? WHERE id=?", (cuzdan, var["id"]))
            r = self.db.one("SELECT * FROM trader WHERE id=?", (var["id"],))
            self._ekle_bellek(r)
            return r
        now = time.time()
        tid = self.db.ekle("trader", dict(taraf=taraf, kimlik=kimlik, ad=ad, cuzdan=cuzdan, kaynak=kaynak,
                                          eklenme_ts=now, durum=durum, durum_ts=now, durum_neden=f"eklendi ({kaynak})",
                                          lab_giris_ts=now, takip=takip))
        self.db.ekle("trader_log", dict(ts=now, trader_id=tid, eski=None, yeni=durum, neden=f"eklendi ({kaynak})"))
        r = self.db.one("SELECT * FROM trader WHERE id=?", (tid,))
        self._ekle_bellek(r)
        return r

    def durum(self, tid: int, yeni: str, neden: str, veri: dict | None = None, olay: bool = True,
              pencere_koru: bool = False) -> dict | None:
        """pencere_koru (26 Eki): koltuktan sonuç dışı nedenle (yer darlığı, boşta) düşende test penceresi sıfırlanmaz."""
        # 24 Eki: kadro turu (iş parçacığı) ve ana döngü aynı trader'ın durumunu aynı anda değiştirebiliyordu (oku-yaz yarışı)
        with self._kilit:
            return self._durum(tid, yeni, neden, veri, olay, pencere_koru)

    def _durum(self, tid: int, yeni: str, neden: str, veri: dict | None, olay: bool,
               pencere_koru: bool = False) -> dict | None:
        r = self.db.one("SELECT * FROM trader WHERE id=?", (tid,))
        if not r or r["durum"] == yeni:
            return r
        now = time.time()
        eski = r["durum"]
        ek = {"durum": yeni, "durum_ts": now, "durum_neden": neden}
        if yeni in ("izleniyor", "aday") and r["durum"] in KOPYALANIR and not pencere_koru:
            ek["lab_giris_ts"] = now                 # sonuçla odadan düşen: yeni test penceresi
        self.db.guncelle("trader", tid, ek)
        self.db.ekle("trader_log", dict(ts=now, trader_id=tid, eski=r["durum"], yeni=yeni, neden=neden, veri=veri))
        r.update(ek)
        self._ekle_bellek(r)
        if olay:
            onemli = yeni in KOPYALANIR or eski in KOPYALANIR
            self.db.olay("kadro", f"{r.get('ad') or r['kimlik'][:8]}: {DURUM_TR.get(eski, eski)} → "
                                  f"{DURUM_TR.get(yeni, yeni)} · {neden}", taraf=r["taraf"], kim=str(tid),
                         veri={"eski": eski, "yeni": yeni, "neden": neden, **(veri or {})},
                         onem=3 if onemli else 1)
        log.info("kadro %s %s: -> %s (%s)", r["taraf"], r.get("ad") or r["kimlik"][:8], yeni, neden)
        return r

    def param_yaz(self, tid: int, puan: float | None, param: dict):
        with self._kilit:
            self.db.x("UPDATE trader SET puan=?, puan_ts=?, param=? WHERE id=?",
                      (puan, time.time(), json.dumps(param, ensure_ascii=False), tid))
            r = self.get(tid)
            if r:
                r.update(puan=puan, puan_ts=time.time(), param=json.dumps(param, ensure_ascii=False))

    def param_guncelle(self, tid: int, degisim: dict, puan: float | None = None, puan_yaz: bool = False,
                       sil: tuple | list = ()):
        """En güncel param'a YALNIZ verilen alanları birleştirir (24 Eki: kadro turu eski kopyayla tüm param'ı ezip eşzamanlı
        yazılan liderlik / cüzdan doğrulama bilgisini siliyordu). sil: kaldırılacak alanlar."""
        with self._kilit:
            ham = self.db.val("SELECT param FROM trader WHERE id=?", (tid,))
            try:
                prm = json.loads(ham) if ham else {}
            except (TypeError, ValueError):
                prm = {}
            for k in sil:
                prm.pop(k, None)
            prm.update(degisim)
            js = json.dumps(prm, ensure_ascii=False)
            if puan_yaz:
                self.db.x("UPDATE trader SET puan=?, puan_ts=?, param=? WHERE id=?", (puan, time.time(), js, tid))
            else:
                self.db.x("UPDATE trader SET param=? WHERE id=?", (js, tid))
            r = self.get(tid)
            if r:
                r["param"] = js
                if puan_yaz:
                    r.update(puan=puan, puan_ts=time.time())
            return prm

    def param_fark_yaz(self, tid: int, once: dict, sonra: dict) -> dict:
        """Okunan param (once) ile değiştirilmiş hali (sonra) arasındaki FARK en güncel kayda işlenir. 24 Eki: ağ isteği
        bekleyen işler (keşif, uzun keşif) elindeki eski kopyayı ve eski puanı param_yaz ile yazıp arada kadro turunun
        yazdığı puanı/parametreleri siliyordu."""
        degisim = {k: v for k, v in sonra.items() if k not in once or once[k] != v}
        sil = [k for k in once if k not in sonra]
        if degisim or sil:
            return self.param_guncelle(tid, degisim, sil=sil)
        return sonra

    def geri_al(self, t: dict, neden: str) -> bool:
        """Çıkarılmış trader'ı yeniden izlemeye alır; kapasite yüzünden çıkarıldıysa 3 gün beklenir (ekle() ile aynı kural:
        21 Eki'de bir trader kapasite turuyla 26 kez gidip gelmişti). Döner: alındı mı."""
        if not t or t.get("durum") != "cikarildi":
            return False
        if "kapasite" in (t.get("durum_neden") or "") and time.time() - (t.get("durum_ts") or 0) < 3 * 86400:
            return False
        self.durum(t["id"], "izleniyor", neden)
        return True

    def ara(self, tid: int, bitis: float, neden: str):
        self.db.x("UPDATE trader SET ara_bitis=? WHERE id=?", (bitis, tid))
        r = self.get(tid)
        if r:
            r["ara_bitis"] = bitis
        self.db.olay("ara", f"{(r or {}).get('ad') or tid}: {neden}", taraf=(r or {}).get("taraf"), kim=str(tid), onem=2)

    def son_islem(self, tid: int, ts: float):
        r = self.get(tid)
        if r and (r.get("son_islem_ts") or 0) < ts:
            r["son_islem_ts"] = ts
            self.db.x("UPDATE trader SET son_islem_ts=? WHERE id=?", (ts, tid))


def _yasak_anahtar(a) -> str:
    a = str(a or "").strip()
    return a.lower() if a.lower().startswith("0x") else a      # HL adresi büyük/küçük harf duyarsız; Solana adresi duyarlı


def yasak_kume(ayar, yol: str = "genel.trader_yasak") -> set:
    """3 Ara: genel.trader_yasak (kullanıcının engellediği kimlik / cüzdanlar); yol = genel.trader_yasak_af -> af listesi."""
    return {_yasak_anahtar(a) for a in (ayar.get(yol) or ()) if _yasak_anahtar(a)}


def yasakli_mi(yasak: set, t: dict | None) -> bool:
    if not t:
        return False
    if t.get("durum") == "yasakli":
        return True
    return bool(yasak) and (_yasak_anahtar(t.get("kimlik")) in yasak or _yasak_anahtar(t.get("cuzdan")) in yasak)


def ad(r: dict | None) -> str:
    if not r:
        return "?"
    return r.get("ad") or (r.get("kimlik") or "?")[:6] + "…" + (r.get("kimlik") or "")[-4:]
