"""24 Eki sistem taraması — kod iyileştirmeleri (tek seferlik yama; satır sonu korunur):
K1 etre2/ileri_test.py (ayrı dosya): ileri test değerlendirmesi pakette; betik ve panel/Telegram aynı fonksiyonu kullanır
K2 Telegram /trader: adayın koltuğa neden giremediği (kadro.koltuk_engeli) ve liderlik bilgisi
K3 kesif.lider: liderlik bilgisi yarışsız param_guncelle ile
K4 liderlik tur başı ekleme sınırı ayardan (lab_spot.lider_tur_ekle, varsayılan 60)
K5 DB.sil(): silinen satır sayısını döndürür (x() son rowid döndürür — bakım döngüsünde düşülen tuzak); bakım bunu kullanır
K6 /api/saglik: bekçi (takılma sayısı, en uzun) + uzun işlerin son çalışma zamanı
K7 dongu: 5 sn'den uzun süren periyodik iş günlüğe (yavaşlık görünür olsun)
K8 pui: kullanılmayan piksel yazı tipi içe aktarımları kaldırıldı
K9 (testler test_akis.py'de)
K10 panel atlama nedenleri: bant eşikleri ayardan (metin "%1'den fazla" diyordu, eşik %3)
"""
from pathlib import Path

K = Path(__file__).resolve().parents[1]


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


# K1: betik pakete bağlanır (çıktı biçimi aynı)
yama("araclar/ileri_test_buyuk_alim.py", [(
    '''kapali = [dict(r) for r in c.execute(''',
    '''# 24 Eki: hesap etre2/ileri_test.py'de (panel/Telegram aynı fonksiyonu kullanır); aşağıdaki ayrıntılı döküm aynı kalır
kapali = [dict(r) for r in c.execute(''')])

# K2
yama("etre2/telegram/bot.py", [(
    '''        if prm.get("bayrak"):
            out.append(f"Bayrak: {MT.E(prm['bayrak'])}")
        return "\\n".join(out)''',
    '''        if prm.get("bayrak"):
            out.append(f"Bayrak: {MT.E(prm['bayrak'])}")
        lider = prm.get("lider") or {}
        if lider:
            out.append("FOMO liderlik: " + " · ".join(f"{p} #{v.get('sira')} ({v.get('pnl') or 0:+,.0f}$)" for p, v in lider.items()))
        if t["durum"] in ("aday", "izleniyor"):
            try:
                out.append(f"Koltuk: {MT.E(k.koltuk_engeli(t))}")
            except Exception:  # noqa: BLE001
                pass
        return "\\n".join(out)''')])

# K3 + K4
yama("etre2/kesif.py", [
    ('''                prm = json.loads(t.get("param") or "{}")
                prm.setdefault("lider", {})[pencere] = bilgi
                K.param_yaz(t["id"], t.get("puan"), prm)''',
     '''                lid = dict((json.loads(t.get("param") or "{}") or {}).get("lider") or {})
                lid[pencere] = bilgi
                K.param_guncelle(t["id"], {"lider": lid})        # yarışsız birleştirme (kadro turu ayrı iş parçacığında)'''),
    ('''                if t["durum"] == "cikarildi" and eklenen + geri < 60:''',
     '''                if t["durum"] == "cikarildi" and eklenen + geri < sinir:'''),
    ('''            if eklenen + geri >= 60:
                continue''',
     '''            if eklenen + geri >= sinir:
                continue'''),
    ('''        eklenen = geri = 0
        now = time.time()
        for i, r in enumerate(rows):''',
     '''        eklenen = geri = 0
        now = time.time()
        sinir = int(self.m.ayar.get("lab_spot.lider_tur_ekle") or 60)
        for i, r in enumerate(rows):'''),
])
yama("etre2/ayar.py", [(
    '''        "izle_max": 800, "aday_max": 150, "oda_max": 20, "oda_min": 10, "deneme_n": 3, "cuzdansiz_deneme": True, "deneme_kazanma": 0.667, "deneme_izlenen": False,''',
    '''        "izle_max": 800, "aday_max": 150, "oda_max": 20, "oda_min": 10, "deneme_n": 3, "cuzdansiz_deneme": True, "deneme_kazanma": 0.667, "deneme_izlenen": False,
        "lider_tur_ekle": 60,   # 24 Eki: FOMO 7g/30g liderlik turu başına yeni + yeniden izlemeye alma sınırı''')])

