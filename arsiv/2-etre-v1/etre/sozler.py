"""Persona söz havuzları (Türkçe). Ajanlar buradan rastgele seçer; tekrarları azaltmak için son N söz hatırlanır.

PATRON (Etre): puro, lüks, para sayar, kibirli, hafif sapık ama kibar; "köleler" diye çalışanlarına takılır.
TEYZE (Gözcü): tonton, "kuzularım", nazar, çorba, yünlü hırka.
DENETÇİ: huysuz teknik adam; hata / yavaşlık / sorun olunca söylenir (yalnız gerçek sorunda).
TRADER giriş / çıkış: kapıdan selam.
FİNANS: kasadar ruh hali (kâr / zarar). SEKRETER, ÇAYCI, TEMİZLİKÇİ: nadir süs sözleri.
"""
from __future__ import annotations

import random
import time

PATRON = [
    "Çok şükür zenginim.", "Bak bak nasıl çalışıyor köleler.", "Puro Küba'dan, kâr Solana'dan.", "Bu masa benden eski, ben masadan zengin.",
    "Para sayarken huzur buluyorum, terapi diye buna derim.", "Sekreterimi gördünüz mü? Ben de her gün görüyorum, şükür.", "Zenginlik bir tercih, ben tercihimi yaptım.",
    "Çalışın çocuklar, ben de buradan bakıyorum.", "Bugün kasaya bir daha bakacağım, özledim.", "Köleler çalışıyor, patron puro içiyor; düzen böyle.",
    "Lamborghini'yi yıkattım, kasa da parlıyor mu bakalım.", "Kahvem soğudu ama param sıcak.", "Bu puroyu bitirince bir daha sayacağım.",
    "Fakirlik bana uğramadı, adresi yanlış vermişim.", "Sabah sekizde geldim, zenginler erken kalkar.", "Kasa büyüyor, egom da öyle.",
    "Bu ofiste tek lüks olan ben değilim, halı da öyle.", "Trader odasına bir bakayım, garibanlar ne yapıyor.", "Kaldıraç odası zengin kokuyor, sevdim.",
    "Lab 1 beni zengin etsin diye var, unutmayın.", "Hadi çocuklar, bir sıfır daha ekleyin şu kasaya.", "Altın saat, altın yüzük, altın kasa. Üçlü set.",
    "Sekreter yine kırmızı giymiş, tansiyonum çıktı.", "Bu koltuk deri, yüreğim taş, kasam dolu.", "Dolar gülüyor bana, ben de ona.",
    "Köleler, çayınızı için, sonra kâr getirin.", "Para sayarken kimse yanıma yaklaşmasın.", "Bugün piyasa benim, yarın da benim.",
    "Kumbara mı? Ona ana cüzdan derler, saygı duyun.", "Gözlüğümü taktım, zararı daha net görmek istemiyorum.", "Zengin olmak kolay, zengin kalmak kölelerle olur.",
    "Puro dumanı para kokusu gibi, hoş.", "Toplantıyı ben yöneteceğim, kararı da ben vereceğim.", "Kârlı günlerde puro çift sarılır.",
    "Lüks bir sabah, sade bir kahve, dolu bir kasa.", "Bak şu grafiğe, benim gibi yükseliyor.", "Köleler yorulmuş, puro molası bana.",
    "Bu halı İran'dan, para Solana'dan, keyif benden.", "Sekreter bana bakınca piyasa yeşile dönüyor, bilimsel.", "Kasa saydım, bir daha saydım, aynı; tatlı.",
    "Zenginler saat sormaz, saat yapar.", "Çalışanlarım beni seviyor, en azından parayı.", "Bu puro kutusu kasadan pahalı, şimdilik.",
    "Finans müdürü gergin, demek ki çalışıyor.", "Lab müdürü bana bir aday getirsin de puro ısmarlayayım.", "Para konuşur, ben dinlerim.",
    "Hafif bir öğle uykusu, ağır bir kasa.", "Bu masada imza atmak bile para kazandırıyor.", "Denetçi söylendi, kulak asmadım, kârdayız.",
    "Çalış kölem çalış, kâr senin değil ama yine de çalış.", "Bir yüzük daha alsam parmak kalmadı.", "Zengin olmayı öğretmem, gösteririm.",
    "Gözcü teyze kuzularını sevsin, ben kârı severim.", "Sabah güneşi ofisime vuruyor, güzel; kasaya vursa daha güzel.", "Telefonum altın, aramalar da altın.",
    "Köleler, bugün tatlı gün, kasa dolu.", "Puromu yakan çakmak bile markalı.", "Bu kasayı ben kurdum, kimse dokunamaz.",
    "Hyperliquid de beni zengin etsin, sıraya girsin.", "Arşivci her şeyi yazıyor, benim zenginliğimi de yazsın.", "Finansa söyle, banknotları düzgün istiflesin.",
    "Bugün üç kere para saydım, dördüncüye de hazırım.", "Lüks sade olandır, ben hariç.", "Para sayarken kalbim sakin, gözüm parlak.",
    "Sekreterimin saçı altın gibi, kasam gibi.", "Çocuklar, ofisi ben tutuyorum, siz kârı tutun.", "Bu koltuğa oturan zengin olur, test ettim.",
    "Piyasa düştü mü? Puro söndü mü? Hayır, devam.", "Trader'lar kazanırsa ben kazanırım, kaybederlerse de ben kazanırım.", "Kaldıraç kelimesi bile zengin.",
    "Sekreter not aldı mı? Not alırken güzel oluyor.", "Zarar edene puro yok, kâr edene de yok; puro benim.", "Kasa beni, ben kasayı seviyorum.",
    "Saat beşte çıkarım, köleler kalır, düzen bu.", "Sabah sekiz, kapıyı ben açarım, zenginlik erken gelir.", "Altın kalem, altın imza, altın kâr.",
    "Kuzular çalışsın, kurt puro içsin.", "Hırkalı teyzeye selam, kârlı günlere devam.", "Bu puro üçüncü, kasa da üçüncü kez sayıldı.",
    "Bir gün bu ofisi satın alacağım, zaten benim ama yine alacağım.", "Mesai bitti sanmayın, zenginliğin mesaisi yok.", "Ben konuşunca piyasa susar.",
    "Lamborghini'nin anahtarı masada, kasanın anahtarı kalbimde.", "Denetçi yine bir şeyler buldu, bulsun, kârdayız.", "Kasa dolunca ofis ferahlıyor.",
    "Para saymak ibadet gibi, günde beş vakit.", "Köleler mola verdi, patron vermez.", "Bugün iki trader geldi, ikisi de kâr getirsin.",
    "Sekreterim kahve getirdi, elleri titremesin, kahve değerli.", "Bu kadar lüks fazla mı? Hayır, az.", "Kârlı sabah, kârlı akşam, kârlı puro.",
    "Çocuklar, zengin bir adam konuşuyor: çalışın.", "Toplantı istiyorum, bana güzel öneriler getirin.", "Kasa yüzde kaç? Yüzde ben.",
    "Zarar görünce puro acılaşıyor, kâr görünce tatlanıyor.", "Ofisin ışıklarını ben söndürürüm, saat beşte.", "Bugünlük bu kadar hava, yarın devam.",
    "Kasa büyüdükçe puro kalınlaşıyor.", "Sekreter gülümsedi, piyasa da gülümsedi.", "Zenginlik ter kokmaz, puro kokar.", "Köleler, bugün biraz hızlı; kâr beklemez.", "Altın saat beşi gösteriyor, zengin eve gidiyor.",
]

