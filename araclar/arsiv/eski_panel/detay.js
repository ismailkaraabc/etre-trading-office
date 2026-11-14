// 29 Eki (kullanıcı): DETAY modu — ofis yok, pencere tam ekran, her ekran geniş ve ayrıntılı (D tuşu / üstteki düğme).
// Genel: spot ve kaldıraç yan yana; Spot (2) / Kaldıraç (3): o tarafın tam detayı + oda kartları; diğer odalar çok sütunlu.
// Veri: /api/durum (canlı) + /api/detay (kasa dönemi istatistikleri, 10 sn önbellekli).
"use strict";
function detayAcik() { try { return localStorage.getItem("etre_detay") === "1"; } catch { return false; } }
const Detay = {
  veri: null, veriTs: 0,
  aktif() { return document.body.classList.contains("detay"); },
  async veriAl(zorla = false) {
    if (!zorla && this.veri && Date.now() - this.veriTs < 10000) return this.veri;
    try { this.veri = await API.al("/api/detay"); this.veriTs = Date.now(); } catch { /* eldeki kalır */ }
    return this.veri;
  },
  // tek tarafın detay bloğu. d = /api/durum[taraf], det = /api/detay[taraf]
  blok(d, det, ad, alt, rk, tek = false) {
    const k = d.kasa, spot = d.taraf === "spot", su = d.sol_usd || 0, ao = d.acik_ozet || {}, b = d.bugun || {};
    det = det || {};
    const pc = (v, dd = 1) => `<span class="${renk(v)}">${yuzde(v, dd)}</span>`;
    const pu = (v) => `<span class="${renk(v)}">${usd(v, true)}</span>`;
    const kzUsd = spot ? (k.kar_zarar || 0) * su : (k.kar_zarar || 0);
    const gun = det.gunluk || [], g7 = gun.slice(-7);
    const g7pnl = g7.reduce((t, x) => t + x.pnl, 0), g7n = g7.reduce((t, x) => t + x.n, 0);
    const kpi = (et, deger, altm, ipucu) => `<div class="k" title="${E(ipucu || "")}"><span class="et">${et}</span><b>${deger}</b>${altm ? `<small>${altm}</small>` : ""}</div>`;
    const ii = det.en_iyi, kk = det.en_kotu;
    const kpiler = [
      kpi("Kasa", usd(k.toplam_usd), spot ? `${sayi(k.toplam, 4)} SOL` : `≈ ${sayi(k.toplam, 3)} SOL`),
      kpi("Başlangıçtan", pc(k.kar_zarar_pct, 2), pu(kzUsd)),
      kpi("Nakit", usd(k.nakit * (spot ? su : 1)), spot ? `serbest ${sayi(k.serbest, 2)} SOL` : "serbest teminat"),
      kpi(spot ? "Açık değer" : "Açık teminat", usd(spot ? (k.acik_deger || 0) * su : ao.ana_usd), `${d.acik.length} işlem`),
      kpi("Açık K/Z", pu(ao.pnl_usd || 0), ao.ana_usd ? pc(ao.pnl_usd / ao.ana_usd) : "gerçekleşmemiş"),
      kpi("Bugün", pu((b.pnl || 0) * (spot ? su : 1)), `${b.acilan || 0} açıldı · ${b.n || 0} kapandı`),
      kpi("Son 7 gün", pu(g7pnl), `${g7n} işlem kapandı`),
      kpi("Dönem gerçekleşen", pu(det.pnl_usd || 0), `${det.n || 0} işlem · ${det.bas ? tarih(det.bas) + "'den" : ""}`, "Kasa döneminin başından beri kapanan işlemlerin toplam kâr/zararı"),
      kpi("Kazanma oranı", det.n ? `%${sayi(100 * det.kazanan / det.n, 0)}` : "—", `${det.kazanan || 0} kazanan / ${(det.n || 0) - (det.kazanan || 0)} kaybeden`),
      kpi("Ort. sonuç", det.ort != null ? pc(det.ort) : "—", det.medyan != null ? `medyan ${yuzde(det.medyan, 1)}` : ""),
      kpi("Ort. kazanç", det.ort_kazanc != null ? pc(det.ort_kazanc) : "—", `toplam ${usd(det.kazanc_usd || 0)}`),
      kpi("Ort. kayıp", det.ort_kayip != null ? pc(det.ort_kayip) : "—", `toplam ${usd(-(det.kayip_usd || 0))}`),
      kpi("Kâr faktörü", det.pf != null ? sayi(det.pf, 2) : "—", "kazanç $ / kayıp $", "1'in üstü: kazançlar kayıplardan büyük"),
      kpi("En iyi işlem", ii ? pu(ii.pnl_usd) : "—", ii ? `${E(ii.sembol)} · ${yuzde(ii.sonuc, 0)}` : ""),
      kpi("En kötü işlem", kk ? pu(kk.pnl_usd) : "—", kk ? `${E(kk.sembol)} · ${yuzde(kk.sonuc, 0)}` : ""),
      kpi("Ort. süre", det.ort_sure != null ? sure(det.ort_sure) : "—", "açılıştan kapanışa"),
      kpi("En büyük düşüş", det.maks_dusus != null ? pc(det.maks_dusus) : "—", "kasa zirvesinden", "Kasa serisinde zirveden en derin iniş"),
      kpi("Yatırılan", usd(spot ? k.yatirilan * su : k.yatirilan), spot ? `${sayi(k.yatirilan, 2)} SOL` : "dolar"),
      kpi("İşlem başı", usd(k.islem_usd), "yeni işlem tutarı"),
      kpi("Oda", `${d.oda.n}+${d.oda.deneme}/${d.oda.max}`, `aday ${d.oda.aday} · izlenen ${d.oda.izlenen}`),
    ].join("");
    const etk = (a) => (a.deneme ? '<em class="e-d">D</em>' : "") + (a.ana_para ? '<em class="e-a">AP</em>' : "");
    const yon = (a) => (!spot && a.yon ? ` <em class="e-${a.yon === "long" ? "l" : "s"}">${a.yon === "long" ? "L" : "S"}${a.kaldirac ? sayi(a.kaldirac, 0) + "x" : ""}</em>` : "");
    const trd = (a) => `<a href="#" data-trader="${a.tid}">${E(a.trader)}</a>`;
    const fd = (a) => (a.fiyat_deg == null ? "—" : `<span class="${renk(a.fiyat_deg * (a.yon === "short" ? -1 : 1))}">${yuzde(a.fiyat_deg, 1)}</span>`);
    const acikBas = spot
      ? "<th class='l'>Token · trader</th><th>Ana para</th><th>Değer</th><th>K/Z $</th><th>Sonuç %</th><th>Fiyat %</th><th>Şimdi</th><th>Zirve</th><th>Dip</th><th>Satılan</th><th>Süre</th>"
      : "<th class='l'>Coin · trader</th><th>Teminat</th><th>Büyüklük</th><th>K/Z $</th><th title='Teminata göre'>Teminat %</th><th>Fiyat %</th><th>Giriş</th><th>Son</th><th>Likidasyon</th><th>Liq uzak.</th><th>Süre</th>";
    const acik = d.acik.map((a) => {
      const ton = Math.min(1, Math.abs(a.sonuc || 0) / 0.3) * 0.12, rgb = (a.sonuc || 0) >= 0 ? "18,128,63" : "200,50,31";
      const ad_ = `<td class="l" style="background:linear-gradient(90deg, rgba(${rgb},${ton.toFixed(3)}), transparent)"><b>${E(a.sembol || "?")}</b>${yon(a)}${etk(a)}${disLinkler(a, spot)}<small>${trd(a)}</small></td>`;
      return spot
        ? `<tr>${ad_}<td>${usd(a.maliyet_usd)}</td><td>${usd(a.deger_usd)}</td><td>${pu(a.pnl_usd)}</td><td>${pc(a.sonuc)}</td><td>${fd(a)}</td>`
          + `<td>${sayi(a.x || 1, 2)}x</td><td>${sayi(a.zirve || 1, 2)}x</td><td>${sayi(a.dip || 1, 2)}x</td><td>${a.gelen_usd > 0.005 ? usd(a.gelen_usd) : "—"}</td><td>${sure(a.yas)}</td></tr>`
        : `<tr>${ad_}<td>${usd(a.teminat)}</td><td>${usd(a.notional)}</td><td>${pu(a.pnl_usd)}</td><td>${pc(a.sonuc)}</td><td>${fd(a)}</td>`
          + `<td>${fiyatK(a.giris)}</td><td>${fiyatK(a.son)}</td><td>${fiyatK(a.likidasyon)}</td>`
          + `<td class="${a.liq_uzak != null && a.liq_uzak < 0.1 ? "eksi" : ""}">${a.liq_uzak != null ? "%" + sayi(a.liq_uzak * 100, 1) : "—"}</td><td>${sure(a.yas)}</td></tr>`;
    }).join("");
    const acikTop = d.acik.length ? `<tr class="top"><td class="l"><b>TOPLAM ${d.acik.length}</b></td><td>${usd(ao.ana_usd)}</td><td>${usd(ao.deger_usd)}</td><td>${pu(ao.pnl_usd)}</td>`
      + `<td>${pc(ao.ana_usd ? ao.pnl_usd / ao.ana_usd : 0)}</td><td colspan="6"></td></tr>` : "";
    const kapali = (det.son || d.kapali).map((c) => `<tr><td class="l"><b>${E(c.sembol || "?")}</b>${yon(c)}${c.deneme ? '<em class="e-d">D</em>' : ""}${disLinkler(c, spot)}<small>${trd(c)}</small></td>`
      + `<td>${usd(c.maliyet_usd)}</td><td>${pu(c.pnl_usd)}</td><td>${pc(c.sonuc)}</td><td class="l"><span class="${nedenSinif(c.neden_kod || c.neden)}">${E(cikisTr(c.neden))}</span></td>`
      + `<td>${sure(c.sure)}</td><td>${c.acilis ? tarih(c.acilis) : "—"}</td><td>${tarih(c.ts)}</td></tr>`).join("");
    const cubuk = (v, maks) => `<span class="dt-cb"><i class="${v >= 0 ? "a" : "e"}" style="width:${Math.min(100, maks ? Math.abs(v) / maks * 100 : 0).toFixed(1)}%"></i></span>`;
    const nmaks = Math.max(1e-9, ...(det.neden || []).map((x) => Math.abs(x.pnl)));
    const nedenler = (det.neden || []).map((x) => `<tr><td class="l">${E(cikisTr(x.ad))}</td><td>${x.n}</td><td>%${sayi(100 * x.w / x.n, 0)}</td><td>${pc(x.ort)}</td>`
      + `<td>${pu(x.pnl)}</td><td class="l">${cubuk(x.pnl, nmaks)}</td></tr>`).join("");
    const tmaks = Math.max(1e-9, ...(det.trader || []).map((x) => Math.abs(x.pnl)));
    const traderler = (det.trader || []).map((x) => `<tr><td class="l"><a href="#" data-trader="${x.id}">${E(x.ad)}</a></td><td>${x.n}</td><td>%${sayi(100 * x.w / x.n, 0)}</td>`
      + `<td>${pc(x.ort)}</td><td>${pu(x.pnl)}</td><td class="l">${cubuk(x.pnl, tmaks)}</td></tr>`).join("");
    const tablo = (bas, govde, bos, sinif = "") => `<div class="dt-tk ${sinif}"><table class="dt-tab"><thead><tr>${bas}</tr></thead><tbody>${govde || `<tr><td class="l bos" colspan="12">${bos}</td></tr>`}</tbody></table></div>`;
    const t = d.taraf;
    return `<section class="blok dt${tek ? " tek" : ""}" style="--renk:${rk}">
      <div class="blok-bas"><b>${ad}</b><span class="alt">${alt}</span>${d.durdur ? '<span class="etiket kirmizi">GİRİŞ DURDU</span>' : ""}<span class="mod ${d.mod === "gercek" ? "gercek" : ""}">${d.mod === "gercek" ? "GERÇEK" : "SİM"}</span></div>
      <div class="ic">
        <div class="dt-ust">
          <div class="dt-kasa"><span class="et">KASA · başlangıçtan bu yana</span><b>${usd(k.toplam_usd)}</b><span>${pc(k.kar_zarar_pct, 2)} · ${pu(kzUsd)}</span></div>
          <canvas class="grafik dt-g" data-k="kasa-${t}" data-seri="${t}" title="Kasa getirisi % · fareyle gezin"></canvas>
        </div>
        <div class="dt-kpi">${kpiler}</div>
        <div class="dt-cift">
          <div><h3 class="bas">GÜNLÜK GERÇEKLEŞEN K/Z <span>son 14 gün · kapanan işlemler</span></h3><canvas class="dt-c" data-k="gun-${t}"></canvas></div>
          <div><h3 class="bas">SONUÇ DAĞILIMI <span>kapanan işlem sayısı · sonuç %</span></h3><canvas class="dt-c" data-k="kova-${t}"></canvas></div>
          <div><h3 class="bas">SAATLİK K/Z DAĞILIMI <span>günün saatlerine göre performans (00–23)</span></h3><canvas class="dt-c" data-k="saat-${t}"></canvas></div>
        </div>
        <h3 class="bas">AÇIK İŞLEMLER <span>${d.acik.length} işlem</span></h3>
        ${tablo(acikBas, acik + acikTop, "Açık işlem yok — odadaki trader’ların ilk alımı bekleniyor.", "acik")}
        <div class="dt-cift">
          <div><h3 class="bas">ÇIKIŞ NEDENLERİ <span>dönem</span></h3>${tablo("<th class='l'>Neden</th><th>n</th><th>Kazanma</th><th>Ort %</th><th>K/Z $</th><th class='l'></th>", nedenler, "Henüz kapanan işlem yok.", "kisa")}</div>
          <div><h3 class="bas">TRADER KATKISI <span>dönem · K/Z'ye göre</span></h3>${tablo("<th class='l'>Trader</th><th>n</th><th>Kazanma</th><th>Ort %</th><th>K/Z $</th><th class='l'></th>", traderler, "Henüz kapanan işlem yok.", "kisa")}</div>
        </div>
        <h3 class="bas">KAPANAN İŞLEMLER <span>son ${(det.son || d.kapali).length}</span></h3>
        ${tablo(`<th class='l'>${spot ? "Token" : "Coin"} · trader</th><th>${spot ? "Ana para" : "Teminat"}</th><th>K/Z $</th><th>Sonuç %</th><th class='l'>Neden</th><th>Süre</th><th>Açılış</th><th>Kapanış</th>`, kapali, "Henüz kapanan işlem yok.", "kapali")}
      </div></section>`;
  },
  // tuvalleri çiz; aynı veri ve boyuttaki eski tuval yeniden kullanılır (GPU belleği şişmesin)
  cizimler(kap, eski) {
    const v = Canli.son, det = this.veri || {};
    if (!v) return;
    kap.querySelectorAll("canvas[data-k]").forEach((cv) => {
      const [tur, t] = cv.dataset.k.split("-"), d = v[t], dt = det[t] || {};
      let imza, ciz;
      if (tur === "kasa") {
        const tb = (d.kasa.yatirilan || 0) - (d.kasa.cekilen || 0), s = d.seri_tum || [], son = s[s.length - 1] || [];
        imza = `${s.length}:${son[0]}:${son[1]}:${tb}`;
        ciz = () => grafik(cv, s, t === "spot" ? "#0E9F7E" : "#6C47DA", d.seri_birim, tb > 0 ? tb : null);
      } else if (tur === "gun") {
        const g = (dt.gunluk || []).map((x) => { const z = new Date(x.gun + "T12:00:00"); return { et: `${z.getDate()} ${AY_KISA[z.getMonth()]}`, v: x.pnl, alt: `${x.n} işlem${x.n ? ` · kazanma %${sayi(100 * x.w / x.n, 0)}` : ""}` }; });
        imza = JSON.stringify(g);
        ciz = () => cubukGrafik(cv, g, { kisa: (x) => (Math.abs(x) >= 100 ? (x > 0 ? "+" : "−") + Math.round(Math.abs(x)) : usd(x, true)) });
      } else if (tur === "saat") {
        const st = (dt.saatlik || []).map((x) => ({ et: x.saat, v: x.pnl, alt: `${x.n} işlem (${x.w} kazanan)` }));
        imza = JSON.stringify(st);
        ciz = () => cubukGrafik(cv, st, { kisa: (x) => (Math.abs(x) >= 100 ? (x > 0 ? "+" : "−") + Math.round(Math.abs(x)) : usd(x, true)) });
      } else {
        const kv = dt.kova || { sinir: [], n: [] }, sn = kv.sinir, p = (x) => `${x > 0 ? "+" : x < 0 ? "−" : ""}${Math.abs(Math.round(x * 100))}`;
        const g = kv.n.map((n, i) => ({ et: i === 0 ? `<${p(sn[0])}` : i === sn.length ? `≥${p(sn[sn.length - 1])}` : `${p(sn[i - 1])}…${p(sn[i])}`,
          v: n, renk: i === 0 || (i < sn.length && sn[i] <= 0) ? "#C8321F" : "#12803F",
          alt: i === 0 ? `sonuç < %${p(sn[0])}` : i === sn.length ? `sonuç ≥ %${p(sn[sn.length - 1])}` : `%${p(sn[i - 1])} ile %${p(sn[i])} arası` }));
        imza = JSON.stringify(g);
        ciz = () => cubukGrafik(cv, g, { fmt: (x) => `${x} işlem`, kisa: (x) => String(x) });
      }
      imza += `:${cv.clientWidth}x${cv.clientHeight}:${window.devicePixelRatio || 1}`;
      const o = eski && eski[cv.dataset.k];
      if (o && o.dataset.imza === imza) { cv.replaceWith(o); return; }
      ciz(); cv.dataset.imza = imza;
    });
  },
  // hedefe HTML yaz: kaydırmalar korunur, tuvaller yeniden kullanılır
  yaz(kap, html) {
    const eski = {};
    kap.querySelectorAll("canvas[data-k]").forEach((cv) => { eski[cv.dataset.k] = cv; });
    const kay = [...kap.querySelectorAll(".dt-tk")].map((el) => el.scrollTop), sc = $("#sol").scrollTop;
    kap.innerHTML = html;
    kap.querySelectorAll(".dt-tk").forEach((el, i) => { if (kay[i]) el.scrollTop = kay[i]; });
    $("#sol").scrollTop = sc;
    this.cizimler(kap, eski);
  },
  genel(kap, v) {
    const det = this.veri || {};
    this.yaz(kap, `<div class="dt-genel">${this.blok(v.spot, det.spot, "SPOT", "meme token · Solana", "#0E9F7E")}`
      + `${this.blok(v.kaldirac, det.kaldirac,"KALDIRAÇ", "Hyperliquid perps", "#6C47DA")}</div>`);
  },
};
