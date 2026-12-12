"""2 Kas (kullanıcı: "işlem sayısını artıralım, güçlü görünen kombinasyon doğrudan sim'e"): spot havuz kopyasına İKİNCİ
giriş kuralı — ORAN: alım ≥ oran_min_usd (1000$), likidite ≥ oran_min_lik (10k$) ve alım/likidite ≥ oran_min (%10).
Temiz lab (29 Eki 16:11+, 4,2 gün): n20 ort +%43 (iki yarı +35/+56) — ama gerçek teklifli kopya kolunda n3 (büyük alım fiyatı
iter, bant dışı kalabilir) -> ana masa gerçek teklif + bant ile karar verir; her açılış kuralını sinyal.karar_neden'e yazar
('kural_buyuk' / 'kural_oran') ki iki kural ayrı ölçülsün. spot.oran_kural=false kapatır."""
from pathlib import Path


def yama(yol, eski, yeni):
    p = Path(yol)
    s = p.read_text(encoding="utf-8")
    assert s.count(eski) == 1, (yol, eski[:70], s.count(eski))
    p.write_text(s.replace(eski, yeni), encoding="utf-8")


M = "etre2/spot/masa.py"
yama(M, '''        havuz = self.havuz()
        if havuz and (s.get("usd") or 0) < sp["kopya_min_usd"]:
            return self._atla(s, t, "kucuk_alim")''', '''        havuz = self.havuz()
        oran_ac = havuz and bool(sp.get("oran_kural"))
        taban = min(sp["kopya_min_usd"], sp["oran_min_usd"]) if oran_ac else sp["kopya_min_usd"]
        if havuz and (s.get("usd") or 0) < taban:
            return self._atla(s, t, "kucuk_alim")''')
yama(M, '''            if havuz:
                lik = await self._likidite(mint)
                if (lik or 0) < sp["kopya_min_lik"]:
                    return self._atla(s, t, "dusuk_likidite", f"({(lik or 0) / 1000:.0f}k$)")''', '''            kural = None
            if havuz:
                lik = await self._likidite(mint) or 0.0
                usd = s.get("usd") or 0
                if usd >= sp["kopya_min_usd"] and lik >= sp["kopya_min_lik"]:
                    kural = "kural_buyuk"
                elif oran_ac and usd >= sp["oran_min_usd"] and lik >= sp["oran_min_lik"] and usd / lik >= sp["oran_min"]:
                    kural = "kural_oran"           # 2 Kas: alım havuzun ≥%10'u (likidite ≥10k)
                else:
                    return self._atla(s, t, "dusuk_likidite", f"({lik / 1000:.0f}k$)")''')
yama(M, '''            self._ayri[s["id"]] = (sol, t["id"], deneme)
            try:''', '''            self._ayri[s["id"]] = (sol, t["id"], deneme)
            s["_kural"] = kural
            try:''')
yama(M, '''        self._karar(s["id"], "acildi")
        self.say["acilan"] += 1''', '''        self._karar(s["id"], "acildi", s.get("_kural"))
        self.say["acilan"] += 1''')
yama(M, '''            "kasa_pct": self.m.ayar.get("spot.kasa_pct"), "risk":''', '''            "kasa_pct": self.m.ayar.get("spot.kasa_pct"), "kural": s.get("_kural"), "risk":''')
A = "etre2/ayar.py"
yama(A, '''        "kopya_kaynak": "oda", "kopya_min_usd": 3000.0, "kopya_min_lik": 30000.0,''',
     '''        "kopya_kaynak": "oda", "kopya_min_usd": 3000.0, "kopya_min_lik": 30000.0,
        # 2 Kas: ikinci havuz kuralı ORAN — alım ≥oran_min_usd, likidite ≥oran_min_lik, alım/likidite ≥oran_min (araclar/yama_oran_kural.py)
        "oran_kural": False, "oran_min_usd": 1000.0, "oran_min_lik": 10000.0, "oran_min": 0.10,''')
B = "etre2/gorsel/bulten.py"
yama(B, '''                "satirlar": [f"{sayi(v.get('sol'), 4)} SOL" + (f" · kasanın %{sayi(v.get('kasa_pct'), 0)}'i" if v.get("kasa_pct") else "")''',
     '''                "satirlar": [{"kural_oran": "kural: alım havuzun %10+'ı · ", "kural_buyuk": "kural: 3000$+ alım · "}.get(v.get("kural"), "")
                             + f"{sayi(v.get('sol'), 4)} SOL" + (f" · kasanın %{sayi(v.get('kasa_pct'), 0)}'i" if v.get("kasa_pct") else "")''')
D = "etre2/durum.py"
yama(D, '''                  "min_lik": m.ayar.get("spot.kopya_min_lik"), "kasa_pct": m.ayar.get("spot.kasa_pct"),''',
     '''                  "min_lik": m.ayar.get("spot.kopya_min_lik"), "kasa_pct": m.ayar.get("spot.kasa_pct"),
                  "oran": m.ayar.get("spot.oran_min") if m.ayar.get("spot.oran_kural") else None,''')
print("ok")
