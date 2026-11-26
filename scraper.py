# -*- coding: utf-8 -*-
"""
scraper.py
----------
RSS feed'inden haber çekme işlemlerini yapan modül.

İki tür haber kaynağı desteklenir:
    1) GLOBAL: Dünya genelindeki haberler (Google News "World" bölümü)
    2) ÜLKEYE ÖZEL: ÜLKELER sözlüğünde listelenen herhangi bir ülkenin
       kendi Google News feed'i

Google News RSS altyapısı kullanıldığı için onlarca ülke tek bir URL
deseniyle desteklenebiliyor; yeni bir ülke eklemek için ÜLKELER
sözlüğüne bir satır eklemeniz yeterli.
"""

import requests
from bs4 import BeautifulSoup

# İstek zaman aşımı (saniye)
ISTEK_ZAMAN_ASIMI = 15

# Tarayıcı gibi görünmek için User-Agent başlığı
HTTP_BASLIKLARI = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}

# Global (dünya geneli) haberler için Google News "World" bölümü
GLOBAL_RSS_URL = "https://news.google.com/rss/headlines/section/topic/WORLD?hl=tr&gl=TR&ceid=TR:tr"

# Ülkeye özel haberler için Google News'in ülke bazlı RSS deseni.
# hl = arayüz/haber dili, gl = ülke kodu, ceid = ülke:dil
GOOGLE_NEWS_ULKE_SABLONU = "https://news.google.com/rss?hl={hl}&gl={gl}&ceid={gl}:{hl}"

# Desteklenen ülkeler: Türkçe görünen ad -> (gl, hl)
# Yeni bir ülke eklemek için buraya bir satır eklemeniz yeterlidir.
ULKELER = {
    "Almanya": ("DE", "de"),
    "Amerika Birleşik Devletleri": ("US", "en"),
    "Arjantin": ("AR", "es"),
    "Avustralya": ("AU", "en"),
    "Avusturya": ("AT", "de"),
    "Azerbaycan": ("AZ", "az"),
    "Belçika": ("BE", "fr"),
    "Brezilya": ("BR", "pt"),
    "Bulgaristan": ("BG", "bg"),
    "Çekya": ("CZ", "cs"),
    "Çin": ("CN", "zh"),
    "Danimarka": ("DK", "da"),
    "Endonezya": ("ID", "id"),
    "Fas": ("MA", "fr"),
    "Finlandiya": ("FI", "fi"),
    "Fransa": ("FR", "fr"),
    "Güney Afrika": ("ZA", "en"),
    "Güney Kore": ("KR", "ko"),
    "Hindistan": ("IN", "en"),
    "Hollanda": ("NL", "nl"),
    "İngiltere": ("GB", "en"),
    "İrlanda": ("IE", "en"),
    "İspanya": ("ES", "es"),
    "İsrail": ("IL", "he"),
    "İsveç": ("SE", "sv"),
    "İsviçre": ("CH", "de"),
    "İtalya": ("IT", "it"),
    "Japonya": ("JP", "ja"),
    "Kanada": ("CA", "en"),
    "Katar": ("QA", "ar"),
    "Kazakistan": ("KZ", "ru"),
    "Lübnan": ("LB", "ar"),
    "Macaristan": ("HU", "hu"),
    "Meksika": ("MX", "es"),
    "Mısır": ("EG", "ar"),
    "Norveç": ("NO", "no"),
    "Pakistan": ("PK", "en"),
    "Polonya": ("PL", "pl"),
    "Portekiz": ("PT", "pt"),
    "Romanya": ("RO", "ro"),
    "Rusya": ("RU", "ru"),
    "Suudi Arabistan": ("SA", "ar"),
    "Türkiye": ("TR", "tr"),
    "Ukrayna": ("UA", "uk"),
    "Yunanistan": ("GR", "el"),
}

# Arayüzün "Global" seçeneği için kullanılan özel anahtar
GLOBAL_ANAHTAR = "global"

# Belirli bir konuyu Google News üzerinde aramak için kullanılan RSS deseni.
# "Takip edilen konular" özelliği bunu kullanır.
GOOGLE_NEWS_ARAMA_SABLONU = "https://news.google.com/rss/search?q={sorgu}&hl=tr&gl=TR&ceid=TR:tr"


def ulke_listesi() -> list[str]:
    """
    Desteklenen ülkelerin Türkçe adlarını alfabetik sırayla döndürür.
    Arayüzdeki ülke listesini / arama filtresini doldurmak için kullanılır.
    """
    return sorted(ULKELER.keys())


def _rss_url_getir(secim: str) -> str:
    """
    Verilen seçime göre kullanılacak RSS URL'sini döndürür.

    Parametreler:
        secim (str): GLOBAL_ANAHTAR ("global") veya ULKELER sözlüğündeki
            bir ülke adı (örn. "Almanya").

    Döndürür:
        str: İlgili RSS feed'inin URL'si.

    Hatalı bir ülke adı verilirse ValueError fırlatır.
    """
    if secim == GLOBAL_ANAHTAR:
        return GLOBAL_RSS_URL

    if secim not in ULKELER:
        raise ValueError(
            f"Bilinmeyen ülke: '{secim}'. "
            f"Geçerli ülkeler: {ulke_listesi()}"
        )

    gl, hl = ULKELER[secim]
    return GOOGLE_NEWS_ULKE_SABLONU.format(hl=hl, gl=gl)


