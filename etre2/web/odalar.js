// Ek sayfalar (/api/oda/<kod>; menü: Lab, Trader, Finans, Kurallar ve "0 Diğer"). Tablo yok: her bilgi tek satır,
// her blok başında ne anlattığını söyleyen kısa açıklama.
"use strict";
const ODA_AD = {
  sekreterlik: "Kurallar · karar defteri", finans: "Finans · cüzdanlar", denetim: "Sistem sağlığı",
  haberlesme: "Telegram", arsiv: "Arşiv", spot_oda: "Spot trader listesi",
  spot_masa: "Spot masası", lab_spot: "Spot lab", lab_kaldirac: "Kaldıraç lab", kaldirac_masa: "Kaldıraç masası",
  kaldirac_oda: "Kaldıraç traderları", kesif: "Keşif · kalıcı kazanan arayışı",
};
const P_AD = {
  golge: "Gölge kopya sonucu", kendi: "Kendi kârı", gecmis: "Cüzdan geçmişi", kazanma: "Kazanma oranı",
  siklik: "Alım sıklığı", tutma: "Tutma süresi", yakala: "Bantta yakalama", tutarli: "Pozitif gün oranı",
  bagimsiz: "En iyi işlem hariç", ivme: "Form (3 gün − 14 gün)", ay_roi: "Aylık getiri", hafta_roi: "Haftalık getiri",
  hesap: "Hesap büyüklüğü", dusus: "Azami düşüş", kaldirac: "Kaldıraç kullanımı",
};
const KARAR_TR = { acildi: "açıldı", atlandi: "atlandı", ara: "molada", golge: "yalnız lab", ayna: "pozisyona yansıtıldı",
  basarisiz: "başarısız", belirsiz: "sonuç belirsiz (mutabakat)" };
Object.assign(ATLA_TR, { ekleme: "trader ekledi", azaltma: "trader azalttı", kapanis: "trader kapattı",
  yon_degisti: "trader yön değiştirdi", ters_sinyal: "daha iyi trader ters yönde açtı", ters_kapanamadi: "ters sinyal: eski pozisyon kapatılamadı", acik_var: "bu coin'de zaten açık işlem var",
  ters_yon_acik: "bu coin'de ters yönde açık işlem var (borsa tek pozisyon tutar)" });
ATLA_TR.ilk_alim_degil = "trader'ın ilk alımı değil (ekleme)";
const ODA_RENK = { spot: "#1D4ED8", kaldirac: "#C2410C", genel: "#0A0A0A" };   // 11 Kas Bilanço

let _oRenk = ODA_RENK.genel;
const kart = (b, ic, acik = "", rk = _oRenk) => `<section class="blok" style="--renk:${rk}">
  <div class="blok-bas"><b>${num(b)}</b></div><div class="ic">${acik ? `<p class="acikla">${acik}</p>` : ""}${ic}</div></section>`;
const olcu = (et, d, cls = "") => `<div class="olcu"><div class="et">${et}</div><div class="d ${cls}">${d}</div></div>`;
const izgara = (...o) => `<div class="izgara">${o.join("")}</div>`;
const sar = (h) => h.replace('class="satir"', 'class="satir sar"');
const liste = (dizi, fn, bos = "Kayıt yok.") => {
  const h = (dizi || []).map(fn).join("");
  return h ? `<div class="liste">${h}</div>` : `<div class="bos">${bos}</div>`;
};
const etiketDurum = (d) => `<span class="etiket ${d === "uygulandi" ? "yesil" : d === "reddedildi" ? "kirmizi" : "altin"}">${E(d)}</span>`;
const solMi = (k) => k.birim === "SOL";
const para = (k, v, d = 4) => (solMi(k) ? `${sayi(v, d)} SOL` : usd(v));
const kasaOzet = (k, ad) => izgara(olcu(`${ad} kasa`, usd(k.toplam_usd)), olcu("Başlangıca göre", yuzde(k.kar_zarar_pct, 2), renk(k.kar_zarar_pct)),
  olcu("Nakit", para(k, k.nakit)), olcu("Açık işlemlerde", para(k, k.acik_deger)),
  olcu("Yatırılan", para(k, k.yatirilan, 3)), olcu("İşlem başı tutar", usd(k.islem_usd)));
// G3: liderlik rozeti (FOMO 7g/30g sırası, HL ilk 150)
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
}
// 24 Eki: "gölge N" 14 günlük (odadan/denemeden düşünce sıfırlanan test penceresinden önceki gölgeler dahil) -> yanıltıcıydı;
// artık test penceresi (lab'a girişten beri) ve koltuğa neden girmediği (kadro.koltuk_engeli, koltuk kuralıyla aynı) gösterilir
const adayAlt = (t) => `${t.engel ? `<b>${E(t.engel)}</b><br>` : ""}test penceresi ${t.test ? `${t.test.n} gölge · ${yuzde(t.test.toplam)}` : "—"}`
  + ` · 14 gün ${t.n || 0} gölge · ort ${yuzde(t.ort)} · günde ${t.gunluk != null ? sayi(t.gunluk, 1) : "—"} token`;

