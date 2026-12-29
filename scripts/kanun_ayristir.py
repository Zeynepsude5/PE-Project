"""Kanun PDF'lerini maddelere ayırır ve data/kanun_maddeleri.json dosyasını yazar.

Çalıştırma (repo kökünden):  python scripts/kanun_ayristir.py
Gereksinim: pdftotext komutu (poppler-utils). Ek Python paketi gerekmez.

İzlenen adımlar:
  1. PDF -> düz metin (pdftotext -layout)
  2. Sayfa altı dipnotlarını ve dipnot işaretlerini sil
  3. Kanun sonundaki tabloları ve bölüm başlıklarını sil
  4. "Madde N -" satırlarından bölerek maddeleri çıkar
  5. Mülga ve geçici maddeleri atla, kalanları JSON olarak yaz
"""

import json
import re
import subprocess
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
KAYNAK_KLASORU = KOK / "data" / "kaynak"
CIKTI = KOK / "data" / "kanun_maddeleri.json"
ERISIM_TARIHI = "2026-12-29"
ADRES = "https://www.mevzuat.gov.tr/MevzuatMetin/1.5.{}.pdf"

# Örnekler: "Madde 17 - ...", "Madde 4 -Aşağıda", "Madde 87 (Mülga", "Ek Madde 2 – ..."
MADDE_SATIRI = re.compile(r"^\s*(Ek |Geçici |Ek Geçici )?Madde (\d+)\s*(?:[-–]|(?=\())\s*(.*)$")

# Kanunun bittiği, değişiklik tablolarının başladığı satır
KANUN_SONU = re.compile(r"^\s*\d+ SAYILI (ANA )?KANUNA ", re.MULTILINE)

# Kelimeye boşluksuz yapışan dipnot işareti: "katılmak.6", "çalışma5", "(…)28", "sorumludur.3 4"
# Tarihler (22/5/2003) ve "Madde 17" gibi boşlukla ayrılan sayılar bu kalıba uymaz.
DIPNOT_ISARETI = re.compile(r"((?:[^\W\d_]|…\))[.;]?)(\d \d$|\d{1,4}(?=\s|$))")

# Metni yalnızca "(Mülga: ... md.)" notundan oluşan madde
TAMAMEN_MULGA = re.compile(r"^\(Mülga\s*:[^)]*\)$")


def pdf_metni(pdf_yolu):
    """PDF'i metne çevirir. Sayfalar birbirinden \\f karakteriyle ayrılır."""
    sonuc = subprocess.run(
        ["pdftotext", "-layout", "-enc", "UTF-8", str(pdf_yolu), "-"],
        capture_output=True, text=True, encoding="utf-8", check=True,
    )
    return sonuc.stdout


def dipnotlari_sil(metin):
    """Her sayfanın altındaki dipnotları ve metin içindeki dipnot işaretlerini siler.

    Dipnot, tek başına bir satırda duran numarayla başlar ve sayfa sonuna kadar sürer.
    Numaralar kanun boyunca 1, 2, 3... diye arttığı için sıradaki numarayı ararız;
    böylece metindeki başka bir sayı yanlışlıkla dipnot sanılmaz.
    """
    satirlar = []
    siradaki = 1
    yarim_dipnot = False  # önceki sayfanın son dipnotu bu sayfaya taştı mı?
    for sayfa in metin.split("\f"):
        sayfa_satirlari = [satir.rstrip() for satir in sayfa.rstrip().splitlines()]
        dipnot_basi = len(sayfa_satirlari)
        for i, satir in enumerate(sayfa_satirlari):
            if satir.strip() == str(siradaki):
                dipnot_basi = min(dipnot_basi, i)
                siradaki += 1

        # Taşan dipnot, bu sayfanın altında boş satırla ayrılmış numarasız bloktur.
        govde_sonu = dipnot_basi
        if yarim_dipnot:
            while govde_sonu > 0 and sayfa_satirlari[govde_sonu - 1]:
                govde_sonu -= 1

        for satir in sayfa_satirlari[:govde_sonu]:
            satirlar.append(DIPNOT_ISARETI.sub(r"\1", satir))

        # Dipnotlar noktayla biter; nokta yoksa cümle sonraki sayfada sürüyordur.
        dipnot_var = dipnot_basi < len(sayfa_satirlari)
        yarim_dipnot = dipnot_var and not sayfa_satirlari[-1].endswith(".")
    return satirlar


