# Katkı rehberi

Katkın için teşekkürler. Bu proje gerçek parayla çalışabilen bir bot olduğu için birkaç kural diğer projelerden sıkıdır.

## Nasıl başlarım?

1. **Issue aç.** Hata mı buldun, fikrin mi var? Önce bir issue aç. Büyük bir değişikliğe başlamadan önce konuşalım.
2. **Fork et**, kendi bilgisayarında bir dal aç: `git checkout -b duzeltme/kisa-aciklama`.
3. **Simülasyonda çalış.** `settings.json` dosyasında `genel.mod_spot` ve `genel.mod_kaldirac` değerleri `"sim"` olsun.
   Geliştirme sırasında gerçek cüzdan kullanma.
4. **Testleri çalıştır:** `.venv\Scripts\python.exe -X utf8 tests\hepsi.py`. Hepsi geçmeli. Yeni davranış için test ekle.
5. **Pull Request gönder.** Ne değişti, neden değişti ve nasıl test ettin, kısaca yaz.

## Kurallar

- **Gizli veri yok.** `settings.json`, `veri/`, `*.dat`, cüzdan dosyaları, API anahtarları, token'lar ve ekran görüntüsündeki
  anahtar parçaları asla commit edilmez. Yanlışlıkla gönderdiysen anahtarı **hemen iptal edip yenile**: git geçmişinden
  silmek yetmez.
- **Para yoluna dokunan değişiklikler** (`etre2/zincir/`, `etre2/hl/`, `etre2/gercek.py`, `etre2/kasa.py`, Telegram komutları,
  ağ çağrıları) ayrıca ve satır satır incelenir. Bu dosyalarda yeni bir dış adres, yeni bir ağ isteği veya anahtar okuma
  varsa PR açıklamasında açıkça belirt.
- **Yeni bağımlılık** eklemeden önce sor. Bağımlılık azsa, güvenlik yüzeyi de küçük kalır.
- **Strateji değişikliği = kanıt.** Giriş/çıkış kuralını değiştiren ya da yeni cep ekleyen bir PR, kanıtla gelir: lab kolu ya da
  `araclar/ileri_test_*` biçiminde, ölçütleri önceden yazılmış bir test. "Bende kâr etti" tek başına yeterli değil.
- **Kod dili Türkçe.** Değişken, fonksiyon ve yorumlar çevredeki kodla aynı dilde ve aynı yoğunlukta olsun.
  Issue ve PR İngilizce de yazılabilir.

## Ne iş var?

`good first issue` etiketli issue'lara bak. Bazı açık alanlar:

- Linux/macOS desteği (DPAPI yerine işletim sisteminin anahtar zinciri)
- İngilizce arayüz seçeneği
- Yeni lab kolları ve analiz araçları
- Belgeler: kurulum videosu, ekran görüntüleri, SSS

## Davranış

Saygılı ol. Kimseyi gerçek parayla risk almaya zorlama, "kesin kazanç" vaadi verme. Ayrıntı: [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