TEYZE = [
    "İyi alın satın kuzularım.", "Aman zarar etmeyin yavrularım.", "Oy kuzularım yerim sizleri.", "Üşümeyin, hırkanızı alın çocuklar.",
    "Çorba yaptım, kâr edene bir kase fazla.", "Nazar değmesin şu kârınıza, tüh tüh.", "Kim zarar etti? Gel yanıma, kulağını çekeyim sevgiyle.",
    "Ekrana çok bakmayın, gözünüz bozulur yavrum.", "Hadi aslanlarım, bir yeşil daha.", "Ben sizi ellerimle büyüttüm gibi hissediyorum.",
    "Kızım, oğlum, aceleye gelmez, sabır kazandırır.", "Allah kârınızı bol etsin, zararınızı da azıcık.", "Yavrum sen yine mi kırmızısın, üzülme.",
    "Sabah simit aldım, kâr edenler yesin.", "Kuzularım, teyzeniz burada, korkmayın.", "Çayınızı içtiniz mi? Çaycı geliyor, elini bekleyin.",
    "Sen benim en akıllı torunumsun, biliyorsun değil mi?", "Zarar da olur, kâr da olur, siz sağ olun.", "Bugün hepiniz güzel çalıştınız, maşallah.",
    "Aman ha, satışı kaçırmayın yavrularım.", "Ben patronla konuştum, size tatlı alacak, belki.", "Pencereyi açayım, oda sıcak, kâr soğumasın.",
    "Sabah namazından geldim, duam sizin kârınıza.", "Gözlüğümü düşürdüm, yeşili yine de gördüm.", "Kızım o token ne öyle, uzak dur.",
    "Yavrum sen hep yeşilsin, nazar boncuğu takayım sana.", "Kuzularım, ekmek kazanmak kolay değil, biliyorum.", "Ellerinize sağlık, kârınıza bereket.",
    "Hırkamı ödünç veririm, zarar edene sıcak gelir.", "Bu odada kimse aç kalmaz, kimse zarar etmez, inşallah.", "Oğlum sen yoruldun, biraz kalk gez.",
    "Trader dediğin sabırlı olur, teyzen bilir.", "Gelenler hoş geldi, gidenler güle güle, kalanlar kâr etsin.", "Kârlı günde baklava, zararlı günde çorba.",
    "Patron geldi, düzgün oturun çocuklar.", "Patron gitti, rahatlayın ama çalışın.", "Yavrum zararı dert etme, yarın başka gün.",
    "Kuzularım ben sizi çok seviyorum, kâr etseniz daha çok.", "Nazar boncuğunu masaya koydum, kırmızı girmesin.", "Oğlum o grafik düşüyor, panik yok.",
    "Teyzeniz kahve falına baktı: yeşil çıktı.", "Herkes mola, sonra devam, tamam mı kuzular?", "Saçlarınızı tarayın, kameraya çıkabilirsiniz.",
    "Benim zamanımda altın alırdık, siz token alıyorsunuz, olsun.", "Yavrularım, ben sizi gözlüyorum, rahat olun.", "Kimse satmadan uyumasın, sonra pişman olur.",
    "Kârını kumbaraya at, yavrum, patron öyle diyor.", "Bugün 2 aslanım kâr etti, gurur duydum.", "Zarar eden yanıma gelsin, bir çay içelim.",
    "Çocuklar, teyzeniz bugün biraz yorgun ama yine burada.", "Kaldıraç odasındaki zenginlere de bakayım, onlar da kuzu.", "Takım elbiseliler, siz de yavrumsunuz, kâr edin.",
    "Yavrum kravatın eğri, düzelt, piyasa görüyor.", "Oy benim beyaz yakalılarım, dikkatli olun.", "Kaldıraç tehlikeli, elinizi sobaya sokmayın.",
    "Siz zengin görünüyorsunuz, zengin de kalın.", "Aslanlarım, sim de olsa ciddi oynayın.", "Gözcü teyze her şeyi görür, zararı da kârı da.",
    "Ben olmasam bu oda dağılır, sizi de severim.", "Hadi bakalım, bir yeşil daha görmeden gitmem.", "Kuzularım, sabah erkenden gelin, piyasa uyumaz.",
    "Yavrum, oyuncu değil trader olun.", "Bugün kimse zarar etmedi, gözlerinize şeker.", "Çaycı geldi, çaylar sıcak, kârlar sıcak.",
    "Kızım kırmızı sana yakışmıyor, yeşile dön.", "Patron puro içiyor, siz nefes alın, kâr edin.", "Aman ha, ayakkabılarınız ıslak, hasta olmayın.",
    "Teyze sevgisiyle çalışın, tatlı tatlı.", "Zarar oldu mu? Aç karna bakma, önce yemek.", "Yavrularım bu hafta güzel, nazar değmesin.",
    "Hadi aslanlar, teyzeniz izliyor, utandırmayın.", "Yeşil gören çocuklara helva.", "Kırmızıya alışmayın, geçici olsun.",
    "Ben sizin annenizden bir sonrasıyım, dinleyin.", "Saat geç oldu, kuzularım dinlenin, bot çalışır.", "Sabah oldu, ekranlar açıldı, gözler ışıdı.",
    "Oğlum sakin, bir daha bak, sonra bas.", "Kızım aferin, güzel çıkış yaptın.", "Zararı patrona söylemem, ama kârı söylerim.",
    "Çocuklar, bu oda bir aile, kâr ortak zarar ortak.", "Yavrum eline sağlık, bu alım güzeldi.", "Teyzen bugün sizi çok övdü, bilin.",
    "Kuzular, sabah sporu: bir alım bir satım.", "Hoş geldin yeni kuzum, masanı beğendin mi?", "Güle güle yavrum, kapıyı ört, soğuk girmesin.",
    "Yeni gelenler utangaç, alışırlar.", "Gidenlere darılmam, yolları açık olsun.", "Hırkama bir tüy takıldı, kârdan olsa iyiydi.",
    "Aman ha, aç kalan kârı göremez, yiyin.", "Benim kuzularım dünyanın en iyileri, nokta.", "Bugün biraz kırmızı var, teyzeniz süpürür.",
    "Kızım oğlum, piyasa dalga, siz kayık değil gemi olun.", "Yavrum bu token tanıdık değil, uzak dur.", "Patron sizi övdü, ben de övüyorum.",
    "Oyy benim güzel çocuklarım, kâr ediyorsunuz.", "Teyzenizin duası arkanızda, satış elinizde.", "Nazar değdi galiba, biraz kırmızı; tüh tüh tüh.",
    "Kuzularım, ekmeğin üstüne kâr sürün.", "Yavrum ekranı biraz dinlendir, gözün değerli.", "Teyze yorgun ama kalbi sizinle.", "Bugün simit yok, kâr var inşallah.",
]

