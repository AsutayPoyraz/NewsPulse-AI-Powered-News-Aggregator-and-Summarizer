# -*- coding: utf-8 -*-
"""
kaynak_guvenilirlik.py
-----------------------
Haber kaynaklarının (BBC, CNN, Sözcü vb.) geçmişteki haberciliğine göre
yaklaşık bir "güvenilirlik yüzdesi" üretip diskte önbelleğe alan modül.

Nasıl çalışır:
    - Her kaynak adı için bir skor (0-100) hesaplanır.
    - Skor, önce aşağıdaki TEMEL_SKORLAR tablosundan aranır (bilinen büyük
      kaynaklar için elle belirlenmiş, kabaca editoryal/fact-check
      geçmişine dayanan tahmini değerlerdir).
    - Tabloda olmayan bir kaynak için Gemini'ye ("bu kaynağın genel
      haber doğruluğu/tarafsızlık geçmişi hakkında ne biliyorsun, 0-100
      arası bir güvenilirlik puanı ver") sorulup tahmini bir puan alınır.
    - Sonuç guvenilirlik_cache.json dosyasına, hangi ay hesaplandığı
      bilgisiyle birlikte kaydedilir.
    - Bir kaynağın puanı AYNI AY içinde tekrar hesaplanmaz; sadece
      kayıtlı ayın değiştiği ilk seferde (pratikte her ayın 1'inde
      botun ilk çalışmasında) otomatik olarak yeniden hesaplanır.

ÖNEMLİ NOT: Bu puanlar kesin/bilimsel bir doğruluk ölçümü değildir;
kaynakların genel yayın geçmişine dayanan KABA bir tahmindir ve sadece
kıyaslama/bilgilendirme amaçlıdır.
"""

import json
import os
import re
from datetime import datetime

GUVENILIRLIK_DOSYASI = "guvenilirlik_cache.json"

# Bilinen büyük/orta ölçekli kaynaklar için elle belirlenmiş taban puanlar.
# Anahtarlar küçük harfe çevrilip gevşek eşleştirme ile aranır.
TEMEL_SKORLAR = {
    "bbc": 95,
    "bbc türkçe": 95,
    "reuters": 97,
    "ap": 96,
    "associated press": 96,
    "afp": 95,
    "dw": 92,
    "dw türkçe": 92,
    "euronews": 88,
    "anadolu ajansı": 85,
    "aa": 85,
    "cnn": 70,
    "cnn türk": 55,
    "hürriyet": 65,
    "milliyet": 65,
    "sabah": 45,
    "habertürk": 60,
    "ntv": 72,
    "sözcü": 55,
    "cumhuriyet": 68,
    "yeni şafak": 40,
    "akşam": 42,
    "star": 40,
    "takvim": 38,
    "odatv": 45,
    "t24": 72,
    "diken": 70,
    "bianet": 78,
    "independent türkçe": 75,
    "the guardian": 85,
    "the new york times": 88,
    "the washington post": 86,
    "al jazeera": 78,
    "fox news": 42,
    "breitbart": 25,
}


def _dosyayi_oku() -> dict:
    if not os.path.exists(GUVENILIRLIK_DOSYASI):
        return {}
    try:
        with open(GUVENILIRLIK_DOSYASI, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _dosyayi_yaz(veri: dict) -> None:
    try:
        with open(GUVENILIRLIK_DOSYASI, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False, indent=2)
    except Exception as hata:
        print(f"[HATA] Güvenilirlik önbelleği yazılamadı: {hata}")


def _anahtar_uret(kaynak_adi: str) -> str:
    return re.sub(r"\s+", " ", (kaynak_adi or "").strip().lower())


def _temel_skoru_bul(kaynak_adi: str) -> int | None:
    anahtar = _anahtar_uret(kaynak_adi)
    if anahtar in TEMEL_SKORLAR:
        return TEMEL_SKORLAR[anahtar]
    # Gevşek eşleştirme: "cnn türk" gibi tabloda olmayan varyasyonlar için,
    # tablo anahtarlarından biri kaynak adının içinde geçiyorsa onu kullan.
    for bilinen, skor in TEMEL_SKORLAR.items():
        if bilinen in anahtar or anahtar in bilinen:
            return skor
    return None


def _ai_ile_tahmin_et(kaynak_adi: str) -> int:
    """
    Tabloda olmayan bir kaynak için Gemini'den kabaca bir güvenilirlik
    tahmini ister. Başarısız olursa nötr bir varsayılan (55) döndürür.
    """
    try:
        from ai_ozetleyici import _modeli_hazirla
    except Exception:
        return 55

    model = _modeli_hazirla()
    if model is None:
        return 55

    istem = (
        f"'{kaynak_adi}' isimli haber kaynağının genel haber doğruluğu, "
        "tarafsızlığı ve editoryal geçmişi hakkındaki bilgine dayanarak "
        "0 ile 100 arasında TEK BİR TAM SAYI güvenilirlik puanı ver. "
        "Sadece sayıyı yaz, başka hiçbir şey yazma. Kaynağı tanımıyorsan 50 yaz."
    )
    try:
        yanit = model.generate_content(istem, request_options={"timeout": 20})
        metin = (yanit.text or "").strip()
        sayi = re.search(r"\d{1,3}", metin)
        if sayi:
            deger = int(sayi.group())
            return max(0, min(100, deger))
    except Exception as hata:
        print(f"[UYARI] '{kaynak_adi}' için AI güvenilirlik tahmini alınamadı: {hata}")

    return 55


def kaynak_guvenilirligi(kaynak_adi: str) -> int:
    """
    Verilen kaynak adının güvenilirlik yüzdesini (0-100) döndürür.

    Puan diskte (guvenilirlik_cache.json) önbelleğe alınır ve o ay zaten
    hesaplanmışsa tekrar hesaplanmaz; API/istek tasarrufu için skor sadece
    kayıtlı ay değiştiğinde (ör. yeni ayın 1'inde botun ilk çalışmasında)
    otomatik olarak yenilenir.
    """
    kaynak_adi = (kaynak_adi or "Bilinmeyen Kaynak").strip() or "Bilinmeyen Kaynak"
    anahtar = _anahtar_uret(kaynak_adi)
    bu_ay = datetime.now().strftime("%Y-%m")

    veri = _dosyayi_oku()
    kayit = veri.get(anahtar)

    if kayit and kayit.get("ay") == bu_ay:
        return kayit.get("skor", 55)

    # Yeni ay ya da hiç hesaplanmamış: yeniden hesapla.
    temel = _temel_skoru_bul(kaynak_adi)
    skor = temel if temel is not None else _ai_ile_tahmin_et(kaynak_adi)

    veri[anahtar] = {
        "kaynak": kaynak_adi,
        "skor": skor,
        "ay": bu_ay,
        "guncellendi": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    _dosyayi_yaz(veri)
    return skor


if __name__ == "__main__":
    for ornek in ["BBC", "CNN Türk", "Sözcü", "Bilinmeyen Yerel Gazete X"]:
        print(f"{ornek}: %{kaynak_guvenilirligi(ornek)}")
