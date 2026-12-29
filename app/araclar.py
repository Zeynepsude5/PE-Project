"""Hesap araçları. Model hesabı kendisi yapmaz, bu fonksiyonları çağırır (tool calling).

Her araç aynı yapıda sözlük döndürür: sonuç, hesabın açıklaması, dayanak madde ve uyarı.
Tutarlar brüttür. Kurallar kanun metninden alınmıştır, madde numaraları yanlarındadır.
"""

HAFTALIK_SINIR_SAAT = 45   # 4857 madde 41 ve 63
AYLIK_SAAT = 225           # 30 gün x 7,5 saat. Kanunda yazmaz, yaygın uygulamadır.


def _tl(tutar):
    """84000 -> '84.000,00 TL'"""
    return f"{tutar:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".") + " TL"


def _sure_kontrol(yil, ay, gun):
    if yil < 0 or not 0 <= ay <= 11 or not 0 <= gun <= 30:
        raise ValueError("Çalışma süresi geçersiz: yıl 0 veya üstü, ay 0-11, gün 0-30 olmalı.")
    if yil == ay == gun == 0:
        raise ValueError("Çalışma süresi gerekli.")


def _ucret_kontrol(ucret):
    if ucret <= 0:
        raise ValueError("Aylık brüt ücret sıfırdan büyük olmalı.")


def ihbar_suresi(yil, ay=0, gun=0, aylik_brut_ucret=None):
    """Bildirim süresi ve ücret verilirse ihbar tazminatı (4857 madde 17)."""
    _sure_kontrol(yil, ay, gun)
    toplam_ay = yil * 12 + ay + gun / 30
    if toplam_ay < 6:
        hafta = 2
    elif toplam_ay < 18:
        hafta = 4
    elif toplam_ay <= 36:   # "üç yıldan fazla" dendiği için tam 3 yıl bu dilimdedir
        hafta = 6
    else:
        hafta = 8

    sonuc = {"ihbar_suresi_hafta": hafta}
    hesap = f"Çalışma süresine göre bildirim süresi {hafta} hafta."
    if aylik_brut_ucret is not None:
        _ucret_kontrol(aylik_brut_ucret)
        tutar = round(aylik_brut_ucret / 30 * hafta * 7, 2)
        sonuc["ihbar_tazminati_tl"] = tutar
        hesap += f" {_tl(aylik_brut_ucret)} / 30 x {hafta * 7} gün = {_tl(tutar)}"
    return {
        "sonuc": sonuc, "hesap": hesap, "dayanak": "4857-17",
        "uyari": "Süreler asgaridir, sözleşmeyle artırılabilir. Tazminat, bildirim süresine "
                 "uyulmadığında gündeme gelir. Tutar brüttür, düzenli yan haklar dahil değildir.",
    }


def yillik_izin(yil, ay=0, yas=None):
    """Yıllık ücretli izin günü (4857 madde 53). İzin, tamamlanan hizmet yılına göre doğar."""
    _sure_kontrol(yil, ay, 0)
    if yas is not None and not 14 <= yas <= 100:
        raise ValueError("Yaş geçersiz.")
    if yil < 1:
        gun, hesap = 0, "Yıllık izin için en az 1 yıl çalışmış olmak gerekir."
    else:
        gun = 14 if yil <= 5 else 20 if yil < 15 else 26
        hesap = f"Tamamlanan {yil} hizmet yılı için {gun} gün."
        if yas is not None and (yas <= 18 or yas >= 50) and gun < 20:
            gun = 20
            hesap += " 18 yaş ve altı ile 50 yaş ve üstünde süre en az 20 gündür."
    return {
        "sonuc": {"yillik_izin_gun": gun}, "hesap": hesap, "dayanak": "4857-53",
        "uyari": "Süreler asgaridir, sözleşmeyle artırılabilir.",
    }