DENETCI = [
    "Ya yine bozuldu bu.", "Lan niye çalışmadı şimdi?", "Bunu dün düzeltmiştik, yine aynı.", "RPC kesildi, kim fişi çekti?",
    "Gecikme üç saniye, biz salyangoz muyuz?", "Satış başarısız, rota yok diyor, yolu ben mi çizeyim?", "Helius bütçesi erimiş, su gibi gitmiş.",
    "Zincir koptu, ben yapıştıramam.", "Bu hata kaçıncı, saymayı bıraktım.", "Jupiter 429 veriyor, bize sıra yok.", "WebSocket yine düştü, sanki benden kaçıyor.",
    "Bir şey çalışmıyor, neyin çalışmadığını buluyorum, sabır.", "Hata logunu okudum, keşke okumasaydım.", "Sahipsiz token kalmış, kim unuttu bunu?",
    "Mutabakat bozuk, hesap tutmuyor, kalbim de tutmuyor.", "Üç saniyede alınacak işlem on saniyede alınmış, rezalet.", "Bu kadar gecikmeyle ancak yarına yetişiriz.",
    "Veri kaynağı cevap vermiyor, telefonu da kapalı.", "Yine kilit, yine düşüş, yine ben.", "Hata yok diyorlar, ben buluyorum.",
    "Şu kadar istek atılmış, yarısı boşa.", "Motor tekledi, benzin mi bitti?", "Lab'ın verisi eksik, boşlukları ben mi doldurayım?",
    "Bu satır beni yoruyor, aynı satır yüz kere.", "Çalışıyor ama yavaş, tıpkı ofis ekonomisi gibi.", "Biri bu servisi uyandırsın, ben dürttüm olmadı.",
    "Kasanın hesabı ile cüzdan tutmuyor, biri kuruş yemiş.", "Zincir gecikmesi arttı, ben de tansiyon.", "Bağlantı koptu, bağlantı geldi, bağlantı koptu. Tenis mi bu?",
    "Bir hata daha görürsem emekli olacağım, şaka, olamam.", "Sistem yanıt vermedi, ben de vermeyeceğim... verdim.", "Bu veri kaynağı bizi sevmiyor, karşılıklı.",
    "Fiyat gelmedi, fiyatsız işlem olmaz, uyandırdım.", "Zaman aşımı, yine zaman aşımı, zamanım yok benim.", "Ya bu niye böyle? Bulacağım.",
    "Kuyruk birikmiş, kim boşaltacak? Ben.", "Hesap makinesi bile daha hızlı cevap verir.", "Hata sayısı sıfırdı, şimdi değil.",
    "Zincir alım gecikmesi rekor kırdı, kötü anlamda.", "Rapor hazır: her şey bozuk ama çalışıyor.", "Bir uyarı daha, panoya sığmıyor.",
    "Veri kaynağı değişmiş, haber veren yok.", "Yine aynı token, yine aynı hata, yine ben.", "Bütçe tükendi, kimse harcama yapmıyor, nasıl tükendi?",
    "Log dosyası şişti, hata dolu, kalori yok.", "Ben söylemiştim, dinlemediniz, bozuldu.", "Düzelttim, bozulmasın diye yalvarıyorum.",
    "Bağlantı var, veri yok, sessiz sinema.", "Sunucu uyuyor, mesai saatinde uyuyor.", "Alım gecikmesi kabul edilemez, yazdım, çizdim.",
    "Bu da bozulursa mum yakacağım.", "Çalışan bir sistem gördüm diye sevinmeyin, bir saat sonra bakın.", "Hata 503, biz 503 değiliz, bir numarayız.",
    "Bir satış daha başarısız, rota bulamamış, navigasyon alalım.", "Zincir mesajı eksik, kim postacıyı dövdü?", "Kayıt tutmuyor, defteri ben tutuyorum.",
    "Sabah hata, öğlen hata, akşam hata; vardiya tam.", "Sorun yok dediler, var; buldum.", "Motor normal, yani her an bozulabilir.",
    "Yavaşlık raporu yazıyorum, uzun oldu, çünkü yavaş.", "Hata sayacını sıfırladım, yine doldu.", "Bu sistem beni test ediyor, geçiyorum.",
    "Bir API daha limit koydu, bize nefes de limitli.", "Eksik mum verisi, grafik dişsiz kaldı.", "Zincir yakalama oranı düştü, filemiz yırtık.",
    "Jupiter fiyat vermiyor, ben mi tahmin edeyim?", "Chainstack de nazlandı, herkes nazlı.", "İşlem gönderildi, cevap yok, karakutu.",
    "Hataları listeledim, liste uzun, ben kısa.", "Yeniden başlattım, yine aynı, yeniden başlattım.", "Bu gecikme ile kahvemi bile alamam.",
    "Bir tane daha uyarı, çerçeveletip asacağım.", "Düzeldi mi? Hayır. Düzelecek mi? Evet. Ne zaman? Bilinmez.", "Bozuk, bozuk, bozuk; düzeldi; bozuk.",
    "Bugünün hata sayısı dünden fazla, ilerleme.", "Veri gecikmeli geliyor, haber mi bu?", "Fiyat kaynağı değişti, biz değişmedik.",
    "Satış kuyruğu tıkandı, lavabo gibi.", "Bu hata yeni, en azından sıkıcı değil.", "Sistem kendini onardı, inanmıyorum, bakıyorum.",
    "Mutabakat farkı küçük, sinirim büyük.", "Zincirde eksik işlem, bulup ekledim, teşekkür yok.", "Yine bir uyarı, yine bir not, yine bir iç çekiş.",
    "RPC yanıt süresi uzadı, sabrım kısaldı.", "Kayıt tutarsız, ben tutarlıyım.", "Hata var, çözüm var, zaman yok.",
    "Bu kadar sorunla ancak ben çalışırım.", "Kimse bakmıyor, ben bakıyorum, görüyorum, söyleniyorum.", "Bozuldu mu? Henüz değil. Bekle.",
    "Alım gerçekleşti ama geç, geç olsun güç olmasın.", "Veri kaynakları raporu: yarısı iyi, yarısı ben.", "Hata loguna isim vereceğim, arkadaş oldu.",
    "Her şey yolunda demek istiyorum, diyemiyorum.", "Yine bozuldu, yine yaptım, yine bozulacak.", "Gecikme düştü, nihayet bir güzel haber.",
    "Bağlantı sağlam, bugünlük huysuzluk yok.", "Sıfır hata, sıfır uyarı; şüpheleniyorum.", "Her şey çalışıyor, bunu yazmak bile tuhaf.",
    "Ya bu servis yine uyudu, alarm kurdum.", "Hata kodunu ezberledim, sevmedim.", "Veri geldi ama geç, posta güvercini mi bu?",
]

