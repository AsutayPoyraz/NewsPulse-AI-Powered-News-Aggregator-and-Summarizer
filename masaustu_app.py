# -*- coding: utf-8 -*-
"""
masaustu_app.py
-----------------
Haber Özeti Botu için Tkinter tabanlı masaüstü uygulaması (v2 - modernize edilmiş).

Yenilikler (eski sürüme göre):
    - Sol menülü, modern/düz (flat) tasarım
    - Koyu / Açık tema geçişi
    - Haberlerde anlık arama/filtre kutusu
    - ⭐ Favoriler sekmesi (haberleri kaydedip sonra tekrar bulma)
    - Paralel özetleme sayesinde çok daha hızlı çalışma (bot_core.py)
    - "Maks. haber sayısı" ayarı: kota tasarrufu ve hız için
    - Tekrarlayan (farklı kaynaktan aynı) haberlerin otomatik elenmesi

Ek bir kütüphane gerektirmez (tkinter Python ile birlikte gelir).
"""

import os
import webbrowser
import threading
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime

from scraper import ulke_listesi, GLOBAL_ANAHTAR
from rapor import RAPOR_KLASORU
from bot_core import (
    calistir_bot,
    favorileri_yukle,
    favori_ekle,
    favori_cikar,
    favori_mi,
    VARSAYILAN_MAKS_HABER,
)
from takip import takip_listesi_yukle, takip_ekle, takip_cikar

YAZI_TIPI = "Segoe UI"

# --- Tema paletleri -------------------------------------------------
TEMALAR = {
    "acik": {
        "arkaplan": "#f4f5f7",
        "panel": "#ffffff",
        "panel_alt": "#f9fafb",
        "kenar": "#e2e4e9",
        "vurgu": "#2563eb",
        "vurgu_koyu": "#1d4ed8",
        "metin": "#111827",
        "metin_soluk": "#6b7280",
        "sidebar": "#1f2430",
        "sidebar_metin": "#c7cbd4",
        "sidebar_secili": "#2563eb",
        "sidebar_metin_secili": "#ffffff",
        "basarili": "#16a34a",
        "hata": "#dc2626",
        "log_arkaplan": "#1e1e1e",
        "log_metin": "#d4d4d4",
        "yildiz": "#f59e0b",
    },
    "koyu": {
        "arkaplan": "#15171c",
        "panel": "#1d2027",
        "panel_alt": "#242831",
        "kenar": "#2d323c",
        "vurgu": "#3b82f6",
        "vurgu_koyu": "#60a5fa",
        "metin": "#e5e7eb",
        "metin_soluk": "#9399a6",
        "sidebar": "#0f1115",
        "sidebar_metin": "#9399a6",
        "sidebar_secili": "#3b82f6",
        "sidebar_metin_secili": "#ffffff",
        "basarili": "#4ade80",
        "hata": "#f87171",
        "log_arkaplan": "#0c0d10",
        "log_metin": "#c7cbd4",
        "yildiz": "#fbbf24",
    },
}


class HaberDetayPenceresi(tk.Toplevel):
    """Seçilen bir haberin başlığını, tam özetini, açıklamasını ve linkini gösterir."""

    def __init__(self, ust_pencere, haber: dict, tema: dict, favori_degisti_fn=None):
        super().__init__(ust_pencere)
        self.haber = haber
        self.tema = tema
        self.favori_degisti_fn = favori_degisti_fn

        self.title("Haber Detayı")
        self.geometry("580x460")
        self.minsize(440, 340)
        self.configure(background=tema["panel"])

        self.transient(ust_pencere)
        self.grab_set()

        self._arayuzu_olustur()

    def _arayuzu_olustur(self) -> None:
        t = self.tema
        ana = ttk.Frame(self, padding=18, style="Panel.TFrame")
        ana.pack(fill="both", expand=True)

        ust = ttk.Frame(ana, style="Panel.TFrame")
        ust.pack(fill="x", pady=(0, 12))

        baslik_etiketi = ttk.Label(
            ust, text=self.haber.get("baslik", "Başlıksız"),
            font=(YAZI_TIPI, 14, "bold"), wraplength=440, justify="left",
            style="Panel.TLabel",
        )
        baslik_etiketi.pack(side="left", fill="x", expand=True)

        self.favori_butonu = ttk.Button(
            ust, text=self._yildiz_metni(), width=4,
            command=self._favoriyi_degistir, style="Yildiz.TButton",
        )
        self.favori_butonu.pack(side="right", padx=(10, 0))

        ttk.Label(
            ana, text="AI ÖZETİ", font=(YAZI_TIPI, 9, "bold"),
            foreground=t["vurgu"], style="PanelVurgu.TLabel",
        ).pack(anchor="w")

        ozet_kutusu = tk.Text(
            ana, height=5, wrap="word", font=(YAZI_TIPI, 10),
            relief="flat", background=t["panel_alt"], foreground=t["metin"],
            padx=10, pady=8,
        )
        ozet_kutusu.insert("1.0", self.haber.get("ozet", "Özet bulunamadı."))
        ozet_kutusu.config(state="disabled")
        ozet_kutusu.pack(fill="x", pady=(4, 14))

        ttk.Label(
            ana, text="ORİJİNAL AÇIKLAMA", font=(YAZI_TIPI, 9, "bold"),
            foreground=t["metin_soluk"], style="PanelSoluk.TLabel",
        ).pack(anchor="w")

        aciklama_kutusu = tk.Text(
            ana, height=6, wrap="word", font=(YAZI_TIPI, 10),
            relief="flat", background=t["arkaplan"], foreground=t["metin"],
            padx=10, pady=8,
        )
        aciklama_kutusu.insert("1.0", self.haber.get("aciklama", "Açıklama bulunamadı."))
        aciklama_kutusu.config(state="disabled")
        aciklama_kutusu.pack(fill="both", expand=True, pady=(4, 14))

        alt = ttk.Frame(ana, style="Panel.TFrame")
        alt.pack(fill="x")

        ttk.Button(
            alt, text="🔗 Haberi Tarayıcıda Aç",
            command=self._linki_ac, style="Vurgu.TButton",
        ).pack(side="left")

        ttk.Button(alt, text="Kapat", command=self.destroy).pack(side="right")

    def _yildiz_metni(self) -> str:
        return "★" if favori_mi(self.haber.get("link", "")) else "☆"

    def _favoriyi_degistir(self) -> None:
        link = self.haber.get("link", "")
        if not link:
            return
        if favori_mi(link):
            favori_cikar(link)
        else:
            favori_ekle(self.haber)
        self.favori_butonu.config(text=self._yildiz_metni())
        if self.favori_degisti_fn:
            self.favori_degisti_fn()

    def _linki_ac(self) -> None:
        link = self.haber.get("link")
        if link:
            webbrowser.open(link)
        else:
            messagebox.showinfo("Bilgi", "Bu haber için link bulunamadı.")


