# -*- coding: utf-8 -*-
"""
rapor.py
--------
Özetlenmiş haberleri .txt ve .html formatında dosyaya kaydeden modül.
"""

import os
from datetime import datetime

# Raporların kaydedileceği klasör
RAPOR_KLASORU = "raporlar"


def _rapor_klasorunu_hazirla() -> str:
    """
    Raporların kaydedileceği klasörü oluşturur (yoksa) ve yolunu döndürür.
    """
    if not os.path.exists(RAPOR_KLASORU):
        os.makedirs(RAPOR_KLASORU, exist_ok=True)
    return RAPOR_KLASORU


def _dosya_adi_tabani_olustur() -> str:
    """
    Geçerli tarih ve saate göre 'rapor_YYYY-MM-DD_HH-MM-SS' formatında
    bir dosya adı tabanı oluşturur (uzantısız).

    BUG FIX: Eskiden saniye bilgisi yoktu (sadece saat-dakika), bu yüzden
    bot aynı dakika içinde iki kez çalıştırılırsa ikinci rapor birinciyi
    sessizce eziyordu. Saniye eklenmesi bunu büyük ölçüde önler; yine de
    aynı saniyede iki çağrı olursa rapor_kaydet() aşağıda ek bir sayaçla
    çakışmayı kesin olarak engeller.
    """
    simdi = datetime.now()
    return f"rapor_{simdi.strftime('%Y-%m-%d_%H-%M-%S')}"


def _benzersiz_yol_bul(klasor: str, taban_ad: str, uzanti: str) -> str:
    """
    klasor/taban_ad.uzanti zaten varsa, sonuna _2, _3 ... ekleyerek
    kullanılmayan bir dosya yolu bulur.
    """
    aday = os.path.join(klasor, f"{taban_ad}{uzanti}")
    sayac = 2
    while os.path.exists(aday):
        aday = os.path.join(klasor, f"{taban_ad}_{sayac}{uzanti}")
        sayac += 1
    return aday


def _guvenilirlik_metni(haber: dict) -> str:
    """Bir haberin kaynağı ve güvenilirlik yüzdesini metin olarak döndürür."""
    kaynak = haber.get("kaynak", "Bilinmeyen Kaynak")
    skor = haber.get("guvenilirlik")
    if skor is None:
        return f"Kaynak: {kaynak}"
    return f"Kaynak: {kaynak} (güvenilirlik: %{skor})"


