"""Prompt zinciri testleri. Gerçek istek atılmaz, her adımın yanıtı elle verilir."""
import json

import pytest

from app import asistan, ayarlar, llm, rag
from app.llm import Yanit

CEVAP = {"durum": "cevaplandi", "yanit": "8 hafta", "dayanak": ["4857-17"], "eksik_bilgiler": []}
COZUMLEME = {"kapsamda": True, "konu": "ihbar", "bilgiler": [], "eksik_bilgiler": [],
             "kapsam_nedeni": ""}
DENETIM = {"sorunlar": [], "son_yanit": CEVAP}


@pytest.fixture
def adimlar(monkeypatch):
    """adimlar(etiket=yanıt, ...) sahte model kurar ve gönderilen istekleri kaydeder."""
    istekler = []
    madde = {**rag.maddeler()["4857-17"], "puan": 0.7}
    monkeypatch.setattr(rag, "ara", lambda soru, adet=5: [madde])

    def kur(**yanitlar):
        def uret(sistem, kullanici, sema=None, etiket="", **ek):
            istekler.append({"etiket": etiket, "sistem": sistem, "kullanici": kullanici, **ek})
            veri = yanitlar[etiket.replace("v4-", "")]
            return Yanit(metin=veri if isinstance(veri, str) else json.dumps(veri))
        monkeypatch.setattr(llm, "uret", uret)
        return istekler
    return kur


def test_prompt_dosyalari_ayni_sablonu_kullanir():
    basliklar = ["ROL", "GÖREV", "BAĞLAM", "GİRDİ", "KISITLAR", "ÇIKTI FORMATI", "BAŞARI KRİTERİ"]
    for dosya in (ayarlar.KOK / "prompts").glob("v[234]*.md"):
        metin = dosya.read_text(encoding="utf-8")
        assert all(f"## {b}\n" in metin for b in basliklar), dosya.name


def test_ornekler_test_sorularinda_yok():
    """Few-shot örneği test sorusuysa ölçüm geçersiz olur."""
    sorular = json.loads((ayarlar.KOK / "data/test_sorulari.json").read_text(encoding="utf-8"))
    for dosya in (ayarlar.KOK / "prompts").glob("*.md"):
        metin = dosya.read_text(encoding="utf-8")
        assert not any(s["soru"] in metin for s in sorular), dosya.name


def test_kullanici_sorusu_sistem_promptuna_girmez(adimlar):
    istekler = adimlar(v2=CEVAP, v3=CEVAP, cozumle=COZUMLEME, yanitla=CEVAP, denetle=DENETIM)
    for surum in ("v2", "v3", "v4"):
        asistan.yanitla("GIZLI-SORU", surum)
    assert len(istekler) == 5
    assert all("GIZLI-SORU" in i["kullanici"] and "GIZLI-SORU" not in i["sistem"]
               for i in istekler)


def test_kapsam_disi_soru_zinciri_bitirir(adimlar):
    istekler = adimlar(cozumle={**COZUMLEME, "kapsamda": False, "kapsam_nedeni": "Kira hukuku."})
    sonuc = asistan.yanitla("Kira artışı ne kadar?")
    assert sonuc["durum"] == "kapsam_disi" and "Kira hukuku." in sonuc["yanit"]
    assert len(istekler) == 1


def test_denetim_sorun_bulursa_duzeltilmis_yanit_kullanilir(adimlar):
    taslak = {**CEVAP, "yanit": "6 hafta"}
    adimlar(cozumle=COZUMLEME, yanitla=taslak, denetle={**DENETIM, "sorunlar": ["Süre yanlış."]})
    sonuc = asistan.yanitla("soru")
    assert sonuc["yanit"] == "8 hafta" and sonuc["taslak"]["yanit"] == "6 hafta"


def test_denetim_sorun_bulmazsa_taslak_degismez(adimlar):
    adimlar(cozumle=COZUMLEME, yanitla={**CEVAP, "yanit": "taslak"}, denetle=DENETIM)
    assert asistan.yanitla("soru")["yanit"] == "taslak"


def test_modele_verilmeyen_maddeye_atif_silinir(adimlar):
    adimlar(cozumle=COZUMLEME, yanitla={**CEVAP, "dayanak": ["4857-17", "4857-999"]},
            denetle=DENETIM)
    assert asistan.yanitla("soru")["dayanak"] == ["4857-17"]


def test_bozuk_json_anlasilir_hata_verir(adimlar):
    adimlar(v2="Merhaba, süreniz 8 hafta.")
    with pytest.raises(asistan.GecersizCikti):
        asistan.yanitla("soru", "v2")


def test_kod_blogu_icindeki_json_okunur():
    assert asistan.coz(f"```json\n{json.dumps(CEVAP)}\n```", asistan.Cevap).yanit == "8 hafta"
