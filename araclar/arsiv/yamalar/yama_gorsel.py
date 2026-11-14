"""24 Eki sistem taraması — 10 görsel iyileştirme (tek seferlik yama; satır sonu korunur):
G1 Lab (spot) odası: İLERİ TEST kartı (A/B, ölçütler, kalan süre, karar)
G2 Çıkış nedenleri Türkçe her yerde (kar_12x -> "12x kâr satışı", trader_satti -> "trader sattı"); karne + lab listeleri
G3 Liderlik rozeti (FOMO 7g/30g sıra, HL ilk 150) aday/lab/oda satırlarında
G4 Üst çubuk motor noktası: ipucunda bekçi (takılma, en uzun) ve sinyal sayaçları; takılma > 3 sn sarı
G5 Sekme başlığı kasa durumuyla (görev çubuğunda görünür)
G6 Genel ekran ölçü hücrelerine açıklayıcı ipucu
G7 Açık işlem satırında kâr/zarara göre hafif renk tonu
G8 Son kapananlarda neden renkli (stop kırmızı, kâr satışı yeşil)
G9 Keşif: LİDERLİK TAKİBİ kartı (FOMO/HL liderlik trader'larının durumu, son tur)
G10 Masa: son 24 saat kararlarında yüzde çubuğu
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


# ---------------------------------------------------------------- veri (odalar.py)
yama("odalar.py", [
    # G3: liderlik bilgisi listelere
    ('''                    "kaynak": t.get("kaynak"), "durum_ts": t.get("durum_ts"), "cuzdan": t.get("cuzdan")})''',
     '''                    "kaynak": t.get("kaynak"), "durum_ts": t.get("durum_ts"), "cuzdan": t.get("cuzdan"),
                    "lider": prm.get("lider"), "lider_sira": prm.get("lider_sira")})'''),
    # G1: ileri test (60 sn önbellek; birleştirme sorgusu)
    ('''        kol = m.spot_lab.kol_ozet() if taraf == "spot" else {}''',
     '''        kol = m.spot_lab.kol_ozet() if taraf == "spot" else {}
        ileri = None
        if taraf == "spot":
            global _ILERI
            if not _ILERI or time.time() - _ILERI[0] > 60:
                try:
                    from . import ileri_test as IT
                    r = IT.degerlendir(m.db)
                    r["olcutler"] = [[a, bool(b)] for a, b in r.get("olcutler") or []]
                    _ILERI = (time.time(), r)
                except Exception as e:  # noqa: BLE001
                    _ILERI = (time.time(), {"hata": str(e)[:120]})
            ileri = _ILERI[1]'''),
    ('''                "params": PU.SPOT_P if taraf == "spot" else PU.KAL_P, "notlar": _notlar(m, f"lab_{taraf}")}''',
     '''                "params": PU.SPOT_P if taraf == "spot" else PU.KAL_P, "notlar": _notlar(m, f"lab_{taraf}"), "ileri": ileri}'''),
    ('''def _kadro_listesi(m, taraf, durumlar, n=40):''',
     '''_ILERI: tuple | None = None                            # ileri test özeti önbelleği (60 sn)


def _lider_takip(m) -> dict:
    """G9: liderlik kaynaklı trader'ların durumu (FOMO 7g/30g son 3 gün, HL ilk 150) ve son tur zamanları."""
    from collections import Counter as _C
    now = time.time()
    fomo, hl = _C(), _C()
    for t in m.kayit.liste("spot"):
        lid = (json.loads(t.get("param") or "{}") or {}).get("lider") or {}
        if any(now - float((v or {}).get("ts") or 0) < 3 * 86400 for v in lid.values()):
            fomo[t["durum"]] += 1
    for t in m.kayit.liste("kaldirac"):
        prm = json.loads(t.get("param") or "{}") or {}
        if int(prm.get("lider_sira") or 10 ** 9) <= 150 and now - float(prm.get("lider_ts") or 0) < 3 * 86400:
            hl[t["durum"]] += 1
    son = {k: m.db.meta(f"dongu_son:{k}") for k in ("kesif_spot", "hl_lider", "kolscan")}
    return {"fomo": dict(fomo), "hl": dict(hl), "son": son}


def _kadro_listesi(m, taraf, durumlar, n=40):'''),
    ('''    if kod == "kesif":
        return kesif_verisi(m)''',
     '''    if kod == "kesif":
        v = kesif_verisi(m)
        v["lider_takip"] = _lider_takip(m)
        return v'''),
])

# ---------------------------------------------------------------- canli.js: G2, G5, G6, G7, G8
yama("web/canli.js", [
    ('''const cikisTr = (n) => CIKIS_TR[n] || n || "";''',
     '''// 24 Eki: bilinmeyen kodlar da okunur (kar_12x -> "12x kâr satışı", sure_yok -> "süre yok"); ham kod panelde görünmesin
