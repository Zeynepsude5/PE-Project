"""data/kanun_maddeleri.json dosyasının doğruluğunu denetleyen testler.

Çalıştırma (repo kökünden):  pytest tests/test_kanun_verisi.py
"""

import json
import re
from pathlib import Path

VERI_YOLU = Path(__file__).resolve().parent.parent / "data" / "kanun_maddeleri.json"
MADDELER = json.loads(VERI_YOLU.read_text(encoding="utf-8"))
METINLER = {m["id"]: m["metin"] for m in MADDELER}

ALANLAR = {"id", "kanun", "madde", "baslik", "metin", "kaynak", "erisim_tarihi"}

# Asistanın cevaplarının dayanacağı, mutlaka bulunması gereken maddeler
KRITIK_MADDELER = [
    "4857-4", "4857-15", "4857-17", "4857-18", "4857-20", "4857-21", "4857-24",
    "4857-25", "4857-27", "4857-32", "4857-34", "4857-41", "4857-46", "4857-47",
    "4857-53", "4857-56", "4857-59", "4857-63", "4857-68", "4857-69", "4857-74",
    "4857-ek2", "1475-14",
]

# Tamamı yürürlükten kaldırılmış maddeler
MULGA_MADDELER = [33, 65, *range(77, 90), 95, 105]


def icerir(madde_id, *ifadeler):
    """Verilen ifadelerin hepsinin madde metninde geçtiğini kontrol eder."""
    for ifade in ifadeler:
        assert ifade in METINLER[madde_id], f"{madde_id} içinde yok: {ifade}"


def test_alanlar_tam():
    for m in MADDELER:
        assert set(m) == ALANLAR, m["id"]


def test_idler_benzersiz():
    assert len(METINLER) == len(MADDELER)


def test_bos_alan_yok():
    for m in MADDELER:
        for alan in ALANLAR:
            assert m[alan].strip(), f"{m['id']}: {alan} boş"


def test_kritik_maddeler_var():
    for madde_id in KRITIK_MADDELER:
        assert madde_id in METINLER, madde_id


def test_yururlukteki_maddeler_eksiksiz():
    """1-122 arasında yalnızca mülga maddeler eksik olmalı."""
    beklenen = {f"4857-{n}" for n in range(1, 123) if n not in MULGA_MADDELER}
    beklenen |= {"4857-ek1", "4857-ek2", "4857-ek3", "1475-14"}
    assert set(METINLER) == beklenen


def test_dipnot_kalintisi_yok():
    # Kelimeye yapışık sayı: "katılmak.6", "çalışma5", "(…)28"
    yapisik_sayi = re.compile(r"(?:[^\W\d_]|…\))[.;]?\d{1,4}(?=\s|$)")
    for m in MADDELER:
        for alan in ("baslik", "metin"):
            assert not yapisik_sayi.search(m[alan]), f"{m['id']}: {alan}"
        # Dipnotlar hep "... ibaresi ... değiştirilmiştir/eklenmiştir" diye yazılır
        assert "ibaresi" not in m["metin"], m["id"]


def test_sonraki_sayfaya_tasan_dipnot_temizlendi():
    """Madde 30'da bir dipnot sonraki sayfaya taşar; fıkra kesintisiz devam etmeli."""
    icerir("4857-30", "gider veya maliyet unsuru olarak dikkate alınmaz.")


def test_baslik_ve_tablo_kalintisi_yok():
    for m in MADDELER:
        assert "BÖLÜM" not in m["metin"], m["id"]
        assert "MEVZUATIN" not in m["metin"], m["id"]
        assert not re.search(r"^(Ek |Geçici )?Madde \d+ ?[-–]", m["metin"], re.MULTILINE), m["id"]
        # Sonraki maddenin başlığı metnin sonunda kalsaydı son satır noktasız biterdi
        assert m["metin"].endswith((".", ")")), m["id"]


def test_basliklar_dogru():
    basliklar = {m["id"]: m["baslik"] for m in MADDELER}
    assert basliklar["4857-17"] == "Süreli fesih"
    assert basliklar["4857-14"] == "Çağrı üzerine çalışma ve uzaktan çalışma"
    assert basliklar["4857-32"] == "Ücret ve ücretin ödenmesi"
    assert basliklar["4857-ek2"] == "Mazeret izni"
    assert basliklar["1475-14"] == "Kıdem tazminatı"


def test_gercek_sayilar_korundu():
    icerir("4857-4", "50'den az işçi", "(50 dahil)", "507 sayılı")
    icerir("4857-63", "(Ek cümle: 6/5/2016-6715/3 md.)")
    icerir("4857-69", "20.00'de", "06.00'ya")
    icerir("1475-14", "12/7/1975 tarihinden", "% 50 hisseden")


def test_bentler_ayri_satirda():
    satirlar = METINLER["4857-17"].split("\n")
    for bent in ("a) ", "b) ", "c) ", "d) "):
        assert any(s.startswith(bent) for s in satirlar), bent


def test_madde_17_bildirim_sureleri():
    icerir("4857-17", "iki hafta sonra", "dört hafta sonra", "altı hafta sonra", "sekiz hafta sonra")


def test_madde_41_fazla_calisma():
    icerir("4857-41", "yüzde elli yükseltilmesi", "ikiyüzyetmiş saatten fazla olamaz")


def test_madde_53_yillik_izin():
    icerir("4857-53", "ondört günden", "yirmi günden", "yirmialtı günden")


def test_madde_74_analik_izni():
    icerir("4857-74", "doğumdan sonra onaltı hafta", "toplam yirmidört haftalık süre")


def test_ek_madde_2_mazeret_izni():
    icerir("4857-ek2", "eşinin doğum yapması hâlinde ise on gün")


def test_kidem_tazminati():
    icerir("1475-14", "her geçen tam yıl için işverence işçiye 30 günlük ücreti tutarında")
