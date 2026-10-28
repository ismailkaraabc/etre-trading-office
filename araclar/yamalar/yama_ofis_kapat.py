"""24 Eki (kullanıcı): ofis görselini kapatma — kapalıyken ofis kodu hiç başlamaz (görsel/atlas yüklenmez, kare döngüsü,
/api/ofis ve laf istekleri yok); sol panel tam genişlik. Telegram görselleri sunucuda üretilir, etkilenmez."""
import io
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "etre2" / "web"


def yama(ad, pairs):
    p = WEB / ad
    s = io.open(p, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (ad, a[:60], s.count(a))
        s = s.replace(a, b)
    io.open(p, "w", encoding="utf-8").write(s)


yama("index.html", [
('''    <button class="dugme altin" id="b-gercek">Gerçeğe geç</button>''',
 '''    <button class="dugme" id="b-ofis" title="Ofis görselini aç/kapat (O tuşu) — kapalıyken RAM/CPU/GPU harcamaz; Telegram etkilenmez">Ofisi kapat</button>
    <button class="dugme altin" id="b-gercek">Gerçeğe geç</button>'''),
])

yama("uygulama.js", [
('''  ["9", "sekreterlik", "Kurallar"], ["0", "ofis", "Ofis tam ekran"],
];''',
 '''  ["9", "sekreterlik", "Kurallar"], ["0", "ofis", "Ofis tam ekran"],
];
// 24 Eki (kullanıcı): ofis görseli kapatılabilir. Tercih bu pencerede saklanır (localStorage). Kapalıyken ofis kodu hiç
// başlamaz: görseller yüklenmez, kare döngüsü ve ofis istekleri yok. Aç/kapat sayfayı yeniler (bellek tümüyle bırakılır).
function ofisKapali() { try { return localStorage.getItem("etre_ofis") === "kapali"; } catch { return false; } }'''),
('''  bolum(k) {
    if (k === "ofis") { document.body.classList.toggle("ofis-tam"); this.menuIsaret(); return; }''',
 '''  ofisAyarla(kapali) {
    try { localStorage.setItem("etre_ofis", kapali ? "kapali" : "acik"); } catch { /* */ }
    try { sessionStorage.setItem("etre_oda", this.acikOda || ""); sessionStorage.setItem("etre_kaydir", String($("#sol").scrollTop)); } catch { /* */ }
    location.reload();
  },
  bolum(k) {
    if (k === "ofis") {
      if (ofisKapali()) return this.ofisAyarla(false);      // kapalıyken 0: ofisi aç
      document.body.classList.toggle("ofis-tam"); this.menuIsaret(); return;
    }'''),
('''    try { await Ofis.baslat((kod) => this.odaAc(kod)); } catch (e) { console.error(e); }''',
 '''    const kapali = ofisKapali();
    document.body.classList.toggle("ofis-kapali", kapali);
    $("#b-ofis").textContent = kapali ? "Ofisi aç" : "Ofisi kapat";
    $("#b-ofis").onclick = () => this.ofisAyarla(!kapali);
    if (!kapali) { try { await Ofis.baslat((kod) => this.odaAc(kod)); } catch (e) { console.error(e); } }'''),
('''    this.ofisYenile(); this._dongu(() => (Gorunurluk.gizli() ? null : this.ofisYenile()), 5000);''',
 '''    if (!kapali) { this.ofisYenile(); this._dongu(() => (Gorunurluk.gizli() ? null : this.ofisYenile()), 5000); }'''),
('''      const m = MENU.find(([t]) => t === e.key); if (m) { e.preventDefault(); this.bolum(m[1]); }''',
 '''      if (e.key === "o" || e.key === "O") { e.preventDefault(); return this.ofisAyarla(!ofisKapali()); }
      const m = MENU.find(([t]) => t === e.key); if (m) { e.preventDefault(); this.bolum(m[1]); }'''),
])

yama("stil.css", [
('''#ofis { image-rendering: pixelated; display: block; cursor: pointer; }''',
 '''#ofis { image-rendering: pixelated; display: block; cursor: pointer; }
/* 24 Eki: ofis kapalı — sol panel tam genişlik, okunur genişlikte ortalanır */
body.ofis-kapali main { grid-template-columns: 1fr; }
body.ofis-kapali #sag { display: none; }
body.ofis-kapali #sol { border-right: 0; }
body.ofis-kapali #canli, body.ofis-kapali #oda-sayfa { max-width: 1180px; margin: 0 auto; }'''),
])
print("tamam")
