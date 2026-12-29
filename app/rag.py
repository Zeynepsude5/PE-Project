"""RAG'in arama kısmı: soruya anlamca en yakın kanun maddelerini bulur.

1. Maddeler önceden parçalara bölünüp vektöre çevrilir (scripts/vektorleri_olustur.py).
2. Soru da vektöre çevrilir ve her parçayla kosinüs benzerliği hesaplanır.
3. En yakın parçaların ait olduğu maddeler tam metniyle prompt'a eklenir.
"""
import json
import math
from functools import lru_cache

from app import ayarlar, llm

MADDE_DOSYASI = ayarlar.KOK / "data" / "kanun_maddeleri.json"
VEKTOR_DOSYASI = ayarlar.KOK / "data" / "kanun_vektorleri.json"
PARCA_SINIRI = 2500  # karakter; uzun maddeler embedding modelinin girdi sınırını aşmasın

# Aramaya alınmayan maddeler: 98-108 para cezaları (metindeki tutarlar güncel değil),
# 109 sonrası yürürlük ve başka kanunlarda değişiklik gibi işçiyi ilgilendirmeyen hükümler.
ARAMA_DISI = {f"4857-{no}" for no in range(98, 123)}


def parcala(madde):
    """Maddeyi fıkra sınırlarından böler. Her parçanın başına madde adı ve başlığı eklenir."""
    ad = "Kıdem tazminatı" if madde["id"] == "1475-14" else madde["baslik"]
    baslik = f"{ad} (madde {madde['madde']})\n"
    parcalar, simdiki = [], ""
    for fikra in madde["metin"].split("\n"):
        if simdiki and len(simdiki) + len(fikra) > PARCA_SINIRI:
            parcalar.append(baslik + simdiki)
            simdiki = ""
        simdiki += fikra + "\n"
    return parcalar + [baslik + simdiki]


@lru_cache
def maddeler():
    """Bütün maddeler: {"4857-17": {...}, ...}"""
    return {m["id"]: m for m in json.loads(MADDE_DOSYASI.read_text(encoding="utf-8"))}


@lru_cache
def _vektorler():
    veri = json.loads(VEKTOR_DOSYASI.read_text(encoding="utf-8"))
    if veri["model"] != ayarlar.EMBEDDING_MODELI:
        raise llm.LLMHatasi("Vektör dosyası başka bir embedding modeliyle oluşturulmuş.")
    return veri["parcalar"]


def benzerlik(a, b):
    """Kosinüs benzerliği: iki vektörün yönü ne kadar aynıysa 1'e o kadar yakındır."""
    carpim = sum(x * y for x, y in zip(a, b, strict=True))
    return carpim / (math.hypot(*a) * math.hypot(*b))


def ara(soru, adet=5):
    """Soruya en yakın maddeleri benzerlik puanıyla, yakından uzağa döndürür."""
    soru_vektoru = llm.vektor_uret([soru], "RETRIEVAL_QUERY")[0]
    puanlar = {}
    for parca in _vektorler():
        puan = benzerlik(soru_vektoru, parca["vektor"])
        # Bir maddenin puanı, en iyi parçasının puanıdır.
        puanlar[parca["id"]] = max(puan, puanlar.get(parca["id"], -1))
    sirali = sorted(puanlar.items(), key=lambda x: x[1], reverse=True)[:adet]
    return [{**maddeler()[kimlik], "puan": round(puan, 3)} for kimlik, puan in sirali]
