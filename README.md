# İşçi Hakları Asistanı

Özel sektör çalışanlarının ihbar, yıllık izin, fazla mesai, kıdem tazminatı ve diğer İş Kanunu haklarıyla ilgili sorularını yanıtlayan web uygulaması. Kullanıcı durumunu günlük dille yazar; uygulama ilgili kanun maddesini bulur, hesabı kodla yapar ve yanıtı dayanağıyla gösterir. Bilgi eksikse tahmin etmez, sorar.

> Bu uygulama hukuki tavsiye vermez. Yanıtlar yapay zekâ ile üretilen ön bilgidir.

Prompt Engineering dersi dönem projesi. Ayrıntılı anlatım: [rapor/rapor.pdf](rapor/rapor.pdf)

## Nasıl çalışır?

```
Soru
 → 1. Çözümle   kapsamda mı, konu ne, hangi bilgi eksik? (JSON)
 → 2. RAG       en yakın 5 kanun maddesi (embedding + kosinüs benzerliği)
 → 3. Yanıtla   önce hesap aracı seçilir, sonra JSON yanıt yazılır
 → 4. Denetle   yanıt, madde metni ve araç sonucuyla karşılaştırılır
 → Ekran        yanıt, hesap, dayanak madde, eksik bilgi alanları
```

- **Model:** Gemini 3.5 Flash-Lite, embedding için gemini-embedding-001 (ikisi de ücretsiz katmanda)
- **Sunucu ve arayüz:** Python, FastAPI, düz HTML/CSS/JavaScript
- **Kaynak:** 4857 sayılı İş Kanunu ve 1475 sayılı Kanun madde 14 (mevzuat.gov.tr, 29.12.2026)

## Prompt teknikleri ve sürümler

| Sürüm | Teknikler | Prompt |
|---|---|---|
| V1 | Zero-shot | [v1.md](prompts/v1.md) |
| V2 | Role prompting, few-shot, structured output | [v2.md](prompts/v2.md) |
| V3 | V2 + RAG | [v3.md](prompts/v3.md) |
| V4 | V3 + tool calling + prompt chaining | [çözümle](prompts/v4_1_cozumle.md), [yanıtla](prompts/v4_2_yanitla.md), [denetle](prompts/v4_3_denetle.md) |

Uygulama V4 ile çalışır, arayüzden diğer sürümler de seçilip karşılaştırılabilir. Prompt'larda yapılan değişiklikler ve nedenleri: [DEGISIKLIKLER.md](prompts/DEGISIKLIKLER.md)

## Test sonuçları

Prompt'lar 16 geliştirme sorusu ve 10 ek zor soruyla düzeltildi. Aşağıdaki sonuç, prompt'lar kesinleştikten sonra bir kez çalıştırılan 28 yeni sorudan geliyor.

| Sürüm | Doğru | Hesap | Kanun bilgisi | Eksik bilgi | Kapsam dışı | Token/soru |
|---|---|---|---|---|---|---|
| V1 | 12/28 | 7/11 | 4/7 | 0/5 | 1/5 | 264 |
| V2 | 18/28 | 6/11 | 4/7 | 3/5 | 5/5 | 1.209 |
| V3 | 24/28 | 8/11 | 7/7 | 4/5 | 5/5 | 3.911 |
| **V4** | **26/28** | 11/11 | 5/7 | 5/5 | 5/5 | 10.081 |

RAG doğru maddeyi 23 sorunun 23'ünde ilk 5 sonuç içinde buldu. Tablolar: [OZET.md](test_sonuclari/OZET.md), hatalar: [HATA_ANALIZI.md](test_sonuclari/HATA_ANALIZI.md)

## Kurulum

Python 3.14 ile denendi.

```bash
git clone https://github.com/Zeynepsude5/PE-Project.git
cd PE-Project
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # Windows: copy .env.example .env
```

[Google AI Studio](https://aistudio.google.com/apikey)'dan ücretsiz bir API anahtarı alıp `.env` dosyasındaki `GEMINI_API_KEY` satırına yazın. Sonra:

```bash
uvicorn app.main:app
```

Tarayıcıda http://127.0.0.1:8000 adresini açın.

## Testler

```bash
python -m pytest                                  # birim testleri, API anahtarı gerekmez
python -m scripts.degerlendir gelistirme v4       # prompt değerlendirmesi, API kotası harcar
python -m scripts.ozet_tablo                      # sonuç tablosu
```

## Klasörler

| Klasör | İçerik |
|---|---|
| `app/` | Sunucu, prompt zinciri, RAG, hesap araçları, arayüz (`static/`) |
| `prompts/` | Bütün prompt sürümleri ve değişiklik günlüğü |
| `data/` | Kanun maddeleri, vektörler, test soruları ve cevap anahtarı |
| `scripts/` | Veri hazırlama ve değerlendirme betikleri |
| `test_sonuclari/` | Bütün yanıtlar, puanlar ve hata analizi |
| `tests/` | Birim testleri |
| `rapor/` | Proje raporu |

## Sınırlar

- Kıdem tazminatı tavanı uygulanmaz, bütün tutarlar brüttür.
- Saatlik ücret aylık brüt / 225 kabul edilir. Bu, kanunda yazmayan ama yaygın kullanılan bir hesaptır.
- Memurlar, gemi adamları ve gazeteciler gibi başka kanunlara tabi çalışanlar kapsam dışıdır.
- Kanun metni sabittir, değişiklikler otomatik izlenmez.

## Hazırlayanlar

Zeynep Sude Akyüz ve Nurgül Gün