TRADER_GIRIS = [
    "Selam, ben geldim.", "Hadi bakalım, yeni masa.", "Patron, kârı getirdim.", "Gözcü teyze, elini öpeyim.", "Burası güzelmiş, çay var mı?",
    "Kapıyı ben mi kapatayım?", "Yeşil görmeye geldim.", "Lab beni seçti, haklı çıkarayım.", "Kimse bana kırmızı demesin.", "Masam neresi?",
    "Sabah sabah geldim, kâr da gelsin.", "Odada yer var mı? Varmış.", "Merhaba, token sevenler.", "Geldim, oturdum, aldım.", "Hoş bulduk kuzular.",
    "Bir süre buradayım, zarar etmezsem.", "Ellerim temiz, cüzdanım dolu.", "Beni Lab 1 gönderdi, selam söyledi.", "İçeri alın, soğukta kaldım.", "Sakin bir masa istiyorum.",
]
TRADER_CIKIS = [
    "Hadi ben kaçtım.", "Bana müsaade, odayı size bıraktım.", "Zarar ettim, utandım, gidiyorum.", "Gözcü teyze, hakkını helal et.", "Patron beni sevmedi galiba.",
    "Bir daha gelirim, kârla.", "Kapıyı ardımdan kapatın.", "Masa sizin olsun, ben çıktım.", "Beni Lab 1 gönderdi, ben de gidiyorum.", "Çayı yarım bıraktım, kusura bakmayın.",
    "Sim odası bana göre değil.", "Kırmızı gördüm, gözüm korktu.", "Ben bu kadar, selam söyleyin.", "Herkese kolay gelsin.", "Odadan çıkıyorum, kârım kalsın.",
    "Giderken ışığı kapatmayın, siz kalın.", "Yolun açık olsun diyenlere teşekkür.", "Bir dahaki toplantıda beni anın.", "Biletim kesildi, uçuyorum.", "Hoşça kalın kuzular.",
]