const cikisTr = (n) => CIKIS_TR[n] || (/^kar_(\\d+)x$/.test(n || "") ? `${n.slice(4, -1)}x kâr satışı` : String(n || "").replace(/_/g, " "));
const nedenSinif = (n) => (/stop|likidasyon/.test(n || "") ? "nd-eksi" : /^kar_|sureli_kar|zirve|ana_para/.test(n || "") ? "nd-arti" : "nd");'''),
    ('''    const hucre = (et, deger, alt_) => `<div class="h"><span class="et">${et}</span><b>${deger}</b>${alt_ ? `<small>${alt_}</small>` : ""}</div>`;''',
     '''    // G6: hücre ipuçları
    const IPUCU = { "Nakit": "İşlemde olmayan para (spot: SOL karşılığı dolar).", "Açık değer": "Açık spot işlemlerin şu anki değeri.",
      "Açık teminat": "Açık kaldıraç işlemlerine bağlı teminat.", "Açık K/Z": "Açık işlemlerin henüz gerçekleşmemiş kâr/zararı.",
      "Bugün": "Bugün kapanan işlemlerin gerçekleşen kâr/zararı (gece yarısından beri).", "Yatırılan": "Kasaya yatırılan toplam (başlangıç).",
      "İşlem başı": "Yeni bir işlemde kullanılan tutar (kasaya göre ölçeklenir).", "Son 24 sa": "Son 24 saatte kapanan işlem sayısı ve kazanma oranı.",
      "Oda": "Ana oda + deneme koltukları / tavan; aday = sıradaki trader'lar." };
    const hucre = (et, deger, alt_) => `<div class="h" title="${E(IPUCU[et] || "")}"><span class="et">${et}</span><b>${deger}</b>${alt_ ? `<small>${alt_}</small>` : ""}</div>`;'''),
    ('''      return `<div class="tr"><div class="ad"><b>${E(a.sembol || "?")}</b>''',
     '''      // G7: kâr/zarara göre hafif ton (|%30|'da en koyu)
      const ton = Math.min(1, Math.abs(a.sonuc || 0) / 0.3) * 0.13, rgb = (a.sonuc || 0) >= 0 ? "18,128,63" : "200,50,31";
      return `<div class="tr" style="background:linear-gradient(90deg, rgba(${rgb},${ton.toFixed(3)}), transparent 70%)"><div class="ad"><b>${E(a.sembol || "?")}</b>'''),
    ('''      + `<small>${E(cikisTr(c.neden))} · ${E(c.trader)}</small></div>''',
     '''      + `<small><span class="${nedenSinif(c.neden)}">${E(cikisTr(c.neden))}</span> · ${E(c.trader)}</small></div>'''),
    ('''    const rs = $("#r-spot"), rk = $("#r-kal");''',
     '''    // G5: sekme başlığında kasa durumu
    document.title = `ETRE · S ${yuzde(v.spot.kasa.kar_zarar_pct, 1)} · K ${yuzde(v.kaldirac.kasa.kar_zarar_pct, 1)}`;
    const rs = $("#r-spot"), rk = $("#r-kal");'''),
])

# ---------------------------------------------------------------- odalar.js: G1, G2, G3, G9, G10
yama("web/odalar.js", [
    ('''function traderSatir(t, alt, sag, sagAlt) {
  const ik = t.durum === "deneme" ? "" : (t.bayrak ? "eksi" : "");
  return satir(ik, `<a href="#" data-trader="${t.id}">${E(t.ad)}</a>${t.durum === "deneme" ? ' <span class="etiket altin">DENEME</span>' : ""}${t.bayrak ? ` <span class="etiket kirmizi">${E(t.bayrak)}</span>` : ""}`,
    alt, sag, sagAlt, _oRenk);
}''',
     '''// G3: liderlik rozeti (FOMO 7g/30g sırası, HL ilk 150)
