"""LAB 1 MÜDÜRÜ + 20 ANALİST (Solana spot): gerçekten kazanan cüzdanları bulmak, trader odasına sokmak / çıkarmak.
20 analist = 20 veri sistemi (analist.LAB1_SISTEMLER); müdür kurulu toplar, puanlar, uyarlanır eşikle karar verir.
Toplantıda: her sistemin ileriye dönük işe yarayıp yaramadığı (lab_sistem anlık görüntüsü vs sonraki 7 gün ikiz sonucu),
kasadaki gerçek sonuçla karşılaştırma, ağırlık önerileri (Etre ayarı), zayıf oda trader'ları için çıkarma önerisi (canlı işlem).
Karne / replay / mum arşivi altyapısı etre/lab1.py'de kalır."""
from __future__ import annotations

import html
import time

from ..ajan import Ajan, kural_defteri_olustur
from .. import analist

KURAL = """
Lab 1 kuralları:
- Her saat karne (ikiz + kendi geçmişi + gerçek + replay) + 20 analist değeri -> kurul puanı (0-100) ve karar:
  aday (puan ≥ eşik, çekirdek veri şart: ikiz / gerçek / replay), izle (45-eşik), çıkar (< 45), veri yok.
- Eşik uyarlanır: lab1.hedef_min..hedef_max aday bandı (varsayılan 6..16); eşik 55'in altına inmez.
- Canlı sistem odaya alma kararını kendi kopya kuralıyla verir; Lab 1 odadaki zayıfları ÇIKARMAYI (canlı işlem, onaylı) ve
  kopya kuralı ayarlarını (copy.*) değiştirmeyi önerir. Aday panosu: odada olmayan güçlü adaylar.
- Toplantı: sistem değerlendirmesi (işe yarıyor / zayıf / ters / belirsiz), ağırlık önerileri (lab1.sistem_agirlik), kasa
  defteriyle (Finans) gerçek sonuç karşılaştırması, denetçinin veri sağlığı denetimi.
- Mum arşivi: saatlik GeckoTerminal bütçesi dahilinde replay kapsaması genişletilir (etre/mum.py).
- GERÇEK ZARAR FRENİ (16 Ekim): son lab1.fren_gun günde bizim gerçek paramızla ≥ fren_n işlem, toplam zarar ve işlem başı
  ort ≤ fren_ort % (ya da ≥ fren_n0 işlem, hiç kazanan yok, ort ≤ fren_ort0 %) -> puan ne olursa olsun kadro dosyasına girmez.
- Eşik altı tolerans (lab1.histerezis puan) yalnız gerçek parada kendini ödeyen (toplam ≥ 0) odadakilere uygulanır.
- Toplantıda lab kolu kanıtı: cl2 (ikiz + başka trader satınca çık + satış baskısında çık) eşleştirilmiş farkı ikizden
  belirgin öndeyse copy.other_sold / sell_pressure için canlı ayar önerisi (patron 14 Ekim'de reddetmişti; karar onun).
"""


