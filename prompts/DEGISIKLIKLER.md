# Prompt değişiklik günlüğü

Her sürüm bir öncekinin hatalarına yanıt olarak yazıldı. Değişikliklere yalnızca geliştirme sorularına bakarak karar verildi. Son test, prompt'lar kesinleştikten sonra bir kez çalıştırıldı.

## V1 → V2: rol, few-shot, JSON çıktı

| V1'de görülen sorun | V2'deki karşılığı |
|---|---|
| Eksik bilgiyi sormuyor, bütün olasılıkları listeliyor (G11, G12) | `eksik_bilgi` durumu ve bunu gösteren few-shot örneği |
| Kira sorusunu eski %25 sınırıyla yanıtlıyor (G14) | Kapsam tanımı, `kapsam_disi` durumu ve ret örneği |
| Kanun numarasını "4855" yazıyor (G06, G07, G12) | `dayanak` alanı için sabit biçim: `4857-17` |
| Kıdemde 2024'ün eski tavanını uyguluyor (G06) | Hesap varsayımları prompt'a yazıldı, tavan uygulanmıyor |

Geliştirme sonucu: 9/16 → 13/16

## V2 → V3: RAG

| V2'de görülen sorun | V3'teki karşılığı |
|---|---|
| Kuralı hafızadan yanlış hatırlıyor: 9 saatlik çalışmada 1,5 saat mola (G10) | En yakın 5 kanun maddesi prompt'a ekleniyor |
| Bilginin kaynağı denetlenemiyor | "Yalnızca verilen maddelere dayan, yoksa tahmin etme" kuralı |

Geliştirme sonucu: 13/16 → 14/16. Kalan iki hata hesap hatasıydı (G02, G05).

## V3 → V4: araçlar ve prompt zinciri

| V3'te görülen sorun | V4'teki karşılığı |
|---|---|
| İhbar tazminatını 84.000 yerine 90.000 TL hesaplıyor (G02) | Hesabı Python fonksiyonları yapıyor (tool calling) |
| Soruda yazan bilgiyi eksik sayıyor (G05) | Ayrı çözümleme adımı: verilen ve eksik bilgiler listeleniyor |
| Yanıtı kontrol eden bir adım yok | Ayrı denetim adımı |

Geliştirme sonucu: 14/16 → 16/16

## V4 içindeki iyileştirmeler

**1. Araç seçimi ayrı isteğe alındı.** İlk hâlinde araçlar ve JSON şeması aynı istekte veriliyordu. Model G02'de aracı çağırmadı ve 12.328,77 TL diye bir tutar uydurdu. Denetim adımı bu tutarın kaynağı olmadığını fark edip çıkardı, ama doğru tutar da yazılmamış oldu. Artık ilk istekte yalnızca araçlar, ikinci istekte araç sonucuyla birlikte JSON şeması veriliyor. Sonuç: 84.000 TL.

**2. Hak doğmuyorsa tutar yazılmıyor.** Geliştirme sorularının hepsi doğru çıkınca V4 on yeni ve daha zor soruyla denendi (`data/ek_gelistirme_sorulari.json`). E01'de başka iş için istifa eden kullanıcıya "kıdem tazminatı alamazsınız" deniyor, ama ardından 120.000 TL yazılıyordu. Otomatik kontrol bunu doğru saymıştı, sorun yanıtlar okununca görüldü. Eklenen kurallar:

- Yanıtlama: "Anlatılan durumda hak hiç doğmuyorsa aracı çağırma ve varsayımsal tutar yazma. Hakkın neden doğmadığını söyle."
- Denetim: "Yanıt hakkın doğmadığını söylüyorsa yine de bir tutar yazıyor mu? Yazıyorsa sorun say ve tutarı çıkar."

Önceki yanıtlar: `test_sonuclari/ek_gelistirme_v4_ilk.json`. Değişiklikten sonra 26 geliştirme sorusunun hepsi yeniden çalıştırıldı, bozulan soru olmadı.

## Son test

V1 12/28, V2 18/28, V3 24/28, V4 26/28. Ayrıntılar: [hata analizi](../test_sonuclari/HATA_ANALIZI.md)

Son testte görülen hatalar için prompt değiştirilmedi. Değiştirilseydi sonuç, görülmemiş sorulardaki başarıyı göstermezdi.
