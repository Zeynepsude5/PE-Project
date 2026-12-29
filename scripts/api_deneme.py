"""API anahtarını dener: uygun modelleri listeler, bir yanıt ve bir embedding alır.

Çalıştırma: python -m scripts.api_deneme   (2 istek harcar)
"""
from pydantic import BaseModel

from app import ayarlar, llm


class Deneme(BaseModel):
    cevap: str
    sayi: int


def main():
    print("Kullanılabilir Flash-Lite ve embedding modelleri:")
    for model in llm.istemci().models.list():
        if "flash-lite" in model.name or "embedding" in model.name:
            print("  ", model.name.removeprefix("models/"))

    print(f"\nYanıt denemesi ({ayarlar.MODEL}):")
    yanit = llm.uret("Türkçe ve kısa yanıt ver.", "Bir haftada kaç gün var?",
                     sema=Deneme, etiket="deneme", onbellek=False)
    print("  ", Deneme.model_validate_json(yanit.metin))
    print(f"   {yanit.girdi_token} girdi, {yanit.cikti_token} çıktı token, {yanit.sure_sn} sn")

    print(f"\nEmbedding denemesi ({ayarlar.EMBEDDING_MODELI}):")
    vektorler = llm.vektor_uret(["yıllık izin", "ihbar süresi"], "RETRIEVAL_DOCUMENT")
    print(f"   {len(vektorler)} vektör, boyut {len(vektorler[0])}")


if __name__ == "__main__":
    try:
        main()
    except llm.LLMHatasi as hata:
        raise SystemExit(f"HATA: {hata} Ayrıntı: {ayarlar.GUNLUK_DOSYASI}")
