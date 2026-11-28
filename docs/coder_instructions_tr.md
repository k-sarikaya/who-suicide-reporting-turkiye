---
title: "İkinci Kodlayıcı Talimatı — İntihar Haberleri WHO Uyum Kodlaması"
subtitle: "Güvenilirlik çalışması · 150 haber"
lang: tr
---

# Neden bu çalışma

Elimizde 841 intihar haberinden oluşan, WHO medya rehberine göre kodlanmış bir veri seti
var. Bu haberler altı kodlayıcı arasında paylaştırılarak kodlandı; ancak hiçbir haber iki
kişi tarafından bağımsız olarak kodlanmadı. Bu nedenle kodlayıcılar arası uyum
(Cohen/Fleiss kappa) hesaplanamıyor.

Sizden ricamız, bu 841 haberden tabakalı rastgele seçilmiş **150 haberi bağımsız olarak
kodlamanız**. Sizin kodlarınızla mevcut kodlar karşılaştırılarak madde bazında uyum
katsayıları hesaplanacak.

**En önemli kural:** Bu haberlerin daha önce nasıl kodlandığını görmemeniz gerekiyor.
Size gönderilen dosyada kod sütunları boştur ve öyle kalmalıdır. Lütfen mevcut kodlamaları
kimseden istemeyin, ekipteki kodlayıcılarla haberler hakkında konuşmayın. Uyumun
ölçülebilmesi kararlarınızın tamamen bağımsız olmasına bağlıdır.

# Ne yapacaksınız

Dosya: `EK1_ikili_kodlama_paketi_150.xlsx` — 150 satır, her satır bir haber.

Her satırda şunlar hazır gelir: haber kimlik numarası, yayın tarihi, haber kaynağı,
**internet adresi**, başlık ve **tam metin**. Doldurmanız gereken sütunlar boştur.

Adımlar:

1. Satırdaki başlığı ve tam metni okuyun.
2. **Haberin internet adresini açın ve sayfayı görün.** Bu adım isteğe bağlı değildir —
   bazı maddeler yalnızca metinden karara bağlanamaz (aşağıda açıklanıyor).
3. Kod kitabındaki tanımlara göre sütunları doldurun.
4. Tereddüt ettiğiniz her satırda `Notlar` sütununa kısa bir açıklama yazın.

Sayfa açılmıyorsa (haber kaldırılmış, erişim engeli vb.) `Notlar` sütununa
**"sayfa açılmadı"** yazın ve maddeleri yalnızca metne göre kodlayın. Bu satırları
analizde ayrıca işaretleyeceğiz.

# Neden sayfayı açmak gerekiyor

Kod kitabındaki bazı maddeler haberin görünen halini gerektirir; düz metinde bu bilgi
bulunmaz:

- **Görsel kullanımı** — video haber, galeri haber, olay yeri veya kişiye ait görüntüler
  yalnızca sayfada görülür.
- **Kimlik ifşası** — kimliği belirlenebilecek fotoğraf yalnızca sayfada görülür.
- **Başlık** — metin dosyasındaki başlık ile sayfadaki manşet farklı olabilir.

Bu nedenle her haber için sayfayı açıp bakmanızı rica ediyoruz. Haber başına bir iki
dakika ek süre anlamına gelir, ama ölçümün doğruluğu buna bağlı.

# Kodlama kuralları

- Değerler yalnızca **0** veya **1** olmalıdır. "Var/Yok", "X", boş bırakma ya da 2, 3
  gibi başka değerler kullanmayın.
- Zararlı habercilik maddelerinde (H1–H10) **1 = ihlal var**, 0 = yok.
- Koruyucu habercilik maddelerinde (P1–P5) **1 = var/uygun**, 0 = yok.
- Demografik alanlarda kod kitabındaki karşılıkları kullanın: cinsiyet 0 = kadın,
  1 = erkek, 9 = belirtilmemiş. Yaş: gerçek yaş; belirtilmemişse **999**
  (lütfen 99 veya başka bir sayı kullanmayın).
- Ünlü durumu yalnızca 0 veya 1'dir; ara kategori yoktur.
- Mağdurla ilişki alanında birden fazla mağdur varsa kod kitabındaki öncelik sırasını
  uygulayıp **tek bir kod** yazın: eş/partner > anne-baba-kardeş > çocuk > diğer akraba >
  akraba olmayan.
- **15 maddenin tamamı doldurulmalıdır.** Hiçbir maddeyi boş bırakmayın. Karar
  veremediğiniz durumda kod kitabına en yakın kararı verin ve `Notlar` sütununa yazın.

Tek başvuru kaynağı ekteki kod kitabıdır. Kod kitabında karşılığı olmayan bir durumla
karşılaşırsanız kendi kuralınızı üretmeyin — kararınızı verip `Notlar` sütununa
gerekçenizi yazın. Bu notlar bizim için değerlidir: hangi madde tanımlarının
netleştirilmesi gerektiğini gösterirler.

Haberin intihar haberi olmadığını düşünürseniz (örneğin mecazi kullanım, cinayet
şüphesi, doğrulanmamış vaka) satırı boş bırakmayın; `Notlar` sütununa
**"intihar haberi değil"** yazın ve diğer maddeleri boş bırakın.

# Çalışma düzeni

- Kendi hızınızda ilerleyin; oturum sayısı önemli değil.
- Tahmini süre: metinler hazır olduğu için yaklaşık iki-üç tam çalışma günü.
- Dosyayı doldurup aynı biçimde geri gönderin. Sütun adlarını ve satır sırasını
  değiştirmeyin, haber kimlik numarasına (`ID`) dokunmayın.

# Sorular

Kod kitabıyla ilgili bir tanım sorusu olursa çekinmeden sorun. Ancak **belirli bir
haberin nasıl kodlanması gerektiğini** sormayın — bu, ölçmeye çalıştığımız bağımsızlığı
bozar. O tür tereddütleri `Notlar` sütununa yazmanız yeterli; sonrasında birlikte
değerlendireceğiz.

Katkınız için şimdiden teşekkür ederiz.
