"""2 Kas: kaldıraç ölçümü (etre2/kal_olcum.py) + uzlaşı özeti -> panel Lab (kaldıraç) kartı ve gün sonu Telegram satırı."""
from pathlib import Path


def yama(yol, eski, yeni):
    p = Path(yol)
    s = p.read_text(encoding="utf-8")
    assert s.count(eski) == 1, (yol, eski[:70], s.count(eski))
    p.write_text(s.replace(eski, yeni), encoding="utf-8")


O = "etre2/odalar.py"
yama(O, '''def _lider_takip(m) -> dict:''', '''_KOLC: tuple | None = None                             # kaldıraç ölçümü önbelleği (10 dk)
_KOLC_KILIT = threading.Lock()


def kal_olcum_ozet(m) -> dict:
    """2 Kas: kaldıraç işlem ölçümü (inanç × büyüklük, etre2/kal_olcum.py) + uzlaşı (lab n6_h12 ve ana masa) — arka planda."""
    global _KOLC

    def hesapla():
        global _KOLC
        try:
            from . import kal_olcum as KO
            c = m.db.thread(ro=True)
            try:
                r = KO.ikisi(c)
                u = c.execute("SELECT COUNT(*), AVG(sonuc), SUM(sonuc>0) FROM lab_sonuc WHERE taraf='kaldirac_uzlasi'"
                              " AND kol='n6_h12' AND sonuc IS NOT NULL").fetchone()
                a = c.execute("SELECT COUNT(*), SUM(pnl), AVG(sonuc_pct) FROM pozisyon WHERE taraf='kaldirac' AND defter='ana'"
                              " AND trader_id=0 AND durum='kapali'").fetchone()
                ac = c.execute("SELECT COUNT(*) FROM pozisyon WHERE taraf='kaldirac' AND defter='ana' AND trader_id=0"
                               " AND durum='acik'").fetchone()
            finally:
                c.close()
            r["uzlasi"] = {"lab_n": u[0] or 0, "lab_ort": u[1], "lab_w": u[2] or 0,
                           "ana_n": a[0] or 0, "ana_pnl": a[1] or 0.0, "ana_ort": a[2], "ana_acik": ac[0] or 0}
            _KOLC = (time.time(), r)
        except Exception as e:  # noqa: BLE001
            _KOLC = (time.time(), {"hata": str(e)[:120]})
        finally:
            _KOLC_KILIT.release()

    if (not _KOLC or time.time() - _KOLC[0] > 600) and _KOLC_KILIT.acquire(blocking=False):
        threading.Thread(target=hesapla, name="kal_olcum", daemon=True).start()
    return _KOLC[1] if _KOLC else {"hata": "hesaplanıyor (birkaç saniye)"}


def _lider_takip(m) -> dict:''')
yama(O, '''        esik = esik_ozet(m) if taraf == "spot" else None
''', '''        esik = esik_ozet(m) if taraf == "spot" else None
        kolc = kal_olcum_ozet(m) if taraf == "kaldirac" else None
''')
yama(O, '''"notlar": _notlar(m, f"lab_{taraf}"), "ileri": ileri, "esik": esik}''',
     '''"notlar": _notlar(m, f"lab_{taraf}"), "ileri": ileri, "esik": esik,
                "kal_olcum": kolc}''')

J = "etre2/web/odalar.js"
yama(J, '''    return esikKart(v.esik) + ileriKart(v.ileri) + kart("KADRO HUNİSİ"''',
     '''    return esikKart(v.esik) + kalOlcumKart(v.kal_olcum) + ileriKart(v.ileri) + kart("KADRO HUNİSİ"''')
