# -*- coding: utf-8 -*-
"""
app.py
------
Haber Özeti Botu için basit bir Flask web arayüzü.

Bu arayüz şunları sağlar:
    - "Haberleri Getir ve Özetle" butonu ile botu anlık çalıştırma
    - Daha önce oluşturulmuş raporların listesini görüntüleme
    - Oluşturulan HTML raporunu tarayıcıda açma

Arayüz, main.py içindeki mevcut iş akışını (scraper -> ai_ozetleyici -> rapor)
olduğu gibi kullanır; iş mantığını tekrar yazmaz.
"""

import os
import secrets
from datetime import datetime

from dotenv import load_dotenv
from flask import Flask, render_template, redirect, url_for, send_from_directory, flash

from bot_core import calistir_bot
from rapor import RAPOR_KLASORU
from takip import takip_listesi_yukle, takip_ekle, takip_cikar

load_dotenv()

app = Flask(__name__)
# GÜVENLİK: Gizli anahtar artık repo içinde sabit kodlu DEĞİL.
# Önce .env dosyasındaki FLASK_SECRET_KEY okunur; o da yoksa (ör. ilk
# kurulumda) her çalıştırmada rastgele üretilen geçici bir anahtar kullanılır
# (bu durumda sunucu yeniden başlatıldığında eski oturumların flash mesajları
# geçersiz olur, ama hiçbir zaman tahmin edilebilir/sabit bir anahtar
# kullanılmaz). Kalıcı oturumlar için .env dosyanıza şunu ekleyin:
#   FLASK_SECRET_KEY=buraya_uzun_rastgele_bir_deger
app.secret_key = os.getenv("FLASK_SECRET_KEY") or secrets.token_hex(32)


def _raporlari_listele() -> list[dict]:
    """
    'raporlar' klasöründeki .html raporlarını, en yeni en üstte olacak
    şekilde listeler.

    Döndürür:
        list[dict]: Her biri {"dosya_adi": str, "olusturulma": str} içeren liste.
    """
    if not os.path.exists(RAPOR_KLASORU):
        return []

    html_dosyalari = [
        dosya for dosya in os.listdir(RAPOR_KLASORU)
        if dosya.endswith(".html")
    ]
    html_dosyalari.sort(reverse=True)  # dosya adları tarih içerdiği için sıralama işe yarar

    sonuc = []
    for dosya_adi in html_dosyalari:
        tam_yol = os.path.join(RAPOR_KLASORU, dosya_adi)
        olusturulma = datetime.fromtimestamp(os.path.getmtime(tam_yol))
        sonuc.append({
            "dosya_adi": dosya_adi,
            "olusturulma": olusturulma.strftime("%Y-%m-%d %H:%M:%S"),
        })

    return sonuc


@app.route("/")
def anasayfa():
    """
    Ana sayfayı gösterir: bot çalıştırma butonu, takip edilen konular ve
    mevcut raporların listesi.
    """
    raporlar = _raporlari_listele()
    takip_konulari = takip_listesi_yukle()
    return render_template("index.html", raporlar=raporlar, takip_konulari=takip_konulari)


@app.route("/calistir", methods=["POST"])
def calistir():
    """
    Botu anlık olarak çalıştırır: haberleri çeker, özetler, takip edilen
    konuları kontrol eder ve rapor kaydeder. Sonucu kullanıcıya flash
    mesajı ile bildirir ve ana sayfaya yönlendirir.
    """
    try:
        islenmis_haberler, _txt_yolu, _html_yolu, takip_sonuclari = calistir_bot(
            secim="global",
            log_fn=print,
        )

        if not islenmis_haberler and not takip_sonuclari:
            flash("Haber bulunamadı. Lütfen daha sonra tekrar deneyin.", "uyari")
            return redirect(url_for("anasayfa"))

        mesaj = f"{len(islenmis_haberler)} haber işlendi ve rapor oluşturuldu."
        gelisme_olan = [k for k, h in takip_sonuclari.items() if h]
        gelisme_olmayan = [k for k, h in takip_sonuclari.items() if not h]
        if gelisme_olan:
            mesaj += f" Takip ettiğiniz şu konularda gelişme var: {', '.join(gelisme_olan)}."
        if gelisme_olmayan:
            for konu in gelisme_olmayan:
                mesaj += f" Takip ettiğiniz '{konu}' konusunda gelişme yok."

        flash(mesaj, "basarili")

    except Exception as hata:
        flash(f"Bot çalıştırılırken bir hata oluştu: {hata}", "hata")

    return redirect(url_for("anasayfa"))


@app.route("/takip/ekle", methods=["POST"])
def takip_ekle_route():
    """Formdan gelen yeni konuyu takip listesine ekler."""
    from flask import request
    konu = (request.form.get("konu") or "").strip()
    if not konu:
        flash("Lütfen takip etmek istediğiniz bir konu girin.", "uyari")
    elif takip_ekle(konu):
        flash(f"'{konu}' takip listesine eklendi.", "basarili")
    else:
        flash(f"'{konu}' zaten takip listenizde.", "uyari")
    return redirect(url_for("anasayfa"))


@app.route("/takip/cikar/<path:konu>", methods=["POST"])
def takip_cikar_route(konu):
    """Verilen konuyu takip listesinden çıkarır."""
    if takip_cikar(konu):
        flash(f"'{konu}' takip listesinden çıkarıldı.", "basarili")
    return redirect(url_for("anasayfa"))


@app.route("/raporlar/<path:dosya_adi>")
def rapor_goster(dosya_adi):
    """
    Seçilen HTML raporunu doğrudan tarayıcıda görüntüler.
    """
    return send_from_directory(RAPOR_KLASORU, dosya_adi)


if __name__ == "__main__":
    # GÜVENLİK: debug modu artık varsayılan olarak KAPALI.
    # Yalnızca .env dosyanıza FLASK_DEBUG=1 yazarsanız geliştirme modunda
    # (interaktif hata konsolu dahil) çalışır. Bu konsol internete açık bir
    # sunucuda kalırsa sunucu üzerinde keyfi kod çalıştırmaya izin verebildiği
    # için üretimde KESİNLİKLE kapalı olmalıdır.
    debug_modu = os.getenv("FLASK_DEBUG", "0") == "1"
    app.run(debug=debug_modu, port=5000)

# ------------------------------------------------------------------
# Nasıl Çalıştırılır:
#
# 1) Gerekli kütüphaneleri kurun (requirements.txt içine Flask eklendi):
#       pip install -r requirements.txt
#
# 2) .env dosyanızın GEMINI_API_KEY ile dolu olduğundan emin olun.
#
# 3) Arayüzü başlatın:
#       python app.py
#
# 4) Tarayıcınızda şu adresi açın:
#       http://127.0.0.1:5000
#
# 5) "Haberleri Getir ve Özetle" butonuna basarak botu çalıştırabilir,
#    altındaki listeden geçmiş raporları görüntüleyebilirsiniz.
# ------------------------------------------------------------------