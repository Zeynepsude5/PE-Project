"""Gemini API istemcisi: zaman aşımı, yeniden deneme, önbellek ve günlük tutma."""
import hashlib
import json
import threading
import time
from collections import deque
from dataclasses import asdict, dataclass, field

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
    istek_sayisi: int = 1
    arac_cagrilari: list = field(default_factory=list)  # [{"ad", "girdiler", "cikti"}]


_istemci = None
_kilit = threading.Lock()
_istek_zamanlari = deque()


def istemci():
    """İstemciyi ilk kullanımda oluşturur."""
    global _istemci
    with _kilit:  # aynı anda gelen isteklerde tek istemci oluşsun
        if _istemci is None:
            if not ayarlar.API_ANAHTARI:
                raise LLMHatasi("GEMINI_API_KEY bulunamadı. .env dosyasını kontrol edin.")
            _istemci = genai.Client(
                api_key=ayarlar.API_ANAHTARI,
                http_options=types.HttpOptions(timeout=ayarlar.ZAMAN_ASIMI_SN * 1000),
            )
    return _istemci


def _sira_bekle():
    """Son 60 saniyedeki istek sayısı sınıra ulaştıysa yer açılana kadar bekler."""
    while True:
        with _kilit:
            simdi = time.monotonic()
            while _istek_zamanlari and simdi - _istek_zamanlari[0] >= 60:
                _istek_zamanlari.popleft()
            if len(_istek_zamanlari) < ayarlar.DAKIKALIK_ISTEK:
                _istek_zamanlari.append(simdi)
                return
            bekleme = 60 - (simdi - _istek_zamanlari[0])
        time.sleep(bekleme)


def _gunluge_yaz(kayit):
    ayarlar.GUNLUK_DOSYASI.parent.mkdir(exist_ok=True)
    with open(ayarlar.GUNLUK_DOSYASI, "a", encoding="utf-8") as dosya:
        dosya.write(json.dumps(kayit, ensure_ascii=False) + "\n")


def _yeniden_dene(istek, model, etiket, once=lambda: None):
    """Geçici hatalarda (429, 5xx, bağlantı) bekleyip tekrar dener.

    once: her denemeden önce çağrılır; burada beklenen süre istek süresine sayılmaz.
    """
    for deneme in range(1, ayarlar.DENEME_SAYISI + 1):
        once()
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


def _uretim_istegi(icerik, ayar, etiket):
    sonuc, sure = _yeniden_dene(
        lambda: istemci().models.generate_content(
            model=ayarlar.MODEL, contents=icerik, config=ayar),
        ayarlar.MODEL, etiket, once=_sira_bekle)
    kullanim = sonuc.usage_metadata
    girdi = (kullanim.prompt_token_count or 0) if kullanim else 0
    cikti = (kullanim.candidates_token_count or 0) if kullanim else 0
    _gunluge_yaz({"zaman": time.strftime("%Y-%m-%d %H:%M:%S"), "model": ayarlar.MODEL,
                  "etiket": etiket, "girdi_token": girdi, "cikti_token": cikti, "sure_sn": sure})
    return sonuc, girdi, cikti, sure


def _gecerli(metin, sema):
    """Bozuk JSON önbelleğe yazılmaz, yoksa aynı soru hep hata verirdi."""
    if sema is None:
        return True
    try:
        sema.model_validate_json(metin)
        return True
    except ValueError:
        return False


def uret(sistem, kullanici, sema=None, etiket="", onbellek=True, araclar=None, calistir=None):
    """Modelden yanıt alır.

    sistem    : bizim yazdığımız sistem prompt'u
    kullanici : kullanıcı mesajı; sistem prompt'una eklenmez, ayrı gönderilir
    sema      : verilirse yanıt bu Pydantic modeline uygun JSON olur
    etiket    : günlükte görünen ad, örneğin "v2"
    araclar   : modelin çağırabileceği araçların tanımları (tool calling)
    calistir  : calistir(ad, girdiler) -> sözlük; modelin istediği aracı çalıştırır
    """
    # Girdilerden biri değişirse anahtar da değişir, eski yanıt kullanılmaz.
    kimlik = json.dumps(
        [ayarlar.MODEL, ayarlar.SICAKLIK, ayarlar.EN_FAZLA_TOKEN, sistem, kullanici,
         sema.model_json_schema() if sema else None, araclar],
        ensure_ascii=False, sort_keys=True)
    dosya = ayarlar.ONBELLEK_KLASORU / (hashlib.sha256(kimlik.encode()).hexdigest() + ".json")
    if onbellek and dosya.exists():
        return Yanit(**{**json.loads(dosya.read_text(encoding="utf-8")), "onbellekten": True})

    yanit = Yanit(metin="", istek_sayisi=0)

    def iste(**ek_ayar):
        ayar = types.GenerateContentConfig(
            system_instruction=sistem or None, temperature=ayarlar.SICAKLIK,
            max_output_tokens=ayarlar.EN_FAZLA_TOKEN, **ek_ayar)
        sonuc, girdi, cikti, sure = _uretim_istegi(icerik, ayar, etiket)
        yanit.girdi_token += girdi
        yanit.cikti_token += cikti
        yanit.sure_sn = round(yanit.sure_sn + sure, 2)
        yanit.istek_sayisi += 1
        return sonuc

    icerik = [types.Content(role="user", parts=[types.Part(text=kullanici)])]
    if araclar:
        # Araç seçimi ayrı istektir. JSON şemasıyla aynı istekte verilince model aracı
        # çağırmak yerine sonucu kendisi uydurabiliyor.
        sonuc = iste(tools=[types.Tool(function_declarations=araclar)])
        parcalar = []
        for cagri in sonuc.function_calls or []:
            girdiler = dict(cagri.args or {})
            arac_ciktisi = calistir(cagri.name, girdiler)
            yanit.arac_cagrilari.append(
                {"ad": cagri.name, "girdiler": girdiler, "cikti": arac_ciktisi})
            parcalar.append(types.Part(function_response=types.FunctionResponse(
                id=cagri.id, name=cagri.name, response=arac_ciktisi)))
        if parcalar:  # modelin isteği ve araç sonuçları konuşmaya eklenir
            icerik += [sonuc.candidates[0].content, types.Content(role="user", parts=parcalar)]

    yanit.metin = iste(response_mime_type="application/json" if sema else None,
                       response_schema=sema).text or ""

    if onbellek and yanit.metin and _gecerli(yanit.metin, sema):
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