def get_haberler(secim: str = GLOBAL_ANAHTAR) -> list[dict]:
    """
    Seçilen kaynaktan (global ya da belirli bir ülke) haberleri çeker.

    Parametreler:
        secim (str, opsiyonel): "global" (varsayılan) ya da ULKELER
            sözlüğünde bulunan bir ülke adı (örn. "Türkiye", "Almanya").

    Döndürür:
        list[dict]: Her biri {"baslik": str, "link": str, "aciklama": str}
        şeklinde haber sözlüklerinden oluşan bir liste.
        Bir hata oluşursa boş liste döndürür.
    """
    haberler = []
    try:
        url = _rss_url_getir(secim)
        yanit = requests.get(url, headers=HTTP_BASLIKLARI, timeout=ISTEK_ZAMAN_ASIMI)
        yanit.raise_for_status()
    except requests.exceptions.RequestException as hata:
        print(f"[HATA] RSS feed alınamadı: {hata}")
        return haberler
    except ValueError as hata:
        print(f"[HATA] {hata}")
        return haberler

    try:
        corba = BeautifulSoup(yanit.content, "xml")
        ogeler = corba.find_all("item")

        for oge in ogeler:
            baslik_etiketi = oge.find("title")
            link_etiketi = oge.find("link")
            aciklama_etiketi = oge.find("description")
            kaynak_etiketi = oge.find("source")

            baslik = baslik_etiketi.get_text(strip=True) if baslik_etiketi else ""
            link = link_etiketi.get_text(strip=True) if link_etiketi else ""
            aciklama_ham = aciklama_etiketi.get_text(strip=True) if aciklama_etiketi else ""

            # Açıklama içinde HTML etiketleri olabilir, onları da temizleyelim
            aciklama_temiz = BeautifulSoup(aciklama_ham, "html.parser").get_text(strip=True)

            # Google News RSS <source> etiketinde haberin geldiği kaynak
            # (ör. "BBC Türkçe", "CNN Türk") yer alır. Yoksa başlığın
            # sonundaki " - Kaynak Adı" kısmından çıkarmayı dene.
            kaynak_adi = kaynak_etiketi.get_text(strip=True) if kaynak_etiketi else ""
            if not kaynak_adi and " - " in baslik:
                kaynak_adi = baslik.rsplit(" - ", 1)[-1].strip()

            if baslik and link:
                haberler.append({
                    "baslik": baslik,
                    "link": link,
                    "aciklama": aciklama_temiz,
                    "kaynak": kaynak_adi or "Bilinmeyen Kaynak",
                })

    except Exception as hata:
        print(f"[HATA] RSS içeriği ayrıştırılırken hata oluştu: {hata}")

    return haberler


def konu_ara(konu: str) -> list[dict]:
    """
    Google News arama RSS'i üzerinden belirli bir konuyla ilgili haberleri
    çeker. "Takip edilen konular" özelliği, kullanıcının eklediği konularda
    yeni gelişme olup olmadığını kontrol etmek için bunu kullanır.

    Parametreler:
        konu (str): Aranacak konu/anahtar kelime (ör. "deprem", "enflasyon").

    Döndürür:
        list[dict]: get_haberler() ile aynı formatta haber sözlükleri listesi.
        Hata ya da sonuç yoksa boş liste döndürür.
    """
    konu = (konu or "").strip()
    if not konu:
        return []

    import urllib.parse
    sorgu = urllib.parse.quote(konu)
    url = GOOGLE_NEWS_ARAMA_SABLONU.format(sorgu=sorgu)

    haberler = []
    try:
        yanit = requests.get(url, headers=HTTP_BASLIKLARI, timeout=ISTEK_ZAMAN_ASIMI)
        yanit.raise_for_status()
    except requests.exceptions.RequestException as hata:
        print(f"[HATA] '{konu}' konusu için RSS alınamadı: {hata}")
        return haberler

    try:
        corba = BeautifulSoup(yanit.content, "xml")
        ogeler = corba.find_all("item")

        for oge in ogeler:
            baslik_etiketi = oge.find("title")
            link_etiketi = oge.find("link")
            aciklama_etiketi = oge.find("description")
            kaynak_etiketi = oge.find("source")

            baslik = baslik_etiketi.get_text(strip=True) if baslik_etiketi else ""
            link = link_etiketi.get_text(strip=True) if link_etiketi else ""
            aciklama_ham = aciklama_etiketi.get_text(strip=True) if aciklama_etiketi else ""
            aciklama_temiz = BeautifulSoup(aciklama_ham, "html.parser").get_text(strip=True)

            kaynak_adi = kaynak_etiketi.get_text(strip=True) if kaynak_etiketi else ""
            if not kaynak_adi and " - " in baslik:
                kaynak_adi = baslik.rsplit(" - ", 1)[-1].strip()

            if baslik and link:
                haberler.append({
                    "baslik": baslik,
                    "link": link,
                    "aciklama": aciklama_temiz,
                    "kaynak": kaynak_adi or "Bilinmeyen Kaynak",
                })
    except Exception as hata:
        print(f"[HATA] '{konu}' konusu için RSS içeriği ayrıştırılamadı: {hata}")

    return haberler


if __name__ == "__main__":
    # Modülü tek başına test etmek için
    print("GLOBAL haberler:")
    for h in get_haberler(GLOBAL_ANAHTAR)[:3]:
        print(f"- {h['baslik']}")

    print("\nTürkiye haberleri:")
    for h in get_haberler("Türkiye")[:3]:
        print(f"- {h['baslik']}")