"""test_sonuclari/*.json dosyalarından karşılaştırma tablosu üretir (test_sonuclari/OZET.md).

Çalıştırma: python -m scripts.ozet_tablo
"""
import json

from app import ayarlar
from app.asistan import SURUMLER
from scripts.degerlendir import SONUC_KLASORU, _oran

GRUPLAR = {
    "son_test": "Son test (28 soru)",
    "gelistirme": "Geliştirme (16 soru)",
    "ek_gelistirme": "Ek geliştirme (10 soru)",
}
SUTUNLAR = [("Hesap", "hesap"), ("Kanun bilgisi", "kanun_bilgisi"),
            ("Eksik bilgi", "eksik_bilgi"), ("Kapsam dışı", "kapsam_disi")]


def rag_orani(kayitlar):
    """Doğru madde aranan ilk 5 madde içinde mi? Aramaya hiç gitmeyen sorular sayılmaz."""
    aranan = [k for k in kayitlar if k["beklenen_madde"] and k.get("cevap", {}).get("maddeler")]
    if not aranan:
        return "-"
    bulunan = sum(k["beklenen_madde"] in [m["id"] for m in k["cevap"]["maddeler"]] for k in aranan)
    return f"{bulunan}/{len(aranan)}"


def satir(surum, kayitlar):
    cevaplar = [k["cevap"] for k in kayitlar if "cevap" in k]
    n = len(cevaplar)
    gecersiz = sum(k.get("hata", "").startswith("GecersizCikti") for k in kayitlar)
    return [surum.upper(), f"**{_oran(kayitlar, 'dogru')}**",
            *[_oran(kayitlar, "dogru", tur) for _, tur in SUTUNLAR],
            _oran(kayitlar, "madde"), rag_orani(kayitlar),
            "-" if surum == "v1" else f"{len(kayitlar) - gecersiz}/{len(kayitlar)}",
            f"{sum(c['istek_sayisi'] for c in cevaplar) / n:.1f}".replace(".", ","),
            str(round(sum(c["girdi_token"] + c["cikti_token"] for c in cevaplar) / n)),
            f"{sorted(c['sure_sn'] for c in cevaplar)[n // 2]:.1f}".replace(".", ",")]


def main():
    baslik = ["Sürüm", "Doğru", *[ad for ad, _ in SUTUNLAR], "Doğru madde", "RAG ilk 5",
              "Geçerli JSON", "İstek/soru", "Token/soru", "Ortanca süre (sn)"]
    parcalar = ["# Test sonuçları", "Bu dosyayı `python -m scripts.ozet_tablo` üretir. "
                "Ayrıntılı yanıtlar aynı klasördeki JSON dosyalarındadır."]
    for grup, ad in GRUPLAR.items():
        satirlar = []
        for surum in SURUMLER:
            dosya = SONUC_KLASORU / f"{grup}_{surum}.json"
            if dosya.exists():
                satirlar.append(satir(surum, json.loads(dosya.read_text(encoding="utf-8"))))
        if satirlar:
            tablo = [baslik, ["---"] * len(baslik), *satirlar]
            parcalar += [f"## {ad}", "\n".join("| " + " | ".join(s) + " |" for s in tablo)]
    (SONUC_KLASORU / "OZET.md").write_text("\n\n".join(parcalar) + "\n", encoding="utf-8")
    print("\n\n".join(parcalar))


if __name__ == "__main__":
    main()
