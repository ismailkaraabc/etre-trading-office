"""29 Eki: spot lab 'kopya' kolu — gölge girişi ana masanın kullandığı Jupiter teklifiyle (bant + fiyat etkisi süzgeci).

Neden: lab gölgelerinin %81'i DexScreener fiyatı trader'ın altında kaldığı için trader fiyatından açılıyor (taban); taze
fiyatlı gölgeler −%23,6 vs taban −%5,3. Seçim walk-forward'ı lab'da güçlü kalıcılık gösterdi ama kopyalanabilir alt kümede
(taze + bant içi) dağıldı; ana masa sonuçları da tersini gösteriyor. Oda seçimini düzeltmeden önce kopyalanabilir sonucu ölçmek
gerekiyor. 'ana' kolu ve oda/kadro/ileri testler DEĞİŞMEZ; 'kopya' yalnız yeni ölçüm.
"""
from pathlib import Path
K = Path(__file__).resolve().parents[1] / "etre2"


def yama(yol, eski, yeni):
    p = K / yol
    s = p.read_text(encoding="utf-8")
    assert s.count(eski) == 1, (yol, eski[:70])
    p.write_text(s.replace(eski, yeni), encoding="utf-8")


# --- ayar
yama("ayar.py", """        "zincir_aday_max": 100, "zincir_lab_max": 150, "oda_bosta_saat": 24,
    },
    "lab_kaldirac": {""", """        "zincir_aday_max": 100, "zincir_lab_max": 150, "oda_bosta_saat": 24,
        # 29 Eki: 'kopya' kolu — ana masanın Jupiter teklifiyle giriş (bant + fiyat etkisi), yalnız bu durumdaki trader'lar
        "kopya_acik": True, "kopya_sol": 0.05, "kopya_maks_sn": 20, "kopya_durum": ["oda", "deneme", "aday", "izleniyor"],
    },
    "lab_kaldirac": {""")

# --- kurallar: kol tanımı (ana ile aynı kural; fark yalnız giriş fiyatı, lab.py)
yama("kurallar.py", """        "ana": K,
        "zirve30": replace(K, zirve_dusus=0.30, zirve_ana_sonra=True),""", """        "ana": K,
        # 29 Eki: ana kuralın aynısı, giriş fiyatı ana masanın Jupiter teklifi (lab.py _kopya); gölge açılırken eklenmez
        "kopya": K,
        "zirve30": replace(K, zirve_dusus=0.30, zirve_ana_sonra=True),""")

# --- lab
L = "spot/lab.py"
yama(L, """from .. import kurallar as KR
from ..kurallar import Durum
""", """from .. import kurallar as KR
from ..kurallar import Durum
from ..zincir import WSOL
""")
yama(L, """BOSLUK_SN = 600
""", """BOSLUK_SN = 600
SONRADAN = ("kopya",)   # 29 Eki: gölge açılınca değil, teklif gelince eklenen kollar


def _kx(dj: dict, k: str, x: float) -> float:
    \"\"\"Kolun x'i: 'kopya' kendi giriş fiyatına göre (jx = lab giriş / teklif giriş).\"\"\"
    return x * float(dj.get("jx") or 1.0) if k == "kopya" else x
""")
yama(L, """        kollar = {k: Durum().js() for k in KR.spot_kollar(KR.spot_kural(self.m.ayar))}
        now = time.time()
        self.m.db.ekle("pozisyon", dict(""", """        kollar = {k: Durum().js() for k in KR.spot_kollar(KR.spot_kural(self.m.ayar)) if k not in SONRADAN}
        now = time.time()
        pid = self.m.db.ekle("pozisyon", dict(""")
