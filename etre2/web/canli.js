// Sol ekran (1 · Genel; 2 Kas muhasebe sütunları): SPOT ve KALDIRAÇ blokları tek ekrana sığar (sayfa kaymaz; uzun liste blok içinde kayar).
"use strict";
// çıkış nedenleri: kurallar.NEDEN_TR ile aynı (21 Eki: akışta ham kod görünüyordu)
const CIKIS_TR = {"trend_don": "trend yönü değişti", "trend_belirsiz": "trend belirsizleşti", "trend_liste": "hacim listesinden çıktı", "trend_gecis": "trend sistemine geçiş", "kar_kilidi": "kâr kilidi", "ters_sinyal": "daha iyi trader ters yönde açtı", "stop": "stop", "ana_para": "ana para alındı", "erken_kar": "erken kâr satışı", "hacim_bosaldi": "hacim boşalması", "zirve": "zirveden düşüş", "sureli_stop": "süreli stop", "sureli_kar": "süreli kâr", "maks_sure": "en uzun süre doldu", "trader_satti": "trader sattı", "ayna": "trader kısmen sattı", "likidasyon": "likidasyon", "trader_kapatti": "trader kapattı", "trader_azaltti": "trader azalttı", "elle": "elle", "kar_3x": "3x kâr satışı", "kar_6x": "6x kâr satışı", "kar_12x": "12x kâr satışı", "kar_4x": "4x kâr satışı", "kar_8x": "8x kâr satışı", "kar_16x": "16x kâr satışı", "fiyat_yok": "fiyat alınamadı (değersiz)", "yon_degisti": "trader yön değiştirdi", "elle_kar": "kullanıcı: kârdayken kapat"};
// 24 Eki: bilinmeyen kodlar da okunur (kar_12x -> "12x kâr satışı", sure_yok -> "süre yok"); ham kod panelde görünmesin
const cikisTr = (n) => CIKIS_TR[n] || (/^kar_(\d+)x$/.test(n || "") ? `${n.slice(4, -1)}x kâr satışı` : String(n || "").replace(/_/g, " "));
const nedenSinif = (n) => (/stop|likidasyon/.test(n || "") ? "nd-eksi" : /^kar_|sureli_kar|zirve|ana_para/.test(n || "") ? "nd-arti" : "nd");
const ATLA_TR = {
  bant_ust: "fiyat trader'ın %1'den fazla üstünde", bant_alt: "fiyat trader'ın %2'den fazla altında",
  bant_bilinmiyor: "trader fiyatı bilinmiyor", gec_sinyal: "sinyal geç geldi", pump_kaynak: "pump akışı kaynaklı alım (kopyalanmıyor)", pilot_dolu: "genç havuz pilotu: açık pozisyon sınırı dolu", pilot_bitti: "genç havuz pilotu bitti", toz_alim: "trader alımı çok küçük", kalabalik: "kalabalık token (çok trader aldı)", kalabalik_24sa: "kalabalık token (24 saatte çok trader aldı)", genc_havuz: "havuz 7 günden genç", yuksek_likidite: "likidite üst sınırın üstünde",
  tekrar_giris: "bu tokendan yeni çıkıldı", patlama_freni: "trader'a fren (çok hızlı alım)", trader_arada: "trader molada",
  nakit_yok: "serbest nakit yok", maruziyet: "kasa tavanı dolu", deneme_tavani: "deneme tavanı dolu", trader_tavani: "trader payı dolu", boy_sisme: "en küçük emir hedef boyun çok üstünde", marj_tavani: "kaldıraç teminat tavanı dolu", trader_poz_siniri: "trader'ın açık pozisyon sınırı", teklif_yok: "teklif alınamadı", fiyat_etkisi: "havuz sığ", riskli_token: "riskli token (rug koruması)", satilamaz: "geri satılamıyor", kural_buyuk: "kural: 3000$+ alım", kural_oran: "kural: alım havuzun %10+'ı", kural_bant: "kural: ek alım bandı",
  dondurulabilir: "dondurulabilir token", vergili_token: "vergili token", durduruldu: "girişler durduruldu",
  yogun_arz: "aşırı yoğun arz (tek cüzdanda yüksek pay)",
  token_okunamadi: "token okunamadı", fiyat_yok: "fiyat yok",
  dusuk_puan: "trader puanı düşük", dusen_trend: "token 12 saattir düşüyor", yukselen_trend: "token 12 saatte fırlamış", taze_degil: "tokende yakın zamanda büyük alım var",
  ilk_alim_degil: "trader'ın ilk alımı değil", acik_var: "bu tokende açık işlem var", kucuk_alim: "alım kural eşiğinin altında",
  dusuk_likidite: "likidite kural eşiğinin altında", secim_siniri: "seçimli kopya dolu", net_siniri: "long/short dengesi sınırı",
  asiri_fonlama: "fonlama oranı aşırı", ters_yon_acik: "aynı coinde ters yönde işlem açık",
};
function satir(ic, ust, alt, sag, sagAlt, rk) {
  return `<div class="satir"${rk ? ` style="--renk:${rk}"` : ""}><span class="i ${ic || ""}"></span>
    <div class="a"><div class="u">${ust}</div>${alt ? `<div class="l">${alt}</div>` : ""}</div>
    <div class="s">${sag || ""}${sagAlt ? `<small>${sagAlt}</small>` : ""}</div></div>`;
}
// 29 Eki (kullanıcı: "57$'lık işlem %63 kârda ama 6$"): % kaldıraçta teminata göredir -> altında ham fiyat değişimi.
// Renk işlemin yönüne göre (short'ta fiyat düşüşü kârdır).
const fiyatDeg = (a, etiket = false) => (a.fiyat_deg == null ? "" :
  `<small class="${renk(a.fiyat_deg * (a.yon === "short" ? -1 : 1))}" title="Fiyat değişimi (girişten bu yana)">${etiket ? "fiyat " : ""}${yuzde(a.fiyat_deg, 1)}</small>`);

