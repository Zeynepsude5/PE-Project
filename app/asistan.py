"""Soruyu yanıtlayan akış. Dört prompt sürümü de buradan çalışır.

v1: zero-shot, kaynaksız           v2: rol, few-shot ve JSON çıktı
v3: v2 + RAG                       v4: v3 + araçlar + prompt zinciri (çözümle, yanıtla, denetle)
"""
import json
from functools import lru_cache
from typing import Literal

from pydantic import BaseModel, ValidationError

from app import araclar, ayarlar, llm, rag

SURUMLER = ("v1", "v2", "v3", "v4")
MADDE_SAYISI = 5


class Cevap(BaseModel):
    durum: Literal["cevaplandi", "eksik_bilgi", "kapsam_disi"]
    yanit: str
    dayanak: list[str]
    eksik_bilgiler: list[str]


class Cozumleme(BaseModel):
    kapsamda: bool
    konu: Literal["ihbar", "yillik_izin", "fazla_mesai", "kidem", "diger"]
    bilgiler: list[str]
    eksik_bilgiler: list[str]
    kapsam_nedeni: str


class Denetim(BaseModel):
    sorunlar: list[str]
    son_yanit: Cevap


class GecersizCikti(llm.LLMHatasi):
    """Modelin yanıtı beklenen JSON yapısında değil."""


@lru_cache
def prompt(ad):
    return (ayarlar.KOK / "prompts" / f"{ad}.md").read_text(encoding="utf-8").strip()


def coz(metin, sema):
    """JSON'u temizleyip şemaya göre doğrular. Şema istenmiş olsa da yanıta güvenilmez."""
    metin = metin.strip().removeprefix("```json").removeprefix("```").removesuffix("```")
    try:
        return sema.model_validate_json(metin.strip())
    except ValidationError as hata:
        raise GecersizCikti("Model geçerli bir yanıt üretemedi, lütfen tekrar deneyin.") from hata


def _blok(ad, icerik):
    """Kullanıcı mesajının bölümlerini etiketle ayırır: <soru>...</soru>"""
    if not isinstance(icerik, str):
        icerik = json.dumps(icerik, ensure_ascii=False, indent=1)
    return f"<{ad}>\n{icerik}\n</{ad}>"


def _madde_metni(maddeler):
    return "\n\n".join(f"[{m['id']}] {m['kanun']} sayılı Kanun madde {m['madde']}: "
                       f"{m['baslik']}\n{m['metin']}" for m in maddeler)


def _sonuc(cevap, yanitlar, maddeler=(), **ek):
    return {
        **cevap.model_dump(),
        "maddeler": [{"id": m["id"], "puan": m["puan"]} for m in maddeler],
        "araclar": [c for y in yanitlar for c in y.arac_cagrilari],
        "istek_sayisi": sum(y.istek_sayisi for y in yanitlar),
        "girdi_token": sum(y.girdi_token for y in yanitlar),
        "cikti_token": sum(y.cikti_token for y in yanitlar),
        "sure_sn": round(sum(y.sure_sn for y in yanitlar), 2),
        **ek,
    }


def _v1(soru):
    yanit = llm.uret(prompt("v1"), soru, etiket="v1")
    return {"durum": None, "yanit": yanit.metin, "dayanak": [], "eksik_bilgiler": [],
            "maddeler": [], "araclar": [], "istek_sayisi": yanit.istek_sayisi,
            "girdi_token": yanit.girdi_token, "cikti_token": yanit.cikti_token,
            "sure_sn": yanit.sure_sn}


def _v2(soru):
    yanit = llm.uret(prompt("v2"), _blok("soru", soru), Cevap, "v2")
    return _sonuc(coz(yanit.metin, Cevap), [yanit])


def _v3(soru):
    maddeler = rag.ara(soru, MADDE_SAYISI)
    mesaj = _blok("kanun_maddeleri", _madde_metni(maddeler)) + "\n\n" + _blok("soru", soru)
    yanit = llm.uret(prompt("v3"), mesaj, Cevap, "v3")
    return _sonuc(coz(yanit.metin, Cevap), [yanit], maddeler)


def _v4(soru):
    # 1. Çözümle: kapsam, konu ve eksik bilgiler
    y1 = llm.uret(prompt("v4_1_cozumle"), _blok("soru", soru), Cozumleme, "v4-cozumle")
    cozumleme = coz(y1.metin, Cozumleme)
    if not cozumleme.kapsamda:
        # Kapsam dışı soru yanıt adımına hiç gitmez.
        cevap = Cevap(durum="kapsam_disi", dayanak=[], eksik_bilgiler=[], yanit=(
            f"Bu soruya yanıt veremiyorum. {cozumleme.kapsam_nedeni} İhbar, yıllık izin, fazla "
            "mesai, kıdem tazminatı ve diğer İş Kanunu haklarınız konusunda yardımcı olabilirim."))
        return _sonuc(cevap, [y1], cozumleme=cozumleme.model_dump())

    # 2. Yanıtla: kanun maddeleri (RAG) ve hesap araçlarıyla
    maddeler = rag.ara(soru, MADDE_SAYISI)
    kaynak = _blok("kanun_maddeleri", _madde_metni(maddeler))
    on_inceleme = cozumleme.model_dump(include={"konu", "bilgiler", "eksik_bilgiler"})
    y2 = llm.uret(prompt("v4_2_yanitla"),
                  "\n\n".join([kaynak, _blok("on_inceleme", on_inceleme), _blok("soru", soru)]),
                  Cevap, "v4-yanitla",
                  araclar=None if cozumleme.konu == "diger" else araclar.ARAC_TANIMLARI,
                  calistir=araclar.arac_calistir)
    taslak = coz(y2.metin, Cevap)

    # 3. Denetle: taslak, kaynak ve araç sonuçlarıyla karşılaştırılır
    y3 = llm.uret(prompt("v4_3_denetle"),
                  "\n\n".join([kaynak, _blok("arac_sonuclari", y2.arac_cagrilari),
                               _blok("soru", soru), _blok("taslak", taslak.model_dump())]),
                  Denetim, "v4-denetle")
    denetim = coz(y3.metin, Denetim)
    cevap = denetim.son_yanit if denetim.sorunlar else taslak

    # Kodla son kontrol: modele verilmeyen bir maddeye atıf yapılamaz.
    gecerli = {m["id"] for m in maddeler} | {c["cikti"].get("dayanak") for c in y2.arac_cagrilari}
    cevap = cevap.model_copy(update={"dayanak": [d for d in cevap.dayanak if d in gecerli]})
    return _sonuc(cevap, [y1, y2, y3], maddeler, cozumleme=cozumleme.model_dump(),
                  taslak=taslak.model_dump(), sorunlar=denetim.sorunlar)


def yanitla(soru, surum="v4"):
    """Soruyu istenen prompt sürümüyle yanıtlar ve ekranda gereken her şeyi döndürür."""
    return {"v1": _v1, "v2": _v2, "v3": _v3, "v4": _v4}[surum](soru)
