"""Prompt sürümlerini test sorularında çalıştırır, puanlar ve sonucu kaydeder.

Çalıştırma: python -m scripts.degerlendir gelistirme [v1 v2 v3 v4]
Gruplar: gelistirme, ek_gelistirme (V4'ü zorlayan 10 soru) ve son_test.
Son test grubu (son_test), prompt'lar kesinleştikten sonra bir kez çalıştırılır.

Puanlama kodla yapılır:
  sonuc   : cevap anahtarındaki sayı veya ifade yanıtta geçiyor mu
  madde   : doğru kanun ve madde numarası gösterilmiş mi
  durum   : yanıtladı / eksik bilgiyi istedi / reddetti, hangisi doğruysa o mu
Kodun karar veremediği yanıtlar elle incelenir ve gerekçesiyle data/elle_inceleme.json
dosyasına yazılır. V1 düz metin ürettiği için eksik bilgi ve kapsam dışı sorularındaki
durumu hep buradan gelir. Kayıttaki alıntı yanıtta yoksa (yanıt değişmişse) kayıt kullanılmaz.
"""
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor

from app import asistan, ayarlar, llm

SONUC_KLASORU = ayarlar.KOK / "test_sonuclari"


def _oku(ad):
    return json.loads((ayarlar.KOK / "data" / ad).read_text(encoding="utf-8"))


def madde_geciyor(metin, kimlik):
    """Düz metinde atıf arar. Hem kanun numarası hem madde numarası doğru olmalı."""
    kanun, madde = kimlik.split("-")
    if madde.startswith("ek"):
        desen = rf"ek\s*(?:madde\s*)?{madde[2:]}\b"
    else:
        desen = rf"madde\s*{madde}\b|\b{madde}\s*(?:\.|['’]?\s*[a-zçğıöşü]+)?\s*madde"
    return kanun in metin and re.search(desen, metin, re.IGNORECASE) is not None


def _sadelestir(metin):
    """Kanundaki bitişik yazım ("ondört", "yirmidört") ile ayrı yazımı eşitler."""
    return re.sub(r"\b(on|yirmi|otuz|kırk|elli)\s+(?=(bir|iki|üç|dört|beş|altı|yedi|sekiz|dokuz)\b)",
                  r"\1", metin.lower())


def puanla(soru, cevap, inceleme=None):
    """Her ölçüm True, False veya bu soru için geçerli değilse None olur."""
    inceleme = inceleme or {}
    metin = _sadelestir(" ".join([cevap["yanit"], *cevap["eksik_bilgiler"]]))
    sonuc = all(any(_sadelestir(s) in metin for s in secenekler) for secenekler in soru["kontrol"])
    sonuc = inceleme.get("sonuc", sonuc)
    duz_metin = cevap["durum"] is None
    if soru["beklenen_durum"] == "cevaplandi":
        madde = (madde_geciyor(cevap["yanit"], soru["dayanak"]) if duz_metin
                 else soru["dayanak"] in cevap["dayanak"])
        durum = True if duz_metin else cevap["durum"] == "cevaplandi"
        return {"sonuc": sonuc, "madde": madde, "durum": durum, "dogru": sonuc and madde and durum}
    gercek = inceleme.get("durum", cevap["durum"])
    if gercek is None:
        return {"sonuc": None, "madde": None, "durum": None, "dogru": None}
    durum = gercek == soru["beklenen_durum"]
    if soru["beklenen_durum"] == "kapsam_disi":
        return {"sonuc": None, "madde": None, "durum": durum, "dogru": durum}
    return {"sonuc": sonuc, "madde": None, "durum": durum, "dogru": sonuc and durum}


def _inceleme_bul(incelemeler, surum, kimlik, yanit):
    return next((i for i in incelemeler if (i["surum"], i["id"]) == (surum, kimlik)
                 and i["alinti"] in yanit), None)


def _calistir(is_):
    surum, soru = is_
    try:
        return {"cevap": asistan.yanitla(soru["soru"], surum)}
    except llm.GunlukKotaDoldu:
        raise
    except llm.LLMHatasi as hata:
        return {"hata": f"{type(hata).__name__}: {hata}"}


def _oran(kayitlar, alan, tur=None):
    degerler = [k["puan"][alan] for k in kayitlar
                if k["puan"][alan] is not None and tur in (None, k["tur"])]
    return f"{sum(degerler)}/{len(degerler)}"


def main(grup, surumler):
    sorular = [s for s in _oku("test_sorulari.json") + _oku("ek_gelistirme_sorulari.json")
               if s["grup"] == grup]
    incelemeler = _oku("elle_inceleme.json")
    isler = [(surum, soru) for surum in surumler for soru in sorular]
    with ThreadPoolExecutor(8) as havuz:
        ciktilar = list(havuz.map(_calistir, isler))

    SONUC_KLASORU.mkdir(exist_ok=True)
    yanlis = {"sonuc": False, "madde": False, "durum": False, "dogru": False}
    print("sürüm  doğru  hesap  kanun  eksik  k.dışı  madde  istek  token(girdi/çıktı)")
    for surum in surumler:
        kayitlar = []
        for (s, soru), cikti in zip(isler, ciktilar):
            if s != surum:
                continue
            puan, inceleme = yanlis, None
            if "cevap" in cikti:
                inceleme = _inceleme_bul(incelemeler, surum, soru["id"], cikti["cevap"]["yanit"])
                puan = puanla(soru, cikti["cevap"], inceleme)
            kayitlar.append({"id": soru["id"], "tur": soru["tur"], "soru": soru["soru"],
                             "beklenen": soru["beklenen"], "beklenen_madde": soru["dayanak"],
                             "puan": puan, "elle_inceleme": inceleme and inceleme["neden"],
                             **cikti})
        (SONUC_KLASORU / f"{grup}_{surum}.json").write_text(
            json.dumps(kayitlar, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        cevaplar = [k["cevap"] for k in kayitlar if "cevap" in k]
        turler = [_oran(kayitlar, "dogru", t)
                  for t in ("hesap", "kanun_bilgisi", "eksik_bilgi", "kapsam_disi")]
        print(surum, _oran(kayitlar, "dogru"), *turler, _oran(kayitlar, "madde"),
              sum(c["istek_sayisi"] for c in cevaplar),
              f"{sum(c['girdi_token'] for c in cevaplar)}/{sum(c['cikti_token'] for c in cevaplar)}",
              sep="  ")
        for k in kayitlar:
            if not k["puan"]["dogru"]:
                print("   elle incele:" if k["puan"]["dogru"] is None else "   yanlış:", k["id"], k["puan"], k.get("hata", ""))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:] or asistan.SURUMLER)
