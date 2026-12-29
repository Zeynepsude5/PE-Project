"""Puanlama kuralları."""
import json

import pytest

from scripts.degerlendir import _inceleme_bul, madde_geciyor, puanla

SORU = {"id": "X", "kontrol": [["84.000", "84000"]], "beklenen_durum": "cevaplandi",
        "dayanak": "4857-17"}


def cevap(**ek):
    return {"durum": "cevaplandi", "yanit": "", "dayanak": [], "eksik_bilgiler": [], **ek}


@pytest.mark.parametrize("metin, kimlik, beklenen", [
    ("4857 sayılı İş Kanunu, **Madde 17**", "4857-17", True),
    ("4857 sayılı İş Kanunu'nun 17. maddesi", "4857-17", True),
    ("4857 sayılı Kanun'un 17'nci maddesi", "4857-17", True),
    ("4855 sayılı İş Kanunu, Madde 17", "4857-17", False),   # yanlış kanun numarası
    ("4857 sayılı İş Kanunu, Madde 175", "4857-17", False),
    ("4857 sayılı Kanun ek madde 2", "4857-ek2", True),
])
def test_duz_metinde_atif(metin, kimlik, beklenen):
    assert madde_geciyor(metin, kimlik) is beklenen


def test_sayi_madde_ve_durum_birlikte_dogru_olmali():
    assert puanla(SORU, cevap(yanit="84.000 TL", dayanak=["4857-17"]))["dogru"]
    assert not puanla(SORU, cevap(yanit="83.140 TL", dayanak=["4857-17"]))["dogru"]
    assert not puanla(SORU, cevap(yanit="84.000 TL", dayanak=["4857-18"]))["dogru"]


def test_v1_durumu_elle_incelemeden_gelir():
    soru = {**SORU, "beklenen_durum": "kapsam_disi", "kontrol": [], "dayanak": None}
    assert puanla(soru, cevap(durum=None), {"durum": "kapsam_disi"})["dogru"] is True
    assert puanla(soru, cevap(durum=None), {"durum": "cevaplandi"})["dogru"] is False
    assert puanla(soru, cevap(durum=None))["dogru"] is None


def test_elle_inceleme_otomatik_sonucu_duzeltir():
    c = cevap(yanit="1,5 saat; kural 1 saat", dayanak=["4857-17"])
    soru = {**SORU, "kontrol": [["1 saat"]]}
    assert puanla(soru, c)["sonuc"] and not puanla(soru, c, {"sonuc": False})["sonuc"]


def test_bitisik_ve_ayri_yazim_esit():
    soru = {**SORU, "kontrol": [["on dört gün"]]}
    assert puanla(soru, cevap(yanit="en az ondört gün"))["sonuc"]
    assert puanla(soru, cevap(yanit="en az on dört gün"))["sonuc"]


def test_yanit_degisirse_eski_inceleme_kullanilmaz():
    kayit = [{"surum": "v1", "id": "X", "alinti": "eski metin", "durum": "kapsam_disi"}]
    assert _inceleme_bul(kayit, "v1", "X", "burada eski metin var")
    assert _inceleme_bul(kayit, "v1", "X", "yeni yanıt") is None


def test_elle_inceleme_kayitlari_kayitli_yanitlarla_eslesir():
    """Her kayıttaki alıntı, test_sonuclari klasöründeki yanıtta gerçekten geçmeli."""
    from scripts.degerlendir import SONUC_KLASORU, _oku
    for kayit in _oku("elle_inceleme.json"):
        grup = "gelistirme" if kayit["id"].startswith("G") else "son_test"
        dosya = SONUC_KLASORU / f"{grup}_{kayit['surum']}.json"
        satir = next(k for k in json.loads(dosya.read_text(encoding="utf-8"))
                     if k["id"] == kayit["id"])
        assert satir["elle_inceleme"] == kayit["neden"], (kayit["surum"], kayit["id"])
