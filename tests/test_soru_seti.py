"""Test sorularının tutarlılık kontrolü. Yapay zekaya istek atılmaz.

Cevap anahtarındaki sayılar hesap araçlarıyla, madde numaraları kanun verisiyle karşılaştırılır.
"""
import json
from collections import Counter
from pathlib import Path

from app.araclar import arac_calistir

VERI = Path(__file__).resolve().parent.parent / "data"
SORULAR = json.loads((VERI / "test_sorulari.json").read_text(encoding="utf-8"))
MADDELER = {m["id"] for m in json.loads((VERI / "kanun_maddeleri.json").read_text(encoding="utf-8"))}


def test_soru_sayilari():
    assert Counter(s["grup"] for s in SORULAR) == {"gelistirme": 16, "son_test": 28}
    assert Counter((s["grup"], s["tur"]) for s in SORULAR) == {
        ("gelistirme", "hesap"): 6, ("gelistirme", "kanun_bilgisi"): 4,
        ("gelistirme", "eksik_bilgi"): 3, ("gelistirme", "kapsam_disi"): 3,
        ("son_test", "hesap"): 11, ("son_test", "kanun_bilgisi"): 7,
        ("son_test", "eksik_bilgi"): 5, ("son_test", "kapsam_disi"): 5,
    }


def test_soru_ve_idler_tekrarsiz():
    # Aynı soru iki grupta birden olursa son test güvenilir olmaz.
    assert len({s["id"] for s in SORULAR}) == len({s["soru"] for s in SORULAR}) == len(SORULAR)


def test_dayanak_maddeler_veride_var():
    for soru in SORULAR:
        assert soru["dayanak"] is None or soru["dayanak"] in MADDELER, soru["id"]


def test_hesap_cevaplari_araclarla_ayni():
    for soru in (s for s in SORULAR if s["tur"] == "hesap"):
        cikti = arac_calistir(soru["arac"]["ad"], soru["arac"]["girdiler"])
        assert cikti["dayanak"] == soru["dayanak"], soru["id"]
        sayilar = {f"{deger:,.0f}".replace(",", ".") for deger in cikti["sonuc"].values()}
        for secenekler in soru["kontrol"]:
            assert secenekler[0].split()[0] in sayilar, (soru["id"], cikti["sonuc"])
