"""Gemini API istemcisi: zaman aşımı, yeniden deneme, önbellek ve günlük tutma."""
import hashlib
import json
import time
from dataclasses import asdict, dataclass

import httpx
from google import genai
from google.genai import errors, types

from app import ayarlar


class LLMHatasi(Exception):
    """Kullanıcıya gösterilebilecek API hatası."""


class GunlukKotaDoldu(LLMHatasi):
    """Günlük istek sınırı doldu; beklemek kısa vadede işe yaramaz."""


@dataclass
class Yanit:
    metin: str
    girdi_token: int = 0
    cikti_token: int = 0
    sure_sn: float = 0.0
    onbellekten: bool = False


_istemci = None


def istemci():
    """İstemciyi ilk kullanımda oluşturur."""
    global _istemci
    if _istemci is None:
        if not ayarlar.API_ANAHTARI:
            raise LLMHatasi("GEMINI_API_KEY bulunamadı. .env dosyasını kontrol edin.")
        _istemci = genai.Client(
            api_key=ayarlar.API_ANAHTARI,
            http_options=types.HttpOptions(timeout=ayarlar.ZAMAN_ASIMI_SN * 1000),
        )
    return _istemci


def _gunluge_yaz(kayit):
    ayarlar.GUNLUK_DOSYASI.parent.mkdir(exist_ok=True)
    with open(ayarlar.GUNLUK_DOSYASI, "a", encoding="utf-8") as dosya:
        dosya.write(json.dumps(kayit, ensure_ascii=False) + "\n")


def _yeniden_dene(istek, model, etiket):
    """Geçici hatalarda (429, 5xx, bağlantı) bekleyip tekrar dener."""
    for deneme in range(1, ayarlar.DENEME_SAYISI + 1):
        baslangic = time.time()
        try:
            sonuc = istek()
            return sonuc, round(time.time() - baslangic, 2)
        except errors.APIError as hata:
            kod, mesaj = hata.code, str(hata)
        except httpx.HTTPError as hata:
            kod, mesaj = 0, f"{type(hata).__name__}: {hata}"

        _gunluge_yaz({"zaman": time.strftime("%Y-%m-%d %H:%M:%S"), "model": model,
                      "etiket": etiket, "hata_kodu": kod, "hata": mesaj[:1500]})
        if kod == 429 and "perday" in mesaj.lower():
            raise GunlukKotaDoldu("Günlük API kotası doldu.")
        gecici = kod in (0, 429, 500, 502, 503, 504)
        if not gecici or deneme == ayarlar.DENEME_SAYISI:
            raise LLMHatasi(f"API isteği başarısız oldu (kod {kod}).")
        # 429'da dakikalık kotanın yenilenmesi beklenir (20, 40, 60 sn), diğerlerinde 5, 10, 15 sn.
        time.sleep((20 if kod == 429 else 5) * deneme)


def uret(sistem, kullanici, sema=None, etiket="", onbellek=True):
    """Modelden yanıt alır.

    sistem    : bizim yazdığımız sistem prompt'u
    kullanici : kullanıcı mesajı; sistem prompt'una eklenmez, ayrı gönderilir
    sema      : verilirse yanıt bu Pydantic modeline uygun JSON olur
    etiket    : günlükte görünen ad, örneğin "v2"
    """
    ayar = types.GenerateContentConfig(
        system_instruction=sistem or None,
        temperature=ayarlar.SICAKLIK,
        max_output_tokens=ayarlar.EN_FAZLA_TOKEN,
        response_mime_type="application/json" if sema else None,
        response_schema=sema,
    )
    # Girdilerden biri değişirse anahtar da değişir, eski yanıt kullanılmaz.
    kimlik = json.dumps(
        [ayarlar.MODEL, ayarlar.SICAKLIK, ayarlar.EN_FAZLA_TOKEN, sistem, kullanici,
         sema.model_json_schema() if sema else None],
        ensure_ascii=False, sort_keys=True)
    dosya = ayarlar.ONBELLEK_KLASORU / (hashlib.sha256(kimlik.encode()).hexdigest() + ".json")
    if onbellek and dosya.exists():
        return Yanit(**{**json.loads(dosya.read_text(encoding="utf-8")), "onbellekten": True})

    sonuc, sure = _yeniden_dene(
        lambda: istemci().models.generate_content(
            model=ayarlar.MODEL, contents=kullanici, config=ayar),
        ayarlar.MODEL, etiket)

    kullanim = sonuc.usage_metadata
    yanit = Yanit(
        metin=sonuc.text or "",
        girdi_token=(kullanim.prompt_token_count or 0) if kullanim else 0,
        cikti_token=(kullanim.candidates_token_count or 0) if kullanim else 0,
        sure_sn=sure,
    )
    _gunluge_yaz({"zaman": time.strftime("%Y-%m-%d %H:%M:%S"), "model": ayarlar.MODEL,
                  "etiket": etiket, "girdi_token": yanit.girdi_token,
                  "cikti_token": yanit.cikti_token, "sure_sn": sure})
    if onbellek and yanit.metin:
        ayarlar.ONBELLEK_KLASORU.mkdir(exist_ok=True)
        dosya.write_text(json.dumps(asdict(yanit), ensure_ascii=False), encoding="utf-8")
    return yanit


def vektor_uret(metinler, gorev):
    """Metinleri embedding vektörüne çevirir. Daha önce çevrilen metin önbellekten gelir.

    gorev: kanun maddeleri için "RETRIEVAL_DOCUMENT", soru için "RETRIEVAL_QUERY"
    """
    ozet = lambda m: hashlib.sha256(
        f"{ayarlar.EMBEDDING_MODELI}|{gorev}|{m}".encode()).hexdigest()
    dosyalar = [ayarlar.ONBELLEK_KLASORU / f"vektor-{ozet(m)}.json" for m in metinler]
    eksikler = [i for i, dosya in enumerate(dosyalar) if not dosya.exists()]
    if eksikler:
        sonuc, _ = _yeniden_dene(
            lambda: istemci().models.embed_content(
                model=ayarlar.EMBEDDING_MODELI, contents=[metinler[i] for i in eksikler],
                config=types.EmbedContentConfig(task_type=gorev, output_dimensionality=768)),
            ayarlar.EMBEDDING_MODELI, "embedding")
        ayarlar.ONBELLEK_KLASORU.mkdir(exist_ok=True)
        for i, vektor in zip(eksikler, sonuc.embeddings, strict=True):
            dosyalar[i].write_text(json.dumps(vektor.values), encoding="utf-8")
    return [json.loads(dosya.read_text(encoding="utf-8")) for dosya in dosyalar]