function liderRozet(t) {
  const lid = t.lider || {}, r = [];
  for (const [p, x] of Object.entries(lid)) if (x && x.sira && Date.now() / 1000 - (x.ts || 0) < 3 * 86400) r.push(`${p === "7d" ? "7g" : p === "30d" ? "30g" : p} #${x.sira}`);
  if (t.lider_sira && t.lider_sira <= 150) r.push(`HL #${t.lider_sira}`);
  return r.length ? ` <span class="etiket lider" title="Liderlik tablosunda (son 3 gün)">${r.join(" · ")}</span>` : "";
}
function traderSatir(t, alt, sag, sagAlt) {
  const ik = t.durum === "deneme" ? "" : (t.bayrak ? "eksi" : "");
  return satir(ik, `<a href="#" data-trader="${t.id}">${E(t.ad)}</a>${t.durum === "deneme" ? ' <span class="etiket altin">DENEME</span>' : ""}${liderRozet(t)}${t.bayrak ? ` <span class="etiket kirmizi">${E(t.bayrak)}</span>` : ""}`,
    alt, sag, sagAlt, _oRenk);
}'''),
    # G10
    ('''      + kart("SON 24 SAAT KARARLAR", liste(v.kararlar, (k) => satir(k.karar === "acildi" ? "arti" : "bos", KARAR_TR[k.karar] || E(k.karar),
        E(ATLA_TR[k.karar_neden] || k.karar_neden || ""), k.n, "sinyal", _oRenk), "Son 24 saatte oda trader'larından değerlendirilecek sinyal gelmedi."),''',
     '''      + kart("SON 24 SAAT KARARLAR", liste(v.kararlar, (k) => {
        const top = (v.kararlar || []).reduce((s, x) => s + x.n, 0) || 1, pay = k.n / top;
        return satir(k.karar === "acildi" ? "arti" : "bos", KARAR_TR[k.karar] || E(k.karar),
          E(ATLA_TR[k.karar_neden] || k.karar_neden || ""), `<span class="cubuk" title="%${sayi(pay * 100, 0)}"><i style="width:${Math.round(pay * 100)}%"></i></span>${k.n}`,
          `%${sayi(pay * 100, 0)}`, _oRenk);
      }, "Son 24 saatte oda trader'larından değerlendirilecek sinyal gelmedi."),'''),
    # G2: lab son gölge + karne nedenleri
    ('''      + kart("SON GÖLGE SONUÇLARI", liste(v.son, (s) => satir(renk(s.sonuc), `<a href="#" data-trader="${s.trader_id}">${E(s.ad || "?")}</a>`, E(s.neden || ""),''',
     '''      + kart("SON GÖLGE SONUÇLARI", liste(v.son, (s) => satir(renk(s.sonuc), `<a href="#" data-trader="${s.trader_id}">${E(s.ad || "?")}</a>`, `<span class="${nedenSinif(s.neden)}">${E(cikisTr(s.neden))}</span>`,'''),
    ('''      <div>${kart("GÖLGE SONUÇLARI", liste(v.lab.slice(-20).reverse(), (r) => satir(renk(r.sonuc), E(r.neden || ""), tarih(r.cikis_ts),''',
     '''      <div>${kart("GÖLGE SONUÇLARI", liste(v.lab.slice(-20).reverse(), (r) => satir(renk(r.sonuc), `<span class="${nedenSinif(r.neden)}">${E(cikisTr(r.neden))}</span>`, tarih(r.cikis_ts),'''),
    # G1: lab ileri test kartı (en üstte)
    ('''  lab(v) {
    const say = v.sayim || {}, rho = (v.model.metrik || {}).rho || {};
    const enb = Math.max(...v.params.map((p) => v.agirlik[p] || 0), 0.01);
    return kart("KADRO HUNİSİ",''',
     '''  lab(v) {
    const say = v.sayim || {}, rho = (v.model.metrik || {}).rho || {};
    const enb = Math.max(...v.params.map((p) => v.agirlik[p] || 0), 0.01);
    return ileriKart(v.ileri) + kart("KADRO HUNİSİ",'''),
    ('''ODALAR.kesif = (v) => {''',
     '''// G1: önceden yazılmış ileri test (buyuk_alim_v1) — ölçüt dosyası araclar/ileri_test_buyuk_alim.json
function ileriKart(r) {
  if (!r || r.hata) return r && r.hata ? kart("İLERİ TEST", `<div class="bos">${E(r.hata)}</div>`) : "";
  const g = r.gruplar || {}, A = g.A || { n: 0 }, B = g.B || { n: 0 }, kalan = Math.max(0, r.bit - Date.now() / 1000);
  const hucre = (x, et) => olcu(et, x.n ? `<span class="${renk(x.ort)}">${yuzde(x.ort, 1)}</span> <small>n${x.n} · kazanma %${sayi(100 * (x.kazanma || 0), 0)}</small>` : "n0");
  const ol = (r.olcutler || []).map(([ad, ok]) => `<span class="etiket ${ok ? "yesil" : ""}">${ok ? "✓" : "·"} ${E(ad)}</span>`).join(" ");
  return kart(`İLERİ TEST · ${E(r.ad)}`, izgara(hucre(A, "A: büyük alım (≥3000$, likit, bant içi)"), hucre(B, "B: bant içindeki diğerleri"),
      olcu("Fark A−B", r.fark != null ? `<span class="${renk(r.fark)}">${yuzde(r.fark, 1)}</span> <small>GA ${r.ga ? `${yuzde(r.ga[0], 1)} … ${yuzde(r.ga[1], 1)}` : "—"}</small>` : "—"),
      olcu("Karar", `${E(r.karar)} <small>${kalan > 0 ? `${sure(kalan)} kaldı` : "pencere bitti"} · açık A ${r.acik_A}</small>`))
    + (ol ? `<p style="margin:6px 0 0">${ol}</p>` : ""),
    "Ölçütler test başlamadan yazıldı ve donduruldu; karar yalnız pencere bitip A gölgeleri kapanınca. Canlı kurallar değişmez.");
}
// G9: liderlik takibi
function liderTakipKart(L) {
  if (!L) return "";
  const s = (d) => `${(d.izleniyor || 0)} izleniyor · ${(d.aday || 0)} aday · ${(d.oda || 0) + (d.deneme || 0)} oda/deneme${d.elendi ? ` · ${d.elendi} elendi` : ""}`;
  const t = (x) => (x ? `${sure(Date.now() / 1000 - x)} önce` : "—");
  return kart("LİDERLİK TAKİBİ", izgara(olcu("FOMO 7g/30g (son 3 gün)", `${Object.values(L.fomo || {}).reduce((a, b) => a + b, 0)} <small>${s(L.fomo || {})}</small>`),
      olcu("Hyperliquid ilk 150", `${Object.values(L.hl || {}).reduce((a, b) => a + b, 0)} <small>${s(L.hl || {})}</small>`),
      olcu("Son FOMO turu", t(L.son && L.son.kesif_spot)), olcu("Son HL / Kolscan turu", `${t(L.son && L.son.hl_lider)} <small>Kolscan ${t(L.son && L.son.kolscan)}</small>`)),
    "Liderlik tablolarındaki trader'lar izlemeye alınır ve 3 gün kapasite tahliyesinden korunur; koltuk yine lab testiyle kazanılır.");
}
ODALAR.kesif = (v) => {'''),
])

# kesif sayfası: liderlik kartını en üste koy (ODALAR.kesif dönüşü sarılır)
yama("web/odalar.js", [(
    '''for (const [k, f, t] of [["spot_oda", "oda", "spot"],''',
    '''{ const asil = ODALAR.kesif; ODALAR.kesif = (v) => liderTakipKart(v.lider_takip) + asil(v); }
for (const [k, f, t] of [["spot_oda", "oda", "spot"],''')])

# ---------------------------------------------------------------- uygulama.js: G4
yama("web/uygulama.js", [(
    '''    try { const s = await API.al("/api/saglik"); const t = $("#r-tg"); t.classList.toggle("acik", s.telegram.aktif); t.textContent = s.telegram.aktif ? "TELEGRAM · AÇIK" : "TELEGRAM · KAPALI"; } catch { /* */ }''',
    '''    try {
      const s = await API.al("/api/saglik"); const t = $("#r-tg"); t.classList.toggle("acik", s.telegram.aktif); t.textContent = s.telegram.aktif ? "TELEGRAM · AÇIK" : "TELEGRAM · KAPALI";
      // G4: motor noktası ipucu — bekçi (olay döngüsü takılmaları) ve sinyal sayaçları
      const b = (s.motor || {}).bekci || {}, sg = (s.motor || {}).sinyal || {}, n = $("#r-saglik");
      n.title = `Motor: ${sure(Date.now() / 1000 - ((s.motor || {}).baslangic || Date.now() / 1000))} açık · döngü takılması ${b.takilma || 0}`
        + (b.en_uzun ? ` (en uzun ${sayi(b.en_uzun, 1)} sn)` : "") + ` · sinyal zincir ${sg.sinyal_zincir || 0} / akış ${sg.sinyal_akis || 0} / HL ${sg.sinyal_hl || 0}`;
      n.classList.toggle("uyari", (b.en_uzun || 0) > 3);
    } catch { /* */ }'''),
])

# ---------------------------------------------------------------- stil
p = K / "web" / "stil.css"
b = p.read_bytes()
crlf = b"\r\n" in b
s = b.decode("utf-8").replace("\r\n", "\n")
s += '''/* 24 Eki görsel iyileştirmeler: liderlik rozeti, neden renkleri, motor uyarısı */
.etiket.lider { background: #E7E1FF; border-color: #C9BEF5; color: #3B2A86; }
.nd-eksi { color: var(--eksi); font-weight: 600; } .nd-arti { color: var(--arti); font-weight: 600; }
.nokta.uyari { background: #F2B73A; }
'''
if crlf:
    s = s.replace("\n", "\r\n")
p.write_bytes(s.encode("utf-8"))
print("ok")
