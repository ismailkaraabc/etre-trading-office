"""24 Eki sistem taraması — hata düzeltmeleri (tek seferlik yama; satır sonu korunur):
1) Kayit: param yazımı kilitli; param_guncelle() en güncel kayda yalnız verilen alanları birleştirir. Kadro turu (ayrı iş parçacığı,
   ~1700 trader) eski kopyayla tüm param'ı ezip liderlik/cüzdan doğrulama gibi eşzamanlı yazılanları siliyordu.
2) Kayit.geri_al(): çıkarılmış trader'ı (kapasite bekleme kuralıyla) yeniden izlemeye alır; FOMO akışı ve Kolscan kullanır —
   ikisi de çıkarılmışı bulup atlıyordu (liderlik hatasının kardeşleri).
3) FOMO akışı: positionValueUsd (alım) ve realizedPnlUsd (satış) aynı tradeId içinde BİRİKİMLİ -> sinyale artış yazılır
   (önceki: ek alım hacmi şişiyordu, satış kârı toplanınca kat kat sayılıyordu; ör. 2072+4883+7441 yerine 7441).
4) Gerçek modda zincir bakiyesi okunamazsa sessiz kalmaz: 10 dk'da bir uyarı.
5) Kadro oda giriş nedeni gerçek önceki durumu yazar ("deneme + lab testi geçti"; önce hep "aday").
"""
from pathlib import Path

K = Path(__file__).resolve().parents[1] / "etre2"


def yama(ad, degisim):
    p = K / ad
    b = p.read_bytes()
    crlf = b"\r\n" in b
    s = b.decode("utf-8").replace("\r\n", "\n")
    for a, y in degisim:
        assert a in s, (ad, a[:90])
        s = s.replace(a, y, 1)
    if crlf:
        s = s.replace("\n", "\r\n")
    p.write_bytes(s.encode("utf-8"))


# ---------------------------------------------------------------- 1 + 2: trader.py
yama("trader.py", [
    ('''    def __init__(self, db):
        self.db = db''',
     '''    def __init__(self, db):
        import threading
        self.db = db
        self._kilit = threading.RLock()                # param yazımı: kadro turu ayrı iş parçacığında'''),
    ('''    def param_yaz(self, tid: int, puan: float | None, param: dict):
        self.db.x("UPDATE trader SET puan=?, puan_ts=?, param=? WHERE id=?",
                  (puan, time.time(), json.dumps(param, ensure_ascii=False), tid))
        r = self.get(tid)
        if r:
            r.update(puan=puan, puan_ts=time.time(), param=json.dumps(param, ensure_ascii=False))''',
     '''    def param_yaz(self, tid: int, puan: float | None, param: dict):
        with self._kilit:
            self.db.x("UPDATE trader SET puan=?, puan_ts=?, param=? WHERE id=?",
                      (puan, time.time(), json.dumps(param, ensure_ascii=False), tid))
            r = self.get(tid)
            if r:
                r.update(puan=puan, puan_ts=time.time(), param=json.dumps(param, ensure_ascii=False))

    def param_guncelle(self, tid: int, degisim: dict, puan: float | None = None, puan_yaz: bool = False):
        """En güncel param'a YALNIZ verilen alanları birleştirir (24 Eki: kadro turu eski kopyayla tüm param'ı ezip eşzamanlı
        yazılan liderlik / cüzdan doğrulama bilgisini siliyordu)."""
        with self._kilit:
            ham = self.db.val("SELECT param FROM trader WHERE id=?", (tid,))
            try:
                prm = json.loads(ham) if ham else {}
            except (TypeError, ValueError):
                prm = {}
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

    def geri_al(self, t: dict, neden: str) -> bool:
        """Çıkarılmış trader'ı yeniden izlemeye alır; kapasite yüzünden çıkarıldıysa 3 gün beklenir (ekle() ile aynı kural:
        21 Eki'de bir trader kapasite turuyla 26 kez gidip gelmişti). Döner: alındı mı."""
        if not t or t.get("durum") != "cikarildi":
            return False
        if "kapasite" in (t.get("durum_neden") or "") and time.time() - (t.get("durum_ts") or 0) < 3 * 86400:
            return False
        self.durum(t["id"], "izleniyor", neden)
        return True'''),
])