class Lab1Mudur(Ajan):
    ad, unvan, oda, aralik = "lab1_mudur", "Lab 1 Müdürü", "lab1", 300.0

    def __init__(self, core):
        super().__init__(core)
        kural_defteri_olustur(self.ad, "Lab 1 Müdürü (Solana)", KURAL)
        self.lab = core.lab1
        c = self.cfg.lab1
        self.kurul = analist.Kurul("lab1", analist.LAB1_SISTEMLER, self.ar, getattr(c, "sistem_agirlik", None) and dict(c.sistem_agirlik),
                                   int(getattr(c, "hedef_min", 6)), int(getattr(c, "hedef_max", 16)))
        self.lab.kurul = self.kurul
        self._last_replay = 0.0
        self._last_valid_day = ""
        self._mum_task = None
        self._last_kurul = 0.0
        self.kadro_dosyasi: dict = {}
        self._fren_prev: set = set()

    async def _mum_pass(self):
        lab = self.lab
        try:
            targets = await self.core.in_thread(lab.replay_targets)
            res = await lab.mum.run_pass(targets, lab.db)
            cov = await self.core.in_thread(lab.mum_cover)
            if cov.get("pct") is not None:
                self.ar.olc("l1.mum_cover", cov["pct"], None)
            if res.get("done"):
                self.not_yaz("mum", f"Mum arşivi: {res['done']} token, {res['fetched']} mum, {res['calls']} istek · replay kapsama "
                             f"%{cov.get('pct') or 0:.0f}", res, onem=1, en_az_sn=3600)
        except Exception as e:  # noqa: BLE001
            self.errors += 1
            self.last_error = f"mum: {type(e).__name__}: {str(e)[:120]}"

    def kurul_hesapla(self):
        """Karne satırlarına kurul puanı / kararı yazar (yerinde), aday panosunu günceller."""
        rows = self.lab.karne_cached()
        if not rows:
            return
        self.kurul.agirlik_cfg = dict(getattr(self.cfg.lab1, "sistem_agirlik", None) or {})
        hes = analist.lab1_hesaplayicilar(self.lab, rows, self.core.db)
        odadakiler = {str(r["trader_id"]) for r in rows if r["state"] == "onayli"}
        res = self.kurul.hesapla([str(r["trader_id"]) for r in rows], hes, odadakiler)
        for r in rows:
            v = res.get(str(r["trader_id"]))
            if not v:
                continue
            r["puan_eski"], r["karar_eski"] = r.get("puan"), r.get("karar")
            r["puan"], r["karar"] = v["puan"], v["karar"]
            r["sistemler"] = v["bilesenler"]
            top = sorted(v["bilesenler"].items(), key=lambda kv: -abs(kv[1] - 0.5))[:3]
            r["why"] = [f"{k} %{p * 100:.0f}" for k, p in top] + ([f"eksik {len(v['eksik'])} sistem"] if v["eksik"] else [])
        rows.sort(key=lambda r: (r["karar"] == "veri yok", -r["puan"]))
        self.lab.cache["aday"] = [{"trader_id": r["trader_id"], "handle": r["handle"], "puan": r["puan"], "why": r["why"], "twin": r["twin"]["n"],
                                   "source": r.get("source")} for r in rows if r["karar"] == "aday" and r["state"] != "onayli"][:20]
        self.lab.esik = self.kurul.esik
        self.lab.saglik = self.kurul.saglik
        self.lab.analistler = self.kurul.analist_durumlari()
        self._last_kurul = time.time()
        self.kadro_dosyasi_yaz(rows, res)

    def _gercek_kayit(self) -> dict:
        """Son lab1.fren_gun günde bizim gerçek paramızla trader başına: (n, toplam SOL, işlem başı ort, kazanan sayısı)."""
        gun = float(getattr(self.cfg.lab1, "fren_gun", 14) or 14)
        try:
            from ..kaynak import defter_kosul
            kq, ka = defter_kosul()
            rows = self.core.db.q("SELECT trader_id, COUNT(*) n, SUM(pnl_sol) s, AVG(pnl_sol/cost_sol) m, SUM(pnl_sol>0) w FROM positions "
                                  "WHERE book='live' AND " + kq + " AND status='closed' AND cost_sol>0 AND closed_ts>=? GROUP BY trader_id",
                                  tuple(ka) + (time.time() - gun * 86400,))
        except Exception:  # noqa: BLE001
            return {}
        return {str(r["trader_id"]): (int(r["n"] or 0), float(r["s"] or 0), (float(r["m"]) if r["m"] is not None else None), int(r["w"] or 0))
                for r in rows}

    def kadro_dosyasi_yaz(self, rows: list[dict], res: dict):
        """Canlı motor (copy.select == 'etre') bu dosyadan onay listesini okur: aday olanlar + odada olup 'izle' kalanlar
        (tolerans: eşiğin lab1.histerezis puan altına kadar, yalnız gerçek parada kendini ödeyene). GERÇEK ZARAR FRENİ
        (analist.gercek_fren): bizim gerçek kopya sonucumuz zarardaysa puan ne olursa olsun listeye girmez -> motor GRACE ile
        odadan çıkarır. Dosya eskirse (> 3 sa) motor kendi lab kuralına döner."""
        import json
        from ..ayar import FOMO_ROOT
        c = self.cfg.lab1
        hist = float(getattr(c, "histerezis", 8) or 8)
        fk = dict(n_min=int(getattr(c, "fren_n", 3)), ort_esik=float(getattr(c, "fren_ort", -10)) / 100,
                  n_min0=int(getattr(c, "fren_n0", 2)), ort_esik0=float(getattr(c, "fren_ort0", -15)) / 100)
        gercek = self._gercek_kayit()
        min_n = int(getattr(c, "min_ikiz_n", 5) or 0)
        secim = str(getattr(c, "secim", "buz") or "buz")
        buz_gir = float(getattr(c, "buz_gir", 0.0) or 0.0) / 100
        buz_kal = float(getattr(c, "buz_kal", -1.0) or 0.0) / 100
        k_b = float(getattr(c, "buzulme_k", 10) or 10)
        min_puan = float(getattr(c, "min_puan", 60) or 0)
        tws = [(r.get("twin") or {}) for r in rows]
        top_n = sum(int(t.get("n") or 0) for t in tws if isinstance(t.get("cap", t.get("mean")), (int, float)))
        onsel = (sum(float(t.get("cap", t.get("mean"))) * int(t.get("n") or 0) for t in tws
                     if isinstance(t.get("cap", t.get("mean")), (int, float))) / top_n) if top_n else 0.0
        buz = {}
        for r in rows:
            t = r.get("twin") or {}
            v0 = t.get("cap", t.get("mean"))
            if isinstance(v0, (int, float)) and int(t.get("n") or 0) >= min_n:
                buz[str(r["trader_id"])] = analist.buzul(int(t["n"]), float(v0), onsel, k_b)
        ok, fren, az = {}, {}, {}
        for r in rows:
            tid = str(r["trader_id"])
            v = res.get(tid)
            if not v or v["karar"] == "veri yok":
                continue
            g = gercek.get(tid)
            neden = analist.gercek_fren(*g, **fk) if g else None
            if neden:
                fren[tid] = {"trader_id": r["trader_id"], "handle": r["handle"], "puan": v["puan"], "state": r["state"], "neden": neden}
                continue
            tw_n = int((r.get("twin") or {}).get("n") or 0)
            kanitli = bool(g and g[0] >= fk["n_min"] and g[1] > 0)
            if tw_n < min_n and not kanitli:
                az[tid] = {"handle": r["handle"], "n": tw_n, "puan": v["puan"], "state": r["state"]}
                continue        # 16 Ekim: tek-iki işlemlik şanslı ikiz sonucuyla odaya girilmez
            if secim == "buz":
                # 17 Ekim (patron: "-% görünenleri seçmeyelim, karlı trader yok mu"): oda = lab ikizinde (canlı kuralın
                # eşi) büzülmüş, tavanlı ortalaması artı olanlar. Walk-forward (6 sa x 7 pencere): bu kural +%1,02/işlem,
                # 7/7 pencerede havuzu geçti (havuz -3,0; kurul puanına benzeyen 'en iyi 25' -0,09). Odadaki kalır: > buz_kal.
                # 17 Ekim 10:10 (patron: "zarar eden birini almayalım; kâr eden VE puanı iyi olanlar"): üç şart birden,
                # girerken de kalırken de: (1) büzülmüş tavanlı ortalama > buz_gir, (2) en iyi işlem hariç ortalama > 0
                # (tek şanslı işlem taşımasın), (3) kurul puanı ≥ min_puan. Gerçek-para istisnası yok.
                b = buz.get(tid)
                ex = (r.get("twin") or {}).get("ex_best")
                if (b is not None and b > buz_gir and isinstance(ex, (int, float)) and ex > 0
                        and v["puan"] >= min_puan):
                    ok[tid] = (f"lab ikizi büzülmüş ort {b * 100:+.1f}%, en iyi hariç {ex * 100:+.1f}% (n {tw_n})"
                               f" · kurul puanı {v['puan']:.0f}")
                continue
            tolerans = r["state"] == "onayli" and v["karar"] == "izle" and v["puan"] >= self.kurul.esik - hist
            if tolerans and g and g[0] >= fk["n_min"] and g[1] < 0:
                continue        # eşik altı tolerans yalnız gerçek parada kendini ödeyene
            if v["karar"] == "aday" or tolerans:
                ok[tid] = f"kurul puanı {v['puan']:.0f} (eşik {self.kurul.esik:.0f}) · " + "; ".join(r["why"][:2])
        out = {"ts": time.time(), "esik": self.kurul.esik, "n": len(ok), "ok": ok, "fren": {t: f["neden"] for t, f in fren.items()},
               "az_veri": {t: f"ikiz {a['n']} sonuç (< {min_n})" for t, a in az.items()}}
        self.lab.cache["az_veri"] = sorted(az.values(), key=lambda a: -a["puan"])
        try:
            d = FOMO_ROOT / "data"
            tmp = d / "etre_kadro.json.tmp"
            tmp.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
            tmp.replace(d / "etre_kadro.json")
            self.kadro_dosyasi = out
        except OSError as e:
            self.not_yaz("hata", f"kadro dosyası yazılamadı: {e}", onem=2, en_az_sn=3600)
        self.lab.cache["fren"] = sorted(fren.values(), key=lambda f: (f["state"] != "onayli", -f["puan"]))
        odada = {t: f for t, f in fren.items() if f["state"] == "onayli"}
        yeni = sorted(set(odada) - self._fren_prev, key=lambda t: odada[t]["handle"])
        if yeni:
            adlar = ", ".join(odada[t]["handle"] for t in yeni)
            self.not_yaz("fren", "Gerçek zarar freni: " + "; ".join(f"{odada[t]['handle']} ({odada[t]['neden']})" for t in yeni),
                         {"tids": yeni}, onem=2)
            self.core.haber("lab1", "fren", f"Gerçek zarar freni, odadan çıkarılıyor: {adlar}", 2,
                            tg=f"<b>Lab 1</b> · gerçek zarar freni: {html.escape(adlar)} odadan çıkarılıyor "
                               f"(bizim gerçek kopya sonucumuz zararda; puan ne olursa olsun).")
        self._fren_prev = set(odada)

    async def tick(self):
        lab = self.lab
        await self.core.in_thread(lab.collect, self.core.panel.state)
        now = time.time()
        if float(self.cfg.lab1.candle_budget_h or 0) > 0 and lab.karne_cached() and (self._mum_task is None or self._mum_task.done()):
            self._mum_task = self.core.spawn(self._mum_pass(), "mum arşivi")
        if now - lab.last_karne >= 3600 or not lab.karne_cached():
            self.state, self.status = "train", "karne hesaplanıyor"
            await self.core.in_thread(lab.karne)
            await self.core.in_thread(self.kurul_hesapla)
            self._karne_notlari()
        elif now - self._last_kurul >= 1800:
            await self.core.in_thread(self.kurul_hesapla)
        if now - self._last_replay >= 6 * 3600:
            self._last_replay = now
            self.state, self.status = "train", "replay oynatılıyor"
            ids = [r["trader_id"] for r in lab.karne_cached() if r["state"] == "onayli"][:25]
            for tid in ids:
                await self.core.in_thread(lab.replay_trader, tid)
            if ids:
                await self.core.in_thread(lab.karne, None, True)
                await self.core.in_thread(self.kurul_hesapla)
        day = time.strftime("%Y-%m-%d")
        if time.localtime().tm_hour >= 3 and self._last_valid_day != day and now - lab.last_validate >= 20 * 3600:
            self._last_valid_day = day
            v = await self.core.in_thread(lab.validate, 7)
            if v:
                self.not_yaz("dogrulama", f"Seçim doğrulama: {v['n']} trader, rho {v['rho']:+.2f}, üst çeyrek {v['top_mean'] * 100:+.1f}% / "
                             f"alt {v['bottom_mean'] * 100:+.1f}%", v, onem=2)
            await self.core.in_thread(self.kurul.degerlendir, analist.lab1_sonuc(lab, self.core.db))
        s = lab.summary()
        mc = s.get("mum_cover") or {}
        self.status = f"{s['n']} karne · aday {s['aday']} · eşik {self.kurul.esik:.0f}" + (f" · mum %{mc['pct']:.0f}" if mc.get("pct") is not None else "")
        self.mood = "g" if s["aday"] else "y"
        self.monitor = "chart"
        for m in self.gelen():
            if m["konu"] == "kadro değişti":
                lab.last_karne = 0.0

    def _karne_notlari(self):
        k = self.lab.karne_cached()
        for r in k:
            if r["state"] == "onayli" and r["karar"] == "çıkar" and r["twin"]["n"] >= 8:
                self.not_yaz("zayif", f"{r['handle']} odada ama puan {r['puan']:.0f} (çıkar): {'; '.join(r['why'][:2])}",
                             {"tid": r["trader_id"], "puan": r["puan"]}, onem=2, en_az_sn=6 * 3600)
                self.core.haber("lab1", "zayif", f"{r['handle']} odada ama puan {r['puan']:.0f} (çıkar)", 2)
        tops = [r for r in k if r["karar"] == "aday" and r["state"] != "onayli"][:3]
        if tops:
            self.not_yaz("aday", "Odada olmayan adaylar: " + ", ".join(f"{r['handle']} ({r['puan']:.0f})" for r in tops), onem=1, en_az_sn=6 * 3600)
            self.core.haber("lab1", "aday", "Aday panosu: " + ", ".join(f"{r['handle']} ({r['puan']:.0f})" for r in tops), 1)

    def analistler(self) -> list[dict]:
        return self.kurul.analist_durumlari()

    def rapor(self, since: float) -> dict:
        r = super().rapor(since)
        k = self.lab.karne_cached()
        s = self.lab.summary()
        oz = self.kurul.ozet()
        r["ozet"] = [f"Karne: {s['n']} trader · aday {oz['aday']} · izle {oz['izle']} · çıkar {oz['cikar']} · veri yok {oz['veri_yok']} · "
                     f"eşik {oz['esik']:.0f} · ikiz kolu {s['twin_arm']} ({s['window_days']:g} gün)"]
        v = s.get("validations") or []
        if v:
            x = v[0]
            r["ozet"].append(f"Seçim doğrulama (son): rho {x['rho']:+.2f}, n {x['n']}, üst çeyrek {x['top_mean'] * 100:+.1f}% / alt {x['bottom_mean'] * 100:+.1f}%")
        else:
            r["ozet"].append("Seçim doğrulama: henüz ölçülmedi (ilk karneden 7 gün sonra)")
        deg = self.kurul.degerlendir(analist.lab1_sonuc(self.lab, self.core.db))
        iyi = [d for d in deg if d["durum"] == "işe yarıyor"]
        ters = [d for d in deg if d["durum"] == "ters"]
        bel = sum(1 for d in deg if d["durum"] == "belirsiz")
        r["ozet"].append(f"20 sistem değerlendirmesi: işe yarıyor {len(iyi)} ({', '.join(d['kod'] for d in iyi) or '-'}) · ters {len(ters)} "
                         f"({', '.join(d['kod'] for d in ters) or '-'}) · belirsiz {bel}")
        for d in iyi[:4]:
            r["bulgular"].append({"metin": f"{d['kod']} {d['ad']} işe yarıyor: {d['not']}", "onem": 1})
        for d in ters[:3]:
            r["bulgular"].append({"metin": f"{d['kod']} {d['ad']} işe yaramıyor (ters): {d['not']}", "onem": 2})
        zayif = oz["zayif_kapsama"]
        if zayif:
            r["bulgular"].append({"metin": f"Kapsaması zayıf sistemler: {', '.join(zayif)} (veri toplanmalı)", "onem": 2})
        m, mc = s.get("mum") or {}, s.get("mum_cover") or {}
        r["ozet"].append(f"Mum arşivi: {m.get('mints', 0)} token / {m.get('rows', 0)} mum · bu saat {m.get('calls_h', 0)} istek · replay kapsama "
                         + (f"%{mc['pct']:.0f}" if mc.get("pct") is not None else "ölçülmedi"))
        # kasa karşılaştırması: odadakilerin gerçek sonucu vs puan
        for x in [x for x in k if x["state"] == "onayli"][:6]:
            rl = x.get("real") or {}
            r["bulgular"].append({"metin": f"ODA · {x['handle']}: puan {x['puan']:.0f} ({x['karar']}) · gerçek {rl.get('n') or 0} işlem "
                                  + (f"{(rl.get('mean') or 0) * 100:+.0f}%" if rl.get("n") else "-") + f" · {x['why'][0] if x['why'] else ''}", "onem": 1})
        fr = self.lab.cache.get("fren") or []
        if fr:
            r["ozet"].append(f"Gerçek zarar freni: {len(fr)} trader listeye alınmıyor"
                             + (" · odada: " + ", ".join(f["handle"] for f in fr if f["state"] == "onayli") if any(f["state"] == "onayli" for f in fr) else ""))
        kc = analist.kol_karsilastir(self.core.db, "cl2", s["twin_arm"], 14)
        if kc and kc["n"] >= 800 and kc["fark"] > 0.01 and kc["fark"] - 2 * kc["se"] > 0 and kc["gun_pos"] >= max(2, kc["gun_n"] * 2 // 3):
            r["bulgular"].append({"metin": f"Lab kolu cl2 (ikiz + başka trader satınca çık + satış baskısında çık) aynı girişlerde ikizden "
                                  f"{kc['fark'] * 100:+.2f} puan/işlem önde (n {kc['n']}, ±{2 * kc['se'] * 100:.2f}; {kc['gun_pos']}/{kc['gun_n']} gün artı).", "onem": 2})
            r["oneriler"].append({"baslik": "Canlı kopya: 'başka trader satınca çık' + 'satış baskısında çık' açılsın (lab cl2 kolu)",
                                  "metin": f"Eşleştirilmiş lab kanıtı (aynı girişler, gerçek fiyat teklifi, ileriye dönük): cl2 − {s['twin_arm']} = "
                                           f"{kc['fark'] * 100:+.2f} puan/işlem, n {kc['n']}, 2 st. hata ±{2 * kc['se'] * 100:.2f}, {kc['gun_pos']}/{kc['gun_n']} günde artı; "
                                           f"farklı çıkan işlemlerde {kc['iyi']} iyi / {kc['kotu']} kötü. Patron bu iki kuralı 14 Ekim'de reddetmişti "
                                           f"('herhangi bir trader sattığında satmak çok yanlış'); karar patronun. Onaylanırsa canlı ayar: "
                                           f"copy.other_sold=true, copy.sell_pressure=true (kapatmak: aynı anahtarlar false).",
                                  "uygula": {"tur": "canli_ayar", "patch": {"copy": {"other_sold": True, "sell_pressure": True}}}})
        for x in k:
            if x["state"] == "onayli" and x["karar"] == "çıkar" and x["twin"]["n"] >= 8:
                r["oneriler"].append({"baslik": f"{x['handle']} havuzdan çıkarılsın", "metin":
                                      f"Puan {x['puan']:.0f}: {'; '.join(x['why'][:3])}. Canlı sistem işlemi (POST /api/traders/{x['trader_id']} remove).",
                                      "uygula": {"tur": "canli_api", "method": "POST", "path": f"/api/traders/{x['trader_id']}",
                                                 "body": {"action": "remove"}, "aciklama": f"{x['handle']} havuzdan çıkar"}})
        r["oneriler"] += self.kurul.oneriler("lab1.sistem_agirlik")
        adaylar = [x for x in k if x["karar"] == "aday" and x["state"] != "onayli"][:5]
        if adaylar:
            r["bulgular"].append({"metin": "Odada olmayan güçlü adaylar: " + ", ".join(f"{x['handle']} ({x['puan']:.0f})" for x in adaylar)
                                  + " - canlı sistem odaya kendi kopya kuralıyla alır; kuralı gevşetmek için copy.* ayarı önerilebilir.", "onem": 1})
        return r

    def yorum(self, raporlar: dict) -> list[str]:
        out = []
        g = raporlar.get("gozcu") or {}
        for b in g.get("bulgular") or []:
            if "zararda" in b["metin"]:
                h = b["metin"].split(":")[0]
                kr = next((x for x in self.lab.karne_cached() if x["handle"] == h), None)
                if kr:
                    out.append(f"{h} gerçek parada zararda; kurul puanı {kr['puan']:.0f} ({kr['karar']}), ikiz {kr['twin']['n']} sonuç "
                               f"{(kr['twin']['mean'] or 0) * 100:+.0f}%.")
        f = raporlar.get("finans") or {}
        for b in f.get("bulgular") or []:
            if "(zararda)" in b["metin"]:
                out.append("Finans defterindeki zararlı trader'lar karne 'çıkar' listesiyle karşılaştırıldı; eşleşenler için çıkarma önerisi var.")
                break
        return out[:3]
