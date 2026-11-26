# -*- coding: utf-8 -*-
"""
main.py
-------
Haber Özeti Botu'nun ana akışını yöneten modül.

İş akışı:
    1. Haberleri çek (scraper.py)
    2. Her haberi özetle (ai_ozetleyici.py)
    3. Özetlenmiş haberleri rapor olarak kaydet (rapor.py)
    4. Sonucu terminale logla
"""

import sys
from datetime import datetime

from bot_core import calistir_bot


def _log(mesaj: str) -> None:
    """
    Zaman damgalı şekilde terminale log mesajı basar.
    """
    zaman = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{zaman}] {mesaj}")


def main() -> None:
    """
    Haber çekme, özetleme ve raporlama adımlarını sırasıyla çalıştırır.
    Her adımda oluşabilecek hatalar yakalanır ve program çökmeden devam eder.
    """
    _log("Haber botu çalışmaya başladı.")

    try:
        islenmis_haberler, txt_yolu, html_yolu, takip_sonuclari = calistir_bot(
            secim="global",
            log_fn=_log,
        )
        if txt_yolu or html_yolu:
            _log(f"Rapor kaydedildi -> TXT: {txt_yolu} | HTML: {html_yolu}")
        _log(f"Toplam {len(islenmis_haberler)} haber işlendi.")
        for konu, konu_haberleri in takip_sonuclari.items():
            if konu_haberleri:
                _log(f"Takip edilen '{konu}' konusunda {len(konu_haberleri)} gelişme bulundu.")
            else:
                _log(f"Takip ettiğiniz '{konu}' konusunda gelişme yok.")
    except Exception as hata:
        _log(f"[HATA] Bot çalışırken beklenmeyen hata oluştu: {hata}")

    _log("Haber botu çalışmasını tamamladı.")


def _terminal_modunda_mi() -> bool:
    """
    "python main.py --terminal" ya da "python main.py --cli" ile
    çalıştırılıp çalıştırılmadığını kontrol eder. Bu durumda masaüstü
    penceresi açılmaz, eski terminal davranışı (sadece log + rapor
    dosyası) kullanılır. Örn. zamanlayici.py veya otomatik görevler
    için kullanışlıdır.
    """
    return "--terminal" in sys.argv or "--cli" in sys.argv


if __name__ == "__main__":
    if _terminal_modunda_mi():
        # Eski davranış: pencere açmadan, sadece terminalde çalış.
        main()
    else:
        # Varsayılan davranış: masaüstü uygulamasını (GUI) aç.
        # main() fonksiyonu burada çağrılmaz; kullanıcı pencere
        # üzerindeki "Haberleri Getir ve Özetle" butonuyla botu başlatır.
        from masaustu_app import ana as masaustu_uygulamasini_baslat
        masaustu_uygulamasini_baslat()

# ------------------------------------------------------------------
# Nasıl Çalıştırılır:
#
# 1) Sanal ortam oluşturun (opsiyonel ama önerilir):
#       python -m venv venv
#       # Windows:
#       venv\Scripts\activate
#       # macOS / Linux:
#       source venv/bin/activate
#
# 2) Gerekli kütüphaneleri kurun:
#       pip install -r requirements.txt
#
# 3) .env.example dosyasını .env olarak kopyalayın ve kendi
#    Gemini API anahtarınızı girin:
#       cp .env.example .env
#       # .env dosyasını açıp GEMINI_API_KEY=... satırını doldurun
#
# 4) Masaüstü uygulamasını açmak için (artık varsayılan davranış):
#       python main.py
#
# 5) Pencere açmadan, eski terminal moduyla tek seferlik çalıştırmak için:
#       python main.py --terminal
#
# 6) Botu her 6 saatte bir otomatik (pencere açmadan, arka planda)
#    çalıştırmak için:
#       python zamanlayici.py
# ------------------------------------------------------------------