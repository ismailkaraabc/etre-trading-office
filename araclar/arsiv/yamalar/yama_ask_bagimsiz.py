"""ask.py: bir öncekinin devamı gibi okunan senaryoları bağımsız yap (karışık sırada da anlamlı olsun) + 300'e tamamla."""
from pathlib import Path

P = Path(__file__).resolve().parents[1] / "etre2" / "sozler" / "ask.py"
s = P.read_text(encoding="utf-8")
DEG = [
    ('((C, "En kısa ve en güzel şiirdi."), (M, "Uzun hâli akşam, evde.")),',
     '((C, "Dünkü şiirin hâlâ aklımda."), (M, "Bu akşam uzun hâlini okurum, evde.")),'),
    ('((C, "Logosu kalp mi olsun mum mu?"), (M, "Yeşil mum şeklinde kalp.")),',
     '((C, "Ortak ofisimizin logosu ne olsun?"), (M, "Yeşil mum şeklinde bir kalp.")),'),
    ('((M, "Kumandayı sana verdim ya sonunda."), (C, "Ve en sevdiğin diziyi açtım, barıştık.")),',
     '((M, "Dün kumandayı sana verdim ya."), (C, "Ben de senin sevdiğin diziyi açtım.")),'),
    ('((M, "Bu ekleri hak etmedim."), (C, "Sen her şeyi hak ediyorsun.")),',
     '((M, "Bu kadar şımartmayı hak etmedim."), (C, "Sen her şeyi hak ediyorsun.")),'),
    ('((M, "O zaman bekleriz biraz."), (C, "Seninle beklemek bile güzel.")),',
     '((M, "Bu akşam metro çok kalabalık olacak."), (C, "Seninle beklemek bile güzel.")),'),
    ('((M, "Gerçekte de demlerim, gel."), (C, "Rüyalar gerçek oluyor demek.")),',
     '((M, "Çay demledim, gel."), (C, "Tam rüyamdaki gibi."), (M, "Rüyalar gerçek oluyor demek.")),'),
    ('((C, "Çok sanatsal."), (M, "Biliyorum, yetenek."), (C, "Seni seviyorum deli.")),',
     '((C, "Duvara bizim resmimizi mi çizdin?"), (M, "Biraz yamuk oldu."), (C, "Seni seviyorum deli.")),'),
    ('((M, "Şimdi heyecandan çalışamam."), (C, "Çalışma, bana bak yeter.")),',
     '((M, "Bugün heyecandan çalışamıyorum."), (C, "Çalışma, bana bak yeter.")),'),
    ('((C, "Kekin yarısını Hatice Abla\'ya verdim."), (M, "İyi yaptın, o da sevinsin.")),',
     '((C, "Yaptığın kekin yarısını Hatice Abla\'ya verdim."), (M, "İyi yaptın, o da sevinsin.")),'),
    ('((C, "Hangi deney?"), (M, "Bir ömür mutlu olabilir miyiz deneyi."), (C, "Sonuç: evet.")),',
     '((C, "Bizim en uzun deneyimiz hangisi?"), (M, "Bir ömür mutlu olabilir miyiz."), (C, "Sonuç: evet.")),'),
    ('((M, "Yamuk kalpler daha samimi."), (C, "Benim kalbim de sana yamuk yumuk âşık.")),',
     '((M, "Kahvemin köpüğündeki kalp yamuk."), (C, "Benim kalbim de sana yamuk yumuk âşık.")),'),
    ('((M, "Kıskanma, ben sadece seninim."), (C, "Biliyorum, yine de söyle arada.")),',
     '((M, "Bilesin, ben sadece seninim."), (C, "Biliyorum, yine de söyle arada.")),'),
    ('((C, "Bir yarısı sende, bir yarısı bende."), (M, "Tam olunca bütün olacak.")),',
     '((C, "Anahtarlığın yarısı bende duruyor."), (M, "Yan yana gelince bütün oluyor.")),'),
    ('((C, "Masamı senin yanına taşıyalım mı?"), (M, "Deniz izin verir mi?"), (C, "Ben ikna ederim.")),',
     '((C, "Masamı senin yanına taşıyayım mı?"), (M, "Deniz izin verir mi?"), (C, "Ben ikna ederim.")),'),
    ('((C, "Hep böyle paylaşalım her şeyi."), (M, "Tatlı hariç."), (C, "Tatlıyı da paylaşırız.")),',
     '((C, "Hep her şeyi paylaşalım."), (M, "Tatlı hariç."), (C, "Tatlıyı da paylaşırız.")),'),
    ('((M, "Balonla uçtuğumuz gün!"), (C, "Korkudan elimi sıkmıştın."), (M, "Hâlâ sıkıyorum.")),',
     '((M, "Kapadokya\'da balonla uçtuğumuz gün!"), (C, "Korkudan elimi sıkmıştın."), (M, "Hâlâ sıkıyorum.")),'),
    ('((C, "Ben de unutmayayım: gözlerin çok güzel."), (M, "Sabah sabah kızardım.")),',
     '((C, "Söylemeyi unutmayayım: gözlerin çok güzel."), (M, "Sabah sabah kızardım.")),'),
    ('((M, "Sen de benim hayatımın en güzel rengisin."), (C, "Hangi renk?"), (M, "Yeşil, tabii.")),',
     '((M, "Sen hayatımın en güzel rengisin."), (C, "Hangi renk?"), (M, "Yeşil, tabii.")),'),
    ('((C, "O zaman sen de benim boğa piyasamsın."), (M, "Hep yukarı, hep birlikte.")),',
     '((C, "Sen benim boğa piyasamsın."), (M, "Hep yukarı, hep birlikte.")),'),
    ('((M, "Mesajı okudun mu?"), (C, "\'Seni görmek için toplantı bitsin\' yazan mı?")),',
     '((M, "Toplantıda attığım mesajı okudun mu?"), (C, "\'Toplantı bitsin\' yazan mı? Okudum.")),'),
    ('((M, "Annen bana benden çok değer veriyor."), (C, "Çünkü oğlunu mutlu ediyorsun.")),',
     '((M, "Annen bana çok değer veriyor."), (C, "Çünkü oğlunu mutlu ediyorsun.")),'),
    ('((E, "Göz kırpmadım, gözüme toz kaçtı."), (M, "Tabii tabii."), (C, "Su ister misin Cem?")),',
     '((E, "Mete, sana göz kırptım fark ettin mi?"), (M, "Gözüne toz mu kaçtı?"), (C, "Su ister misin Cem?")),'),
    ('((E, "Mete, o şanslı kim?"), (M, "Cüneyt, her zaman Cüneyt.")),',
     '((E, "Mete, kalbindeki o şanslı kim?"), (M, "Cüneyt, her zaman Cüneyt.")),'),
]
for eski, yeni in DEG:
    assert s.count(eski) == 1, eski
    s = s.replace(eski, yeni)
son = '     (E, "En azından kibarsın.")),\n'
ek = ('    ((E, "Mete, öğle arasında piknik?"), (M, "Cüneyt\'le gidiyoruz Cem."),\n'
      '     (E, "Sepeti ben taşırım, sadece arkadaş."), (M, "O zaman gel, üçümüz.")),\n')
assert s.count(son) == 1
s = s.replace(son, son + ek)
P.write_text(s, encoding="utf-8")
print("tamam")