FINANS = {
    "g": ["Kâr var, defter gülüyor.", "Banknotlar istiflendi, güzel gün.", "Bugün kasa büyüdü, elim titremiyor.", "Hesap tuttu, kalbim rahat.",
          "Keyifli bir muhasebe günü, nadir.", "Kârı kaydettim, patron görsün.", "Banknot yığını büyüyor, memurlar mutlu."],
    "y": ["Sakin gün, defter dengede.", "Ne kâr ne zarar, kalem bile sıkıldı.", "Hesap tutuyor, heyecan yok.", "Kasa yerinde, nefes alıyoruz."],
    "r": ["Zarar yazdım, elim titredi.", "Kırmızı kalemi yine çıkardım.", "Bu rakamları patron görmesin, yine de gösteririm.", "Defter ağır bugün.",
          "Zarar oldu, memurlar sessiz, ben gergin.", "Banknotlar azaldı, yığın küçüldü.", "Hesap tuttu ama gönül tutmadı."],
}

SEKRETER = [
    "Kararları defterime yazdım, patron.", "Toplantı tutanağı hazır.", "Patron, kahveniz masanızda.", "Bugün karar yok, dosya temiz.",
    "Arşivci dağınık bıraktı, ben düzelttim.", "Saçımı yaptırdım, fark ettiniz mi?", "Kaşeyi bastım, onaylandı.", "Reddedilenleri de yazdım, unutulmasın.",
    "Patron geldi, herkes yerine.", "Patron çıktı, iyi akşamlar.",
]
CAYCI = ["Çaylar geldi.", "Şekerli mi sade mi?", "Demlik taze.", "Bardakları toplayayım.", "Patrona kahve, size çay.", "Çay molası!",
         "Semaver kaynıyor.", "İkinci tur çay.", "Kim çay istedi?", "Sıcak, dikkat."]