# K5
yama("etre2/db.py", [(
    '''    def x(self, sql: str, args: Iterable = ()) -> int:''',
    '''    def sil(self, sql: str, args: Iterable = ()) -> int:
        """Değiştirilen/silinen satır sayısı (x() son eklenen rowid döndürür; DELETE için yanıltıcı)."""
        cur = self.c.execute(sql, tuple(args))
        self.c.commit()
        return max(0, cur.rowcount)

    def x(self, sql: str, args: Iterable = ()) -> int:''')])
yama("etre2/motor.py", [
    ('''        c = self.db.c                                   # db.x() son rowid döndürür, silinen sayısı için imleç rowcount
        while True:                                     # küçük parçalarla: yazma kilidi uzun tutulmasın
            k = c.execute("DELETE FROM mum WHERE (varlik, ts) IN (SELECT varlik, ts FROM mum WHERE ts < ? LIMIT 5000)",
                          (now - 14 * 86400,)).rowcount            # mum WITHOUT ROWID: birincil anahtarla
            c.commit()
            n1 += max(0, k)
            if k <= 0:
                break
        n2 = max(0, c.execute("DELETE FROM param_gecmis WHERE ts < ?", (now - 45 * 86400,)).rowcount)
        c.commit()
        c.execute("PRAGMA optimize")''',
     '''        while True:                                     # küçük parçalarla: yazma kilidi uzun tutulmasın
            k = self.db.sil("DELETE FROM mum WHERE (varlik, ts) IN (SELECT varlik, ts FROM mum WHERE ts < ? LIMIT 5000)",
                            (now - 14 * 86400,))         # mum WITHOUT ROWID: birincil anahtarla
            n1 += k
            if not k:
                break
        n2 = self.db.sil("DELETE FROM param_gecmis WHERE ts < ?", (now - 45 * 86400,))
        self.db.c.execute("PRAGMA optimize")'''),
])

# K6
yama("etre2/sunucu.py", [(
    '''                 motor={"baslangic": m.basladi, "sinyal": m.say, "surum": SURUM})
        return _js(d)''',
    '''                 motor={"baslangic": m.basladi, "sinyal": m.say, "surum": SURUM,
                        "bekci": getattr(m, "say_bekci", None),
                        "son_calisma": {r["k"].split(":", 1)[1]: float(r["v"]) for r in
                                        m.db.q("SELECT k, v FROM meta WHERE k LIKE 'dongu_son:%'")}})
        return _js(d)''')])

# K7
yama("etre2/yardim.py", [(
    '''            r = fn()
            if asyncio.iscoroutine(r):
                await r
            hata_say = 0''',
    '''            r = fn()
            if asyncio.iscoroutine(r):
                await r
            hata_say = 0
            gec = time.monotonic() - t0
            if gec > 5:                                 # 24 Eki: yavaş periyodik işler görünür olsun
                lg.info("%s döngüsü %.1f sn sürdü", ad, gec)''')])

# K8
yama("etre2/gorsel/pui.py", [(
    '''from .pfont import ciz as _pciz
from .pfont import genislik as _pgen
''', '')])

# K10
yama("etre2/odalar.py", [(
    '''        return {"durum": d, "kararlar": _kararlar(m, taraf),''',
    '''        return {"durum": d, "kararlar": _kararlar(m, taraf),
                "bant": {"ust": m.ayar.get(f"{taraf}.bant_ust_pct"), "alt": m.ayar.get(f"{taraf}.bant_alt_pct")},''')])
yama("etre2/web/odalar.js", [(
    '''  masa(v) {
    const d = v.durum, y = v.yurutme || {}, kal = d.taraf === "kaldirac";''',
    '''  masa(v) {
    const d = v.durum, y = v.yurutme || {}, kal = d.taraf === "kaldirac";
    if (v.bant) {                                       // 24 Eki: eşikler ayardan (metin eski %1/%2'de kalmıştı)
      ATLA_TR.bant_ust = `fiyat trader'ın %${sayi(v.bant.ust, 0)}'den fazla üstünde`;
      ATLA_TR.bant_alt = `fiyat trader'ın %${sayi(v.bant.alt, 0)}'den fazla altında`;
    }''')])
print("ok")
