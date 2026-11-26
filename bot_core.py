# -*- coding: utf-8 -*-
"""
bot_core.py
-----------
main.py, app.py ve masaustu_app.py tarafından ortak kullanılan iş akışı.

Önceden bu üç dosyada "haberleri çek -> özetle -> raporla" mantığı ayrı
ayrı (ve biraz farklı şekillerde) tekrarlanıyordu. Bu modül:

    - Aynı haberin farklı kaynaklardan gelen kopyalarını eler (tekilleştirme)
    - Haber sayısını isteğe bağlı sınırlar (kota tasarrufu için)
    - Özetleri PARALEL olarak çeker (tek tek değil), bu yüzden eskiye göre
      ciddi anlamda daha hızlıdır
    - Favori haberleri diske kaydedip geri okur

tek bir yerden sağlar.
"""

import json
import os
import re
from concurrent.futures import ThreadPoolExecutor, as_completed

from scraper import get_haberler
from ai_ozetleyici import ozetle
from rapor import rapor_kaydet
from kaynak_guvenilirlik import kaynak_guvenilirligi
from takip import tum_takip_sonuclarini_getir, takip_haberlerini_getir

FAVORILER_DOSYASI = "favoriler.json"

VARSAYILAN_MAKS_HABER = 25
VARSAYILAN_PARALEL_ISLEM = 3


def _basligi_normallestir(baslik: str) -> str:
    """Tekilleştirme karşılaştırması için başlığı sadeleştirir."""
    b = (baslik or "").lower().strip()
    b = re.sub(r"[^\wçğıöşü\s]", "", b, flags=re.UNICODE)
    b = re.sub(r"\s+", " ", b)
    return b


def haberleri_tekillestir(haberler: list[dict]) -> list[dict]:
    """
    Aynı/çok benzer başlıklı haberleri (farklı kaynaklardan gelen
    kopyalarını) listeden ayıklar, her başlıktan ilk gördüğünü tutar.
    Google News aynı haberi onlarca farklı kaynaktan tekrar listeleyebildiği
    için bu, hem gereksiz API çağrısını hem de tekrarlı raporları önler.
    """
    gorulenler = set()
    sonuc = []
    for haber in haberler:
        anahtar = _basligi_normallestir(haber.get("baslik", ""))
        if anahtar and anahtar not in gorulenler:
            gorulenler.add(anahtar)
            sonuc.append(haber)
    return sonuc


def calistir_bot(
    secim: str,
    maks_haber: int | None = VARSAYILAN_MAKS_HABER,
    paralel_islem: int = VARSAYILAN_PARALEL_ISLEM,
    log_fn=print,
    ilerleme_fn=None,
    takip_dahil_et: bool = True,
    ekstra_konu: str | None = None,
):
    """
    Tam iş akışını çalıştırır: çek -> tekilleştir -> sınırla -> paralel özetle -> raporla.

    Parametreler:
        secim (str): scraper.get_haberler'a geçilecek kaynak ("global" ya da ülke adı).
        maks_haber (int | None): en fazla kaç haberin işleneceği (None = sınırsız).
        paralel_islem (int): aynı anda kaç özetleme isteğinin gönderileceği.
        log_fn (callable): ilerleme mesajlarının gönderileceği fonksiyon, (str) -> None.
        ilerleme_fn (callable | None): her haber özetlendiğinde çağrılır,
            (islenmis_haberler: list[dict]) -> None. Canlı tablo güncellemesi içindir.
        takip_dahil_et (bool): True ise, "Takip Edilen Konular" listesindeki her
            konu için de ayrıca haber aranır, özetlenir ve rapora eklenir.
            Bir konuda gelişme yoksa raporda bunu açıkça belirten bir not
            gösterilir.
        ekstra_konu (str | None): Kullanıcının o an için ek olarak araştırılmasını
            istediği tek seferlik bir konu (örn. kullanıcı "X konusunu da
            özetle" dediğinde). Takip listesine kalıcı olarak eklenmez, sadece
            bu çalıştırmanın raporuna dahil edilir.

    Döndürür:
        tuple: (islenmis_haberler, txt_yolu, html_yolu, takip_sonuclari)
            takip_sonuclari (dict): {konu: [haber, ...]} - bir konuda
            gelişme yoksa değeri boş liste olur.
    """
    log_fn(f"Haberler çekiliyor (kaynak: {secim})...")
    haberler = get_haberler(secim)
    log_fn(f"{len(haberler)} haber bulundu.")

    oncesi = len(haberler)
    haberler = haberleri_tekillestir(haberler)
    if oncesi != len(haberler):
        log_fn(f"Tekrarlayan haberler ayıklandı: {oncesi} -> {len(haberler)}")

    if maks_haber:
        if len(haberler) > maks_haber:
            log_fn(f"Haber sayısı {maks_haber} ile sınırlandı.")
        haberler = haberler[:maks_haber]

    if not haberler:
        log_fn("İşlenecek haber bulunamadı.")
        takip_sonuclari_bos = _takip_sonuclarini_hazirla(takip_dahil_et, ekstra_konu, log_fn)
        return [], "", "", takip_sonuclari_bos

    islenmis_haberler: list[dict | None] = [None] * len(haberler)
    basarili = 0
    basarisiz = 0
    tamamlanan = 0

    def _ozetle_is(index: int, haber: dict):
        metin = f"{haber.get('baslik', '')}. {haber.get('aciklama', '')}"
        try:
            ozet = ozetle(metin)
        except Exception as hata:
            ozet = f"[Özet alınamadı: {hata}]"
        haber_kopyasi = dict(haber)
        haber_kopyasi["ozet"] = ozet
        # Kaynağın geçmiş haberciliğine dayanan tahmini güvenilirlik yüzdesi
        # (ayda bir otomatik olarak yenilenir, bkz. kaynak_guvenilirlik.py).
        try:
            haber_kopyasi["guvenilirlik"] = kaynak_guvenilirligi(haber.get("kaynak", ""))
        except Exception:
            haber_kopyasi["guvenilirlik"] = None
        return index, haber_kopyasi

    with ThreadPoolExecutor(max_workers=max(1, paralel_islem)) as havuz:
        gorevler = [havuz.submit(_ozetle_is, i, h) for i, h in enumerate(haberler)]
        for gorev in as_completed(gorevler):
            index, haber_kopyasi = gorev.result()
            islenmis_haberler[index] = haber_kopyasi
            tamamlanan += 1

            if haber_kopyasi["ozet"].startswith("[Özet alınamadı"):
                basarisiz += 1
            else:
                basarili += 1

            log_fn(f"({tamamlanan}/{len(haberler)}) özetlendi: {haber_kopyasi.get('baslik', '?')[:60]}")

            if ilerleme_fn:
                simdiki = [h for h in islenmis_haberler if h is not None]
                ilerleme_fn(simdiki)

    log_fn(f"Özetleme tamamlandı. Başarılı: {basarili}, Başarısız: {basarisiz}")

    sonuc_haberler = [h for h in islenmis_haberler if h is not None]

    takip_sonuclari = _takip_sonuclarini_hazirla(takip_dahil_et, ekstra_konu, log_fn)

    txt_yolu, html_yolu = rapor_kaydet(sonuc_haberler, takip_sonuclari)
    log_fn(f"Rapor kaydedildi -> {html_yolu}")

    return sonuc_haberler, txt_yolu, html_yolu, takip_sonuclari