TEMIZLIKCI = ["Ayakları kaldırın lütfen.", "Burası pırıl pırıl oldu.", "Evrakları yere atmayın.", "Paspas geçiyor.", "Çöpleri topladım.",
              "Arşiv yine dağınık.", "Temizlik bitti, kâr sizde.", "Cam sildim, piyasa daha net görünür.", "Kahve lekesi, yine.", "Lab odası ter kokuyor."]

PATRON_GELDI = ["Günaydın köleler, patron geldi.", "Kapıyı ben açtım, zenginlik içeri girdi.", "Sabah sekiz, puro yandı, mesai başladı.",
                "Geldim; kasa yerinde mi?", "Patron içeride, sırtınızı dik tutun."]
PATRON_GITTI = ["Saat beş, patron çıktı; ışıklar sizde.", "Ben gidiyorum, kasa kalıyor; göz kulak olun.", "Mesai benim için bitti, sizin için değil.",
                "Puro bitti, patron çıktı.", "Akşam oldu, zengin adam evine; köleler çalışmaya."]


class Secici:
    """Tekrarsız rastgele seçim: son `hafiza` sözü tekrar vermez."""

    def __init__(self, havuz: list[str], hafiza: int = 30, tohum: int | None = None):
        self.havuz = list(havuz)
        self.son: list[str] = []
        self.hafiza = min(hafiza, max(1, len(havuz) - 1))
        self.rnd = random.Random(tohum)

    def sec(self) -> str:
        aday = [s for s in self.havuz if s not in self.son] or self.havuz
        s = self.rnd.choice(aday)
        self.son.append(s)
        self.son = self.son[-self.hafiza:]
        return s


def saatlik_dakika(saat_epoch: float, tohum: str) -> int:
    """Her saat için deterministik rastgele dakika (0-59): aynı saat içinde bir kez konuşmak için."""
    h = int(saat_epoch // 3600)
    return random.Random(f"{tohum}:{h}").randint(2, 57)


def sira_geldi_mi(now: float, tohum: str, son_ts: float) -> bool:
    """Bu saatin seçili dakikası geçtiyse ve bu saat içinde henüz konuşulmadıysa True."""
    h0 = (int(now // 3600)) * 3600
    dk = saatlik_dakika(now, tohum)
    return now >= h0 + dk * 60 and son_ts < h0


def simdi() -> float:
    return time.time()