def bolum_basliklarini_sil(satirlar):
    """"ÜÇÜNCÜ BÖLÜM" satırını ve altındaki bölüm adını siler."""
    kalan = []
    bolum_adi_bekleniyor = False
    for satir in satirlar:
        if satir.strip().endswith(" BÖLÜM"):
            bolum_adi_bekleniyor = True
        elif bolum_adi_bekleniyor and satir.strip():
            bolum_adi_bekleniyor = False
        else:
            kalan.append(satir)
    return kalan


def basligi_ayir(satirlar):
    """Listenin sonundaki madde başlığını listeden çıkarıp döndürür; başlık yoksa "" döner.

    Başlık, "Madde N" satırından hemen önceki dolu satırdır. Bu satır nokta veya
    parantezle bitiyorsa başlık değil, önceki maddenin son cümlesidir.
    """
    while satirlar and not satirlar[-1].strip():
        satirlar.pop()
    if not satirlar or satirlar[-1].endswith((".", ")")):
        return ""
    return satirlar.pop().strip().rstrip(":")


def paragraflari_birlestir(satirlar):
    """Satır sonlarında bölünmüş cümleleri birleştirir.

    PDF'te yeni fıkra ve bentler (a, b, c...) girintili başlar, devam satırları
    girintisizdir. Girintili satır yeni satır olur, girintisiz satır öncekine eklenir.
    """
    paragraflar = []
    for satir in satirlar:
        if not satir.strip():
            continue
        temiz = " ".join(satir.split())
        if satir.startswith(" ") or not paragraflar:
            paragraflar.append(temiz)
        elif paragraflar[-1].endswith("-"):  # "6/5/2016-" + "6715/3 md." gibi bölünmüş not
            paragraflar[-1] += temiz
        else:
            paragraflar[-1] += " " + temiz
    return "\n".join(paragraflar)


def maddelere_ayir(satirlar, kanun):
    """Satırları maddelere böler; (yürürlükteki maddeler, atlanan maddeler) döndürür."""
    # Önce ham parçalar: her parçada tür, numara, başlık ve satırlar durur.
    parcalar = []
    onceki_satirlar = []
    for satir in satirlar:
        eslesme = MADDE_SATIRI.match(satir)
        if eslesme:
            baslik = basligi_ayir(onceki_satirlar)
            tur, no, ilk_satir = eslesme.groups()
            onceki_satirlar = [ilk_satir]
            parcalar.append(((tur or "").strip(), no, baslik, onceki_satirlar))
        else:
            onceki_satirlar.append(satir)

    maddeler, atlananlar = [], []
    for tur, no, baslik, madde_satirlari in parcalar:
        metin = paragraflari_birlestir(madde_satirlari)
        ad = f"{tur} {no}".strip()
        if "Geçici" in tur or TAMAMEN_MULGA.match(metin):
            atlananlar.append(ad)
            continue
        maddeler.append({
            "id": f"{kanun}-ek{no}" if tur == "Ek" else f"{kanun}-{no}",
            "kanun": kanun,
            "madde": ad,
            "baslik": baslik or f"Madde {ad}",  # 116-118 kanunda başlıksızdır
            "metin": metin,
            "kaynak": ADRES.format(kanun),
            "erisim_tarihi": ERISIM_TARIHI,
        })
    return maddeler, atlananlar


def kanunu_isle(kanun):
    """Bir kanunun PDF'ini baştan sona işler."""
    metin = pdf_metni(KAYNAK_KLASORU / f"{kanun}.pdf")
    metin = KANUN_SONU.split(metin)[0]
    satirlar = bolum_basliklarini_sil(dipnotlari_sil(metin))
    return maddelere_ayir(satirlar, kanun)


def main():
    maddeler, atlananlar = kanunu_isle("4857")
    # 1475 sayılı Kanunun yalnızca 14. maddesi (kıdem tazminatı) yürürlüktedir.
    eski_kanun, _ = kanunu_isle("1475")
    maddeler += [m for m in eski_kanun if m["id"] == "1475-14"]

    CIKTI.write_text(
        json.dumps(maddeler, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"{len(maddeler)} madde yazıldı: {CIKTI.relative_to(KOK)}")
    print("4857'de atlanan (mülga veya geçici):", ", ".join(atlananlar))


if __name__ == "__main__":
    main()
