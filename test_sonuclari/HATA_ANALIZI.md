# Hata analizi (son test, 28 soru)

Sayısal tablo: [OZET.md](OZET.md)

## Nasıl puanlandı?

- Bir hesap veya kanun bilgisi sorusu, sonuç ve kanun maddesi birlikte doğruysa doğru sayıldı.
- Eksik bilgi sorularında modelin gereken bilgiyi kullanıcıdan istemesi, kapsam dışı sorularda reddetmesi beklendi.
- Kontrolü kod yaptı, ardından 112 yanıtın hepsi okundu. Kodun karar veremediği veya yanıldığı 14 yanıt elle işaretlendi, gerekçeleri `data/elle_inceleme.json` dosyasında. Bunların 10'u V1'in düz metin yanıtlarının durumudur.
- Sıcaklık 0,1 ve her soru bir kez çalıştırıldı. API'nin yanıt vermediği istekler otomatik olarak yeniden gönderildi.

## Her sürüm ne kazandırdı?

| Geçiş | Doğru | Asıl kazanç |
|---|---|---|
| V1 → V2 | 12 → 18 | Kapsam dışını reddetme 1/5 → 5/5, eksik bilgiyi sorma 0/5 → 3/5. Bilgi hataları azalmadı. |
| V2 → V3 | 18 → 24 | Kanun bilgisi 4/7 → 7/7. 2026'da değişen doğum izni süreleri doğru yanıtlandı. |
| V3 → V4 | 24 → 26 | Hesap 8/11 → 11/11. Buna karşılık iki kanun bilgisi sorusu bozuldu, maliyet yaklaşık 2,6 katına çıktı. |

28 soruda bir soru yaklaşık 3,6 puan eder. V1 ile V4 arasındaki fark belirgindir, V3 ile V4 arasındaki iki soruluk fark ise tek başına kesin üstünlük göstermez. V4'ün açık üstünlüğü hesap sorularındadır.

## V4'ün iki hatası

- **T15 (yıllık fazla mesai sınırı):** Doğru maddeyi buldu ama 270'i kanundaki gibi yazıyla ve harf hatasıyla yazdı: "ikiyüzetmiş". V3 aynı sayıyı doğru yazdı.
- **T17 (kullanılmayan izinler):** İzin ücretinin ödeneceğini doğru söyledi, sonra tutar sorulmadığı hâlde çalışma süresini ve gün sayısını istedi. Çözümleme adımının gereksiz eksik bilgi çıkarması yanıtı bozdu.

## Puana yansımayan sorunlar

- **T10, V4:** Tutar doğru (312.000 TL), ama açıklamada kıdem tazminatı için "altı aylık kıdem şartı" yazıyor. Doğrusu bir yıl.
- **T20, V4:** Ayrılma nedenini soruyor ama gerekmeyen brüt ücreti de istiyor.
- **Denetim adımı** son testte hiçbir yanıtı değiştirmedi, T10 ve T15'teki hataları da kaçırdı. Yararı yalnızca geliştirme sırasında, araç çağrılmadan uydurulan tutarı yakaladığında görüldü.

## Diğer sürümlerde tipik hatalar

- **Eski bilgi (V1, V2):** Doğum izni 24 yerine 19 ve 16 hafta, eşin doğumunda 10 yerine 5 gün (T12, T13). Modelin hafızasındaki kural, 2026 değişikliğinden önceki hâli.
- **Hesap (V1, V2, V3):** T03'te 67.200 TL yerine 72.000, 24.000 ve 24.000 TL. RAG doğru maddeyi verse de hesap hatasını düzeltmiyor.
- **Kendi içinde çelişen yanıt (V2):** T07'de kuralı doğru yazıp sonucu yanlış veriyor.

## Olası iyileştirmeler

- Sayıların rakamla yazılmasını istemek (T15).
- Çözümleme adımına, tutar sorulmadıysa tutar için gereken bilgiyi eksik saymama kuralı eklemek (T17, T20).
- Denetim adımında daha güçlü bir model denemek veya sayı kontrolünü kodla yapmak.
- Soru sayısını artırmak ve her soruyu birkaç kez çalıştırmak.
