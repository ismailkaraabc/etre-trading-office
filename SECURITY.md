# Güvenlik

## Açık bildirimi

Bir güvenlik açığı bulduysan (anahtar sızıntısı, yetkisiz Telegram komutu, para çekme yolunda hata vb.) **herkese açık
issue açma.** GitHub'daki **Security → Report a vulnerability** ile özel olarak bildir ya da
[𝕏 @yavruetre_tr](https://x.com/yavruetre_tr) üzerinden DM at.

## Kullanıcı için öneriler

- Botun gerçek parası **ayrı ve sınırlı bir cüzdanda** dursun; ana cüzdanını asla bağlama.
- Cüzdan anahtarları `veri/cuzdan/*.dat` içinde Windows DPAPI ile şifrelidir. Bu klasörü kimseyle paylaşma, buluta yedekleme.
- `settings.json` içindeki API anahtarları düz metindir. Bu dosyayı paylaşma; ekran görüntüsü alırken Ayarlar ekranını
  gösterme.
- `telegram.yonetici` listesine kendi Telegram kullanıcı numaranı ekle. Liste boşken `/ayar` `/cek` `/devam` komutlarını,
  iki taraf da simülasyondayken sohbetteki herkes kullanabilir; gerçek modda liste zorunludur. Anahtarlar ve gerçek-para modu
  Telegram'dan hiç değiştirilemez.
- Panel yalnız `127.0.0.1` üzerinden dinler. İnternete açma (port yönlendirme, tünel vb.).
- Başkasının değiştirdiği kodu ilk kez **simülasyonda** çalıştır.
