"""API istemcisi testleri. Gerçek istek atılmaz, sahte istemci kullanılır."""
from types import SimpleNamespace

import pytest
from google.genai import errors

from app import ayarlar, llm


class SahteIstemci:
    """Sırayla verilen sonuçları döndürür; sonuç hataysa fırlatır."""

    def __init__(self, *sonuclar):
        self.sonuclar = list(sonuclar)
        self.istek_sayisi = 0
        self.models = SimpleNamespace(generate_content=self._yanitla)

    def _yanitla(self, **_):
        self.istek_sayisi += 1
        sonuc = self.sonuclar.pop(0)
        if isinstance(sonuc, Exception):
            raise sonuc
        return SimpleNamespace(text=sonuc, usage_metadata=None)


def api_hatasi(kod, mesaj="hata"):
    return errors.APIError(kod, {"error": {"code": kod, "message": mesaj, "status": "X"}})


@pytest.fixture
def kur(monkeypatch, tmp_path):
    monkeypatch.setattr(ayarlar, "ONBELLEK_KLASORU", tmp_path / "cache")
    monkeypatch.setattr(ayarlar, "GUNLUK_DOSYASI", tmp_path / "log" / "istekler.jsonl")
    monkeypatch.setattr(llm.time, "sleep", lambda _: None)

    def _kur(*sonuclar):
        sahte = SahteIstemci(*sonuclar)
        monkeypatch.setattr(llm, "_istemci", sahte)
        return sahte
    return _kur


def test_ayni_soru_onbellekten_gelir(kur):
    sahte = kur("merhaba")
    assert not llm.uret("s", "soru").onbellekten
    ikinci = llm.uret("s", "soru")
    assert ikinci.onbellekten and ikinci.metin == "merhaba"
    assert sahte.istek_sayisi == 1


def test_prompt_degisince_yeni_istek_atilir(kur):
    sahte = kur("a", "b")
    llm.uret("sistem 1", "soru")
    assert llm.uret("sistem 2", "soru").metin == "b"
    assert sahte.istek_sayisi == 2


def test_gecici_hatada_yeniden_denenir(kur):
    sahte = kur(api_hatasi(503), api_hatasi(429, "PerMinute"), "tamam")
    assert llm.uret("s", "soru").metin == "tamam"
    assert sahte.istek_sayisi == 3


def test_gunluk_kota_dolunca_beklenmez(kur):
    sahte = kur(api_hatasi(429, "GenerateRequestsPerDayPerProjectPerModel-FreeTier"))
    with pytest.raises(llm.GunlukKotaDoldu):
        llm.uret("s", "soru")
    assert sahte.istek_sayisi == 1


def test_gecersiz_istek_tekrarlanmaz(kur):
    sahte = kur(api_hatasi(400))
    with pytest.raises(llm.LLMHatasi):
        llm.uret("s", "soru")
    assert sahte.istek_sayisi == 1


def test_anahtar_yoksa_anlasilir_hata(monkeypatch):
    monkeypatch.setattr(llm, "_istemci", None)
    monkeypatch.setattr(ayarlar, "API_ANAHTARI", "")
    with pytest.raises(llm.LLMHatasi, match="GEMINI_API_KEY"):
        llm.istemci()