def fazla_mesai(aylik_brut_ucret, fazla_saat=None, haftalik_saat=None):
    """Fazla çalışma ücreti (4857 madde 41). Fazla saat ya da haftalık toplam saat verilir."""
    _ucret_kontrol(aylik_brut_ucret)
    if (fazla_saat is None) == (haftalik_saat is None):
        raise ValueError("Fazla çalışma saati veya haftalık toplam saatten yalnızca biri verilmeli.")
    if fazla_saat is None:
        if not 0 < haftalik_saat <= 168:
            raise ValueError("Haftalık çalışma saati geçersiz.")
        fazla_saat = max(0, haftalik_saat - HAFTALIK_SINIR_SAAT)
    if fazla_saat < 0:
        raise ValueError("Fazla çalışma saati negatif olamaz.")

    saatlik = aylik_brut_ucret / AYLIK_SAAT
    tutar = round(saatlik * 1.5 * fazla_saat, 2)
    return {
        "sonuc": {"fazla_calisma_saati": fazla_saat, "fazla_mesai_ucreti_tl": tutar},
        "hesap": f"{_tl(aylik_brut_ucret)} / {AYLIK_SAAT} = {_tl(saatlik)} saatlik ücret. "
                 f"{_tl(saatlik)} x 1,5 x {fazla_saat:g} saat = {_tl(tutar)}",
        "dayanak": "4857-41",
        "uyari": "Haftalık 45 saatlik çalışma varsayıldı. 225 saat böleni kanunda yazmaz, "
                 "yaygın uygulamadır. Tutar brüttür.",
    }


def kidem_tazminati(aylik_brut_ucret, yil, ay=0, gun=0):
    """Tahmini brüt kıdem tazminatı (1475 madde 14): her tam yıl için 30 günlük ücret."""
    _sure_kontrol(yil, ay, gun)
    _ucret_kontrol(aylik_brut_ucret)
    if yil < 1:
        tutar, hesap = 0, "Kıdem tazminatı için en az 1 yıl çalışmış olmak gerekir."
    else:
        tutar = round(aylik_brut_ucret * (yil + ay / 12 + gun / 365), 2)
        hesap = f"{_tl(aylik_brut_ucret)} x ({yil} yıl + {ay}/12 + {gun}/365) = {_tl(tutar)}"
    return {
        "sonuc": {"kidem_tazminati_tl": tutar}, "hesap": hesap, "dayanak": "1475-14",
        "uyari": "Hak kazanmak işten ayrılma nedenine bağlıdır. Kıdem tazminatı tavanı "
                 "uygulanmadı, ücret tavanı aşıyorsa gerçek tutar daha düşüktür. Tutar brüttür.",
    }


def _tanim(ad, aciklama, alanlar, zorunlu):
    return {"name": ad, "description": aciklama,
            "parameters_json_schema": {"type": "object", "properties": alanlar,
                                       "required": zorunlu}}


_YIL = {"type": "integer", "description": "Tamamlanan çalışma yılı"}
_AY = {"type": "integer", "description": "Yıldan artan ay, 0-11"}
_GUN = {"type": "integer", "description": "Aydan artan gün, 0-30"}
_UCRET = {"type": "number", "description": "Aylık brüt ücret, TL"}

# Modele gönderilen araç tanımları. Model hangi aracı çağıracağını açıklamalardan seçer.
ARAC_TANIMLARI = [
    _tanim("ihbar_suresi",
           "Bildirim (ihbar) süresini, ücret verilirse ihbar tazminatını hesaplar.",
           {"yil": _YIL, "ay": _AY, "gun": _GUN, "aylik_brut_ucret": _UCRET}, ["yil"]),
    _tanim("yillik_izin", "Yıllık ücretli izin gün sayısını bulur.",
           {"yil": _YIL, "ay": _AY,
            "yas": {"type": "integer", "description": "İşçinin yaşı, söylenmişse"}}, ["yil"]),
    _tanim("fazla_mesai",
           "Fazla mesai ücretini hesaplar. fazla_saat ve haftalik_saat'ten yalnızca biri verilir.",
           {"aylik_brut_ucret": _UCRET,
            "fazla_saat": {"type": "number", "description": "45 saati aşan çalışma saati"},
            "haftalik_saat": {"type": "number", "description": "Haftada çalışılan toplam saat"}},
           ["aylik_brut_ucret"]),
    _tanim("kidem_tazminati", "Tahmini brüt kıdem tazminatını hesaplar.",
           {"aylik_brut_ucret": _UCRET, "yil": _YIL, "ay": _AY, "gun": _GUN},
           ["aylik_brut_ucret", "yil"]),
]

ARACLAR = {f.__name__: f for f in (ihbar_suresi, yillik_izin, fazla_mesai, kidem_tazminati)}


def arac_calistir(ad, girdiler):
    """Modelin istediği aracı çalıştırır. Hata olursa uygulama çökmez, hata modele döner."""
    if ad not in ARACLAR:
        return {"hata": f"Bilinmeyen araç: {ad}"}
    try:
        return ARACLAR[ad](**girdiler)
    except (TypeError, ValueError) as hata:
        return {"hata": str(hata)}
