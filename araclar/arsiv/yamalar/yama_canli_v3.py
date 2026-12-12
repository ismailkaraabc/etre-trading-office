"""2 Kas: panel Genel blokları muhasebeyle (Telegram kartı ile aynı): kasa $ önce + işlem kârı / SOL fiyat etkisi,
açık: yatırılan · geri alınan · içeride · içerideki K/Z · toplam K/Z · %, kapanan: yatırılan · geri alınan · K/Z · % · süre."""
from pathlib import Path

p = Path("etre2/web/canli.js")
s = p.read_text(encoding="utf-8")
a, b = s.index("  blok(d, ad, alt, rk) {"), s.index("  // sunucu seri_tum'u yalnız değişince gönderir")
YENI = r'''  blok(d, ad, alt, rk) {
    const k = d.kasa, b = d.bugun || {}, spot = d.taraf === "spot", ao = d.acik_ozet || {}, ay = d.ayrim || {}, kp = d.kopya || {};
    const su = d.sol_usd || 0;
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
        : `${sure(a.yas)}${a.liq_uzak != null ? ` · likidasyona %${sayi(a.liq_uzak * 100, 0)}` : ""} · ${E(a.trader)}`;
      const ikAlt = spot && h.ic_kz_pct != null && (h.ic_pay || 1) < 0.999 ? `<small>${pc(h.ic_kz_pct, 0)}</small>` : "";
      const ton = Math.min(1, Math.abs(a.sonuc || 0) / 0.3) * 0.13, rgb = (a.sonuc || 0) >= 0 ? "18,128,63" : "200,50,31";
      return `<div class="tr" style="background:linear-gradient(90deg, rgba(${rgb},${ton.toFixed(3)}), transparent 70%)"><div class="ad"><b>${E(a.sembol || "?")}</b>${yonu(a)}<small title="${alt2.replace(/"/g, "&quot;")}">${alt2}</small></div>`
        + `<div>${usd(v[0])}</div><div>${(v[1] || 0) > 0.005 ? usd(v[1]) : "—"}</div><div>${usd(v[2])}</div>`
        + `<div>${pu(v[3])}${ikAlt}</div><div>${pu(v[4])}</div><div class="yz">${pc(a.sonuc, 0)}</div></div>`;
    }).join("") || `<div class="bos">${spot ? "Açık işlem yok — kurala uyan büyük alım bekleniyor." : "Açık işlem yok."}</div>`;
    const toplam = d.acik.length ? `<div class="tr top"><div class="ad"><b>TOPLAM ${d.acik.length}</b></div><div>${usd(top.y)}</div>`
      + `<div>${usd(top.g)}</div><div>${usd(top.i)}</div><div>${pu(top.ik)}</div><div>${pu(top.kz)}</div><div>${pc(top.y ? top.kz / top.y : 0, 0)}</div></div>` : "";
    const kap = d.kapali.slice(0, 6).map((c) => {
      const geri = spot ? (c.h || {}).geri_usd : (c.maliyet_usd || 0) + (c.pnl_usd || 0);
      return `<div class="tr tek"><div class="ad"><b>${E(c.sembol || "?")}</b>${yonu(c)}`
        + `<small><span class="${nedenSinif(c.neden_kod)}">${E(c.neden)}</span> · ${E(c.trader)}</small></div><div>${usd(c.maliyet_usd)}</div>`
        + `<div>${usd(geri)}</div><div>${pu(c.pnl_usd)}</div><div>${pc(c.sonuc)}</div><div class="ince">${sure(c.sure)}</div></div>`;
    }).join("") || '<div class="bos">Henüz kapanan işlem yok.</div>';
    const ayrim = spot && ay.islem_kari_usd != null
      ? `<span class="kz ayr"><span class="et">işlem kârı</span> ${pu(ay.islem_kari_usd)} <span class="et">(${sayi(ay.islem_kari_sol || 0, 3, true)} SOL) · SOL fiyatı</span> ${pu(ay.sol_etkisi_usd)}${ay.sol_usd_bas ? ` <span class="et">(${usd(ay.sol_usd_bas, false, 0)} → ${usd(su, false, 0)})</span>` : ""}</span>` : "";
    return `<section class="blok genel-blok gb" style="--renk:${rk}">
      <div class="blok-bas"><b>${ad}</b><span class="alt">${alt}</span>${d.durdur ? '<span class="etiket kirmizi">GİRİŞ DURDU</span>' : ""}<span class="mod ${d.mod === "gercek" ? "gercek" : ""}">${d.mod === "gercek" ? "GERÇEK" : "SİM"}</span></div>
      <div class="ic">
        <div class="kasa">
          <div><span class="et">KASA${spot ? ` · ${sayi(k.toplam, 3)} SOL` : " · USDC"}</span><b class="buyuk">${usd(k.toplam_usd)}</b>
            <span class="kz">${pu(ay.degisim_usd || 0)} <span class="et">başlangıçtan (${usd(ay.net_yatirilan_usd)} yatırıldı)</span></span>${ayrim}</div>
          <canvas class="grafik" data-seri="${d.taraf}" title="Kasa getirisi % · başlangıçtan bu yana"></canvas>
        </div>
        <div class="izg dort">
          ${hucre("Nakit", usd(k.nakit * (spot ? su : 1)), spot ? `${sayi(k.nakit, 3)} SOL` : "USDC")}
          ${hucre("İçeride", usd(spot ? ao.deger_usd || 0 : ao.ana_usd || 0), `${d.acik.length} açık işlem`)}
          ${hucre("Bugün", pu(bugunUsd), `${b.acilan || 0} açıldı · ${b.n || 0} kapandı`)}
          ${spot ? hucre("Kural", `≥${usd(kp.min_usd, false, 0)} alım`, `lik ≥${sayi((kp.min_lik || 0) / 1000, 0)}k · işlem %${sayi(kp.kasa_pct || 0, 0)} · tavan %${sayi(kp.tavan_pct || 0, 0)}`)
                 : hucre("Son 24 sa", `${s24.n || 0} kapanış`, s24.n ? `kazanma %${sayi(100 * (s24.w || 0) / s24.n, 0)}` : "—")}
        </div>
        <div class="tb"><div class="tr bas"><div class="ad">AÇIK İŞLEMLER</div><div>yatırılan</div><div>geri alınan</div><div>içeride</div><div title="İçeride kalan payın kâr/zararı">içerideki</div><div>toplam K/Z</div><div>%</div></div></div>
        <div class="kaydir tb">${acik}${toplam}</div>
        <div class="tb kapanan"><div class="tr bas"><div class="ad">SON KAPANAN</div><div>yatırılan</div><div>geri alınan</div><div>K/Z</div><div>%</div><div>süre</div></div>${kap}</div>
      </div></section>`;
  },
'''
s = s[:a] + YENI + s[b:]
s = s.replace('kap.innerHTML = this.blok(v.spot, "SPOT", "meme token · Solana", "#0E9F7E")\n      + this.blok(v.kaldirac, "KALDIRAÇ", "Hyperliquid perps", "#6C47DA");',
              'kap.innerHTML = this.blok(v.spot, "SPOT", "büyük alım kopyası · Solana", "#0E9F7E")\n      + this.blok(v.kaldirac, "KALDIRAÇ", "Hyperliquid · USDC", "#6C47DA");')
s = s.replace("// Sol ekran (1 · Genel): SPOT ve KALDIRAÇ blokları", "// Sol ekran (1 · Genel; 2 Kas muhasebe sütunları): SPOT ve KALDIRAÇ blokları")
p.write_text(s, encoding="utf-8")
print("ok")
