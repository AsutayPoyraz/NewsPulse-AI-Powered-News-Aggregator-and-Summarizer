# -*- coding: utf-8 -*-
"""
ai_ozetleyici.py
-----------------
Google Gemini API kullanarak metinleri özetleyen modül.

API anahtarı .env dosyasından (GEMINI_API_KEY) okunur.
"""

import os
import time

from dotenv import load_dotenv
import google.generativeai as genai

# .env dosyasındaki değişkenleri ortam değişkenlerine yükle
load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# Kullanılacak model adı. Gerekirse buradan değiştirilebilir.
# Not: "gemini-1.5-flash" Google tarafından kullanımdan kaldırıldı (404 hatası verir).
# Güncel ve hızlı bir model olan "gemini-flash-latest" kullanılıyor.
MODEL_ADI = "gemini-flash-latest"

# Kota/limit hatası durumunda kaç kez tekrar denenecek
# Not: Google'ın GÜNLÜK kota hatası (ör. "limit: 20, ... per day") dakikalar
# içinde kendiliğinden düzelmez; bu yüzden böyle bir hata tespit edilince
# tekrar denemek yerine doğrudan atlanır (aşağıdaki _GUNLUK_KOTA_ASILDI bayrağı).
MAKS_DENEME = 2
# Denemeler arası bekleme süresi (saniye) - sadece geçici/ara sıra oluşan hatalar için
DENEME_BEKLEME_SURESI = 5

_model = None

# BUG FIX: Eskiden bu bayrak kalıcı bir "True/False" idi ve bir kez True
# olduğunda process kapanana kadar (örn. zamanlayici.py ile sürekli açık
# kalan bir süreçte) BİR DAHA ASLA Gemini'ye istek atılmıyordu — kota
# ertesi gün sıfırlanmış olsa bile. Şimdi bunun yerine kotanın aşıldığı
# ZAMAN tutuluyor ve belirli bir bekleme süresinden (KOTA_BEKLEME_SURESI)
# sonra otomatik olarak tekrar denenmeye başlanıyor.
_KOTA_ASILMA_ZAMANI = None  # None = aşılmadı; aksi halde time.time() değeri
KOTA_BEKLEME_SURESI = 60 * 60  # saniye (1 saat) sonra tekrar denemeye başla


def _modeli_hazirla():
    """
    Gemini modelini bir kez oluşturup tekrar kullanılabilir hale getirir.
    API anahtarı tanımlı değilse None döndürür.
    """
    global _model

    if not GEMINI_API_KEY:
        print("[UYARI] GEMINI_API_KEY bulunamadı. .env dosyanızı kontrol edin.")
        return None

    if _model is None:
        try:
            genai.configure(api_key=GEMINI_API_KEY)
            _model = genai.GenerativeModel(MODEL_ADI)
        except Exception as hata:
            print(f"[HATA] Gemini modeli oluşturulamadı: {hata}")
            return None

    return _model


def ozetle(metin: str) -> str:
    """
    Verilen metni Google Gemini API kullanarak Türkçe olarak
    en fazla 3 cümleyle özetler.

    Parametreler:
        metin (str): Özetlenecek haber metni (başlık + açıklama vb.)

    Döndürür:
        str: Türkçe özet metni. Bir hata veya kota aşımı durumunda
        özetleme yapılamadığını belirten kısa bir uyarı metni döndürür,
        exception fırlatmaz.
    """
    global _KOTA_ASILMA_ZAMANI

    if not metin or not metin.strip():
        return "Özetlenecek içerik bulunamadı."

    # Kota daha önce aşıldıysa ve bekleme süresi dolmadıysa, Gemini'ye
    # tekrar istek atmadan direkt atla (zaman + terminal kirliliği tasarrufu).
    # Bekleme süresi dolduysa otomatik olarak tekrar denenir.
    if _KOTA_ASILMA_ZAMANI is not None:
        gecen_sure = time.time() - _KOTA_ASILMA_ZAMANI
        if gecen_sure < KOTA_BEKLEME_SURESI:
            kalan_dakika = int((KOTA_BEKLEME_SURESI - gecen_sure) / 60) + 1
            return f"[Özet alınamadı: API kotası doldu, ~{kalan_dakika} dk sonra tekrar denenecek]"
        else:
            # Bekleme süresi doldu, tekrar denemeye izin ver.
            _KOTA_ASILMA_ZAMANI = None

    model = _modeli_hazirla()
    if model is None:
        return "[Özet alınamadı: Gemini API anahtarı yapılandırılmamış]"

    istem = (
        "Aşağıdaki haber metnini Türkçe olarak, en fazla 3 cümle ile, "
        "net ve tarafsız bir şekilde özetle. Sadece özeti yaz, başka açıklama ekleme.\n\n"
        f"Haber metni:\n{metin}"
    )

    for deneme in range(1, MAKS_DENEME + 1):
        try:
            yanit = model.generate_content(
                istem,
                request_options={"timeout": 30},  # 30 saniyede yanıt gelmezse hata ver
            )
            ozet_metni = (yanit.text or "").strip()
            if ozet_metni:
                return ozet_metni
            return "[Özet alınamadı: Model boş yanıt döndürdü]"

        except Exception as hata:
            hata_metni = str(hata).lower()

            # Kota / rate-limit hatalarını yakala, programı durdurma, uyarı ver
            kota_hatasi_mi = (
                "quota" in hata_metni
                or "rate limit" in hata_metni
                or "429" in hata_metni
                or "resourceexhausted" in hata_metni
            )

            if kota_hatasi_mi:
                # Hata mesajında "per day" / "günlük" geçiyorsa bu kalıcı bir
                # günlük limit demektir; dakikalar içinde tekrar denemenin
                # anlamı yoktur (retry_delay genelde saatler sürer).
                gunluk_limit_mi = "per day" in hata_metni or "daily" in hata_metni

                if gunluk_limit_mi:
                    _KOTA_ASILMA_ZAMANI = time.time()
                    print(
                        "[UYARI] Gemini API günlük kota sınırına ulaşıldı. "
                        f"Sonraki {KOTA_BEKLEME_SURESI // 60} dakika içinde tekrar "
                        "denenmeyecek, sonrasında otomatik olarak tekrar denenecek. "
                        "Ücretsiz plan günlük istek limitiniz dolmuş olabilir; "
                        "yarın tekrar deneyin ya da planınızı yükseltin: "
                        "https://aistudio.google.com/docs/rate-limits"
                    )
                    return "[Özet alınamadı: Günlük API kotası doldu, bu haber atlandı]"

                print(
                    f"[UYARI] Gemini API kotası/sınırı aşılmış olabilir "
                    f"(deneme {deneme}/{MAKS_DENEME})."
                )
                if deneme < MAKS_DENEME:
                    time.sleep(DENEME_BEKLEME_SURESI)
                    continue
                return "[Özet alınamadı: API kotası aşıldı. Bu haber atlanıyor.]"
            else:
                print(f"[HATA] Özetleme sırasında beklenmeyen hata: {hata}")
                return "[Özet alınamadı: beklenmeyen bir hata oluştu]"

    return "[Özet alınamadı: bilinmeyen bir durum oluştu]"


if __name__ == "__main__":
    # Modülü tek başına test etmek için
    ornek_metin = (
        "Türkiye'de bugün açıklanan yeni ekonomik verilere göre enflasyon "
        "beklentilerin altında kaldı. Uzmanlar bu durumun piyasalarda olumlu "
        "karşılandığını belirtti."
    )
    print(ozetle(ornek_metin))