def _takip_sonuclarini_hazirla(takip_dahil_et: bool, ekstra_konu: str | None, log_fn) -> dict:
    """
    İstenirse takip listesindeki tüm konuları, istenirse de kullanıcının o an
    için verdiği ek/tek seferlik konuyu araştırıp sonuç sözlüğünü hazırlar.
    """
    takip_sonuclari: dict[str, list[dict]] = {}

    if takip_dahil_et:
        try:
            takip_sonuclari.update(tum_takip_sonuclarini_getir(log_fn=log_fn))
        except Exception as hata:
            log_fn(f"[HATA] Takip edilen konular kontrol edilirken hata oluştu: {hata}")

    ekstra_konu = (ekstra_konu or "").strip()
    if ekstra_konu and ekstra_konu not in takip_sonuclari:
        try:
            takip_sonuclari[ekstra_konu] = takip_haberlerini_getir(ekstra_konu, log_fn=log_fn)
        except Exception as hata:
            log_fn(f"[HATA] '{ekstra_konu}' konusu araştırılırken hata oluştu: {hata}")
            takip_sonuclari[ekstra_konu] = []

    return takip_sonuclari


# ---------------------------------------------------------------------
# Favoriler (link -> haber sözlüğü olarak diskte JSON şeklinde tutulur)
# ---------------------------------------------------------------------

def _favorileri_yukle_ham() -> dict:
    if not os.path.exists(FAVORILER_DOSYASI):
        return {}
    try:
        with open(FAVORILER_DOSYASI, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _favorileri_kaydet_ham(ham: dict) -> None:
    with open(FAVORILER_DOSYASI, "w", encoding="utf-8") as f:
        json.dump(ham, f, ensure_ascii=False, indent=2)


def favorileri_yukle() -> list[dict]:
    """Kayıtlı tüm favori haberleri liste olarak döndürür (en son eklenen üstte)."""
    ham = _favorileri_yukle_ham()
    return list(reversed(list(ham.values())))


def favori_mi(link: str) -> bool:
    """Verilen linkin favorilerde olup olmadığını döndürür."""
    return link in _favorileri_yukle_ham()


def favori_ekle(haber: dict) -> None:
    """Haberi favorilere ekler (link'e göre, üzerine yazarak günceller)."""
    link = haber.get("link", "")
    if not link:
        return
    ham = _favorileri_yukle_ham()
    ham[link] = haber
    _favorileri_kaydet_ham(ham)


def favori_cikar(link: str) -> None:
    """Haberi favorilerden çıkarır."""
    ham = _favorileri_yukle_ham()
    if link in ham:
        del ham[link]
        _favorileri_kaydet_ham(ham)
