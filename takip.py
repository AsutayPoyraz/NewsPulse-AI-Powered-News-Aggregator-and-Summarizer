# -*- coding: utf-8 -*-
"""
takip.py
--------
"Takip Edilen Konular" özelliği: kullanıcının eklediği konu başlıklarını
(ör. "deprem", "merkez bankası faiz kararı") diskte saklar ve her bot
çalışmasında bu konularla ilgili YENİ gelişme olup olmadığını Google
News araması üzerinden kontrol edip özetler.

Bir konuda haber bulunamazsa, raporda bunun yerine açıkça
"Takip ettiğiniz '<konu>' konusunda gelişme yok." ifadesi kullanılır.
"""

import json
import os

from scraper import konu_ara
from ai_ozetleyici import ozetle

TAKIP_DOSYASI = "takip_edilenler.json"


def _dosyayi_oku() -> list[str]:
    if not os.path.exists(TAKIP_DOSYASI):
        return []
    try:
        with open(TAKIP_DOSYASI, "r", encoding="utf-8") as f:
            veri = json.load(f)
            return veri if isinstance(veri, list) else []
    except Exception:
        return []


def _dosyayi_yaz(konular: list[str]) -> None:
    with open(TAKIP_DOSYASI, "w", encoding="utf-8") as f:
        json.dump(konular, f, ensure_ascii=False, indent=2)


def takip_listesi_yukle() -> list[str]:
    """Takip edilen tüm konuları liste olarak döndürür."""
    return _dosyayi_oku()


def takip_ekle(konu: str) -> bool:
    """
    Yeni bir konuyu takip listesine ekler (aynı konu zaten varsa eklemez).
    Döndürür: eklendiyse True, zaten varsa/boşsa False.
    """
    konu = (konu or "").strip()
    if not konu:
        return False
    konular = _dosyayi_oku()
    if any(k.lower() == konu.lower() for k in konular):
        return False
    konular.append(konu)
    _dosyayi_yaz(konular)
    return True


def takip_cikar(konu: str) -> bool:
    """Bir konuyu takip listesinden çıkarır."""
    konular = _dosyayi_oku()
    yeni_liste = [k for k in konular if k.lower() != (konu or "").lower()]
    if len(yeni_liste) == len(konular):
        return False
    _dosyayi_yaz(yeni_liste)
    return True


def _konuyla_ilgili_mi(haber: dict, konu: str) -> bool:
    """
    Google News araması bazen alakasız sonuçlar da döndürebildiği için,
    başlık ya da açıklamada konunun gerçekten geçip geçmediğini basitçe
    kontrol eder (ek bir güvenlik filtresi).
    """
    konu_kucuk = konu.lower().strip()
    if not konu_kucuk:
        return False
    metin = f"{haber.get('baslik', '')} {haber.get('aciklama', '')}".lower()
    # Konu birden fazla kelimeden oluşuyorsa, kelimelerin çoğunluğunun
    # geçmesi yeterli sayılır (tam cümle eşleşmesi aranmaz).
    kelimeler = [k for k in konu_kucuk.split() if len(k) > 2]
    if not kelimeler:
        return konu_kucuk in metin
    eslesen = sum(1 for k in kelimeler if k in metin)
    return eslesen >= max(1, len(kelimeler) // 2 + (len(kelimeler) % 2))


def takip_haberlerini_getir(konu: str, maks_haber: int = 5, log_fn=print) -> list[dict]:
    """
    Verilen konu için Google News'te arama yapar, alakasız sonuçları eler,
    kalanları özetler ve döndürür.

    Döndürür:
        list[dict]: {"baslik", "link", "aciklama", "kaynak", "ozet"} alanlarını
        içeren haber sözlükleri. Hiç ilgili haber bulunamazsa boş liste döner
        (bu durumda raporda "gelişme yok" mesajı gösterilir).
    """
    konu = (konu or "").strip()
    if not konu:
        return []

    log_fn(f"Takip edilen konu kontrol ediliyor: '{konu}'...")
    ham_sonuclar = konu_ara(konu)

    ilgili = [h for h in ham_sonuclar if _konuyla_ilgili_mi(h, konu)]

    # Aynı haberin tekrarlarını başlığa göre ele (ana bot_core mantığıyla tutarlı).
    gorulen = set()
    tekil = []
    for h in ilgili:
        anahtar = h.get("baslik", "").lower().strip()
        if anahtar and anahtar not in gorulen:
            gorulen.add(anahtar)
            tekil.append(h)

    tekil = tekil[:maks_haber]

    if not tekil:
        log_fn(f"'{konu}' konusunda gelişme bulunamadı.")
        return []

    sonuc = []
    for haber in tekil:
        metin = f"{haber.get('baslik', '')}. {haber.get('aciklama', '')}"
        try:
            ozet = ozetle(metin)
        except Exception as hata:
            ozet = f"[Özet alınamadı: {hata}]"
        haber_kopyasi = dict(haber)
        haber_kopyasi["ozet"] = ozet
        sonuc.append(haber_kopyasi)

    log_fn(f"'{konu}' konusunda {len(sonuc)} haber bulundu ve özetlendi.")
    return sonuc


def tum_takip_sonuclarini_getir(maks_haber_basina: int = 5, log_fn=print) -> dict:
    """
    Takip listesindeki TÜM konular için güncel gelişmeleri getirir.

    Döndürür:
        dict: {konu: [haber, ...] } şeklinde; bir konuda haber yoksa
        değeri boş liste ([]) olur (bu, "gelişme yok" anlamına gelir).
    """
    konular = takip_listesi_yukle()
    sonuc = {}
    for konu in konular:
        sonuc[konu] = takip_haberlerini_getir(konu, maks_haber=maks_haber_basina, log_fn=log_fn)
    return sonuc


if __name__ == "__main__":
    takip_ekle("deprem")
    print(takip_listesi_yukle())
    for konu, haberler in tum_takip_sonuclarini_getir().items():
        print(f"\n== {konu} ==")
        if not haberler:
            print(f"Takip ettiğiniz '{konu}' konusunda gelişme yok.")
        for h in haberler:
            print(f"- {h['baslik']} ({h.get('kaynak')})")
