# Lab 1 Müdürü (Solana)

Lab 1 kuralları:
- Her saat karne (ikiz + kendi geçmişi + gerçek + replay) + 20 analist değeri -> kurul puanı (0-100) ve karar:
  aday (puan ≥ eşik, çekirdek veri şart: ikiz / gerçek / replay), izle (45-eşik), çıkar (< 45), veri yok.
- Eşik uyarlanır: lab1.hedef_min..hedef_max aday bandı (varsayılan 6..16); eşik 55'in altına inmez.
- Canlı sistem odaya alma kararını kendi kopya kuralıyla verir; Lab 1 odadaki zayıfları ÇIKARMAYI (canlı işlem, onaylı) ve
  kopya kuralı ayarlarını (copy.*) değiştirmeyi önerir. Aday panosu: odada olmayan güçlü adaylar.
- Toplantı: sistem değerlendirmesi (işe yarıyor / zayıf / ters / belirsiz), ağırlık önerileri (lab1.sistem_agirlik), kasa
  defteriyle (Finans) gerçek sonuç karşılaştırması, denetçinin veri sağlığı denetimi.
- Mum arşivi: saatlik GeckoTerminal bütçesi dahilinde replay kapsaması genişletilir (etre/mum.py).

## Öğrenilenler

- 2026-10-16 08:31: (müdür) 16.10 toplantısı: GERÇEK ZARAR FRENİ eklendi (analist.gercek_fren; lab1.fren_*): bizim gerçek kopya sonucumuz 14 günde ≥3 işlem / toplam zarar / ort ≤ −%10 (ya da ≥2 işlem, hiç kazanan yok, ≤ −%15) ise puan ne olursa olsun kadro dosyasına girmez. Eşik altı tolerans (8 puan) yalnız gerçek parada kendini ödeyene. Gerekçe: odadaki 27 kişiden 4'ü (2bYB, HGiY, bigbabba, Harko) −%20 civarı gerçek ortalamayla puanla tutuluyordu.
- 2026-10-16 08:31: (müdür) 16.10 toplantısı: kurul ağırlıkları (lab1.sistem_agirlik) 14 günlük kesitte gerçek kopya sonucuyla sıra korelasyonuna göre: trader'ın kendi geçmişi ters çıktı (S08 −0,36, S09 −0,32, S07 −0,13) → S07 0,5 / S08 0,3 / S09 0,2 / S10 0,3 / S12 0,3 / S02 0,5; S05 gerçek kopya sonucu 3,0; S20 ivme 1,0; S19 gecikme 0,6. 7 günlük ileriye dönük değerlendirme sürüyor; ters çıkan ağırlık toplantıda yeniden ele alınır.
- 2026-10-16 08:31: (müdür) 16.10 toplantısı: stop-loss 7 günde 38 işlemde −1,0 SOL götürdü (trader satışlarının +0,44'ünün iki katı); %30 stop ortalama −%41'de doluyor (memecoin boşluğu). Stop seviyesini kanıtsız değiştirme (stop50 daha kötü ölçülmüştü); lab kolu kanıtı: cl2 (başka trader satınca + satış baskısında çık) ikizden +1,9 puan/işlem önde (n 2040, 3/3 gün) → canlı ayar önerisi, karar patronun (14 Ekim'de reddetmişti).