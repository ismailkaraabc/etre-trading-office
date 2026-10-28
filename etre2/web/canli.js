// Sol ekran (1 · Genel): SPOT ve KALDIRAÇ blokları tek ekrana sığar (sayfa kaymaz; uzun liste blok içinde kayar).
"use strict";
// çıkış nedenleri: kurallar.NEDEN_TR ile aynı (21 Eki: akışta ham kod görünüyordu)
const CIKIS_TR = {"stop": "stop", "ana_para": "ana para alındı", "zirve": "zirveden düşüş", "sureli_stop": "süreli stop", "sureli_kar": "süreli kâr", "maks_sure": "en uzun süre doldu", "trader_satti": "trader sattı", "ayna": "trader kısmen sattı", "likidasyon": "likidasyon", "trader_kapatti": "trader kapattı", "trader_azaltti": "trader azalttı", "elle": "elle", "kar_3x": "3x kâr satışı", "kar_6x": "6x kâr satışı", "kar_12x": "12x kâr satışı", "kar_4x": "4x kâr satışı", "kar_8x": "8x kâr satışı", "kar_16x": "16x kâr satışı", "fiyat_yok": "fiyat alınamadı (değersiz)", "yon_degisti": "trader yön değiştirdi", "elle_kar": "kullanıcı: kârdayken kapat"};
// 24 Eki: bilinmeyen kodlar da okunur (kar_12x -> "12x kâr satışı", sure_yok -> "süre yok"); ham kod panelde görünmesin
const cikisTr = (n) => CIKIS_TR[n] || (/^kar_(\d+)x$/.test(n || "") ? `${n.slice(4, -1)}x kâr satışı` : String(n || "").replace(/_/g, " "));
const nedenSinif = (n) => (/stop|likidasyon/.test(n || "") ? "nd-eksi" : /^kar_|sureli_kar|zirve|ana_para/.test(n || "") ? "nd-arti" : "nd");
const ATLA_TR = {
  bant_ust: "fiyat trader'ın %1'den fazla üstünde", bant_alt: "fiyat trader'ın %2'den fazla altında",
  bant_bilinmiyor: "trader fiyatı bilinmiyor", gec_sinyal: "sinyal geç geldi", toz_alim: "trader alımı çok küçük", kalabalik: "kalabalık token (çok trader aldı)",
  tekrar_giris: "bu tokendan yeni çıkıldı", patlama_freni: "trader'a fren (çok hızlı alım)", trader_arada: "trader molada",
  nakit_yok: "serbest nakit yok", maruziyet: "kasa tavanı dolu", deneme_tavani: "deneme tavanı dolu", trader_tavani: "trader payı dolu", marj_tavani: "kaldıraç teminat tavanı dolu", trader_poz_siniri: "trader'ın açık pozisyon sınırı", teklif_yok: "teklif alınamadı", fiyat_etkisi: "havuz sığ",
  dondurulabilir: "dondurulabilir token", vergili_token: "vergili token", durduruldu: "girişler durduruldu",
  token_okunamadi: "token okunamadı", fiyat_yok: "fiyat yok",
};
function satir(ic, ust, alt, sag, sagAlt, rk) {
  return `<div class="satir"${rk ? ` style="--renk:${rk}"` : ""}><span class="i ${ic || ""}"></span>
    <div class="a"><div class="u">${ust}</div>${alt ? `<div class="l">${alt}</div>` : ""}</div>
    <div class="s">${sag || ""}${sagAlt ? `<small>${sagAlt}</small>` : ""}</div></div>`;
}
const Canli = {
  son: null,
  // 24 Eki yeniden tasarım (kullanıcı: "daha çok veri, keskin, küçük ama okunur"): kasa şeridi + 8 ölçü + açık işlemler
  // tablosu (ana para · değer/büyüklük · K/Z $ · %) ve toplam satırı + son kapananlar tablosu. Telegram kartı aynı düzen.
  blok(d, ad, alt, rk) {
    const k = d.kasa, b = d.bugun || {}, spot = d.taraf === "spot", ao = d.acik_ozet || {};
    const su = d.sol_usd || 0;
    const bugunUsd = (b.pnl || 0) * (spot ? su : 1);
    const kzUsd = spot ? (k.kar_zarar || 0) * su : (k.kar_zarar || 0);
    const s24 = d.son24 || {};
    const pc = (v, dd = 1) => `<span class="${renk(v)}">${yuzde(v, dd)}</span>`;
    const pu = (v) => `<span class="${renk(v)}">${usd(v, true)}</span>`;
    // G6: hücre ipuçları
    const IPUCU = { "Nakit": "İşlemde olmayan para (spot: SOL karşılığı dolar).", "Açık değer": "Açık spot işlemlerin şu anki değeri.",
      "Açık teminat": "Açık kaldıraç işlemlerine bağlı teminat.", "Açık K/Z": "Açık işlemlerin henüz gerçekleşmemiş kâr/zararı.",
      "Bugün": "Bugün kapanan işlemlerin gerçekleşen kâr/zararı (gece yarısından beri).", "Yatırılan": "Kasaya yatırılan toplam (başlangıç).",
      "İşlem başı": "Yeni bir işlemde kullanılan tutar (kasaya göre ölçeklenir).", "Son 24 sa": "Son 24 saatte kapanan işlem sayısı ve kazanma oranı.",
      "Oda": "Ana oda + deneme koltukları / tavan; aday = sıradaki trader'lar." };
    const hucre = (et, deger, alt_) => `<div class="h" title="${E(IPUCU[et] || "")}"><span class="et">${et}</span><b>${deger}</b>${alt_ ? `<small>${alt_}</small>` : ""}</div>`;
    const etiket = (a) => (a.deneme ? '<em class="e-d">D</em>' : "") + (a.ana_para ? '<em class="e-a">AP</em>' : "");
    const yonu = (a) => !spot && a.yon ? ` <em class="e-${a.yon === "long" ? "l" : "s"}">${a.yon === "long" ? "L" : "S"}${a.kaldirac ? sayi(a.kaldirac, 0) + "x" : ""}</em>` : "";
    const acik = d.acik.map((a) => {
      const alt2 = spot
        ? `${E(a.trader)} · şimdi ${sayi(a.x || 1, 2)}x · dip ${sayi(a.dip || 1, 2)}x${a.gelen_usd > 0.005 ? ` · satılan ${usd(a.gelen_usd)}` : ""}`
        : `${E(a.trader)} · ${sure(a.yas)}`;
      // 24 Eki (kullanıcı: daha çok detay): spot zirve + süre, kaldıraç giriş/son fiyat + likidasyona uzaklık
      const ek = spot
        ? `<div class="ince">${sayi(a.zirve || 1, 2)}x</div><div class="ince">${sure(a.yas)}</div>`
        : `<div class="ince">${fiyatK(a.giris)}<small>${fiyatK(a.son)}</small></div><div class="ince ${a.liq_uzak != null && a.liq_uzak < 0.1 ? "eksi" : ""}">${a.liq_uzak != null ? "%" + sayi(a.liq_uzak * 100, 0) : "—"}</div>`;
      // G7: kâr/zarara göre hafif ton (|%30|'da en koyu)
      const ton = Math.min(1, Math.abs(a.sonuc || 0) / 0.3) * 0.13, rgb = (a.sonuc || 0) >= 0 ? "18,128,63" : "200,50,31";
      return `<div class="tr" style="background:linear-gradient(90deg, rgba(${rgb},${ton.toFixed(3)}), transparent 70%)"><div class="ad"><b>${E(a.sembol || "?")}</b>${yonu(a)}${etiket(a)}<small title="${alt2.replace(/"/g, "&quot;")}">${alt2}</small></div>`
        + `<div>${usd(spot ? a.maliyet_usd : a.teminat)}</div><div>${usd(spot ? a.deger_usd : a.notional)}</div>`
        + `<div>${pu(a.pnl_usd)}</div><div>${pc(a.sonuc)}</div>${ek}</div>`;
    }).join("") || '<div class="bos">Açık işlem yok — odadaki trader’ların ilk alımı bekleniyor.</div>';
    const toplam = d.acik.length ? `<div class="tr top"><div class="ad"><b>TOPLAM ${d.acik.length}</b></div><div>${usd(ao.ana_usd)}</div>`
      + `<div>${usd(ao.deger_usd)}</div><div>${pu(ao.pnl_usd)}</div><div>${pc(ao.ana_usd ? ao.pnl_usd / ao.ana_usd : 0)}</div><div></div><div></div></div>` : "";
    const kap = d.kapali.slice(0, 6).map((c) => `<div class="tr tek"><div class="ad"><b>${E(c.sembol || "?")}</b>${yonu(c)}`
      + `<small><span class="${nedenSinif(c.neden)}">${E(cikisTr(c.neden))}</span> · ${E(c.trader)}</small></div><div>${usd(c.maliyet_usd)}</div>`
      + `<div>${pu(c.pnl_usd)}</div><div>${pc(c.sonuc)}</div><div class="ince">${sure(c.sure)}</div><div class="ince">${saat(c.ts)}</div></div>`).join("") || '<div class="bos">Henüz kapanan işlem yok.</div>';
    const sol = spot ? `${sayi(k.toplam, 4)} SOL` : `≈ ${sayi(k.toplam, 3)} SOL`;
    return `<section class="blok genel-blok gb" style="--renk:${rk}">
      <div class="blok-bas"><b>${ad}</b><span class="alt">${alt}</span>${d.durdur ? '<span class="etiket kirmizi">GİRİŞ DURDU</span>' : ""}<span class="mod ${d.mod === "gercek" ? "gercek" : ""}">${d.mod === "gercek" ? "GERÇEK" : "SİM"}</span></div>
      <div class="ic">
        <div class="kasa">
          <div><span class="et">KASA · ${sol}</span><b class="buyuk">${usd(k.toplam_usd)}</b>
            <span class="kz">${pc(k.kar_zarar_pct, 2)} · ${pu(kzUsd)} <span class="et">başlangıçtan</span></span></div>
          <canvas class="grafik" data-seri="${d.taraf}" title="Kasa getirisi % · başlangıçtan bu yana"></canvas>
        </div>
        <div class="izg">
          ${hucre("Nakit", usd(k.nakit * (spot ? su : 1)), spot ? `serbest ${sayi(k.serbest, 2)} SOL` : "serbest teminat")}
          ${hucre(spot ? "Açık değer" : "Açık teminat", usd(spot ? (k.acik_deger || 0) * su : ao.ana_usd), `${d.acik.length} işlem`)}
          ${hucre("Açık K/Z", pu(ao.pnl_usd || 0), "gerçekleşmemiş")}
          ${hucre("Bugün", pu(bugunUsd), `${b.acilan || 0} aç · ${b.n || 0} kap`)}
          ${hucre("Yatırılan", usd(spot ? k.yatirilan * su : k.yatirilan), spot ? `${sayi(k.yatirilan, 2)} SOL` : "dolar")}
          ${hucre("İşlem başı", usd(k.islem_usd), "tutar")}
          ${hucre("Son 24 sa", `${s24.n || 0} işlem`, s24.n ? `kazanma %${sayi(100 * (s24.w || 0) / s24.n, 0)}` : "—")}
          ${hucre("Oda", `${d.oda.n}+${d.oda.deneme}/${d.oda.max}`, `aday ${d.oda.aday}`)}
        </div>
        <div class="tb"><div class="tr bas"><div class="ad">AÇIK İŞLEMLER</div><div>${spot ? "ana para" : "teminat"}</div><div>${spot ? "değer" : "büyüklük"}</div><div>K/Z $</div><div>%</div>${spot ? "<div>zirve</div><div>süre</div>" : "<div>giriş/son</div><div>liq</div>"}</div></div>
        <div class="kaydir tb">${acik}${toplam}</div>
        <div class="tb kapanan"><div class="tr bas"><div class="ad">SON KAPANAN</div><div>ana para</div><div>K/Z $</div><div>%</div><div>süre</div><div>kapanış</div></div>${kap}</div>
      </div></section>`;
  },
  // sunucu seri_tum'u yalnız değişince gönderir (24 Eki): eldeki serinin son damgası bildirilir, gelmezse eldeki kullanılır
  seri: {},
  seriSorgu() {
    const s = this.seri, d = (t) => (s[t] && s[t].length ? s[t][s[t].length - 1][0] : "");
    return s.spot && s.kaldirac ? `?seri=${d("spot")},${d("kaldirac")}` : "";
  },
  ciz(v) {
    if (v) {
      for (const t of ["spot", "kaldirac"]) {
        if (v[t].seri_tum) this.seri[t] = v[t].seri_tum; else v[t].seri_tum = this.seri[t] || [];
      }
      this.son = v;
    }
    v = this.son; if (!v) return;
    const kap = $("#canli");
    // 23 Eki: grafik tuvali her 4 sn'de yeniden yaratılmaz (günde ~43 bin tuval uzun açık pencerede GPU belleğini şişiriyordu);
    // seri ya da boyut değişmediyse eski tuval yerine konur, değiştiyse çizilir.
    const eski = {};
    kap.querySelectorAll("canvas.grafik").forEach((cv) => { eski[cv.dataset.seri] = cv; });
    // 24 Eki: 4 sn'lik yeniden çizim kaydırılan listeleri en başa atıyordu -> her blok/listenin kaydırma konumu korunur
    const kaydirma = {};
    kap.querySelectorAll(".gb").forEach((b, i) => b.querySelectorAll(".kaydir, .kapanan").forEach((el, j) => { kaydirma[`${i}:${j}`] = el.scrollTop; }));
    kap.innerHTML = this.blok(v.spot, "SPOT", "meme token · Solana", "#0E9F7E")
      + this.blok(v.kaldirac, "KALDIRAÇ", "Hyperliquid perps", "#6C47DA");
    kap.querySelectorAll(".gb").forEach((b, i) => b.querySelectorAll(".kaydir, .kapanan").forEach((el, j) => {
      if (kaydirma[`${i}:${j}`]) el.scrollTop = kaydirma[`${i}:${j}`];
    }));
    kap.querySelectorAll("canvas.grafik").forEach((cv) => {
      const d = v[cv.dataset.seri];
      const tb = (d.kasa.yatirilan || 0) - (d.kasa.cekilen || 0);
      const s = d.seri_tum || d.seri || [], son = s[s.length - 1] || [];
      const imza = `${s.length}:${son[0]}:${son[1]}:${tb}:${cv.clientWidth}x${cv.clientHeight}:${window.devicePixelRatio || 1}`;
      const o = eski[cv.dataset.seri];
      if (o && o.dataset.imza === imza) { cv.replaceWith(o); return; }
      grafik(cv, s, cv.dataset.seri === "spot" ? "#0E9F7E" : "#6C47DA", d.seri_birim, tb > 0 ? tb : null);
      cv.dataset.imza = imza;
    });
    // G5: sekme başlığında kasa durumu
    document.title = `ETRE v2 · S ${yuzde(v.spot.kasa.kar_zarar_pct, 1)} · K ${yuzde(v.kaldirac.kasa.kar_zarar_pct, 1)}`;
    const rs = $("#r-spot"), rk = $("#r-kal");
    rs.textContent = `SPOT · ${v.spot.mod === "gercek" ? "GERÇEK" : "SİM"}`; rs.classList.toggle("gercek", v.spot.mod === "gercek");
    rk.textContent = `KALDIRAÇ · ${v.kaldirac.mod === "gercek" ? "GERÇEK" : "SİM"}`; rk.classList.toggle("gercek", v.kaldirac.mod === "gercek");
  },
};
