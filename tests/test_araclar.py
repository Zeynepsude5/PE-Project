"""Hesap araçlarının testleri. Beklenen değerler kanundaki sınırlara göre elle yazıldı."""
import pytest

from app import araclar


@pytest.mark.parametrize("yil, ay, gun, hafta", [
    (0, 4, 0, 2), (0, 5, 29, 2),
    (0, 6, 0, 4), (1, 0, 0, 4), (1, 5, 29, 4),
    (1, 6, 0, 6), (1, 8, 0, 6), (3, 0, 0, 6),
    (3, 0, 1, 8), (3, 6, 0, 8), (10, 0, 0, 8),
])
def test_ihbar_suresi_sinirlari(yil, ay, gun, hafta):
    assert araclar.ihbar_suresi(yil, ay, gun)["sonuc"] == {"ihbar_suresi_hafta": hafta}


def test_ihbar_tazminati():
    # 45.000 / 30 = 1.500 TL günlük, 8 hafta = 56 gün
    assert araclar.ihbar_suresi(4, aylik_brut_ucret=45000)["sonuc"]["ihbar_tazminati_tl"] == 84000


@pytest.mark.parametrize("yil, ay, yas, gun", [
    (0, 11, None, 0), (1, 0, None, 14), (5, 0, None, 14),
    (5, 6, None, 14),               # 6. hizmet yılı henüz dolmadı
    (6, 0, None, 20), (14, 11, None, 20), (15, 0, None, 26),
    (1, 0, 17, 20), (1, 0, 18, 20), (1, 0, 19, 14),
    (2, 0, 49, 14), (2, 0, 50, 20), (20, 0, 55, 26),
    (0, 8, 52, 0),                  # yaş kuralı 1 yıl şartını kaldırmaz
])
def test_yillik_izin_sinirlari(yil, ay, yas, gun):
    assert araclar.yillik_izin(yil, ay, yas)["sonuc"]["yillik_izin_gun"] == gun


def test_fazla_mesai():
    # 45.000 / 225 = 200 TL saatlik, yüzde 50 zamla 300 TL
    assert araclar.fazla_mesai(45000, fazla_saat=5)["sonuc"]["fazla_mesai_ucreti_tl"] == 1500
    assert araclar.fazla_mesai(45000, haftalik_saat=52)["sonuc"] == {
        "fazla_calisma_saati": 7, "fazla_mesai_ucreti_tl": 2100}
    assert araclar.fazla_mesai(45000, haftalik_saat=40)["sonuc"]["fazla_mesai_ucreti_tl"] == 0


def test_kidem_tazminati():
    kidem = lambda *g: araclar.kidem_tazminati(*g)["sonuc"]["kidem_tazminati_tl"]
    assert kidem(45000, 4) == 180000
    assert kidem(48000, 6, 6) == 312000
    assert kidem(36500, 1, 0, 10) == 37500
    assert kidem(45000, 0, 11) == 0


@pytest.mark.parametrize("ad, girdiler", [
    ("ihbar_suresi", {"yil": -1}), ("ihbar_suresi", {"yil": 0}),
    ("ihbar_suresi", {"yil": 1, "ay": 12}), ("ihbar_suresi", {}),
    ("fazla_mesai", {"aylik_brut_ucret": 45000}),
    ("fazla_mesai", {"aylik_brut_ucret": 45000, "fazla_saat": 5, "haftalik_saat": 50}),
    ("kidem_tazminati", {"aylik_brut_ucret": 0, "yil": 3}),
    ("olmayan_arac", {}),
])
def test_hatali_girdi_uygulamayi_cokertmez(ad, girdiler):
    assert set(araclar.arac_calistir(ad, girdiler)) == {"hata"}


def test_tanimlar_fonksiyonlarla_uyumlu():
    import inspect
    assert {t["name"] for t in araclar.ARAC_TANIMLARI} == set(araclar.ARACLAR)
    for tanim in araclar.ARAC_TANIMLARI:
        parametreler = inspect.signature(araclar.ARACLAR[tanim["name"]]).parameters
        assert set(tanim["parameters_json_schema"]["properties"]) == set(parametreler)
