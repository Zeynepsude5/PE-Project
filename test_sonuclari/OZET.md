# Test sonuçları

Bu dosyayı `python -m scripts.ozet_tablo` üretir. Ayrıntılı yanıtlar aynı klasördeki JSON dosyalarındadır.

## Son test (28 soru)

| Sürüm | Doğru | Hesap | Kanun bilgisi | Eksik bilgi | Kapsam dışı | Doğru madde | RAG ilk 5 | Geçerli JSON | İstek/soru | Token/soru | Ortanca süre (sn) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V1 | **12/28** | 7/11 | 4/7 | 0/5 | 1/5 | 16/18 | - | - | 1,0 | 264 | 2,5 |
| V2 | **18/28** | 6/11 | 4/7 | 3/5 | 5/5 | 16/18 | - | 28/28 | 1,0 | 1209 | 1,4 |
| V3 | **24/28** | 8/11 | 7/7 | 4/5 | 5/5 | 18/18 | 23/23 | 28/28 | 1,0 | 3911 | 2,0 |
| V4 | **26/28** | 11/11 | 5/7 | 5/5 | 5/5 | 18/18 | 23/23 | 28/28 | 3,3 | 10081 | 4,1 |

## Geliştirme (16 soru)

| Sürüm | Doğru | Hesap | Kanun bilgisi | Eksik bilgi | Kapsam dışı | Doğru madde | RAG ilk 5 | Geçerli JSON | İstek/soru | Token/soru | Ortanca süre (sn) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V1 | **9/16** | 3/6 | 3/4 | 1/3 | 2/3 | 8/10 | - | - | 1,0 | 254 | 1,6 |
| V2 | **13/16** | 4/6 | 3/4 | 3/3 | 3/3 | 10/10 | - | 16/16 | 1,0 | 1206 | 2,1 |
| V3 | **14/16** | 4/6 | 4/4 | 3/3 | 3/3 | 10/10 | 13/13 | 16/16 | 1,0 | 4076 | 1,5 |
| V4 | **16/16** | 6/6 | 4/4 | 3/3 | 3/3 | 10/10 | 13/13 | 16/16 | 3,2 | 9945 | 7,9 |

## Ek geliştirme (10 soru)

| Sürüm | Doğru | Hesap | Kanun bilgisi | Eksik bilgi | Kapsam dışı | Doğru madde | RAG ilk 5 | Geçerli JSON | İstek/soru | Token/soru | Ortanca süre (sn) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V4 | **10/10** | 4/4 | 3/3 | 1/1 | 2/2 | 7/7 | 8/8 | 10/10 | 3,2 | 11600 | 6,7 |