class HaberBotuUygulamasi:
    """Ana pencere: sol menü, kaynak seçimi ve sekme içerikleri."""

    def __init__(self, pencere: tk.Tk):
        self.pencere = pencere
        self.pencere.title("📰 Haber Özeti Botu")
        self.pencere.geometry("980x700")
        self.pencere.minsize(820, 560)

        self.tema_adi = "acik"
        self.tema = TEMALAR[self.tema_adi]

        self.calisiyor_mu = False
        self.mevcut_haberler: list[dict] = []
        self.gosterilen_haberler: list[dict] = []  # arama/filtre sonrası

        self.kaynak_turu = tk.StringVar(value=GLOBAL_ANAHTAR)
        self.secili_ulke = tk.StringVar(value="")
        self.tum_ulkeler = ulke_listesi()
        self.maks_haber_degiskeni = tk.StringVar(value=str(VARSAYILAN_MAKS_HABER))
        self.arama_degiskeni = tk.StringVar()

        self.aktif_sekme = tk.StringVar(value="haberler")

        self._stilleri_tanimla()
        self._arayuzu_olustur()
        self._sekmeyi_goster("haberler")
        self._raporlari_yenile()
        self._favorileri_tabloya_yukle()
        self._takip_listesini_yenile()

    # ------------------------------------------------------------------
    # Tema / stil
    # ------------------------------------------------------------------

    def _stilleri_tanimla(self) -> None:
        t = self.tema
        self.pencere.configure(background=t["arkaplan"])

        stil = ttk.Style(self.pencere)
        try:
            stil.theme_use("clam")
        except tk.TclError:
            pass

        stil.configure("TFrame", background=t["arkaplan"])
        stil.configure("Panel.TFrame", background=t["panel"])
        stil.configure("Sidebar.TFrame", background=t["sidebar"])

        stil.configure("TLabel", background=t["arkaplan"], foreground=t["metin"], font=(YAZI_TIPI, 10))
        stil.configure("Panel.TLabel", background=t["panel"], foreground=t["metin"], font=(YAZI_TIPI, 10))
        stil.configure("PanelVurgu.TLabel", background=t["panel"])
        stil.configure("PanelSoluk.TLabel", background=t["panel"])
        stil.configure("Baslik.TLabel", background=t["arkaplan"], foreground=t["metin"], font=(YAZI_TIPI, 18, "bold"))
        stil.configure("AltBaslik.TLabel", background=t["panel"], foreground=t["metin"], font=(YAZI_TIPI, 10, "bold"))
        stil.configure("Durum.TLabel", background=t["kenar"], foreground=t["metin"], font=(YAZI_TIPI, 9), padding=5)
        stil.configure("Kaynak.TRadiobutton", background=t["panel"], foreground=t["metin"], font=(YAZI_TIPI, 10))

        stil.configure(
            "Vurgu.TButton", background=t["vurgu"], foreground="#ffffff",
            font=(YAZI_TIPI, 10, "bold"), padding=9, borderwidth=0,
        )
        stil.map("Vurgu.TButton", background=[("active", t["vurgu_koyu"]), ("disabled", "#9ca3af")])

        stil.configure(
            "Yildiz.TButton", background=t["panel"], foreground=t["yildiz"],
            font=(YAZI_TIPI, 13, "bold"), borderwidth=0,
        )
        stil.map("Yildiz.TButton", background=[("active", t["panel_alt"])])

        stil.configure(
            "Sidebar.TButton", background=t["sidebar"], foreground=t["sidebar_metin"],
            font=(YAZI_TIPI, 11), padding=(16, 12), borderwidth=0, anchor="w",
        )
        stil.map(
            "Sidebar.TButton",
            background=[("active", t["sidebar_secili"])],
            foreground=[("active", t["sidebar_metin_secili"])],
        )
        stil.configure(
            "SidebarSecili.TButton", background=t["sidebar_secili"], foreground=t["sidebar_metin_secili"],
            font=(YAZI_TIPI, 11, "bold"), padding=(16, 12), borderwidth=0, anchor="w",
        )

        stil.configure(
            "Treeview", font=(YAZI_TIPI, 10), rowheight=28,
            background=t["panel"], fieldbackground=t["panel"], foreground=t["metin"], borderwidth=0,
        )
        stil.configure("Treeview.Heading", font=(YAZI_TIPI, 10, "bold"))
        stil.map("Treeview", background=[("selected", t["vurgu"])], foreground=[("selected", "#ffffff")])

        self._style = stil

    def _temayi_degistir(self) -> None:
        self.tema_adi = "koyu" if self.tema_adi == "acik" else "acik"
        self.tema = TEMALAR[self.tema_adi]
        self._stilleri_tanimla()
        self.tema_butonu.config(text=self._tema_buton_metni())
        self.log_kutusu.config(background=self.tema["log_arkaplan"], foreground=self.tema["log_metin"])
        for widget in (self.ozet_kutusu_onizleme,):
            pass
        self._haber_tablosunu_guncelle(self.mevcut_haberler)
        self._favorileri_tabloya_yukle()

    def _tema_buton_metni(self) -> str:
        return "☀️  Açık Tema" if self.tema_adi == "koyu" else "🌙  Koyu Tema"

    # ------------------------------------------------------------------
    # Arayüz kurulumu
    # ------------------------------------------------------------------

    def _arayuzu_olustur(self) -> None:
        govde = ttk.Frame(self.pencere, style="TFrame")
        govde.pack(fill="both", expand=True)

        self._sidebar_olustur(govde)

        sag = ttk.Frame(govde, style="TFrame")
        sag.pack(side="left", fill="both", expand=True)

        self._ustbar_olustur(sag)
        self._kaynak_secim_panelini_olustur(sag)

        self.icerik_alani = ttk.Frame(sag, style="TFrame")
        self.icerik_alani.pack(fill="both", expand=True, padx=18, pady=(0, 8))

        self._haberler_icerigini_olustur()
        self._favoriler_icerigini_olustur()
        self._takip_icerigini_olustur()
        self._raporlar_icerigini_olustur()
        self._log_icerigini_olustur()

        self.durum_metni = tk.StringVar(value="Hazır. Bir kaynak seçip 'Getir ve Özetle' butonuna tıklayın.")
        ttk.Label(self.pencere, textvariable=self.durum_metni, style="Durum.TLabel", anchor="w").pack(fill="x", side="bottom")

    def _sidebar_olustur(self, ust) -> None:
        self.sidebar = ttk.Frame(ust, style="Sidebar.TFrame", width=190)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        ttk.Label(
            self.sidebar, text="📰  Haber Botu", background=self.tema["sidebar"],
            foreground="#ffffff", font=(YAZI_TIPI, 13, "bold"),
        ).pack(anchor="w", padx=16, pady=(20, 24))

        self.sidebar_butonlari = {}
        ogeler = [
            ("haberler", "🗞️  Haberler"),
            ("favoriler", "⭐  Favoriler"),
            ("takip", "🔖  Takip Edilen Konular"),
            ("raporlar", "🗂️  Raporlar"),
            ("log", "🧾  Çalışma Kayıtları"),
        ]
        for anahtar, etiket in ogeler:
            buton = ttk.Button(
                self.sidebar, text=etiket, style="Sidebar.TButton",
                command=lambda a=anahtar: self._sekmeyi_goster(a),
            )
            buton.pack(fill="x")
            self.sidebar_butonlari[anahtar] = buton

    def _sekmeyi_goster(self, anahtar: str) -> None:
        self.aktif_sekme.set(anahtar)
        for ad, buton in self.sidebar_butonlari.items():
            buton.config(style="SidebarSecili.TButton" if ad == anahtar else "Sidebar.TButton")

        for ad, cerceve in self._sekme_cerceveleri.items():
            if ad == anahtar:
                cerceve.pack(fill="both", expand=True)
            else:
                cerceve.pack_forget()

        if anahtar == "raporlar":
            self._raporlari_yenile()
        elif anahtar == "favoriler":
            self._favorileri_tabloya_yukle()
        elif anahtar == "takip":
            self._takip_listesini_yenile()

    def _ustbar_olustur(self, ust) -> None:
        cerceve = ttk.Frame(ust, padding=(18, 16, 18, 10))
        cerceve.pack(fill="x")

        ttk.Label(cerceve, text="Haber Özeti Botu", style="Baslik.TLabel").pack(side="left")

        self.tema_butonu = ttk.Button(
            cerceve, text=self._tema_buton_metni(), command=self._temayi_degistir,
        )
        self.tema_butonu.pack(side="right", padx=(0, 8))

        self.calistir_butonu = ttk.Button(
            cerceve, text="▶  Getir ve Özetle", command=self._botu_baslat, style="Vurgu.TButton",
        )
        self.calistir_butonu.pack(side="right")

    def _kaynak_secim_panelini_olustur(self, ust) -> None:
        panel = ttk.Frame(ust, padding=14, style="Panel.TFrame")
        panel.pack(fill="x", padx=18, pady=(0, 10))

        ust_satir = ttk.Frame(panel, style="Panel.TFrame")
        ust_satir.pack(fill="x")

        ttk.Label(ust_satir, text="Haber Kaynağı", style="AltBaslik.TLabel").pack(side="left")

        maks_cercevesi = ttk.Frame(ust_satir, style="Panel.TFrame")
        maks_cercevesi.pack(side="right")
        ttk.Label(maks_cercevesi, text="Maks. haber:", style="Panel.TLabel").pack(side="left", padx=(0, 6))
        maks_kutusu = ttk.Spinbox(
            maks_cercevesi, from_=5, to=200, increment=5, width=5,
            textvariable=self.maks_haber_degiskeni,
        )
        maks_kutusu.pack(side="left")

        secim_cercevesi = ttk.Frame(panel, style="Panel.TFrame")
        secim_cercevesi.pack(fill="x", pady=(10, 0))

        ttk.Radiobutton(
            secim_cercevesi, text="🌍 Global Haberler", value=GLOBAL_ANAHTAR,
            variable=self.kaynak_turu, style="Kaynak.TRadiobutton",
            command=self._kaynak_turu_degisti,
        ).pack(side="left", padx=(0, 20))

        ttk.Radiobutton(
            secim_cercevesi, text="🏳️ Belirli Bir Ülke", value="ulke",
            variable=self.kaynak_turu, style="Kaynak.TRadiobutton",
            command=self._kaynak_turu_degisti,
        ).pack(side="left")

        self.ulke_cercevesi = ttk.Frame(panel, style="Panel.TFrame")
        self.ulke_cercevesi.pack(fill="x", pady=(10, 0))

        arama_satiri = ttk.Frame(self.ulke_cercevesi, style="Panel.TFrame")
        arama_satiri.pack(fill="x")

        ttk.Label(arama_satiri, text="🔍", style="Panel.TLabel").pack(side="left", padx=(0, 6))

        self.ulke_arama_degiskeni = tk.StringVar()
        self.ulke_arama_degiskeni.trace_add("write", lambda *_: self._ulke_listesini_filtrele())

        ttk.Entry(arama_satiri, textvariable=self.ulke_arama_degiskeni, font=(YAZI_TIPI, 10)).pack(fill="x", expand=True, side="left")

        ttk.Label(
            self.ulke_cercevesi, text="Örn. 'a' yazarsanız A ile başlayan ülkeler listelenir.",
            foreground=self.tema["metin_soluk"], style="PanelSoluk.TLabel",
        ).pack(anchor="w", pady=(4, 6))

        liste_cercevesi = ttk.Frame(self.ulke_cercevesi, style="Panel.TFrame")
        liste_cercevesi.pack(fill="x")

        self.ulke_listesi_kutusu = tk.Listbox(
            liste_cercevesi, height=5, font=(YAZI_TIPI, 10), activestyle="none",
            background=self.tema["panel_alt"], selectbackground=self.tema["vurgu"], selectforeground="#ffffff",
            relief="flat", highlightthickness=1, highlightbackground=self.tema["kenar"],
        )
        self.ulke_listesi_kutusu.pack(fill="both", expand=True, side="left")
        self.ulke_listesi_kutusu.bind("<<ListboxSelect>>", self._ulke_secildi)

        ulke_scroll = ttk.Scrollbar(liste_cercevesi, command=self.ulke_listesi_kutusu.yview)
        ulke_scroll.pack(fill="y", side="right")
        self.ulke_listesi_kutusu.config(yscrollcommand=ulke_scroll.set)

        self.secili_ulke_etiketi = ttk.Label(
            self.ulke_cercevesi, text="Seçili ülke: (henüz seçilmedi)",
            style="Panel.TLabel", font=(YAZI_TIPI, 10, "bold"), foreground=self.tema["vurgu"],
        )
        self.secili_ulke_etiketi.pack(anchor="w", pady=(8, 0))

        self._ulke_listesini_filtrele()
        self._kaynak_turu_degisti()

    def _kaynak_turu_degisti(self) -> None:
        if self.kaynak_turu.get() == "ulke":
            for widget in self.ulke_cercevesi.winfo_children():
                self._widget_etkinlestir(widget, True)
        else:
            for widget in self.ulke_cercevesi.winfo_children():
                self._widget_etkinlestir(widget, False)

    def _widget_etkinlestir(self, widget, etkin: bool) -> None:
        try:
            if isinstance(widget, (tk.Listbox, tk.Entry)):
                widget.config(state="normal" if etkin else "disabled")
            elif isinstance(widget, ttk.Entry):
                widget.state(["!disabled"] if etkin else ["disabled"])
        except tk.TclError:
            pass
        for alt_widget in widget.winfo_children():
            self._widget_etkinlestir(alt_widget, etkin)

    def _ulke_listesini_filtrele(self) -> None:
        arama_metni = self.ulke_arama_degiskeni.get().strip().lower()
        self.ulke_listesi_kutusu.delete(0, "end")
        filtrelenmis = (
            [u for u in self.tum_ulkeler if u.lower().startswith(arama_metni)]
            if arama_metni else self.tum_ulkeler
        )
        if not filtrelenmis:
            self.ulke_listesi_kutusu.insert("end", "(eşleşen ülke bulunamadı)")
            self.ulke_listesi_kutusu.config(state="disabled")
        else:
            self.ulke_listesi_kutusu.config(state="normal")
            for ulke in filtrelenmis:
                self.ulke_listesi_kutusu.insert("end", ulke)

    def _ulke_secildi(self, _olay=None) -> None:
        secim = self.ulke_listesi_kutusu.curselection()
        if not secim:
            return
        secilen_metin = self.ulke_listesi_kutusu.get(secim[0])
        if secilen_metin == "(eşleşen ülke bulunamadı)":
            return
        self.secili_ulke.set(secilen_metin)
        self.secili_ulke_etiketi.config(text=f"Seçili ülke: {secilen_metin}")

    # ------------------------------------------------------------------
    # Haberler sekmesi
    # ------------------------------------------------------------------

    def _haberler_icerigini_olustur(self) -> None:
        self._sekme_cerceveleri = getattr(self, "_sekme_cerceveleri", {})
        sekme = ttk.Frame(self.icerik_alani, padding=0, style="TFrame")
        self._sekme_cerceveleri["haberler"] = sekme

        ust = ttk.Frame(sekme, style="TFrame")
        ust.pack(fill="x", pady=(0, 8))

        ttk.Label(ust, text="🔍", style="TLabel").pack(side="left", padx=(0, 6))
        self.arama_degiskeni.trace_add("write", lambda *_: self._haberleri_filtrele())
        ttk.Entry(ust, textvariable=self.arama_degiskeni, font=(YAZI_TIPI, 10)).pack(side="left", fill="x", expand=True)
        ttk.Label(
            ust, text="Başlıkta ara...", foreground=self.tema["metin_soluk"],
        ).pack(side="left", padx=(8, 0))

        tablo_cercevesi = ttk.Frame(sekme)
        tablo_cercevesi.pack(fill="both", expand=True)

        sutunlar = ("baslik", "ozet_kisa")
        self.haber_tablosu = ttk.Treeview(tablo_cercevesi, columns=sutunlar, show="headings", selectmode="browse")
        self.haber_tablosu.heading("baslik", text="Başlık")
        self.haber_tablosu.heading("ozet_kisa", text="Özet (kısa önizleme)")
        self.haber_tablosu.column("baslik", width=320, anchor="w")
        self.haber_tablosu.column("ozet_kisa", width=420, anchor="w")
        self.haber_tablosu.pack(fill="both", expand=True, side="left")
        self.haber_tablosu.bind("<Double-Button-1>", self._secili_haberi_goster)

        scroll = ttk.Scrollbar(tablo_cercevesi, command=self.haber_tablosu.yview)
        scroll.pack(fill="y", side="right")
        self.haber_tablosu.config(yscrollcommand=scroll.set)

        self.ozet_kutusu_onizleme = None  # placeholder (detay penceresi kullanılıyor)

        alt = ttk.Frame(sekme)
        alt.pack(fill="x", pady=(10, 0))

        ttk.Button(alt, text="🔍 Seçili Haberin Detayını Gör", command=self._secili_haberi_goster).pack(side="left")
        ttk.Button(alt, text="⭐ Favorilere Ekle/Çıkar", command=self._secili_haberi_favori_yap).pack(side="left", padx=(8, 0))

    def _kisa_onizleme(self, metin: str, uzunluk: int = 70) -> str:
        metin = (metin or "").replace("\n", " ").strip()
        if len(metin) <= uzunluk:
            return metin
        return metin[:uzunluk].rstrip() + "..."

    def _haber_tablosunu_guncelle(self, haberler: list[dict]) -> None:
        self.mevcut_haberler = haberler
        self._haberleri_filtrele()

    def _haberleri_filtrele(self) -> None:
        arama = self.arama_degiskeni.get().strip().lower()
        if arama:
            filtrelenmis = [h for h in self.mevcut_haberler if arama in h.get("baslik", "").lower()]
        else:
            filtrelenmis = list(self.mevcut_haberler)

        self.gosterilen_haberler = filtrelenmis
        self.haber_tablosu.delete(*self.haber_tablosu.get_children())
        for i, haber in enumerate(filtrelenmis):
            yildiz = "★ " if favori_mi(haber.get("link", "")) else ""
            self.haber_tablosu.insert(
                "", "end", iid=str(i),
                values=(yildiz + haber.get("baslik", "Başlıksız"), self._kisa_onizleme(haber.get("ozet", ""))),
            )

    def _secili_haberden_al(self):
        secim = self.haber_tablosu.selection()
        if not secim:
            messagebox.showinfo("Bilgi", "Lütfen önce listeden bir haber seçin.")
            return None
        indeks = int(secim[0])
        if 0 <= indeks < len(self.gosterilen_haberler):
            return self.gosterilen_haberler[indeks]
        return None

    def _secili_haberi_goster(self, _olay=None) -> None:
        haber = self._secili_haberden_al()
        if haber:
            HaberDetayPenceresi(self.pencere, haber, self.tema, favori_degisti_fn=self._favoriler_guncellendi)

    def _secili_haberi_favori_yap(self) -> None:
        haber = self._secili_haberden_al()
        if not haber:
            return
        link = haber.get("link", "")
        if favori_mi(link):
            favori_cikar(link)
        else:
            favori_ekle(haber)
        self._favoriler_guncellendi()

    def _favoriler_guncellendi(self) -> None:
        self._haberleri_filtrele()
        self._favorileri_tabloya_yukle()

    # ------------------------------------------------------------------
    # Favoriler sekmesi
    # ------------------------------------------------------------------

    def _favoriler_icerigini_olustur(self) -> None:
        sekme = ttk.Frame(self.icerik_alani, padding=0, style="TFrame")
        self._sekme_cerceveleri["favoriler"] = sekme

        ttk.Label(
            sekme, text="Favorilere eklediğiniz haberler burada listelenir.",
            foreground=self.tema["metin_soluk"],
        ).pack(anchor="w", pady=(0, 8))

        tablo_cercevesi = ttk.Frame(sekme)
        tablo_cercevesi.pack(fill="both", expand=True)

        self.favori_tablosu = ttk.Treeview(tablo_cercevesi, columns=("baslik",), show="headings", selectmode="browse")
        self.favori_tablosu.heading("baslik", text="Başlık")
        self.favori_tablosu.column("baslik", width=700, anchor="w")
        self.favori_tablosu.pack(fill="both", expand=True, side="left")
        self.favori_tablosu.bind("<Double-Button-1>", self._secili_favoriyi_goster)

        scroll = ttk.Scrollbar(tablo_cercevesi, command=self.favori_tablosu.yview)
        scroll.pack(fill="y", side="right")
        self.favori_tablosu.config(yscrollcommand=scroll.set)

        alt = ttk.Frame(sekme)
        alt.pack(fill="x", pady=(10, 0))
        ttk.Button(alt, text="🔍 Detayı Gör", command=self._secili_favoriyi_goster).pack(side="left")
        ttk.Button(alt, text="🗑️ Favorilerden Çıkar", command=self._secili_favoriyi_cikar).pack(side="left", padx=(8, 0))

    def _favorileri_tabloya_yukle(self) -> None:
        self._favori_listesi_verisi = favorileri_yukle()
        self.favori_tablosu.delete(*self.favori_tablosu.get_children())
        for i, haber in enumerate(self._favori_listesi_verisi):
            self.favori_tablosu.insert("", "end", iid=str(i), values=(haber.get("baslik", "Başlıksız"),))

    def _secili_favoriden_al(self):
        secim = self.favori_tablosu.selection()
        if not secim:
            messagebox.showinfo("Bilgi", "Lütfen önce listeden bir favori seçin.")
            return None
        indeks = int(secim[0])
        if 0 <= indeks < len(self._favori_listesi_verisi):
            return self._favori_listesi_verisi[indeks]
        return None

    def _secili_favoriyi_goster(self, _olay=None) -> None:
        haber = self._secili_favoriden_al()
        if haber:
            HaberDetayPenceresi(self.pencere, haber, self.tema, favori_degisti_fn=self._favoriler_guncellendi)

    def _secili_favoriyi_cikar(self) -> None:
        haber = self._secili_favoriden_al()
        if haber:
            favori_cikar(haber.get("link", ""))
            self._favoriler_guncellendi()

    # ------------------------------------------------------------------
    # Takip Edilen Konular sekmesi
    # ------------------------------------------------------------------

    def _takip_icerigini_olustur(self) -> None:
        sekme = ttk.Frame(self.icerik_alani, padding=0, style="TFrame")
        self._sekme_cerceveleri["takip"] = sekme

        ttk.Label(
            sekme,
            text=(
                "Buraya eklediğiniz konular, bot her çalıştığında otomatik olarak\n"
                "araştırılır; gelişme varsa özetlenip rapora eklenir, yoksa raporda\n"
                "\"gelişme yok\" olarak belirtilir."
            ),
            foreground=self.tema["metin_soluk"], justify="left",
        ).pack(anchor="w", pady=(0, 10))

        ekleme_cercevesi = ttk.Frame(sekme, style="TFrame")
        ekleme_cercevesi.pack(fill="x", pady=(0, 10))

        self.takip_konu_degiskeni = tk.StringVar()
        giris_kutusu = ttk.Entry(ekleme_cercevesi, textvariable=self.takip_konu_degiskeni, font=(YAZI_TIPI, 10))
        giris_kutusu.pack(side="left", fill="x", expand=True)
        giris_kutusu.bind("<Return>", lambda _o: self._takip_konusu_ekle())

        ttk.Button(
            ekleme_cercevesi, text="+ Takip Et", command=self._takip_konusu_ekle, style="Vurgu.TButton",
        ).pack(side="left", padx=(8, 0))

        tablo_cercevesi = ttk.Frame(sekme)
        tablo_cercevesi.pack(fill="both", expand=True)

        self.takip_tablosu = ttk.Treeview(tablo_cercevesi, columns=("konu",), show="headings", selectmode="browse")
        self.takip_tablosu.heading("konu", text="Takip Edilen Konu")
        self.takip_tablosu.column("konu", width=700, anchor="w")
        self.takip_tablosu.pack(fill="both", expand=True, side="left")

        scroll = ttk.Scrollbar(tablo_cercevesi, command=self.takip_tablosu.yview)
        scroll.pack(fill="y", side="right")
        self.takip_tablosu.config(yscrollcommand=scroll.set)

        alt = ttk.Frame(sekme)
        alt.pack(fill="x", pady=(10, 0))
        ttk.Button(alt, text="🗑️ Seçili Konuyu Çıkar", command=self._takip_konusu_cikar).pack(side="left")

    def _takip_listesini_yenile(self) -> None:
        self.takip_tablosu.delete(*self.takip_tablosu.get_children())
        for i, konu in enumerate(takip_listesi_yukle()):
            self.takip_tablosu.insert("", "end", iid=str(i), values=(konu,))

    def _takip_konusu_ekle(self) -> None:
        konu = self.takip_konu_degiskeni.get().strip()
        if not konu:
            messagebox.showinfo("Bilgi", "Lütfen takip etmek istediğiniz bir konu girin.")
            return
        if takip_ekle(konu):
            self.takip_konu_degiskeni.set("")
            self._takip_listesini_yenile()
        else:
            messagebox.showinfo("Bilgi", f"'{konu}' zaten takip listenizde.")

    def _takip_konusu_cikar(self) -> None:
        secim = self.takip_tablosu.selection()
        if not secim:
            messagebox.showinfo("Bilgi", "Lütfen önce listeden bir konu seçin.")
            return
        konu = self.takip_tablosu.item(secim[0], "values")[0]
        takip_cikar(konu)
        self._takip_listesini_yenile()

    # ------------------------------------------------------------------
    # Raporlar sekmesi
    # ------------------------------------------------------------------

    def _raporlar_icerigini_olustur(self) -> None:
        sekme = ttk.Frame(self.icerik_alani, padding=0, style="TFrame")
        self._sekme_cerceveleri["raporlar"] = sekme

        ttk.Label(
            sekme, text="Bir rapora çift tıklayarak tarayıcıda açabilirsiniz.",
            foreground=self.tema["metin_soluk"],
        ).pack(anchor="w", pady=(0, 8))

        liste_cercevesi = ttk.Frame(sekme)
        liste_cercevesi.pack(fill="both", expand=True)

        self.rapor_listesi = tk.Listbox(
            liste_cercevesi, font=(YAZI_TIPI, 10), activestyle="none",
            background=self.tema["panel"], foreground=self.tema["metin"],
            selectbackground=self.tema["vurgu"], selectforeground="#ffffff",
            relief="flat", highlightthickness=1, highlightbackground=self.tema["kenar"],
        )
        self.rapor_listesi.pack(fill="both", expand=True, side="left")
        self.rapor_listesi.bind("<Double-Button-1>", self._secili_raporu_ac)

        rapor_scroll = ttk.Scrollbar(liste_cercevesi, command=self.rapor_listesi.yview)
        rapor_scroll.pack(fill="y", side="right")
        self.rapor_listesi.config(yscrollcommand=rapor_scroll.set)

    def _raporlari_yenile(self) -> None:
        self.rapor_listesi.delete(0, "end")
        if not os.path.exists(RAPOR_KLASORU):
            return
        html_dosyalari = sorted(
            [d for d in os.listdir(RAPOR_KLASORU) if d.endswith(".html")], reverse=True,
        )
        for dosya_adi in html_dosyalari:
            self.rapor_listesi.insert("end", dosya_adi)

    def _secili_raporu_ac(self, _olay=None) -> None:
        secim = self.rapor_listesi.curselection()
        if not secim:
            return
        dosya_adi = self.rapor_listesi.get(secim[0])
        tam_yol = os.path.abspath(os.path.join(RAPOR_KLASORU, dosya_adi))
        webbrowser.open(f"file://{tam_yol}")

    # ------------------------------------------------------------------
    # Log sekmesi
    # ------------------------------------------------------------------

    def _log_icerigini_olustur(self) -> None:
        sekme = ttk.Frame(self.icerik_alani, padding=0, style="TFrame")
        self._sekme_cerceveleri["log"] = sekme

        self.log_kutusu = tk.Text(
            sekme, wrap="word", state="disabled", font=("Consolas", 10),
            background=self.tema["log_arkaplan"], foreground=self.tema["log_metin"],
            insertbackground="#ffffff", relief="flat", padx=10, pady=10,
        )
        self.log_kutusu.pack(fill="both", expand=True, side="left")

        log_scroll = ttk.Scrollbar(sekme, command=self.log_kutusu.yview)
        log_scroll.pack(fill="y", side="right")
        self.log_kutusu.config(yscrollcommand=log_scroll.set)

    def _log_yaz(self, mesaj: str) -> None:
        zaman = datetime.now().strftime("%H:%M:%S")
        satir = f"[{zaman}] {mesaj}\n"
        self.pencere.after(0, self._log_kutusuna_ekle, satir)

    def _log_kutusuna_ekle(self, satir: str) -> None:
        self.log_kutusu.config(state="normal")
        self.log_kutusu.insert("end", satir)
        self.log_kutusu.see("end")
        self.log_kutusu.config(state="disabled")

    # ------------------------------------------------------------------
    # Botu çalıştırma
    # ------------------------------------------------------------------

    def _maks_haber_degerini_al(self) -> int | None:
        try:
            deger = int(self.maks_haber_degiskeni.get())
            return deger if deger > 0 else None
        except ValueError:
            return VARSAYILAN_MAKS_HABER

    def _botu_baslat(self) -> None:
        if self.calisiyor_mu:
            messagebox.showinfo("Bilgi", "Bot zaten çalışıyor, lütfen bekleyin.")
            return

        if self.kaynak_turu.get() == "ulke" and not self.secili_ulke.get():
            messagebox.showwarning("Ülke seçilmedi", "Lütfen listeden bir ülke seçin.")
            return

        secim = self.secili_ulke.get() if self.kaynak_turu.get() == "ulke" else GLOBAL_ANAHTAR
        kaynak_adi = secim if secim != GLOBAL_ANAHTAR else "Global"
        maks_haber = self._maks_haber_degerini_al()

        self.calisiyor_mu = True
        self.calistir_butonu.config(state="disabled", text="⏳  Çalışıyor...")
        self.durum_metni.set(f"'{kaynak_adi}' kaynağından haberler alınıyor...")
        self._sekmeyi_goster("log")

        is_parcacigi = threading.Thread(
            target=self._botu_calistir_arka_planda, args=(secim, maks_haber), daemon=True,
        )
        is_parcacigi.start()

    def _botu_calistir_arka_planda(self, secim: str, maks_haber) -> None:
        try:
            calistir_bot(
                secim=secim,
                maks_haber=maks_haber,
                log_fn=self._log_yaz,
                ilerleme_fn=lambda haberler: self.pencere.after(0, self._haber_tablosunu_guncelle, haberler),
            )
        except Exception as hata:
            self._log_yaz(f"[HATA] Bot çalışırken beklenmeyen hata oluştu: {hata}")
        finally:
            self.pencere.after(0, self._botu_bitir)

    def _botu_bitir(self) -> None:
        self.calisiyor_mu = False
        self.calistir_butonu.config(state="normal", text="▶  Getir ve Özetle")
        self.durum_metni.set("Hazır.")
        self._raporlari_yenile()
        self._sekmeyi_goster("haberler")


def ana() -> None:
    pencere = tk.Tk()
    HaberBotuUygulamasi(pencere)
    pencere.mainloop()


if __name__ == "__main__":
    ana()

# ------------------------------------------------------------------
# Nasıl Çalıştırılır:
#
# 1) Ek bir kütüphane gerekmez (tkinter Python ile birlikte gelir).
# 2) .env dosyanızda GEMINI_API_KEY'in dolu ve geçerli olduğundan emin olun.
# 3) Uygulamayı başlatın:  python masaustu_app.py
#
# Yeni: sol menüden Haberler / Favoriler / Raporlar / Kayıtlar arasında
# geçiş yapabilir, sağ üstten koyu/açık tema değiştirebilir, "Maks. haber"
# kutusundan tek seferde kaç haberin işleneceğini ayarlayabilirsiniz.
# ------------------------------------------------------------------
