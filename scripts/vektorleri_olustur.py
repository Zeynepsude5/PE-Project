"""Kanun maddelerini vektöre çevirip data/kanun_vektorleri.json dosyasına yazar.

Çalıştırma: python -m scripts.vektorleri_olustur
Yalnızca kanun verisi veya embedding modeli değişince gerekir.
"""
import json
import time

from app import ayarlar, llm, rag

# Ücretsiz katman dakikada 30.000 token ve 100 metin kabul ediyor.
GRUP = 10  # bir istekte gönderilen parça sayısı
BEKLEME_SN = 12


def main():
    parcalar = [(kimlik, metin) for kimlik, madde in rag.maddeler().items()
                if kimlik not in rag.ARAMA_DISI for metin in rag.parcala(madde)]
    kayitlar = []
    for i in range(0, len(parcalar), GRUP):
        grup = parcalar[i:i + GRUP]
        for (kimlik, _), vektor in zip(
                grup, llm.vektor_uret([m for _, m in grup], "RETRIEVAL_DOCUMENT"), strict=True):
            kayitlar.append({"id": kimlik, "vektor": [round(x, 5) for x in vektor]})
        print(f"{len(kayitlar)}/{len(parcalar)} parça", flush=True)
        time.sleep(BEKLEME_SN)
    rag.VEKTOR_DOSYASI.write_text(
        json.dumps({"model": ayarlar.EMBEDDING_MODELI, "parcalar": kayitlar}), encoding="utf-8")


if __name__ == "__main__":
    main()