def _txt_raporu_yaz(dosya_yolu: str, haberler: list[dict], takip_sonuclari: dict | None = None) -> None:
    """
    Haber listesini (ve varsa takip edilen konu sonuçlarını) sade bir
    .txt dosyasına yazar.

    Parametreler:
        dosya_yolu (str): Yazılacak .txt dosyasının tam yolu.
        haberler (list[dict]): "baslik", "link", "ozet", "kaynak",
            "guvenilirlik" alanlarını içeren haberler.
        takip_sonuclari (dict | None): {konu: [haber, ...]} - takip edilen
            konuların güncel gelişmeleri. Boş liste = gelişme yok.
    """
    with open(dosya_yolu, "w", encoding="utf-8") as dosya:
        dosya.write("HABER ÖZET RAPORU\n")
        dosya.write(f"Oluşturulma zamanı: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        dosya.write("=" * 50 + "\n\n")

        for i, haber in enumerate(haberler, start=1):
            dosya.write(f"{i}. {haber.get('baslik', 'Başlıksız')}\n")
            dosya.write(f"Link: {haber.get('link', '')}\n")
            dosya.write(f"{_guvenilirlik_metni(haber)}\n")
            dosya.write(f"Özet: {haber.get('ozet', '')}\n")
            dosya.write("-" * 50 + "\n\n")

        if takip_sonuclari:
            dosya.write("\nTAKİP EDİLEN KONULAR\n")
            dosya.write("=" * 50 + "\n\n")
            for konu, konu_haberleri in takip_sonuclari.items():
                dosya.write(f"# {konu}\n")
                if not konu_haberleri:
                    dosya.write(f"Takip ettiğiniz '{konu}' konusunda gelişme yok.\n\n")
                    continue
                for haber in konu_haberleri:
                    dosya.write(f"  - {haber.get('baslik', 'Başlıksız')}\n")
                    dosya.write(f"    Link: {haber.get('link', '')}\n")
                    dosya.write(f"    {_guvenilirlik_metni(haber)}\n")
                    dosya.write(f"    Özet: {haber.get('ozet', '')}\n")
                dosya.write("\n")


def _guvenilirlik_rozeti_html(haber: dict) -> str:
    """Kaynak adı ve güvenilirlik yüzdesini renkli bir rozet olarak döndürür."""
    kaynak = haber.get("kaynak", "Bilinmeyen Kaynak")
    skor = haber.get("guvenilirlik")
    if skor is None:
        return f"<span class='kaynak-rozet kaynak-bilinmiyor'>📡 {kaynak}</span>"
    if skor >= 80:
        renk_sinifi = "kaynak-yuksek"
    elif skor >= 55:
        renk_sinifi = "kaynak-orta"
    else:
        renk_sinifi = "kaynak-dusuk"
    return f"<span class='kaynak-rozet {renk_sinifi}'>📡 {kaynak} · güvenilirlik %{skor}</span>"


def _html_raporu_yaz(dosya_yolu: str, haberler: list[dict], takip_sonuclari: dict | None = None) -> None:
    """
    Haber listesini (ve varsa takip edilen konu sonuçlarını) sade ve
    okunabilir bir .html dosyasına yazar.

    Parametreler:
        dosya_yolu (str): Yazılacak .html dosyasının tam yolu.
        haberler (list[dict]): "baslik", "link", "ozet", "kaynak",
            "guvenilirlik" alanlarını içeren haberler.
        takip_sonuclari (dict | None): {konu: [haber, ...]} - takip edilen
            konuların güncel gelişmeleri. Boş liste = gelişme yok.
    """
    olusturulma_zamani = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    html_parcalari = [
        "<!DOCTYPE html>",
        "<html lang='tr'>",
        "<head>",
        "<meta charset='UTF-8'>",
        "<title>Haber Özet Raporu</title>",
        "<style>",
        "  body { font-family: Arial, Helvetica, sans-serif; background:#f7f7f7; "
        "color:#222; max-width:800px; margin:40px auto; padding:0 20px; }",
        "  h1 { color:#1a1a1a; border-bottom:3px solid #333; padding-bottom:10px; }",
        "  h2.bolum-basligi { margin-top:40px; color:#1a1a1a; border-bottom:2px solid #ccc; "
        "padding-bottom:8px; }",
        "  .tarih { color:#666; font-size:0.9em; margin-bottom:30px; }",
        "  .haber { background:#fff; border:1px solid #ddd; border-radius:8px; "
        "padding:16px 20px; margin-bottom:16px; box-shadow:0 1px 3px rgba(0,0,0,0.08); }",
        "  .haber h2, .haber h3 { font-size:1.1em; margin:0 0 8px 0; color:#111; }",
        "  .haber p { margin:6px 0; line-height:1.5; }",
        "  .haber a { color:#1a73e8; text-decoration:none; }",
        "  .haber a:hover { text-decoration:underline; }",
        "  .etiket { font-weight:bold; color:#444; }",
        "  .kaynak-rozet { display:inline-block; font-size:0.8em; font-weight:bold; "
        "padding:3px 10px; border-radius:12px; margin-bottom:8px; }",
        "  .kaynak-yuksek { background:#e6f4ea; color:#1e7e34; }",
        "  .kaynak-orta { background:#fff4e5; color:#975a16; }",
        "  .kaynak-dusuk { background:#fce8e6; color:#c5221f; }",
        "  .kaynak-bilinmiyor { background:#eee; color:#555; }",
        "  .konu-blogu { background:#fff; border:1px solid #ddd; border-radius:8px; "
        "padding:16px 20px; margin-bottom:20px; }",
        "  .konu-blogu h3 { margin-top:0; color:#1a73e8; }",
        "  .gelisme-yok { color:#777; font-style:italic; }",
        "</style>",
        "</head>",
        "<body>",
        "<h1>📰 Haber Özet Raporu</h1>",
        f"<div class='tarih'>Oluşturulma zamanı: {olusturulma_zamani}</div>",
    ]

    for haber in haberler:
        baslik = haber.get("baslik", "Başlıksız")
        link = haber.get("link", "#")
        ozet = haber.get("ozet", "")

        html_parcalari.append("<div class='haber'>")
        html_parcalari.append(f"  <h2>{baslik}</h2>")
        html_parcalari.append(f"  {_guvenilirlik_rozeti_html(haber)}")
        html_parcalari.append(f"  <p><span class='etiket'>Özet:</span> {ozet}</p>")
        html_parcalari.append(f"  <p><a href='{link}' target='_blank'>Haberin devamı &rarr;</a></p>")
        html_parcalari.append("</div>")

    if takip_sonuclari:
        html_parcalari.append("<h2 class='bolum-basligi'>🔖 Takip Edilen Konular</h2>")
        for konu, konu_haberleri in takip_sonuclari.items():
            html_parcalari.append("<div class='konu-blogu'>")
            html_parcalari.append(f"  <h3>{konu}</h3>")
            if not konu_haberleri:
                html_parcalari.append(
                    f"  <p class='gelisme-yok'>Takip ettiğiniz '{konu}' konusunda gelişme yok.</p>"
                )
            else:
                for haber in konu_haberleri:
                    html_parcalari.append("  <div class='haber'>")
                    html_parcalari.append(f"    <h3>{haber.get('baslik', 'Başlıksız')}</h3>")
                    html_parcalari.append(f"    {_guvenilirlik_rozeti_html(haber)}")
                    html_parcalari.append(f"    <p><span class='etiket'>Özet:</span> {haber.get('ozet', '')}</p>")
                    html_parcalari.append(
                        f"    <p><a href='{haber.get('link', '#')}' target='_blank'>Haberin devamı &rarr;</a></p>"
                    )
                    html_parcalari.append("  </div>")
            html_parcalari.append("</div>")

    html_parcalari.append("</body>")
    html_parcalari.append("</html>")

    with open(dosya_yolu, "w", encoding="utf-8") as dosya:
        dosya.write("\n".join(html_parcalari))


def rapor_kaydet(haberler: list[dict], takip_sonuclari: dict | None = None) -> tuple[str, str]:
    """
    Verilen özetlenmiş haber listesini (ve varsa takip edilen konu
    sonuçlarını) hem .txt hem .html olarak kaydeder.

    Parametreler:
        haberler (list[dict]): Her biri "baslik", "link", "ozet", "kaynak",
            "guvenilirlik" alanlarını içeren haber sözlüklerinden oluşan liste.
        takip_sonuclari (dict | None): {konu: [haber, ...]} - takip edilen
            konuların güncel gelişmeleri.

    Döndürür:
        tuple[str, str]: (txt_dosya_yolu, html_dosya_yolu)
    """
    klasor = _rapor_klasorunu_hazirla()
    taban_ad = _dosya_adi_tabani_olustur()

    txt_yolu = _benzersiz_yol_bul(klasor, taban_ad, ".txt")
    html_yolu = _benzersiz_yol_bul(klasor, taban_ad, ".html")

    try:
        _txt_raporu_yaz(txt_yolu, haberler, takip_sonuclari)
    except Exception as hata:
        print(f"[HATA] TXT raporu yazılamadı: {hata}")
        txt_yolu = ""

    try:
        _html_raporu_yaz(html_yolu, haberler, takip_sonuclari)
    except Exception as hata:
        print(f"[HATA] HTML raporu yazılamadı: {hata}")
        html_yolu = ""

    return txt_yolu, html_yolu