yama(J, '''// G9: liderlik takibi''', '''// 2 Kas: kaldıraç ölçümü (ön kayıt araclar/ileri_test_kal_olcum_v1.json): trader inancı (pozisyon $ / hesap) × büyüklük;
// büyük sayı = 19 Eki'den beri lab (bilgi), etiket = 2–12 Kas penceresi (karar). Üstte uzlaşı: lab n6_h12 + ana masa.
function kalOlcumKart(r) {
  if (!r || r.hata) return r && r.hata ? kart("KALDIRAÇ ÖLÇÜMÜ", `<div class="bos">${E(r.hata)}</div>`) : "";
  const G = r.gecmis, P = r.pencere, pen = {}, u = r.uzlasi || {};
  for (const h of P.hucreler) pen[`${h.inanc}|${h.buyukluk}`] = h;
  const sat = (h) => {
    const a = h.ana, p = pen[`${h.inanc}|${h.buyukluk}`] || { ana: { n: 0 }, etiket: "VERİ BİRİKİYOR" };
    return satir(a.n ? renk(a.ort) : "bos", `inanç ${E(h.inanc)} <small>· büyüklük ${E(h.buyukluk)}</small> <span class="etiket ${ESIK_RENK[p.etiket] || ""}">${E(p.etiket)}</span>`,
      `${a.ga ? `GA ${yuzde(a.ga[0], 1)} … ${yuzde(a.ga[1], 1)} · ` : ""}pencere ${p.ana.n ? `${yuzde(p.ana.ort, 1)} n${p.ana.n}` : "henüz yok"}`,
      a.n ? `<span class="${renk(a.ort)}">${yuzde(a.ort, 2)}</span>` : "—", `n${a.n || 0} · kazanma %${sayi(100 * (a.kazanma || 0), 0)}`, _oRenk);
  };
  const kalan = Math.max(0, P.bit - Date.now() / 1000), basla = P.bas - Date.now() / 1000;
  const durum = basla > 0 ? `pencere ${sure(basla)} sonra başlar` : kalan > 0 ? `pencere sürüyor, ${sure(kalan)} kaldı` : "pencere bitti";
  return kart("KALDIRAÇ · UZLAŞI", izgara(
      olcu("Lab (≥6 trader, 12 sa, kaldıraçsız)", u.lab_n ? `<span class="${renk(u.lab_ort)}">${yuzde(u.lab_ort, 2)}</span> <small>n${u.lab_n} · kazanma %${sayi(100 * u.lab_w / u.lab_n, 0)}</small>` : "n0"),
      olcu("Ana masa (2x)", u.ana_n ? `<span class="${renk(u.ana_pnl)}">${usd(u.ana_pnl, true)}</span> <small>n${u.ana_n} · ort ${yuzde(u.ana_ort, 1)}</small>` : "henüz kapanan yok"),
      olcu("Açık uzlaşı", u.ana_acik || 0)),
      "6+ izlenen trader 6 saat içinde aynı coinde aynı yöne girince ana masa 2x kaldıraçla girer, 12 saatte çıkar. Bireysel kopya sürer.")
    + kart("KALDIRAÇ ÖLÇÜMÜ · İNANÇ × BÜYÜKLÜK", liste(G.hucreler.filter((h) => h.ana.n), sat, "Henüz gölge yok."),
      `İnanç = trader'ın açtığı pozisyon $ / trader'ın hesap değeri. Büyük sayı: 19 Eki'den beri lab (bilgi, n${G.tum.n || 0}). Etiket: ön kayıt (${durum}). Canlı kural değişmez.`);
}
// G9: liderlik takibi''')

B = "etre2/telegram/bot.py"
yama(B, '''        if es:
            alt += "\\n" + es''', '''        if es:
            alt += "\\n" + es
        try:                                                                          # 2 Kas: kaldıraç ölçümü satırı
            from .. import kal_olcum as KO
            from ..odalar import kal_olcum_ozet
            ks = KO.tg_satir(kal_olcum_ozet(self.m))
        except Exception as e:  # noqa: BLE001
            log.debug("kaldıraç ölçüm satırı: %s", e)
            ks = ""
        if ks:
            alt += "\\n" + ks''')
print("ok")