# ---------------------------------------------------------------- 1 + 5: kadro.py
yama("kadro.py", [
    ('''        for t in izlenen:
            tid = t["id"]
            prm = json.loads(t.get("param") or "{}") if t.get("param") else {}
            prm["p"] = saf[tid]                                                        # puan bileşenleri (ham: 0–1 / oran)
            # 23 Eki: panelin gösterdiği yüzdelik sıra (0–100); değeri olmayan parametre yazılmaz (puanda 35 sayılır)
            prm["s"] = {p: round(sira[p][tid], 1) for p, v in saf[tid].items() if v is not None and p in sira}
            prm.update({k: v for k, v in ham[tid].items() if k.startswith("_")})      # özet istatistikler
            prm["bayrak"] = bayrak.get(tid)
            K.param_yaz(tid, round(puanlar.get(tid, 0), 2), prm)''',
     '''        for t in izlenen:
            tid = t["id"]
            # 24 Eki: yalnız kadronun kendi alanları en güncel kayda birleştirilir (eski kopyayla ezme yok)
            deg = {"p": saf[tid],                                                      # puan bileşenleri (ham: 0–1 / oran)
                   # 23 Eki: panelin gösterdiği yüzdelik sıra (0–100); değeri olmayan parametre yazılmaz (puanda 35 sayılır)
                   "s": {p: round(sira[p][tid], 1) for p, v in saf[tid].items() if v is not None and p in sira},
                   "bayrak": bayrak.get(tid)}
            deg.update({k: v for k, v in ham[tid].items() if k.startswith("_")})      # özet istatistikler
            K.param_guncelle(tid, deg, round(puanlar.get(tid, 0), 2), puan_yaz=True)'''),
    ('''            neden = (f"aday + lab testi geçti (son {ts['n']} gölge işlemi toplam {ts['toplam']*100:+.1f}%), puan {p:.0f}")''',
     '''            neden = (f"{t['durum']} + lab testi geçti (son {ts['n']} gölge işlemi toplam {ts['toplam']*100:+.1f}%), puan {p:.0f}")'''),
])

