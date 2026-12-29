"""Web sunucusu testleri. Modele istek atılmaz."""
import pytest
from fastapi.testclient import TestClient

from app import araclar, asistan, llm
from app.main import app

istemci = TestClient(app)


def sonuc(**ek):
    return {"durum": "cevaplandi", "yanit": "8 hafta", "dayanak": ["4857-17"],
            "eksik_bilgiler": [], "maddeler": [{"id": "4857-17", "puan": 0.7}], "araclar": [],
            "istek_sayisi": 4, "girdi_token": 1, "cikti_token": 1, "sure_sn": 1.0, **ek}


def test_anasayfa_ve_dosyalari_acilir():
    sayfa = istemci.get("/")
    assert sayfa.status_code == 200 and "hukuki tavsiye vermez" in sayfa.text
    for dosya in ("stil.css", "uygulama.js"):
        assert f"/static/{dosya}" in sayfa.text
        assert istemci.get(f"/static/{dosya}").status_code == 200


def test_yanitta_madde_metni_ve_hesap_bulunur(monkeypatch):
    cagrilar = [
        {"ad": "ihbar_suresi", "girdiler": {"yil": 4}, "cikti": araclar.ihbar_suresi(4)},
        {"ad": "yillik_izin", "girdiler": {"yil": 4}, "cikti": araclar.yillik_izin(4)},
        {"ad": "ihbar_suresi", "girdiler": {"yil": 0}, "cikti": {"hata": "Çalışma süresi gerekli."}},
    ]
    monkeypatch.setattr(asistan, "yanitla", lambda soru, surum: sonuc(araclar=cagrilar))
    veri = istemci.post("/api/sor", json={"soru": "ihbar sürem?"}).json()
    assert "sekiz hafta" in veri["dayanak"][0]["metin"]
    # Yalnızca yanıtın dayanağı olan ve hata vermeyen hesap gösterilir.
    assert [h["ad"] for h in veri["hesaplar"]] == ["ihbar_suresi"]


@pytest.mark.parametrize("govde", [
    {"soru": "a"}, {"soru": "a" * 1001}, {}, {"soru": "ihbar sürem?", "surum": "v9"}])
def test_gecersiz_istek_reddedilir(govde):
    assert istemci.post("/api/sor", json=govde).status_code == 422


@pytest.mark.parametrize("hata, beklenen", [
    (llm.GunlukKotaDoldu("x"), "Günlük kullanım sınırı"),
    (llm.LLMHatasi("GEMINI_API_KEY bulunamadı"), "ulaşılamıyor"),
])
def test_api_hatasi_kullaniciya_sade_gosterilir(monkeypatch, hata, beklenen):
    def yanitla(soru, surum):
        raise hata
    monkeypatch.setattr(asistan, "yanitla", yanitla)
    yanit = istemci.post("/api/sor", json={"soru": "ihbar sürem?"})
    assert yanit.status_code == 503
    assert beklenen in yanit.json()["hata"] and "GEMINI" not in yanit.text
