# -*- coding: utf-8 -*-
"""
zamanlayici.py
---------------
'schedule' kütüphanesini kullanarak main.py içindeki main() fonksiyonunu
her 6 saatte bir otomatik olarak çalıştıran modül.
"""

import time
from datetime import datetime

import schedule

from main import main as haber_botu_calistir


def _zamanli_gorev() -> None:
    """
    Zamanlanmış görevi çalıştırır: main() fonksiyonunu çağırır ve
    çalışma zamanını terminale loglar.
    """
    zaman = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"\n[{zaman}] Zamanlanmış görev tetiklendi. Haber botu çalıştırılıyor...")

    try:
        haber_botu_calistir()
    except Exception as hata:
        print(f"[HATA] Zamanlanmış görev sırasında hata oluştu: {hata}")

    print(f"[{zaman}] Görev tamamlandı. Sıradaki çalışma 6 saat sonra.\n")


def baslat() -> None:
    """
    Zamanlayıcıyı başlatır: her 6 saatte bir _zamanli_gorev fonksiyonunu
    çalıştıracak şekilde ayarlar ve sonsuz döngüde bekler.
    """
    print("Zamanlayıcı başlatıldı. Bot her 6 saatte bir çalışacak.")
    print("Çıkmak için Ctrl+C tuşlarına basın.\n")

    # İlk çalıştırmayı hemen yap, sonra her 6 saatte bir tekrarla
    _zamanli_gorev()
    schedule.every(6).hours.do(_zamanli_gorev)

    try:
        while True:
            schedule.run_pending()
            time.sleep(30)  # CPU'yu yormamak için 30 saniyede bir kontrol et
    except KeyboardInterrupt:
        print("\nZamanlayıcı kullanıcı tarafından durduruldu.")


if __name__ == "__main__":
    baslat()

# ------------------------------------------------------------------
# Nasıl Çalıştırılır:
#
#   python zamanlayici.py
#
# Bu komut, botu hemen bir kez çalıştırır ve ardından her 6 saatte
# bir otomatik olarak tekrar çalıştırmaya devam eder. Programı
# durdurmak için terminalde Ctrl+C tuşlarına basabilirsiniz.
# ------------------------------------------------------------------
