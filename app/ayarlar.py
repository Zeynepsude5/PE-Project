"""Uygulama ayarları. Gizli bilgiler .env dosyasından okunur."""
import os
from pathlib import Path

from dotenv import load_dotenv

KOK = Path(__file__).resolve().parent.parent
load_dotenv(KOK / ".env")

API_ANAHTARI = os.getenv("GEMINI_API_KEY", "").strip()
# Model adı sabit yazılır; "latest" kullanılırsa davranış habersiz değişebilir.
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
EMBEDDING_MODELI = os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001")

SICAKLIK = 0.1  # Düşük değer: tutarlı ve tekrarlanabilir yanıt
EN_FAZLA_TOKEN = 2048
ZAMAN_ASIMI_SN = 60
DENEME_SAYISI = 4
DAKIKALIK_ISTEK = 14  # ücretsiz katmanın sınırı 15

ONBELLEK_KLASORU = KOK / ".cache"
GUNLUK_DOSYASI = KOK / "gunlukler" / "istekler.jsonl"