const ODALAR = {
  sekreterlik(v) {
    const ad = { boyut: "İşlem tutarı", spot: "Spot kuralları", cep: "Spot cepleri", kaldirac: "Kaldıraç kuralları", kal_cep: "Kaldıraç cepleri",
      lab_spot: "Spot lab", lab_kaldirac: "Kaldıraç lab", eslesme: "Cüzdan eşleştirme", telegram: "Telegram" };
    let h = kart("Bu defter nedir", "", "Kurallar canlı ayarlardan üretilir: burada yazan, sistemin şu an uyguladığı kuraldır. Panelden ya da Telegram'dan bir ayar değişince bu sayfa da kendiliğinden değişir.");
    // 8 Ara (kullanıcı): yalnız şu an işlemi etkileyen kurallar bölümlerde; kapalı olanlar (trend modunda kopya kuralları, kapalı cepler)
    // en altta soluk tek kartta — silinmedi, anahtar açılınca yeniden yürürlüğe girer.
    const kapali = [];
    for (const [b, lst] of Object.entries(v.kurallar)) {
      const rk = b.includes("kal") ? ODA_RENK.kaldirac : (b.includes("spot") || b === "cep" ? ODA_RENK.spot : ODA_RENK.genel);
      const yur = lst.filter((r) => r.yururlukte !== false);
      kapali.push(...lst.filter((r) => r.yururlukte === false).map((r) => [ad[b] || b, r]));
      if (yur.length) h += kart((ad[b] || b).toLocaleUpperCase("tr-TR"), yur.map((r, i) => `<div class="kural"><span class="no">${i + 1}</span>${E(r.metin)}</div>`).join(""), "", rk);
    }
    if (kapali.length) h += `<div style="opacity:.55">${kart("KAPALI KURALLAR · ŞU AN UYGULANMIYOR", kapali.map(([b, r]) => `<div class="kural"><span class="no">${E(b)}</span>${E(r.metin)}</div>`).join(""),
      "Trend modunda kaldıraç kopya kuralları, kapalı cepler ve kullanılmayan tutar eğrisi. Ayarları duruyor; anahtarı açılınca yeniden yürürlüğe girer.", ODA_RENK.genel)}</div>`;
    h += kart("Karar defteri", liste(v.konsey, (o) => `<div class="kural"><b>#${o.id} ${E(o.baslik)}</b> ${etiketDurum(o.durum)}
        <div class="soluk">${tarih(o.ts)} · ${E(o.kaynak)}${o.karar_notu ? " · " + E(o.karar_notu) : ""}</div>
        <div class="kucuk-yazi">${Object.entries(o.degisiklik || {}).map(([k, x]) => `${E(k)} → <b>${x === null ? "(boş)" : E(JSON.stringify(x))}</b>`).join(" · ")}</div>
        <div class="kucuk-yazi">${Object.values(o.oylar || {}).filter((x) => x.oy).map((x) => `${E(x.ad)}: ${x.oy > 0 ? "evet" : "hayır"}${x.gerekce ? ` (${E(x.gerekce)})` : ""}`).join(" · ")}</div></div>`));
    return h;
  },
  async finans(v) {
    const c = await API.al("/api/cuzdan").catch(() => ({}));
    const s = c.spot || {}, k = c.kaldirac || {}, a = c.ana || {};
    const tok = (lst, bos) => liste(lst, (t) => satir("", E(t.sembol || "?") + disLinkler(t, true), kopyalanir(t.mint, kisa(t.mint, 6)), usd(t.usd), sayi(t.miktar, 2) + " adet", ODA_RENK.spot), bos);
    const cz = (ad, et, adres, bakiye, ek = "") => `<div class="cz"><div class="cz-ust"><b>${ad}</b> ${et}<span class="cz-b">${bakiye}</span></div>${kopyalanir(adres)}${ek}</div>`;
    const mod = (m) => (m === "gercek" ? '<span class="etiket altin">GERÇEK</span>' : '<span class="etiket">SİM</span>');
    // spot kasasının hesap birimi (veriden): çekim, hareket ve kira tutarları bu birimdedir; USDC'de $ olarak yazılır
    const hb = (v.spot || {}).birim || "SOL", solKasa = hb === "SOL";
    const tutar = (x, d = 4) => (solKasa ? `${sayi(x, d)} SOL` : usd(x));
    return kart("Cüzdanlar", cz("Spot cüzdanı · Solana", mod(s.mod), s.adres, `${sayi(s.sol, 4)} SOL · ${usd(s.usd)}`, s.hata ? `<div class="eksi">${E(s.hata)}</div>` : "")
        + cz("Kaldıraç cüzdanı · Hyperliquid", mod(k.mod), k.adres, `${usd(k.usd || 0)} USDC`, k.hata ? `<div class="eksi">${E(k.hata)}</div>` : "")
        + cz("Ana cüzdan · kâr çekimi", "", a.adres, a.sol != null ? `${sayi(a.sol, 4)} SOL · ${usd(a.usd)}` : "—")
        + `<div class="form"><input id="f-ana" placeholder="Ana cüzdan Solana adresi" value="${E(a.adres || "")}"><button class="dugme" id="f-ana-kaydet">Kaydet</button></div>`
        + cz("Kaldıraç çekim adresi · Arbitrum USDC", "", (c.ana_evm || {}).adres, (c.ana_evm || {}).adres ? "kayıtlı" : "—")
        + `<div class="form"><input id="f-evm" placeholder="Arbitrum / EVM adresi (0x…)" value="${E((c.ana_evm || {}).adres || "")}"><button class="dugme" id="f-evm-kaydet">Kaydet</button></div>`,
      "Adrese tıklayınca kopyalanır. Simülasyonda gerçek bakiyeler yalnız gösterilir, işlem yapılmaz.")
      + kart("Spot cüzdanındaki tokenlar", tok(s.tokenlar, "Zincirde token yok."), "Zincirdeki gerçek token bakiyeleri.", ODA_RENK.spot)
      + kart("Simülasyon pozisyonları", tok(s.sim_tokenlar, "Açık simülasyon pozisyonu yok."), "Sim defterinde tutulan tokenlar.", ODA_RENK.spot)
      + kart(`Para çekme (spot: ana cüzdana ${E(hb)} · kaldıraç: Arbitrum adresine USDC)`, `<div class="form"><select id="f-taraf"><option value="spot">Spot</option><option value="kaldirac">Kaldıraç</option></select>
        <input id="f-sol" placeholder="Miktar (spot ${E(hb)} · kaldıraç $)"><button class="dugme altin" id="f-cek">Çek</button></div>
        <div class="form"><button class="dugme" id="f-fazla">Fazla parayı çek (10.000$ üstü)</button></div>
        <h3 class="bas">Çekim talepleri</h3>${liste(v.cekimler, (x) => satir(x.durum === "tamam" ? "arti" : "", `#${x.id} · ${x.taraf}`, `${E(x.durum)}${x.notlar ? " · " + E(x.notlar) : ""}`,
          x.taraf === "kaldirac" && x.mod === "gercek" ? usd(x.istenen_sol) : tutar(x.istenen_sol),
          `gönderilen ${x.taraf === "kaldirac" && x.mod === "gercek" ? usd(x.gonderilen_sol) : solKasa ? sayi(x.gonderilen_sol, 4) : usd(x.gonderilen_sol)}`, _oRenk), "Çekim talebi yok.")}`,
      "Açık işlemler etkilenmez: serbest nakit hemen gönderilir, kalanı işlemler kapandıkça en yakın güvenli anda.")
      + kart("İşlem tutarı eğrisi", liste(v.egri, ([kk, t]) => satir("", `Kasa ${usd(kk)}`, `kasanın ${yuzde(t / kk)}`, usd(t), "işlem başı", _oRenk)),
        "Kasa büyüdükçe işlem tutarı azalan oranla büyür; 10.000$'dan sonra sabit kalır.")
      + kart("Kasa hareketleri", liste(v.hareket, (h) => satir(renk(h.sol || h.usd), `${E(h.tur)} · ${h.taraf}`, `${tarih(h.ts)}${h.notlar ? " · " + E(h.notlar) : ""}`,
        solKasa && h.taraf === "spot" && h.sol ? `${sayi(h.sol, 4)} SOL` : usd(h.usd), solKasa && h.taraf === "spot" && h.sol ? usd(h.usd) : "", _oRenk)) + `<p class="acikla">Kira iadesi (kapanan token hesapları): <b>${tutar(v.kira, 5)}</b></p>`);
  },
  denetim(v) {
    const s = v.saglik || {}, r = s.rpc || {};
    const bag = (b) => (b ? "arti" : "eksi");
    return kart("Sağlık", izgara(olcu("Hata (son 1 saat)", s.hata_saat ?? "—", (s.hata_saat || 0) > 10 ? "eksi" : ""),
        olcu("Helius çağrı / saat", r.ana ?? "—"), olcu("İkinci RPC / saat", r.ikinci ?? "—"), olcu("Jupiter 429", (s.jupiter || {})["429"] ?? "—"),
        olcu("HL ağırlık / dk", s.hl_agirlik ?? "—"), olcu("HL izlenen", v.hl.izlenen ?? "—")),
      "Sistemin bağlantıları ve kota kullanımı. Kırmızı bir şey yoksa her şey yolunda.")
      + kart("Bağlantılar", (v.izleyici || []).map((i) => i.ad === "pump"
        ? satir(bag(i.bagli), "pump.fun akışı", `${i.izlenen} izlenen işlem · ${i.kesif_ekle} keşif · ${i.kopma} kopma`, i.bagli ? "bağlı" : "kopuk", "", _oRenk)
        : satir(bag(i.bagli), `İzleyici · ${E(i.ad)}`, `${i.abone}/${i.cuzdan} cüzdan abone`, i.bagli ? "bağlı" : "kopuk", "", _oRenk)).join("")
        + satir(bag(v.fomo.bagli), "FOMO akışı", "trader alımlarını 15 sn gecikmeyle bildirir", v.fomo.bagli ? "bağlı" : "kopuk", "", _oRenk)
        + satir(bag(v.hl.ws_bagli), "Hyperliquid canlı akış", `${v.hl.ws_kisi ?? 0} trader anlık izleniyor`, v.hl.ws_bagli ? "bağlı" : "kopuk", "", _oRenk))
      + `<div class="form"><button class="dugme" id="rpc3-gir">${v.rpc3 ? "Yan RPC anahtarını değiştir" : "Yan RPC (Alchemy) anahtarı gir"}</button>
        <span class="mut2">${v.rpc3 ? "yan yol tanımlı: aday işlem okuma orada (WS yok, ücretsiz plan)" : "tanımlı değil: aday izleme Chainstack / Helius'ta"}</span></div>`
      + kart("Son uyarı / hata kayıtları", `<div class="kayit">${(v.kayit || []).map(E).join("\n") || "temiz"}</div>`, "Motor günlüğünden son uyarılar.");
  },
  haberlesme(v) {
    return kart("Telegram", izgara(olcu("Durum", v.aktif ? "açık" : "kapalı", v.aktif ? "arti" : "eksi"), olcu("Son 1 saatte mesaj", v.saatlik),
        olcu("Durum görseli", `${v.ayar.durum_dk} dk'da bir`), olcu("Gün sonu", v.ayar.gun_sonu),
        olcu("İşlem bülteni", "olaylar toplanır, tek görsel"))
      + `<div class="form"><button class="dugme ${v.aktif ? "kirmizi" : "altin"}" id="tg-ac" data-deger="${v.aktif ? 0 : 1}">${v.aktif ? "Telegram'ı kapat" : "Telegram'ı aç"}</button>
        <button class="dugme" data-tgtest="durum">Durum görseli</button><button class="dugme" data-tgtest="gunsonu">Gün sonu</button>
        <a class="dugme" href="/api/kart.png" target="_blank">Önizleme</a></div>`,
      "Tüm mesajlar sessiz gider. İşlem olayları 45 sn toplanıp tek görselli bülten olarak gönderilir.")
      + kart("Son gönderilenler", liste(v.son, (o) => `<div class="not"><span class="z">${tarih(o.ts)} · ${E(o.tur)}</span>${E(o.metin)}</div>`));
  },
  arsiv(v) {
    return kart("Arşiv tabloları", liste(v.tablolar, (t) => satir("", E(t.ad), "", t.satir == null ? "sayılıyor…" : (t.yaklasik ? "≈ " : "") + sayi(t.satir, 0),
      t.satir == null ? "" : t.sayim_ts ? `satır · ${tarih(t.sayim_ts)}` : "satır", _oRenk)),
      "Eski kayıtlar ana veritabanını şişirmesin diye arşive taşınır. ≈ = son satır numarası (anlık); büyük mum/dolum tabloları arka planda 6 saatte bir sayılır.")
      + kart("Günlükler", liste(v.gunluk, (g) => satir("", g.gun, "", E(g.tur), "", _oRenk)))
      + kart("Gece rafı", liste(v.raf, (r) => satir("", `${r.gun} · ${E(r.tablo)}`, "", sayi(r.satir || 0, 0), "satır", _oRenk)), "Sıkıştırılmış günlük dosyalar.")
      + kart("v1 göçü", liste(Object.entries(v.gecis || {}), ([k, x]) => satir("", E(k), "", E(typeof x === "object" ? JSON.stringify(x) : x), "", _oRenk)), "v1'den taşınan veriler.");
  },
  oda(v) {
    const o = v.ozet || {};
    return kart(`ANA ODA · ${v.uye.length}`, izgara(olcu("Giriş eşiği (puan)", sayi(o.esik || 0, 0)), olcu("Aday", o.aday ?? "—"),
        olcu("Lab'da izlenen", o.izlenen ?? "—"), olcu("Elenen (bot / scalper)", o.elendi ?? "—"))
      + liste(v.uye, (t) => traderSatir(t, `lab testi ${t.test.n}/${t.test.gerek} · ${yuzde(t.test.toplam)} · ${t.acik} açık${t.neden ? " · " + E(t.neden) : ""}`,
        sayi(t.puan || 0, 0), `ana defter ${t.ana_n} · <span class="${renk(t.ana_pnl)}">${sayi(t.ana_pnl, 3)}</span>`), "Odada henüz trader yok."),
      "Gerçek kasayla kopyalanan trader'lar. Sağdaki sayı puan (0–100); isme tıklayınca karnesi açılır. Üst üste iki zarar odadan çıkarır.")
      + kart("Aday kadro", liste(v.aday, (t) => traderSatir(t, adayAlt(t), sayi(t.puan || 0, 0), "puan")),
        `Puanı en yüksek 30 aday. Puan yalnız sıralamadır, koltuğu getirmez: koltuk için lab'a girişten sonraki gölgeler sayılır`
        + ` (oda: son ${(v.kural || {}).test_n ?? "?"} gölge tam test; deneme: en az ${(v.kural || {}).deneme_n ?? "?"} gölge, sınırlı toplam artı),`
        + ` son ${(v.kural || {}).bosta ?? "?"} sa'te alım${v.taraf === "spot" ? " ve zincirde doğrulanmış cüzdan" : ""} gerekir.`
        + ` Deneme üyesi şartı bozulmadıkça koltuğunu korur; yeni aday ancak boş koltuğa girer. Kalın satır, adayın neden beklediğidir.`)
      + kart("Giriş / çıkış geçmişi", liste(v.olay, (x) => sar(satir(/→ ana oda/.test(x.metin) ? "arti" : "eksi", E(x.metin), "", "", tarih(x.ts), _oRenk))));
  },
  masa(v) {
    const d = v.durum, y = v.yurutme || {}, kal = d.taraf === "kaldirac";
    if (v.bant) {                                       // 24 Eki: eşikler ayardan (metin eski %1/%2'de kalmıştı)
      ATLA_TR.bant_ust = `fiyat trader'ın %${sayi(v.bant.ust, 0)}'den fazla üstünde`;
      ATLA_TR.bant_alt = `fiyat trader'ın %${sayi(v.bant.alt, 0)}'den fazla altında`;
    }
    const kol = Object.entries(v.kollar || {});
    return kart("Yürütme", izgara(olcu("Kasa", usd(d.kasa.toplam_usd)), olcu("Açık işlem", d.acik.length), olcu("7 günde açılan", y.n ?? 0),
        olcu("Medyan gecikme", y.gecikme_med != null ? sayi(y.gecikme_med, 1) + " sn" : "—"),
        olcu("Medyan bant farkı", y.kayma_med != null ? yuzde(y.kayma_med, 2) : "—"), olcu("Mod", d.mod === "gercek" ? "GERÇEK" : "SİM")),
      "Odadaki trader ilk alımını yapınca masa, fiyat bant içindeyse aynı yöne girer. Gecikme ve bant farkı ne kadar geç ve pahalı girdiğimizi gösterir.")
      + kart("Açık işlemler", liste(d.acik, (a) => satir(renk(a.sonuc), `${E(a.sembol || "?")}${kal ? ` · ${a.yon === "long" ? "LONG" : "SHORT"} ${sayi(a.kaldirac, 0)}x` : ""}`,
        `${E(a.trader)} · ${sure(a.yas)}${a.ana_para ? " · ana para alındı" : ""}`, `<span class="${renk(a.sonuc)}">${yuzde(a.sonuc)}</span>`,
        a.deger_usd != null ? usd(a.deger_usd) : "teminat " + usd(a.teminat), _oRenk), "Açık işlem yok."))
      + kart("Son 24 saat kararlar", liste(v.kararlar, (k) => {
        const top = (v.kararlar || []).reduce((s, x) => s + x.n, 0) || 1, pay = k.n / top;
        return satir(k.karar === "acildi" ? "arti" : "bos", KARAR_TR[k.karar] || E(k.karar),
          E(ATLA_TR[k.karar_neden] || k.karar_neden || ""), `<span class="cubuk" title="%${sayi(pay * 100, 0)}"><i style="width:${Math.round(pay * 100)}%"></i></span>${k.n}`,
          `%${sayi(pay * 100, 0)}`, _oRenk);
      }, "Son 24 saatte oda trader'larından değerlendirilecek sinyal gelmedi."),
        "Gelen her sinyalin akıbeti: açıldı mı, neden atlandı.")
      + kart("Son sinyaller", liste(v.son, (s) => satir(s.karar === "acildi" ? "arti" : "bos", `${E(s.sembol || kisa(s.varlik))} · ${E(s.ad || "?")}`,
        `${KARAR_TR[s.karar] || E(s.karar)}${s.karar_neden ? " · " + E(ATLA_TR[s.karar_neden] || s.karar_neden) : ""}`, usd(s.usd), saat(s.alinan_ts), _oRenk), "Sinyal yok."))
      + kart("Kural kolları", kol.length ? liste(kol, ([k, x]) => satir(x.kanit ? "arti" : "", E(k), `${x.n} eşleşme · %95 GA ${x.ga ? `${sayi(x.ga[0], 2)} … ${sayi(x.ga[1], 2)}` : "—"} · pozitif gün ${x.gun ? `${x.gun_pozitif}/${x.gun}` : "—"}`,
        x.fark != null ? `${sayi(x.fark, 2)} puan` : "—", x.kanit ? "KANIT" : "", _oRenk)) : '<div class="bos">Gece eğitiminden sonra dolar.</div>',
        "Lab'da aynı işlemler farklı çıkış kurallarıyla da oynanır; bir kol kanıtlanırsa burada görünür (kural kendiliğinden değişmez).");
  },
  lab(v) {
    const say = v.sayim || {}, rho = (v.model.metrik || {}).rho || {};
    const enb = Math.max(...v.params.map((p) => v.agirlik[p] || 0), 0.01);
    return esikKart(v.esik) + kalOlcumKart(v.kal_olcum) + ileriKart(v.ileri) + kart("Kadro hunisi", izgara(olcu("Lab'da izlenen", (say.izleniyor || 0) + (say.aday || 0) + (say.oda || 0) + (say.deneme || 0)),
        olcu("Aday", say.aday || 0), olcu("Ana oda", (say.oda || 0) + (say.deneme ? " +" + say.deneme : "")), olcu("Elenen", say.elendi || 0),
        olcu("Açık gölge işlem", v.acik_golge), olcu("Son 24 saat gölge", `${v.gun.n || 0} · ${yuzde(v.gun.ort)}`, renk(v.gun.ort))),
      "Lab, izlenen her trader'ın alımını gerçek kasa kurallarıyla sanal olarak kopyalar (gölge işlem). Puan bu sonuçlardan çıkar.")
      + kart("Puan ağırlıkları", liste(v.params, (p) => satir("", P_AD[p] || p, `önsel ${sayi(v.onsel[p] || 0, 2)} · ileriye dönük ρ ${rho[p] != null ? sayi(rho[p], 3) : "—"}`,
        `<span class="cubuk"><i style="width:${Math.round((v.agirlik[p] || 0) / enb * 100)}%"></i></span>${sayi(v.agirlik[p] || 0, 2)}`, "", _oRenk)),
        `10 parametre ve yürürlükteki ağırlığı. Model: ${E(v.model.metrik.durum || "önsel")}${v.model.metrik.n ? ", " + v.model.metrik.n + " örnek" : ""}.`)
      + kart("En yüksek puanlılar", liste(v.ust.slice(0, 30), (t) => traderSatir(t, `${E(t.durum_tr || t.durum)} · ${adayAlt(t)}`, sayi(t.puan || 0, 0), "puan")))
      + kart("Son gölge sonuçları", liste(v.son, (s) => satir(renk(s.sonuc), `<a href="#" data-trader="${s.trader_id}">${E(s.ad || "?")}</a>`, `<span class="${nedenSinif(s.neden)}">${E(cikisTr(s.neden))}</span>`,
        `<span class="${renk(s.sonuc)}">${yuzde(s.sonuc)}</span>`, tarih(s.cikis_ts), _oRenk)));
  },
};
// G1: önceden yazılmış ileri test (buyuk_alim_v2; v1 arşivde) — ölçüt dosyası araclar/ileri_test_buyuk_alim_v2.json
function ileriKart(r) {
  if (!r || r.hata) return r && r.hata ? kart("İleri test", `<div class="bos">${E(r.hata)}</div>`) : "";
  const g = r.gruplar || {}, A = g.A || { n: 0 }, B = g.B || { n: 0 }, kalan = Math.max(0, r.bit - Date.now() / 1000);
  const hucre = (x, et) => olcu(et, x.n ? `<span class="${renk(x.ort)}">${yuzde(x.ort, 1)}</span> <small>n${x.n} · kazanma %${sayi(100 * (x.kazanma || 0), 0)}</small>` : "n0");
  const ol = (r.olcutler || []).map(([ad, ok]) => `<span class="etiket ${ok ? "yesil" : ""}">${ok ? "✓" : "·"} ${E(ad)}</span>`).join(" ");
  return kart(`İLERİ TEST · ${E(r.ad)}`, izgara(hucre(A, "A: büyük alım (≥3000$, likit, bant içi)"), hucre(B, "B: bant içindeki diğerleri"),
      olcu("Fark A−B", r.fark != null ? `<span class="${renk(r.fark)}">${yuzde(r.fark, 1)}</span> <small>GA ${r.ga ? `${yuzde(r.ga[0], 1)} … ${yuzde(r.ga[1], 1)}` : "—"}</small>` : "—"),
      olcu("Karar", `${E(r.karar)} <small>${kalan > 0 ? `${sure(kalan)} kaldı` : "pencere bitti"} · açık A ${r.acik_A}</small>`))
    + (ol ? `<p style="margin:6px 0 0">${ol}</p>` : ""),
    "Ölçütler test başlamadan yazıldı ve donduruldu; karar yalnız pencere bitip A gölgeleri kapanınca. Canlı kurallar değişmez.");
}
// 1 Kas: spot alım eşiği takibi (ön kayıt araclar/ileri_test_esik_v1.json) — her bant × likidite ayrı; geçmiş = 29 Eki 16:11'den
// beri temiz lab (bilgi), pencere = 2–9 Kas ön kayıt (karar). Token başına ilk gölge; kopya kolu Jupiter teklifiyle giriş.
// 2 Kas: likidite 5 banda bölündü (esik_v2, 20 hücre); satırlar likidite bandına göre gruplu.
const ESIK_RENK = { "KÂRLI ADAY": "yesil", "ZARARDA": "kirmizi", "BELİRSİZ": "", "VERİ BİRİKİYOR": "altin" };
function esikKart(r) {
  if (!r || r.hata) return r && r.hata ? kart("Eşik takibi", `<div class="bos">${E(r.hata)}</div>`) : "";
  const G = r.gecmis, P = r.pencere, pen = {};
  for (const h of P.hucreler) pen[`${h.ad}|${h.lik}`] = h;
  const ga = (a) => (a.ga ? ` · %99,5 GA ${yuzde(a.ga[0], 0)} … ${yuzde(a.ga[1], 0)}` : "");
  const sat = (h) => {
    const a = h.ana, k = h.kopya, p = pen[`${h.ad}|${h.lik}`] || { ana: { n: 0 }, etiket: "VERİ BİRİKİYOR" };
    const pa = p.ana.n ? `${yuzde(p.ana.ort, 1)} n${p.ana.n}` : "henüz yok";
    return satir(a.n ? renk(a.ort) : "bos", `${E(h.ad)} <small>· likidite ${E(h.lik)}</small>${h.kural ? ' <span class="etiket">ŞU ANKİ KURAL</span>' : ""} <span class="etiket ${ESIK_RENK[p.etiket] || ""}">${E(p.etiket)}</span>`,
      `kopya ${k.n ? `${yuzde(k.ort, 1)} n${k.n}` : "—"} · günde ${sayi(a.gunluk || 0, 0)} token${ga(a)} · pencere ${pa}`,
      a.n ? `<span class="${renk(a.ort)}">${yuzde(a.ort, 1)}</span>` : "—", `n${a.n || 0} · kazanma %${sayi(100 * (a.kazanma || 0), 0)}`, _oRenk);
  };
  const kalan = Math.max(0, P.bit - Date.now() / 1000), basla = P.bas - Date.now() / 1000;
  const durum = basla > 0 ? `ön kayıt penceresi ${sure(basla)} sonra başlar` : kalan > 0 ? `pencere sürüyor, ${sure(kalan)} kaldı` : `pencere bitti · açık gölge ${P.acik}`;
  const bir = (G.birikimli || []).map((b) => `≥${b.esik}$ ${b.n ? yuzde(b.ort, 1) : "—"}`).join(" · ");
  const grup = (likit) => liste(G.hucreler.filter((h) => h.likit === likit && (h.ana.n || (pen[`${h.ad}|${h.lik}`] || { ana: {} }).ana.n)), sat, "Bu likidite bantlarında henüz gölge yok.");
  return kart("Eşik takibi · likit (30k$+)", grup(true),
      `Büyük sayı: 29 Eki 16:11'den beri temiz lab sonucu (${sayi(G.gun, 1)} gün, token başına ilk gölge). Etiket: ön kayıt (${durum}). Birikimli (bilgi): ${bir}.`)
    + kart("Eşik takibi · sığ (30k$ altı)", grup(false),
      "Boş hücreler gizli. Sığ havuzda lab 0,05 SOL ile girer, canlı ~0,16 SOL — fiyat etkisi canlıda daha büyük; kopya kolu onaylamadan aday sayılmaz. Canlı eşik değişmez, karar senin.");
}
// 2 Kas: kaldıraç ölçümü (ön kayıt araclar/ileri_test_kal_olcum_v1.json): trader inancı (pozisyon $ / hesap) × büyüklük;
// büyük sayı = 19 Eki'den beri lab (bilgi), etiket = 2–12 Kas penceresi (karar). Üstte uzlaşı: lab n6_h12 + ana masa.
function kalOlcumKart(r) {
  if (!r || r.hata) return r && r.hata ? kart("Kaldıraç ölçümü", `<div class="bos">${E(r.hata)}</div>`) : "";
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
  return kart("Kaldıraç · uzlaşı", izgara(
      olcu("Lab (≥6 trader, 12 sa, kaldıraçsız)", u.lab_n ? `<span class="${renk(u.lab_ort)}">${yuzde(u.lab_ort, 2)}</span> <small>n${u.lab_n} · kazanma %${sayi(100 * u.lab_w / u.lab_n, 0)}</small>` : "n0"),
      olcu("Ana masa (2x)", u.ana_n ? `<span class="${renk(u.ana_pnl)}">${usd(u.ana_pnl, true)}</span> <small>n${u.ana_n} · ort ${yuzde(u.ana_ort, 1)}</small>` : "henüz kapanan yok"),
      olcu("Açık uzlaşı", u.ana_acik || 0)),
      "6+ izlenen trader 6 saat içinde aynı coinde aynı yöne girince ana masa 2x kaldıraçla girer, 12 saatte çıkar. Bireysel kopya sürer.")
    + kart("Kaldıraç ölçümü · inanç × büyüklük", liste(G.hucreler.filter((h) => h.ana.n), sat, "Henüz gölge yok."),
      `İnanç = trader'ın açtığı pozisyon $ / trader'ın hesap değeri. Büyük sayı: 19 Eki'den beri lab (bilgi, n${G.tum.n || 0}). Etiket: ön kayıt (${durum}). Canlı kural değişmez.`);
}
// G9: liderlik takibi
function liderTakipKart(L) {
  if (!L) return "";
  const s = (d) => `${(d.izleniyor || 0)} izleniyor · ${(d.aday || 0)} aday · ${(d.oda || 0) + (d.deneme || 0)} oda/deneme${d.elendi ? ` · ${d.elendi} elendi` : ""}`;
  const t = (x) => (x ? `${sure(Date.now() / 1000 - x)} önce` : "—");
  return kart("Liderlik takibi", izgara(olcu("FOMO 7g/30g (son 3 gün)", `${Object.values(L.fomo || {}).reduce((a, b) => a + b, 0)} <small>${s(L.fomo || {})}</small>`),
      olcu("Hyperliquid ilk 150", `${Object.values(L.hl || {}).reduce((a, b) => a + b, 0)} <small>${s(L.hl || {})}</small>`),
      olcu("Son FOMO turu", t(L.son && L.son.kesif_spot)), olcu("Son HL / Kolscan turu", `${t(L.son && L.son.hl_lider)} <small>Kolscan ${t(L.son && L.son.kolscan)}</small>`)),
    "Liderlik tablolarındaki trader'lar izlemeye alınır ve 3 gün kapasite tahliyesinden korunur; koltuk yine lab testiyle kazanılır.");
}
ODALAR.kesif = (v) => {
  const K = v.kriter, grp = (d, g) => d.grup[g] || { n: 0 };
  const taraf = (t, ad, rk) => {
    const d = v.deger[t], f = d.fark;
    const g = (x, et) => olcu(et, x.n >= 2 ? `<span class="${renk(x.ort)}">${yuzde(x.ort, 2)}</span> <small>n${x.n} · ${x.trader} trader</small>` : `n${x.n || 0}`);
    const karar = d.gecti ? '<span class="etiket yesil">GEÇTİ</span>' : (d.yeterli ? '<span class="etiket kirmizi">GEÇMEDİ</span>' : '<span class="etiket altin">VERİ BİRİKİYOR</span>');
    return kart(`${ad} · KOHORT ↔ HAVUZ`, izgara(g(grp(d, "uzun"), "Kohort (tutarlı)"), g(grp(d, "uzun_kontrol"), "Kontrol grubu"), g(grp(d, "havuz"), "Havuzun geri kalanı"),
        olcu("Fark (kohort − havuz)", f ? `${sayi(f.ort * 100, 2)} puan <small>[${sayi(f.alt * 100, 1)} … ${sayi(f.ust * 100, 1)}]</small>` : "—", f ? renk(f.ort) : ""),
        olcu("Gün (kohort önde)", `${Object.keys(d.gun_fark).length} (${Object.values(d.gun_fark).filter((x) => x > 0).length})`), olcu("Karar", karar)),
      `Kohort etiketinden SONRA açılan lab gölgeleri. Karar ölçütü önceden sabit: ≥${K.deger.min_gun} gün, ≥${K.deger.min_golge} gölge, ≥${K.deger.min_trader} trader, fark aralığı 0'ın üstünde, günlerin %${K.deger.gun_oran * 100}'inde kohort önde.`, rk);
  };
  const hafta = (h) => (h || []).slice(0, 12).reverse().map((x) => `<i class="hb ${x > 0 ? "a" : "e"}" style="height:${Math.min(14, 3 + Math.abs(x) * 60)}px" title="${yuzde(x, 1)}"></i>`).join("");
  const ts = (x) => satir(x.gecti ? "arti" : "", `<a href="#" data-trader="${x.id}">${E(x.ad)}</a> <span class="etiket ${x.taraf === "spot" ? "yesil" : ""}">${x.taraf === "spot" ? "SPOT" : "KALDIRAÇ"}</span>${x.kohort === "uzun_kontrol" ? ' <span class="etiket altin">KONTROL</span>' : ""}`,
    `${x.hafta_n ?? 0} hafta · kârlı %${Math.round((x.pozitif_oran || 0) * 100)} · ${E(x.neden || "")}`,
    x.lab_n != null ? `<span class="${renk(x.lab_ort)}">${x.lab_n ? yuzde(x.lab_ort) : "—"}</span>` : `<span class="hafta">${hafta(x.hafta_getiri)}</span>`,
    x.lab_n != null ? `lab n${x.lab_n}` : "haftalar", _oRenk);
  return taraf("spot", "SPOT", ODA_RENK.spot) + taraf("kaldirac", "KALDIRAÇ", ODA_RENK.kaldirac)
    + kart("Kohort ve kontrol", liste(v.kohort, ts, "Henüz ölçütü geçen yok — kuyruk işleniyor."),
      "Tutarlı bulunan trader'lar lab'da izlenir; para açmaz. Kontrol grubu: aynı kaynaktan (GeckoTerminal) gelen ama ölçütü GEÇEMEYEN rastgele cüzdanlar — işe yarayanın kural mı kaynak mı olduğunu ayırır.")
    + kart("Son analizler", liste(v.son, ts), `${v.analiz_n} cüzdan analiz edildi · kuyrukta ${v.kuyruk} cüzdan · ölçüt sürümü ${E(v.surum)}. Sağdaki çubuklar haftalık getiri (yeşil kâr, kırmızı zarar).`)
    + kart("Ölçütler (donmuş)", `<p class="acikla">SPOT tutarlı: son ${K.spot.hafta} haftada ≥${K.spot.min_hafta} ölçülebilir hafta (her biri ≥${K.spot.min_tur_hafta} tur), kârlı hafta ≥%${K.spot.pozitif_oran * 100}, en iyi işlem hariç kâr &gt; 0, medyan tutma ≥${K.spot.min_tutma_dk} dk, günde ≤${K.spot.maks_token_gun} token.<br>
      KALDIRAÇ tutarlı: son ${K.kal.hafta} haftada ≥${K.kal.min_hafta} hafta, kârlı hafta ≥%${K.kal.pozitif_oran * 100}, en kötü hafta ≥ %${K.kal.en_kotu_hafta * 100}.</p>`);
};
{ const asil = ODALAR.kesif; ODALAR.kesif = (v) => liderTakipKart(v.lider_takip) + asil(v); }
for (const [k, f, t] of [["spot_oda", "oda", "spot"], ["kaldirac_oda", "oda", "kaldirac"], ["spot_masa", "masa", "spot"],
  ["kaldirac_masa", "masa", "kaldirac"], ["lab_spot", "lab", "spot"], ["lab_kaldirac", "lab", "kaldirac"]]) {
  ODALAR[k] = (v) => { _oRenk = ODA_RENK[t]; try { return ODALAR[f](v); } finally { _oRenk = ODA_RENK.genel; } };
}

