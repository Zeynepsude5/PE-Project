"""Web sunucusu. Çalıştırma: uvicorn app.main:app

Tarayıcı yalnızca bu sunucuyla konuşur, API anahtarı tarayıcıya hiç gitmez.
"""
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app import asistan, ayarlar, llm, rag

STATIK = ayarlar.KOK / "app" / "static"

app = FastAPI(title="İşçi Hakları Asistanı")
app.mount("/static", StaticFiles(directory=STATIK), name="static")


class Istek(BaseModel):
    soru: str = Field(min_length=3, max_length=1000)
    surum: Literal["v1", "v2", "v3", "v4"] = "v4"


@app.get("/")
def anasayfa():
    return FileResponse(STATIK / "index.html")


@app.post("/api/sor")
def sor(istek: Istek):
    sonuc = asistan.yanitla(istek.soru.strip(), istek.surum)
    maddeler = rag.maddeler()
    alanlar = ("id", "kanun", "madde", "baslik")
    # Ekranda gösterilecek bilgiler eklenir: dayanak maddelerin metni ve aranan maddelerin adı.
    sonuc["dayanak"] = [{k: maddeler[d][k] for k in (*alanlar, "metin", "kaynak")}
                        for d in sonuc["dayanak"] if d in maddeler]
    sonuc["maddeler"] = [{**{k: maddeler[m["id"]][k] for k in alanlar}, "puan": m["puan"]}
                         for m in sonuc["maddeler"]]
    # Hata veren veya yanıtta kullanılmayan araç çağrısının hesap kartı gösterilmez.
    kullanilan = {d["id"] for d in sonuc["dayanak"]}
    sonuc["hesaplar"] = [
        {"ad": a["ad"], **a["cikti"]} for a in sonuc["araclar"]
        if sonuc["durum"] == "cevaplandi" and a["cikti"].get("dayanak") in kullanilan]
    return sonuc


@app.exception_handler(llm.LLMHatasi)
def llm_hatasi(_, hata):
    if isinstance(hata, llm.GunlukKotaDoldu):
        mesaj = "Günlük kullanım sınırı doldu. Lütfen yarın tekrar deneyin."
    elif isinstance(hata, asistan.GecersizCikti):
        mesaj = str(hata)
    else:
        mesaj = "Yapay zekâ servisine şu an ulaşılamıyor. Lütfen biraz sonra tekrar deneyin."
    return JSONResponse({"hata": mesaj}, status_code=503)
