"""RAG doğru maddeyi buluyor mu? Cevap anahtarındaki madde ilk 1 ve ilk 5 sonuçta aranır.

Çalıştırma: python -m scripts.rag_olcum [gelistirme|son_test]
Son test grubu, ayarlar kesinleştikten sonra bir kez çalıştırılır.
"""
import json
import sys

from app import ayarlar, rag


def main(grup):
    sorular = json.loads((ayarlar.KOK / "data" / "test_sorulari.json").read_text(encoding="utf-8"))
    sorular = [s for s in sorular if s["grup"] == grup and s["dayanak"]]
    ilk1 = ilk5 = 0
    for soru in sorular:
        bulunan = [m["id"] for m in rag.ara(soru["soru"], 5)]
        sira = bulunan.index(soru["dayanak"]) + 1 if soru["dayanak"] in bulunan else None
        ilk1 += sira == 1
        ilk5 += sira is not None
        print(f"{soru['id']}  aranan {soru['dayanak']:9} sıra {sira or '-'}  {bulunan}")
    print(f"\nİlk 1: {ilk1}/{len(sorular)}   İlk 5: {ilk5}/{len(sorular)}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "gelistirme")