async function traderKarne(id) {
  if (!+id) return;
  const v = await API.al(`/api/trader/${id}`);
  if (!v || !v.trader) return;
  const t = v.trader, p = v.param || {};
  _oRenk = ODA_RENK[t.taraf] || ODA_RENK.genel;
  try {
    // 23 Eki: p = ham değer (oran), s = yüzdelik sıra (0–100). Önceden ham değer 0–100 diye yuvarlanıyordu (hep 0/1 görünüyordu).
    const prm = liste(v.params, (k) => {
      const h = (p.p || {})[k], s = (p.s || {})[k];
      return satir("", P_AD[k] || k, typeof h === "number" ? `ham ${sayi(h, 2)}` : "veri yok — puanda 35 sayılır",
        typeof s === "number" ? sayi(s, 0) : "—", "sıra 0–100", _oRenk);
    });
    // 19 Kas (kullanıcı): kart kararı GERÇEKTEN veren bilgiyi gösterir. Kaldıraç: seçim ölçütleri (trader'ın kendi 14 g kapanan
    // işlemleri) + canlı masa ikizi gölgesi; puan / oda testi kaldıraç kararına girmediği için gösterilmez. Spot: puan eşiği +
    // gerçek teklifli 'kopya' gölgesi (okunan fiyatlı eski 'Lab testi' değil).
    const kr = v.karar || {}, gol = (L) => liste((L || []).slice(-20).reverse(), (r) => satir(renk(r.sonuc),
      `<span class="${nedenSinif(r.neden)}">${E(cikisTr(r.neden))}</span>`, tarih(r.cikis_ts), `<span class="${renk(r.sonuc)}">${yuzde(r.sonuc)}</span>`, "", _oRenk),
      "Henüz kapanan gölge yok.");
    const ort = (L) => L && L.length ? L.reduce((a, r) => a + (r.sonuc || 0), 0) / L.length : null;
    let ust, govde;
    if (t.taraf === "kaldirac") {
      const sc = kr.secim || {}, tamam = (k, x) => (x ? "arti" : "eksi");
      ust = izgara(olcu("Durum", E(t.durum)), olcu("Seçimli kopya", sc.secili ? "seçili · kopyalanır" : "seçili değil", sc.secili ? "arti" : "eksi"),
        olcu(`Son ${sayi(sc.gun || 14, 0)} gün işlem`, sc.n != null ? `${sc.n} (en az ${sc.min_n})` : "—", tamam("n", sc.n >= sc.min_n)),
        olcu("Ortalama getiri", sc.ort != null ? `${yuzde(sc.ort)} (eşik ${yuzde(sc.min_ort)})` : "—", tamam("o", sc.ort > sc.min_ort)),
        olcu("Açık pozisyonlar", sc.acik_n ? `${sc.acik_n} · ${yuzde(sc.acik_ort)}` : "yok", sc.acik_n ? renk(sc.acik_ort) : ""),
        olcu("Kazanma", sc.kazanma != null ? `%${sayi(sc.kazanma * 100, 0)}` : "—"),
        olcu("Tutma (medyan)", sc.tutma_sa != null ? `${sayi(sc.tutma_sa, 1)} sa` : "—", tamam("h", sc.tutma_sa >= sc.min_tutma_sa)));
      const o = ort(kr.golge);
      govde = `<div class="iki"><div>${kart(`Trader'ın kendi kapanan işlemleri (${sayi(sc.gun || 14, 0)} g)`, liste(sc.son || [], (r) => satir(renk(r.r), E(r.c), tarih(r.t),
          `<span class="${renk(r.r)}">${yuzde(r.r)}</span>`, "", _oRenk), "Bu dönemde kapanan işlemi yok."),
          "Seçim bu işlemlere bakar: kaldıraçsız fiyat getirisi, ücret ve funding düşülmüş, ±%10'da kırpılır.")}</div>
        <div>${kart(`Canlı kural gölgesi · ${sayi(kr.kaldirac || 2, 0)}x · %${sayi(kr.stop_pct || 0, 0)} stop · ${sayi(kr.maks_saat || 48, 0)} sa`, gol(kr.golge),
          `Masanın kuralıyla kâğıt üstünde: trader kapatınca çık. ${kr.golge && kr.golge.length ? `${kr.golge.length} gölge, ortalama ${yuzde(o)} (teminata göre).` : "Bu kol 19 Kas'ta eklendi; yeni gölgelerle dolar."}`)}</div></div>`;
    } else {
      const o = ort(kr.golge);
      ust = izgara(olcu("Durum", E(t.durum)), olcu("Puan", sayi(t.puan || 0, 0)),
        olcu("Kopya şartı", t.puan == null ? "puan yok · girilir" : kr.gecer ? `puan ≥ ${sayi(kr.esik || 0, 0)} · girilir` : `puan < ${sayi(kr.esik || 0, 0)} · girilmez`, kr.gecer ? "arti" : "eksi"),
        olcu("Gerçek teklif gölgesi", kr.golge && kr.golge.length ? `${kr.golge.length} · ${yuzde(o)}` : "—", renk(o)));
      govde = `<div class="iki"><div>${kart("10 parametre", prm, "Puanı oluşturan parametreler; her biri diğer trader'lara göre yüzdelik sıradır.")}</div>
        <div>${kart("Gerçek teklif gölgesi (kopya)", gol(kr.golge), "Masanın kuralıyla, gerçek Jupiter teklif fiyatından; yalnız kural büyüklüğündeki (≥3000 $) alımlar.")}</div></div>`;
    }
    Uygulama.modal(`<div class="oda-bas"><h1>${E(t.ad || kisa(t.kimlik))} · ${t.taraf === "spot" ? "SPOT" : "KALDIRAÇ"}</h1>
      <button class="dugme" onclick="Uygulama.modalKapat()">Kapat ✕</button></div>
      ${kart("Kimlik", `<p>${kopyalanir(t.kimlik)}</p>` + ust
        + (t.durum_neden && t.taraf === "spot" ? `<p class="acikla">${E(t.durum_neden)}</p>` : "") + (p.bayrak ? `<p class="eksi">${E(p.bayrak)}</p>` : ""))}
      ${govde}
      ${kart("Ana defter işlemleri", liste(v.ana, (r) => satir(renk(r.sonuc_pct), E(r.sembol || kisa(r.varlik)), `${tarih(r.acilis_ts)}${r.cikis_neden ? " · " + E(r.cikis_neden) : ""}`,
        r.sonuc_pct != null ? `<span class="${renk(r.sonuc_pct)}">${yuzde(r.sonuc_pct)}</span>` : "açık", "", _oRenk), "Ana defterde işlemi yok."))}
      ${kart("Kadro geçmişi", liste(v.log, (l) => sar(satir("", `${E(l.eski || "—")} → ${E(l.yeni)}`, E(l.neden || ""), "", tarih(l.ts), _oRenk))))}`);
  } finally { _oRenk = ODA_RENK.genel; }
}