yama(L, """        self.say["acilan"] += 1

    def _ayna(self, s: dict, t: dict):""", """        self.say["acilan"] += 1
        la = self.m.ayar["lab_spot"]
        if la.get("kopya_acik") and tf and t.get("durum") in (la.get("kopya_durum") or ()):
            self.m.gorev.baslat(self._kopya(pid, mint, tf, s.get("ts") or now), "lab_kopya")

    async def _kopya(self, pid: int, mint: str, tf: float, t0: float):
        \"\"\"29 Eki: ana masanın yaptığı gibi kendi tutarımızla Jupiter teklifi al (düşük öncelik); bant ve fiyat etkisi
        süzgecinden geçerse 'kopya' kolu teklif fiyatıyla başlar. Kol _kaydet'te birleşir (izle döngüsü durum_json'u
        aynı anda yazabilir; ayrı yazım ezilirdi).\"\"\"
        la, sp = self.m.ayar["lab_spot"], self.m.ayar["spot"]
        sol = float(la.get("kopya_sol") or 0.05)
        try:
            ond, _ = await self.m.fiyat.ondalik(mint)
            q = await self.m.jup.teklif(WSOL, mint, int(sol * 1e9), int(sp["alim_kayma_bps"]), dusuk=True)
            su = await self.m.fiyat.sol_usd()
        except Exception:  # noqa: BLE001
            self.say["kopya_yok"] = self.say.get("kopya_yok", 0) + 1
            return
        token_q = int(q.get("outAmount") or 0) / 10 ** int(ond or 0)
        if not token_q or not su:
            self.say["kopya_yok"] = self.say.get("kopya_yok", 0) + 1
            return
        bizim = sol * su / token_q
        fark = bizim / tf - 1
        etki = abs(float(q.get("priceImpactPct") or 0)) * 100
        if time.time() - t0 > float(la.get("kopya_maks_sn") or 20):
            neden = "gec"
        elif fark > sp["bant_ust_pct"] / 100:
            neden = "bant_ust"
        elif fark < -sp["bant_alt_pct"] / 100:
            neden = "bant_alt"
        elif etki > sp["maks_fiyat_etkisi_pct"]:
            neden = "fiyat_etkisi"
        else:
            neden = None
        self.say["kopya_" + (neden or "acildi")] = self.say.get("kopya_" + (neden or "acildi"), 0) + 1
        self._kopya_bekleyen[pid] = {"bizim": bizim, "kx": round(fark, 5), "kn": neden}

    def _kopya_birlestir(self, p: dict, dj: dict):
        ek = self._kopya_bekleyen.pop(p["id"], None)
        if not ek or "kopya" in dj["kollar"] or "kn" in dj:
            return
        dj["kx"], dj["kn"] = ek["kx"], ek["kn"]
        if ek["kn"] is None:
            if dj.get("satis_n", 0):           # trader biz teklif alamadan sattı: masa da kaçırırdı -> ölçülmez
                dj["kn"] = "satis_once"
                return
            dj["jx"] = (p["giris_fiyat"] or ek["bizim"]) / ek["bizim"]
            dj["kollar"]["kopya"] = Durum().js()

    def _ayna(self, s: dict, t: dict):""")
# _ayna: kol x
yama(L, """                D = Durum.yukle(dj["kollar"].get(k) or {})
                if not D.bitti:
                    KR.spot_ayna(D, oran, x, kural)""", """                D = Durum.yukle(dj["kollar"].get(k) or {})
                if not D.bitti:
                    KR.spot_ayna(D, oran, _kx(dj, k, x), kural)""")
# _kaydet: birleştir
yama(L, """        now = time.time()
        maliyet = self.m.dolum.lab_maliyet(dj.get("lik"))
        for k, d in dj["kollar"].items():""", """        now = time.time()
        self._kopya_birlestir(p, dj)
        maliyet = self.m.dolum.lab_maliyet(dj.get("lik"))
        for k, d in dj["kollar"].items():""")
# izle: kol x
yama(L, """            x = self._x(p, px)
            yas = (now - p["acilis_ts"]) / 3600
            for k, kural in K.items():
                if k not in dj["kollar"]:          # sonradan eklenen kol yalnız yeni gölgelerde ölçülür
                    continue
                D = Durum.yukle(dj["kollar"].get(k) or {})
                if not D.bitti:
                    KR.spot_adim(D, x, yas, kural)""", """            x = self._x(p, px)
            yas = (now - p["acilis_ts"]) / 3600
            for k, kural in K.items():
                if k not in dj["kollar"]:          # sonradan eklenen kol yalnız yeni gölgelerde ölçülür
                    continue
                D = Durum.yukle(dj["kollar"].get(k) or {})
                if not D.bitti:
                    KR.spot_adim(D, _kx(dj, k, x), yas, kural)""")
# bosluk: kol x
yama(L, """                x = self._x(p, fiyat)
                for k, kural in K.items():
                    if k not in dj["kollar"]:          # sonradan eklenen kol yalnız yeni gölgelerde ölçülür
                        continue
                    D = Durum.yukle(dj["kollar"].get(k) or {})
                    if not D.bitti:
                        KR.spot_adim(D, x, yas, kural)""", """                x = self._x(p, fiyat)
                for k, kural in K.items():
                    if k not in dj["kollar"]:          # sonradan eklenen kol yalnız yeni gölgelerde ölçülür
                        continue
                    D = Durum.yukle(dj["kollar"].get(k) or {})
                    if not D.bitti:
                        KR.spot_adim(D, _kx(dj, k, x), yas, kural)""")
print("tamam")

yama(L, """        self._bosluk_kuyruk: list[int] = []
        self._gec_temizle()""", """        self._bosluk_kuyruk: list[int] = []
        self._kopya_bekleyen: dict[int, dict] = {}   # 29 Eki: pozisyon_id -> Jupiter teklifi sonucu (_kaydet'te birleşir)
        self._gec_temizle()""")
print("tamam 2")