const Canli = {
  son: null,
  _oncekiAcik: null,
  _oncekiKapali: null,
  olaylariKontrolEt(v) {
    if (!v) return;
    const simdikiAcik = new Set(), simdikiKapali = new Set();
    const acikList = [...(v.spot?.acik || []), ...(v.kaldirac?.acik || [])];
    const kapaliList = [...(v.spot?.kapali || []), ...(v.kaldirac?.kapali || [])];
    acikList.forEach((a) => simdikiAcik.add(a.id));
    kapaliList.forEach((c) => simdikiKapali.add(c.id));

    if (this._oncekiAcik && this._oncekiKapali) {
      for (const a of acikList) {
        if (!this._oncekiAcik.has(a.id)) {
          if (window.Ses) Ses.giris();
          break;
        }
      }
      for (const c of kapaliList) {
        if (!this._oncekiKapali.has(c.id)) {
          const sonuc = c.sonuc || 0;
          if (sonuc >= 0.30) {
            if (window.Ses) Ses.para();
            if (window.Kutlama) Kutlama.patlat();
          } else if (sonuc > 0.05 || (c.pnl_usd || 0) > 0) {
            if (window.Ses) Ses.para();
          } else if (sonuc < -0.05) {
            if (window.Ses) Ses.stop();
          }
        }
      }
    }
    this._oncekiAcik = simdikiAcik;
    this._oncekiKapali = simdikiKapali;
  },
  // 24 Eki yeniden tasarım (kullanıcı: "daha çok veri, keskin, küçük ama okunur"): kasa şeridi + 8 ölçü + açık işlemler
  // tablosu (ana para · değer/büyüklük · K/Z $ · %) ve toplam satırı + son kapananlar tablosu. Telegram kartı aynı düzen.
  blok(d, ad, alt, rk) {
    const k = d.kasa, b = d.bugun || {}, spot = d.taraf === "spot", ao = d.acik_ozet || {}, ay = d.ayrim || {}, kp = d.kopya || {};
    const su = d.sol_usd || 0;                          // hesap biriminin $ fiyatı (USDC kasada 1)
    const solKasa = spot && (k.birim || "SOL") === "SOL";   // spot kasası SOL mu tutuluyor (birim veriden)
    const bugunUsd = (b.pnl || 0) * (spot ? su : 1);
    const s24 = d.son24 || {};
    const pc = (v, dd = 1) => `<span class="${renk(v)}">${yuzde(v, dd)}</span>`;
    const pu = (v) => `<span class="${renk(v)}">${usd(v, true)}</span>`;
    const IPUCU = { "Nakit": "İşlemde olmayan para.", "İçeride": "Açık işlemlerde duran tokenların şu anki değeri.",
      "Bugün": "Bugün kapanan işlemlerin gerçekleşen kâr/zararı (gece yarısından beri).",
      "Kural": "Spot: izlenen herhangi bir trader'ın bu tutarın üstündeki alımı, likidite şartıyla kopyalanır." };
    const hucre = (et, deger, alt_) => `<div class="h" title="${E(IPUCU[et] || "")}"><span class="et">${et}</span><b>${deger}</b>${alt_ ? `<small>${alt_}</small>` : ""}</div>`;
    const yonu = (a) => !spot && a.yon ? ` <em class="e-${a.yon === "long" ? "l" : "s"}">${a.yon === "long" ? "L" : "S"}${a.kaldirac ? sayi(a.kaldirac, 0) + "x" : ""}</em>` : "";
    const top = { y: 0, g: 0, i: 0, ik: 0, kz: 0 };
    const acik = d.acik.map((a) => {
      const h = a.h || {};
      const v = spot ? [h.yatirilan_usd, h.geri_usd, h.ic_usd, (h.ic_kz_sol || 0) * su, a.pnl_usd]
                     : [h.yatirilan_usd, h.geri_usd, h.ic_usd, h.ic_kz_usd, a.pnl_usd];
      ["y", "g", "i", "ik", "kz"].forEach((kk, j) => { top[kk] += v[j] || 0; });
      const alt2 = spot
        ? `${sure(a.yas)} · fiyat ${yuzde(a.fiyat_deg, 0)}${a.ana_para ? " · ana para alındı" : ""} · ${E(a.trader)}`
        : `${sure(a.yas)}${a.stop_uzak != null ? ` · stopa %${sayi(a.stop_uzak * 100, 0)}` : a.liq_uzak != null ? ` · likidasyona %${sayi(a.liq_uzak * 100, 0)}` : ""} · ${E(a.trader)}`;
      const ikAlt = spot && h.ic_kz_pct != null && (h.ic_pay || 1) < 0.999 ? `<small>${pc(h.ic_kz_pct, 0)}</small>` : "";
      const ton = Math.min(1, Math.abs(a.sonuc || 0) / 0.3) * 0.13, rgb = (a.sonuc || 0) >= 0 ? "18,128,63" : "200,50,31";
      return `<div class="tr" style="background:linear-gradient(90deg, rgba(${rgb},${ton.toFixed(3)}), transparent 70%)"><div class="ad"><b>${E(a.sembol || "?")}</b>${yonu(a)}${disLinkler(a, spot)}<small title="${alt2.replace(/"/g, "&quot;")}">${alt2}</small>${pnlCubuk(a, spot)}</div>`
        + `<div>${usd(v[0])}</div><div>${(v[1] || 0) > 0.005 ? usd(v[1]) : "—"}</div><div>${usd(v[2])}</div>`
        + `<div>${pu(v[3])}${ikAlt}</div><div>${pu(v[4])}</div><div class="yz">${pc(a.sonuc, 0)}</div></div>`;
    }).join("") || `<div class="bos">${spot ? "Açık işlem yok — kurala uyan büyük alım bekleniyor." : "Açık işlem yok."}</div>`;
    const toplam = d.acik.length ? `<div class="tr top"><div class="ad"><b>TOPLAM ${d.acik.length}</b></div><div>${usd(top.y)}</div>`
      + `<div>${usd(top.g)}</div><div>${usd(top.i)}</div><div>${pu(top.ik)}</div><div>${pu(top.kz)}</div><div>${pc(top.y ? top.kz / top.y : 0, 0)}</div></div>` : "";
    const kap = d.kapali.slice(0, 6).map((c) => {
      const geri = spot ? (c.h || {}).geri_usd : (c.maliyet_usd || 0) + (c.pnl_usd || 0);
      return `<div class="tr tek"><div class="ad"><b>${E(c.sembol || "?")}</b>${yonu(c)}${disLinkler(c, spot)}`
        + `<small><span class="${nedenSinif(c.neden_kod)}">${E(c.neden)}</span> · ${E(c.trader)}</small></div><div>${usd(c.maliyet_usd)}</div>`
        + `<div>${usd(geri)}</div><div>${pu(c.pnl_usd)}</div><div>${pc(c.sonuc)}</div><div class="ince">${sure(c.sure)}</div></div>`;
    }).join("") || '<div class="bos">Henüz kapanan işlem yok.</div>';
    const ayrim = solKasa && ay.islem_kari_usd != null      // USDC kasada SOL fiyat etkisi yok: ayrım satırı gösterilmez
      ? `<span class="kz ayr"><span class="et">işlem kârı</span> ${pu(ay.islem_kari_usd)} <span class="et">(${sayi(ay.islem_kari_sol || 0, 3, true)} SOL) · SOL fiyatı</span> ${pu(ay.sol_etkisi_usd)}${ay.sol_usd_bas ? ` <span class="et">(${usd(ay.sol_usd_bas, false, 0)} → ${usd(su, false, 0)})</span>` : ""}</span>` : "";
    // 8 Ara (kullanıcı): trend dönem okumaları (her gün sayısının oyu), sıradaki okumaya / aylık coin seçimine kalan süre;
    // spotta kasanın SOL'de mi USDC'de mi durduğu (SOL koruması) ve SOL'ün okumaları.
    const simdi = Date.now() / 1000;
    const kalan = (ts) => (ts ? sure(ts - simdi) : "—");
    const hucreler = (ok, gun) => (ok || []).map((o, i) => `<i class="o${o > 0 ? "l" : o < 0 ? "s" : "0"}" title="${gun[i] || "?"} gün önceye göre ${o > 0 ? "yukarıda · long oyu" : o < 0 ? "aşağıda · short oyu" : "aynı"}"></i>`).join("");
    const oySay = (ok) => { const l = (ok || []).filter((o) => o > 0).length, s_ = (ok || []).filter((o) => o < 0).length; return ok && ok.length ? `${l}–${s_}` : ""; };
    const yonEt = (y) => (y === "long" ? '<em class="e-l">L</em>' : y === "short" ? '<em class="e-s">S</em>' : '<em class="e-0">—</em>');
    let okuma = "";
    if (!spot && d.trend) {
      const T = d.trend, gun = T.gunler || [];
      const chip = T.coinler.map((c) => `<div class="trc${c.acik && c.acik !== c.yon ? " uyumsuz" : ""}" title="${E(c.coin)}: ${oySay(c.oku)} (long–short oy) · hedef ${c.yon || "yok"}${c.acik ? ` · açık ${c.acik}` : " · açık pozisyon yok"}"><b>${E(c.coin)}</b><span class="ok">${hucreler(c.oku, gun) || '<small>okuma bekleniyor</small>'}</span>${yonEt(c.yon)}<small>${oySay(c.oku)}</small></div>`).join("");
      okuma = `<div class="trd"><div class="trd-bas"><b>TREND OKUMALARI</b><span class="et">${gun.join("·")} gün · yeşil = o günden yukarıda (long), kırmızı = aşağıda (short)</span>`
        + `<span class="sag">sıradaki okuma <b>${kalan(T.sonraki_ts)}</b>${T.evren_n ? ` · coin seçimi <b>${kalan(T.evren_sonraki_ts)}</b>` : ""}</span></div><div class="trd-iz">${chip}</div></div>`;
    }
    if (spot && d.koruma) {
      const K = d.koruma, gun = K.gunler || [];
      const yer = K.yer === "USDC"
        ? `<b class="eksi">USDC</b> <span class="et">${sayi(K.u, 2)} USDC (≈${sayi(K.park_sol, 3)} SOL) · cüzdanda ${sayi(K.cuzdan_sol, 3)} SOL işlemler için</span>`
        : `<b class="arti">SOL</b> <span class="et">kasanın tamamı SOL</span>`;
      okuma = `<div class="trd"><div class="trd-bas"><b>KASA YERİ</b> ${yer}${K.bekleyen ? ' <span class="eksi">takas sonucu bekleniyor</span>' : ""}${K.aktif ? "" : ' <span class="eksi">koruma kapalı, SOL\'e dönüyor</span>'}</div>`
        + `<div class="trd-bas"><span class="et">SOL trendi</span> ${yonEt(K.yon)} <span class="ok">${hucreler(K.oku, gun)}</span> <small>${oySay(K.oku)}</small>`
        + `<span class="sag">sıradaki okuma <b>${kalan(K.sonraki_ts)}</b> · short ise USDC, değilse SOL</span></div></div>`;
    }
    return `<section class="blok genel-blok gb" style="--renk:${rk}">
      <div class="blok-bas"><b>${ad}</b><span class="alt">${alt}</span>${d.durdur ? '<span class="etiket kirmizi">GİRİŞ DURDU</span>' : ""}<span class="mod ${d.mod === "gercek" ? "gercek" : ""}">${d.mod === "gercek" ? "GERÇEK" : "SİM"}</span></div>
      <div class="ic">
        <div class="kasa">
          <div><span class="et">KASA${solKasa ? ` · ${sayi(k.toplam, 3)} SOL` : " · USDC"}</span><b class="buyuk">${usd(k.toplam_usd)}</b>
            <span class="kz">${pu(ay.degisim_usd || 0)} <span class="et">başlangıçtan (${usd(ay.net_yatirilan_usd)} yatırıldı)</span></span>${ayrim}</div>
          <canvas class="grafik" data-seri="${d.taraf}" title="Kasa getirisi % · başlangıçtan bu yana"></canvas>
        </div>
        <div class="izg dort">
          ${hucre("Nakit", usd(k.nakit * (spot ? su : 1)), solKasa ? `${sayi(k.nakit, 3)} SOL` : "USDC")}
          ${hucre("İçeride", usd(spot ? ao.deger_usd || 0 : ao.ana_usd || 0), `${d.acik.length} açık işlem`)}
          ${hucre("Bugün", pu(bugunUsd), `${b.acilan || 0} açıldı · ${b.n || 0} kapandı`)}
          ${spot ? hucre("Kural", `≥${usd(kp.min_usd, false, 0)} alım`, `${(kp.bantlar || []).map((b) => `${sayi(b[0] / 1000, 0)}–${sayi(b[1] / 1000, 0)}k$ · `).join("")}${kp.oran ? `havuzun %${sayi(kp.oran * 100, 0)}+'ı` : `lik ≥${sayi((kp.min_lik || 0) / 1000, 0)}k`} · işlem %${sayi(kp.kasa_pct || 0, 0)} · tavan %${sayi(kp.tavan_pct || 0, 0)}`)
                 : hucre("Son 24 sa", `${s24.n || 0} kapanış`, s24.n ? `kazanma %${sayi(100 * (s24.w || 0) / s24.n, 0)}` : "—")}
        </div>${okuma}
        <div class="tb"><div class="tr bas"><div class="ad">AÇIK İŞLEMLER</div><div>yatırılan</div><div>geri alınan</div><div>içeride</div><div title="İçeride kalan payın kâr/zararı">içerideki</div><div>toplam K/Z</div><div>%</div></div></div>
        <div class="kaydir tb">${acik}${toplam}</div>
        <div class="tb kapanan"><div class="tr bas"><div class="ad">SON KAPANAN</div><div>yatırılan</div><div>geri alınan</div><div>K/Z</div><div>%</div><div>süre</div></div>${kap}</div>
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
      this.olaylariKontrolEt(v);
    }
    v = this.son; if (!v) return;
    const kap = $("#canli");
    if (kap.hidden) return;                       // 29 Eki: oda açıkken yalnız veri tazelenir (Detay modu masa sayfaları kullanır)
    if (Detay.aktif()) { Detay.genel(kap, v); this.baslik(v); return; }
    // 23 Eki: grafik tuvali her 4 sn'de yeniden yaratılmaz (günde ~43 bin tuval uzun açık pencerede GPU belleğini şişiriyordu);
    // seri ya da boyut değişmediyse eski tuval yerine konur, değiştiyse çizilir.
    const eski = {};
    kap.querySelectorAll("canvas.grafik").forEach((cv) => { eski[cv.dataset.seri] = cv; });
    // 24 Eki: 4 sn'lik yeniden çizim kaydırılan listeleri en başa atıyordu -> her blok/listenin kaydırma konumu korunur
    const kaydirma = {};
    kap.querySelectorAll(".gb").forEach((b, i) => b.querySelectorAll(".kaydir, .kapanan").forEach((el, j) => { kaydirma[`${i}:${j}`] = el.scrollTop; }));
    kap.innerHTML = this.blok(v.spot, "SPOT", "büyük alım kopyası · Solana", "#1D4ED8")
      + this.blok(v.kaldirac, "KALDIRAÇ", "Hyperliquid · USDC", "#C2410C");
    kap.querySelectorAll(".gb").forEach((b, i) => b.querySelectorAll(".kaydir, .kapanan").forEach((el, j) => {
      if (kaydirma[`${i}:${j}`]) el.scrollTop = kaydirma[`${i}:${j}`];
    }));
    kap.querySelectorAll("canvas.grafik").forEach((cv) => {
      const d = v[cv.dataset.seri];
      const tb = d.seri_taban != null ? d.seri_taban : (d.kasa.yatirilan || 0) - (d.kasa.cekilen || 0);   // 8 Ara: eğri $
      const s = d.seri_tum || d.seri || [], son = s[s.length - 1] || [];
      const imza = `${s.length}:${son[0]}:${son[1]}:${tb}:${cv.clientWidth}x${cv.clientHeight}:${window.devicePixelRatio || 1}`;
      const o = eski[cv.dataset.seri];
      if (o && o.dataset.imza === imza) { cv.replaceWith(o); return; }
      grafik(cv, s, cv.dataset.seri === "spot" ? "#1D4ED8" : "#C2410C", d.seri_birim, tb > 0 ? tb : null);
      cv.dataset.imza = imza;
    });
    this.baslik(v);
  },
  baslik(v) {
    // G5: sekme başlığında kasa durumu
    document.title = `ETRE v2 · S ${yuzde(v.spot.kasa.kar_zarar_pct, 1)} · K ${yuzde(v.kaldirac.kasa.kar_zarar_pct, 1)}`;
    const rs = $("#r-spot"), rk = $("#r-kal");
    rs.textContent = `SPOT · ${v.spot.mod === "gercek" ? "GERÇEK" : "SİM"}`; rs.classList.toggle("gercek", v.spot.mod === "gercek");
    rk.textContent = `KALDIRAÇ · ${v.kaldirac.mod === "gercek" ? "GERÇEK" : "SİM"}`; rk.classList.toggle("gercek", v.kaldirac.mod === "gercek");
  },
};