# ---------------------------------------------------------------- 2: kesif.py (FOMO akışı + Kolscan)
yama("kesif.py", [
    ('''        t = K.adla("spot", handle)
        if t:
            return t
        if a.get("alertType") != "buy":
            return None
        try:
            usd = float(a.get("positionValueUsd") or a.get("usdValue") or 0)
        except (TypeError, ValueError):
            usd = 0
        if usd < 100:
            return None
        L = self.m.ayar["lab_spot"]
        n = len(K.liste("spot", ("izleniyor", "aday", "oda", "deneme", "elendi")))
        if n >= L["izle_max"] + 20:
            return None
        now = time.time()
        self._akis_eklenen = [x for x in self._akis_eklenen if now - x < L["kesif_saat"] * 3600]
        if len(self._akis_eklenen) >= L["ekle_tur"]:
            return None
        self._akis_eklenen.append(now)
        self.say["akis_ekle"] += 1
        return K.ekle("spot", f"fomo:{handle.lower()}", handle, None, "fomo-akis", takip="akis")''',
     '''        t = K.adla("spot", handle)
        if t and t["durum"] != "cikarildi":
            return t
        if a.get("alertType") != "buy":
            return t
        try:
            usd = float(a.get("positionValueUsd") or a.get("usdValue") or 0)
        except (TypeError, ValueError):
            usd = 0
        if usd < 100:
            return t
        L = self.m.ayar["lab_spot"]
        n = len(K.liste("spot", ("izleniyor", "aday", "oda", "deneme", "elendi")))
        if n >= L["izle_max"] + 20:
            return t
        now = time.time()
        self._akis_eklenen = [x for x in self._akis_eklenen if now - x < L["kesif_saat"] * 3600]
        if len(self._akis_eklenen) >= L["ekle_tur"]:
            return t
        if t:
            # 24 Eki: çıkarılmış trader bulunup sessizce atlanıyordu -> büyük alım yapmaya devam ediyorsa (bekleme kuralıyla) geri
            if not K.geri_al(t, f"FOMO akışında {usd:,.0f}$ alım: yeniden izlemeye alındı"):
                return t
            self._akis_eklenen.append(now)
            self.say["akis_geri"] = self.say.get("akis_geri", 0) + 1
            return K.get(t["id"])
        self._akis_eklenen.append(now)
        self.say["akis_ekle"] += 1
        return K.ekle("spot", f"fomo:{handle.lower()}", handle, None, "fomo-akis", takip="akis")'''),
    ('''        eklenen = 0
        for w in sira:
            if eklenen >= min(bos, int(A.get("kolscan.tur_ekle"))):
                break
            if K.cuzdanla(w):
                continue''',
     '''        eklenen = 0
        for w in sira:
            if eklenen >= min(bos, int(A.get("kolscan.tur_ekle"))):
                break
            var = K.cuzdanla(w)
            if var:
                # 24 Eki: çıkarılmış ama Kolscan liderliğinde kârlı -> (bekleme kuralıyla) yeniden izlemeye
                if kar.get(w, 0) > 0 and K.geri_al(var, f"Kolscan liderliğinde kârlı ({kar[w]:,.0f}$): yeniden izlemeye alındı"):
                    eklenen += 1
                continue'''),
])

