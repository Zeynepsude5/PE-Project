"""RAG aramasının testleri. Embedding isteği atılmaz, küçük sahte vektörler kullanılır."""
import json

import pytest

from app import llm, rag


def test_benzerlik():
    assert rag.benzerlik([1, 0], [2, 0]) == pytest.approx(1)   # uzunluk önemsiz, yön önemli
    assert rag.benzerlik([1, 0], [0, 1]) == pytest.approx(0)


def test_uzun_madde_metin_kaybetmeden_bolunur():
    fikralar = [f"{i}. fıkra " + "a" * 900 for i in range(6)]
    madde = {"id": "x", "madde": "9", "baslik": "Deneme", "metin": "\n".join(fikralar)}
    parcalar = rag.parcala(madde)
    assert len(parcalar) > 1
    assert all(p.startswith("Deneme (madde 9)\n") for p in parcalar)
    assert "".join(p.split("\n", 1)[1] for p in parcalar).split("\n")[:-1] == fikralar


def test_en_yakin_madde_once_gelir_ve_tekrarlanmaz(monkeypatch):
    parcalar = [{"id": "a", "vektor": [0, 1]}, {"id": "b", "vektor": [1, 0]},
                {"id": "a", "vektor": [1, 1]}]
    monkeypatch.setattr(rag, "_vektorler", lambda: parcalar)
    monkeypatch.setattr(rag, "maddeler", lambda: {"a": {"id": "a"}, "b": {"id": "b"}})
    monkeypatch.setattr(llm, "vektor_uret", lambda metinler, gorev: [[1, 0]])
    assert [m["id"] for m in rag.ara("soru")] == ["b", "a"]


def test_vektor_dosyasi_kanun_verisiyle_uyumlu():
    veri = json.loads(rag.VEKTOR_DOSYASI.read_text(encoding="utf-8"))
    aranacak = set(rag.maddeler()) - rag.ARAMA_DISI
    assert {p["id"] for p in veri["parcalar"]} == aranacak
    assert {len(p["vektor"]) for p in veri["parcalar"]} == {768}