# ---------------------------------------------------------------- 3 + 4: motor.py
yama("motor.py", [
    ('''        usd = None
        # tradeId = FOMO'nun pozisyon ömrü numarası (ek alım/kısmi satış aynı; tam çıkış sonrası yeni giriş yeni numara) -> _ilk_mi
        ekstra = {"metin": a.get("text"), "trade": a.get("tradeId")}
        try:
            if yon == "buy":
                usd = float(a.get("positionValueUsd") or a.get("usdValue") or 0) or None
            else:
                ekstra["pnl"] = float(a.get("realizedPnlUsd")) if a.get("realizedPnlUsd") is not None else None
        except (TypeError, ValueError):
            pass''',
     '''        usd = None
        # tradeId = FOMO'nun pozisyon ömrü numarası (ek alım/kısmi satış aynı; tam çıkış sonrası yeni giriş yeni numara) -> _ilk_mi
        trade = a.get("tradeId")
        ekstra = {"metin": a.get("text"), "trade": trade}
        try:
            if yon == "buy":
                # 24 Eki: positionValueUsd o anki TOPLAM pozisyon -> aynı işlemdeki önceki değerden farkı alım tutarıdır
                poz = float(a.get("positionValueUsd") or a.get("usdValue") or 0) or None
                onceki = self._akis_birikimli(t["id"], mint, trade, "buy", "poz_usd")
                usd = (poz - onceki) if poz and onceki is not None and poz > onceki else poz
                ekstra["poz_usd"] = poz
            elif a.get("realizedPnlUsd") is not None:
                ekstra.update(self._akis_pnl(t["id"], mint, trade, float(a["realizedPnlUsd"])))
        except (TypeError, ValueError):
            pass'''),
    ('''    async def _kal_olay(self, e: dict):''',
     '''    def _akis_birikimli(self, tid: int, mint: str, trade, yon: str, alan: str):
        """Aynı FOMO işlemindeki (tradeId) önceki akış sinyalinin birikimli alanı (yoksa None)."""
        if not trade:
            return None
        v = self.db.val(f"SELECT json_extract(ekstra,'$.{alan}') FROM sinyal WHERE trader_id=? AND varlik=? AND yon=?"
                        " AND json_extract(ekstra,'$.trade')=? ORDER BY ts DESC, id DESC LIMIT 1", (tid, mint, yon, trade))
        try:
            return float(v) if v is not None else None
        except (TypeError, ValueError):
            return None

    def _akis_pnl(self, tid: int, mint: str, trade, birikimli: float) -> dict:
        """24 Eki: realizedPnlUsd aynı işlemde BİRİKİMLİ (2072 -> 4883 -> 7441); 'pnl' = bu satışın payı, 'pnl_top' = birikimli."""
        onceki = self._akis_birikimli(tid, mint, trade, "sell", "pnl_top")
        return {"pnl": birikimli - (onceki or 0.0), "pnl_top": birikimli}

    async def _kal_olay(self, e: dict):'''),
    ('''        elif yon == "sell" and a.get("realizedPnlUsd") is not None:
            # 23 Eki: satışı zincir yakaladı, akış işlenmiyor; trader'ın kendi kârı (P2 kendi) yalnız akışta var -> zincir satışına yaz
            try:
                self.db.x("UPDATE sinyal SET ekstra=json_set(COALESCE(ekstra,'{}'),'$.pnl',?) WHERE id=(SELECT id FROM sinyal"
                          " WHERE trader_id=? AND varlik=? AND yon='sell' AND ts>=? AND kaynak LIKE 'zincir%'"
                          " AND json_extract(COALESCE(ekstra,'{}'),'$.pnl') IS NULL ORDER BY ABS(ts-?) LIMIT 1)",
                          (float(a["realizedPnlUsd"]), t["id"], mint, ts - 120, ts))
            except (TypeError, ValueError):
                pass''',
     '''        elif yon == "sell" and a.get("realizedPnlUsd") is not None:
            # 23 Eki: satışı zincir yakaladı, akış işlenmiyor; trader'ın kendi kârı (P2 kendi) yalnız akışta var -> zincir satışına yaz
            # 24 Eki: birikimli değerin bu satışa düşen payı (pnl) + birikimli (pnl_top) ve tradeId (sonraki satışlar için)
            try:
                pn = self._akis_pnl(t["id"], mint, a.get("tradeId"), float(a["realizedPnlUsd"]))
                self.db.x("UPDATE sinyal SET ekstra=json_set(json_set(json_set(COALESCE(ekstra,'{}'),'$.pnl',?),'$.pnl_top',?),"
                          "'$.trade',?) WHERE id=(SELECT id FROM sinyal"
                          " WHERE trader_id=? AND varlik=? AND yon='sell' AND ts>=? AND kaynak LIKE 'zincir%'"
                          " AND json_extract(COALESCE(ekstra,'{}'),'$.pnl') IS NULL ORDER BY ABS(ts-?) LIMIT 1)",
                          (pn["pnl"], pn["pnl_top"], a.get("tradeId"), t["id"], mint, ts - 120, ts))
            except (TypeError, ValueError):
                pass'''),
    ('''    async def bakiye_guncelle(self):
        if self.ayar.get("genel.mod_spot") == "gercek" and self.spot_cuzdan.var():
            try:
                self.kasa.zincir_bakiye["spot"] = await self.yurutucu.bakiye()
            except Exception:  # noqa: BLE001
                pass''',
     '''    async def bakiye_guncelle(self):
        if self.ayar.get("genel.mod_spot") == "gercek" and self.spot_cuzdan.var():
            try:
                self.kasa.zincir_bakiye["spot"] = await self.yurutucu.bakiye()
                self._bakiye_hata = 0
            except Exception as e:  # noqa: BLE001
                # 24 Eki: gerçek modda kasa eski bakiyeyle hesaplanırken sessiz kalınmaz (10 dk'da bir uyarı)
                self._bakiye_hata = getattr(self, "_bakiye_hata", 0) + 1
                if self._bakiye_hata % 10 == 1:
                    log.warning("spot zincir bakiyesi okunamadı (%d. kez, kasa son bilinen bakiyeyle): %s", self._bakiye_hata, e)'''),
])
print("ok")
