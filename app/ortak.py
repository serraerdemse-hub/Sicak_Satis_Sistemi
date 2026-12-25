"""Temsilci sayfalari (app.py) ile yonetim panelinin (yonetim.py) ortak parcalari.

Sabitler, bicimlendirme filtreleri, yetki kontrolleri, form okuma ve CSRF korumasi.
"""

import csv
import io
import re
import secrets
from datetime import date, datetime, timedelta
from decimal import Decimal
from functools import wraps

from flask import Response, abort, g, redirect, request, session, url_for
from markupsafe import Markup

import veri

ZIYARET_SONUCLARI = {
    "SatisYapildi": "Satış yapıldı",
    "SatisYok": "Satış yok",
    "MusteriYok": "Yetkili yok",
    "Kapali": "Kapalı",
}
TAHSILAT_TURLERI = {"Nakit": "Nakit", "KrediKarti": "Kredi kartı", "Havale": "Havale"}
TALEP_TURLERI = {"Istek": "İstek", "Sikayet": "Şikâyet", "Oneri": "Öneri", "UrunTalebi": "Ürün talebi"}
TALEP_DURUMLARI = {"Acik": "Açık", "Inceleniyor": "İnceleniyor", "Cozuldu": "Çözüldü", "Reddedildi": "Reddedildi"}
SIPARIS_DURUMLARI = {
    "delivered": "Teslim edildi", "shipped": "Kargoda", "canceled": "İptal", "unavailable": "Stokta yok",
    "invoiced": "Faturalandı", "processing": "Hazırlanıyor", "created": "Oluşturuldu", "approved": "Onaylandı",
}
HAREKET_TURLERI = {
    "DepoGiris": "Depoya giriş", "AracaYukleme": "Araca yükleme", "AractanIade": "Araçtan iade",
    "Satis": "Satış", "SayimDuzeltme": "Sayım düzeltme",
}
ROLLER = {"Yonetici": "Yönetici", "SatisTemsilcisi": "Satış temsilcisi"}
AZ_STOK = 10          # bu adedin altindaki arac stogu "azaldi" sayilir
SAYFA_BOYU = 25

# Olist kategorileri Ingilizce/Portekizcedir: kategori -> (Turkce ad, ikon)
KATEGORILER = {
    "agro_industry_and_commerce": ("Tarım ve ticaret", "yaprak"),
    "air_conditioning": ("Klima ve havalandırma", "fis"),
    "art": ("Sanat", "firca"),
    "arts_and_craftmanship": ("El sanatları", "firca"),
    "audio": ("Ses sistemleri", "muzik"),
    "auto": ("Oto aksesuar", "araba"),
    "baby": ("Bebek", "bebek"),
    "bed_bath_table": ("Yatak, banyo ve sofra", "yatak"),
    "books_general_interest": ("Kitap", "kitap"),
    "books_imported": ("İthal kitap", "kitap"),
    "books_technical": ("Teknik kitap", "kitap"),
    "cds_dvds_musicals": ("CD ve DVD", "muzik"),
    "christmas_supplies": ("Yılbaşı ürünleri", "hediye"),
    "cine_photo": ("Fotoğraf ve kamera", "resim"),
    "computers": ("Bilgisayar", "bilgisayar"),
    "computers_accessories": ("Bilgisayar aksesuarı", "bilgisayar"),
    "consoles_games": ("Oyun ve konsol", "oyun"),
    "construction_tools_construction": ("İnşaat aletleri", "alet"),
    "construction_tools_lights": ("Aydınlatma", "fis"),
    "construction_tools_safety": ("İş güvenliği", "alet"),
    "cool_stuff": ("İlginç ürünler", "hediye"),
    "costruction_tools_garden": ("Bahçe yapı aletleri", "yaprak"),
    "costruction_tools_tools": ("El aletleri", "alet"),
    "diapers_and_hygiene": ("Bebek bezi ve hijyen", "bebek"),
    "drinks": ("İçecek", "bardak"),
    "dvds_blu_ray": ("DVD ve Blu-ray", "muzik"),
    "electronics": ("Elektronik", "fis"),
    "fashio_female_clothing": ("Kadın giyim", "giyim"),
    "fashion_bags_accessories": ("Çanta ve aksesuar", "canta"),
    "fashion_childrens_clothes": ("Çocuk giyim", "giyim"),
    "fashion_male_clothing": ("Erkek giyim", "giyim"),
    "fashion_shoes": ("Ayakkabı", "giyim"),
    "fashion_sport": ("Spor giyim", "giyim"),
    "fashion_underwear_beach": ("İç giyim ve plaj", "giyim"),
    "fixed_telephony": ("Sabit telefon", "telefon"),
    "flowers": ("Çiçek", "yaprak"),
    "food": ("Gıda", "bardak"),
    "food_drink": ("Yiyecek ve içecek", "bardak"),
    "furniture_bedroom": ("Yatak odası mobilyası", "yatak"),
    "furniture_decor": ("Mobilya ve dekorasyon", "koltuk"),
    "furniture_living_room": ("Oturma odası mobilyası", "koltuk"),
    "furniture_mattress_and_upholstery": ("Yatak ve döşeme", "yatak"),
    "garden_tools": ("Bahçe aletleri", "yaprak"),
    "health_beauty": ("Sağlık ve güzellik", "kalp"),
    "home_appliances": ("Ev aletleri", "fis"),
    "home_appliances_2": ("Ev aletleri (2)", "fis"),
    "home_comfort_2": ("Ev konforu (2)", "ana"),
    "home_confort": ("Ev konforu", "ana"),
    "home_construction": ("Ev yapı malzemesi", "alet"),
    "housewares": ("Ev gereçleri", "ana"),
    "industry_commerce_and_business": ("Sanayi ve ticaret", "alet"),
    "kitchen_dining_laundry_garden_furniture": ("Mutfak ve bahçe mobilyası", "koltuk"),
    "la_cuisine": ("Mutfak", "bardak"),
    "luggage_accessories": ("Bavul ve aksesuar", "canta"),
    "market_place": ("Pazar yeri", "sepet"),
    "music": ("Müzik", "muzik"),
    "musical_instruments": ("Müzik aletleri", "muzik"),
    "office_furniture": ("Ofis mobilyası", "koltuk"),
    "party_supplies": ("Parti malzemesi", "hediye"),
    "pc_gamer": ("Oyuncu bilgisayarı", "oyun"),
    "perfumery": ("Parfümeri", "parfum"),
    "pet_shop": ("Evcil hayvan", "kalp"),
    "portateis_cozinha_e_preparadores_de_alimentos": ("Mutfak robotları", "bardak"),
    "security_and_services": ("Güvenlik ve hizmet", "kilit"),
    "signaling_and_security": ("İşaretleme ve güvenlik", "kilit"),
    "small_appliances": ("Küçük ev aletleri", "fis"),
    "small_appliances_home_oven_and_coffee": ("Fırın ve kahve makinesi", "bardak"),
    "sports_leisure": ("Spor ve eğlence", "spor"),
    "stationery": ("Kırtasiye", "duzenle"),
    "tablets_printing_image": ("Tablet ve baskı", "bilgisayar"),
    "telephony": ("Telefon", "telefon"),
    "toys": ("Oyuncak", "oyun"),
    "watches_gifts": ("Saat ve hediyelik", "saat"),
}

# 24x24 cizgi ikonlar
IKONLAR = {
    "ana": '<path d="M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1z"/>',
    "panel": '<rect x="3" y="3" width="7" height="9" rx="1"/><rect x="14" y="3" width="7" height="5" rx="1"/>'
             '<rect x="14" y="12" width="7" height="9" rx="1"/><rect x="3" y="16" width="7" height="5" rx="1"/>',
    "rota": '<path d="M12 21s7-6.1 7-11.5A7 7 0 0 0 5 9.5C5 14.9 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/>',
    "musteri": '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0"/>'
               '<path d="M16 4.8a3.5 3.5 0 0 1 0 6.4M18 14.2a6.5 6.5 0 0 1 3.5 5.8"/>',
    "kullanici": '<circle cx="12" cy="8" r="4"/><path d="M4.5 21a7.5 7.5 0 0 1 15 0"/>',
    "kutu": '<path d="m12 3 8.5 4.5v9L12 21l-8.5-4.5v-9z"/><path d="M3.5 7.5 12 12l8.5-4.5M12 12v9"/>',
    "kamyon": '<path d="M2 6h12v11H2zM14 10h4l4 4v3h-8z"/><circle cx="6.5" cy="18" r="2"/><circle cx="17.5" cy="18" r="2"/>',
    "sepet": '<circle cx="9" cy="20" r="1.5"/><circle cx="18" cy="20" r="1.5"/><path d="M2 3h3l2.5 12h11L21 7H6"/>',
    "para": '<rect x="2" y="6" width="20" height="12" rx="2"/><circle cx="12" cy="12" r="2.8"/><path d="M6 12h.01M18 12h.01"/>',
    "mesaj": '<path d="M21 12a8 8 0 0 1-8 8H4l2-3.2A8 8 0 1 1 21 12z"/>',
    "grafik": '<path d="M4 20V10M10 20V4M16 20v-7M21 20H3"/>',
    "ara": '<circle cx="11" cy="11" r="7"/><path d="m20.5 20.5-4.5-4.5"/>',
    "arti": '<path d="M12 5v14M5 12h14"/>',
    "cikis": '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9"/>',
    "resim": '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="8.5" cy="9.5" r="1.5"/><path d="m4 18 5-5 4 4 3-3 4 4"/>',
    "duzenle": '<path d="M4 20h4L19.5 8.5a2.1 2.1 0 0 0-4-4L4 16z"/>',
    "yazdir": '<path d="M7 8V3h10v5M7 17H4a1 1 0 0 1-1-1v-6a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v6a1 1 0 0 1-1 1h-3"/><path d="M7 14h10v7H7z"/>',
    "indir": '<path d="M12 3v12M7 10l5 5 5-5M4 21h16"/>',
    "yukle": '<path d="M12 16V4M7 9l5-5 5 5M4 21h16"/>',
    "menu": '<path d="M4 6h16M4 12h16M4 18h16"/>',
    "sag": '<path d="m9 6 6 6-6 6"/>',
    "tik": '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
    "uyari": '<path d="M12 4 2.5 20h19zM12 10v4M12 17h.01"/>',
    "telefon": '<rect x="7" y="2" width="10" height="20" rx="2"/><path d="M11 18h2"/>',
    "takvim": '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
    "hareket": '<path d="M4 8h14M14 4l4 4-4 4M20 16H6M10 12l-4 4 4 4"/>',
    "kilit": '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
    "hedef": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/>',
    "dunya": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18 14 14 0 0 1 0-18"/>',
    "yaprak": '<path d="M5 19C4 10 10 4 20 4c0 10-6 16-14 14M4 21c2-6 5-9 10-11"/>',
    "saat": '<circle cx="12" cy="12" r="6"/><path d="M12 9v3l2 1M9 6.5 9.5 2h5l.5 4.5M9 17.5l.5 4.5h5l.5-4.5"/>',
    "kalp": '<path d="M12 20s-8-4.8-8-10.5A4.5 4.5 0 0 1 12 7a4.5 4.5 0 0 1 8 2.5C20 15.2 12 20 12 20z"/>',
    "bilgisayar": '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/>',
    "yatak": '<path d="M3 19V6M3 15h18v4M21 15v-2a3 3 0 0 0-3-3h-7v5"/><circle cx="7" cy="11.5" r="1.5"/>',
    "koltuk": '<path d="M6 11V7a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v4"/><path d="M3 13a2 2 0 0 1 4 0v2h10v-2a2 2 0 0 1 4 0v5H3zM6 18v2M18 18v2"/>',
    "parfum": '<rect x="6" y="9" width="12" height="12" rx="2"/><path d="M10 9V6h4v3M10 3h4M9 15h6"/>',
    "oyun": '<path d="M7 7h10a5 5 0 0 1 5 5v3a3 3 0 0 1-5.5 1.6L15 15H9l-1.5 1.6A3 3 0 0 1 2 15v-3a5 5 0 0 1 5-5z"/><path d="M8 10v3M6.5 11.5h3M16 11h.01M18 12.5h.01"/>',
    "fis": '<path d="M9 2v5M15 2v5M6 7h12v4a6 6 0 0 1-12 0zM12 17v5"/>',
    "canta": '<path d="M5 8h14l1 13H4zM9 8V6a3 3 0 0 1 6 0v2"/>',
    "bardak": '<path d="M5 9h12v6a5 5 0 0 1-5 5h-2a5 5 0 0 1-5-5zM17 10h1.5a2.5 2.5 0 0 1 0 5H17M8 3v3M12 3v3"/>',
    "kitap": '<path d="M4 5a2 2 0 0 1 2-2h14v15H6a2 2 0 0 0-2 2zM4 20a1.5 1.5 0 0 0 1.5 1.5H20V18"/>',
    "giyim": '<path d="m8 3-6 4 2.5 4L7 9.5V21h10V9.5l2.5 1.5L22 7l-6-4a4 4 0 0 1-8 0z"/>',
    "muzik": '<circle cx="6.5" cy="18" r="2.5"/><circle cx="17.5" cy="16" r="2.5"/><path d="M9 18V6l11-3v13"/>',
    "alet": '<path d="M14.5 6.5a4.5 4.5 0 0 1 6-3l-3 3 .5 2.5 2.5.5 3-3a4.5 4.5 0 0 1-6 6L9 21l-3-3 8.5-8.5a4.5 4.5 0 0 1 0-3z" transform="translate(-1.5)"/>',
    "bebek": '<circle cx="12" cy="12" r="9"/><path d="M9 10h.01M15 10h.01M9 15a4 4 0 0 0 6 0"/>',
    "araba": '<path d="M4 16v-4l2-5h12l2 5v4zM4 12h16"/><circle cx="7.5" cy="17" r="1.8"/><circle cx="16.5" cy="17" r="1.8"/>',
    "hediye": '<path d="M4 11h16v10H4zM3 7h18v4H3zM12 7v14M12 7S7 7 7.5 4.5 12 4 12 7zm0 0s5 0 4.5-2.5S12 4 12 7z"/>',
    "firca": '<path d="M20 4 10 14M9 13a4 4 0 0 0-4 4c0 2-2 3-2 3 4 1 8-.5 8-4a3 3 0 0 0-2-3z"/>',
    "spor": '<path d="M7 7v10M4 9v6M17 7v10M20 9v6M7 12h10"/>',
}


# ---------------------------------------------------------------- bicimlendirme

def para_bicimi(deger):
    """1234.5 -> 'R$ 1.234,50' (Olist fiyatlari Brezilya reali cinsindendir)."""
    if deger is None:
        deger = 0
    metin = f"{Decimal(deger):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {metin}"


def sayi_bicimi(deger):
    """12345 -> '12.345'"""
    return f"{int(deger or 0):,}".replace(",", ".")


def tarih_bicimi(deger, saat=True):
    if not deger:
        return "-"
    if isinstance(deger, datetime):
        return deger.strftime("%d.%m.%Y %H:%M" if saat else "%d.%m.%Y")
    return deger.strftime("%d.%m.%Y")


def kategori_adi(kategori):
    if not kategori:
        return "Kategorisiz"
    return KATEGORILER.get(kategori, (kategori.replace("_", " ").capitalize(), ""))[0]


def kategori_ikonu(kategori):
    return KATEGORILER.get(kategori, ("", "kutu"))[1]


def urun_adi(ad, urun_id=None):
    """Otomatik turetilen Ingilizce adi Turkce gosterir: 'garden tools #4244A3' -> 'Bahçe aletleri #4244A3'.

    Panelden elle verilen adlar bu kaliba uymadigi icin oldugu gibi kalir.
    """
    if not ad:
        return f"Ürün #{urun_id}" if urun_id else "Ürün"
    eslesme = re.fullmatch(r"(.+) #([0-9A-F]{6})", ad)
    if eslesme:
        kategori = eslesme.group(1).replace(" ", "_")
        if kategori in KATEGORILER:
            return f"{KATEGORILER[kategori][0]} #{eslesme.group(2)}"
        if kategori == "urun":
            return f"Ürün #{eslesme.group(2)}"
    return ad


def bas_harfler(ad):
    parcalar = (ad or "?").split()
    return (parcalar[0][0] + (parcalar[-1][0] if len(parcalar) > 1 else "")).upper()


def ikon(ad, boyut=20):
    return Markup(
        f'<svg class="ikon" width="{int(boyut)}" height="{int(boyut)}" viewBox="0 0 24 24" fill="none" '
        'stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" '
        f'aria-hidden="true">{IKONLAR.get(ad, IKONLAR["kutu"])}</svg>'
    )


# ---------------------------------------------------------------- form okuma

def ondalik(metin):
    """Turkce yazilmis tutari okur; gecersizse None doner.

    '1.234' ve '1.234,50' binlik ayraclidir (1234 / 1234.50).
    '100,40' ve '100.40' ondaliklidir. Ucuncu ondalik hane, eksi deger,
    'nan' gibi metinler kabul edilmez. Bos metin 0 sayilir.
    """
    metin = (metin or "").replace("R$", "").strip()
    if not metin:
        return Decimal("0")
    if re.fullmatch(r"[0-9]{1,3}(\.[0-9]{3})+(,[0-9]{1,2})?", metin):
        metin = metin.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"[0-9]+([.,][0-9]{1,2})?", metin):
        metin = metin.replace(",", ".")
    else:
        return None
    deger = Decimal(metin)
    return deger if deger < Decimal("100000000") else None   # DECIMAL(10,2) siniri


def tarih_parametresi(ad="tarih", varsayilan=None):
    try:
        return datetime.strptime(request.args.get(ad, ""), "%Y-%m-%d").date()
    except ValueError:
        return varsayilan or date.today()


def tarih_araligi(gun=30):
    """?bas= ve ?son= parametreleri; ters girilirse yer degistirir."""
    son = tarih_parametresi("son")
    bas = tarih_parametresi("bas", son - timedelta(days=gun - 1))
    return (bas, son) if bas <= son else (son, bas)


def sayfa_no():
    return min(max(request.args.get("sayfa", 1, type=int), 1), 100000)


def metin_alani(ad, azami):
    """Formdaki metni kirpar; bos ise None doner."""
    return (request.form.get(ad) or "").strip()[:azami] or None


# ---------------------------------------------------------------- yetki

def yonetici_mi():
    return session.get("kullanici", {}).get("Rol") == "Yonetici"


def _oturum_gecerli_mi():
    """Pasif yapilan kullanicinin acik oturumu da kapanir."""
    if "kullanici" not in session:
        return False
    if "aktif" not in g:
        g.aktif = veri.kullanici_aktif_mi(session["kullanici"]["KullaniciID"])
        if not g.aktif:
            session.clear()
    return g.aktif


def giris_gerekli(fonksiyon):
    @wraps(fonksiyon)
    def sarmalayici(*args, **kwargs):
        if not _oturum_gecerli_mi():
            return redirect(url_for("giris", sonra=request.path))
        return fonksiyon(*args, **kwargs)

    return sarmalayici


def temsilci_gerekli(fonksiyon):
    """Saha sayfalari: yonetici kendi paneline yonlendirilir."""
    @wraps(fonksiyon)
    @giris_gerekli
    def sarmalayici(*args, **kwargs):
        if yonetici_mi():
            return redirect(url_for("yonetim.panel"))
        if not session["kullanici"].get("SatisTemsilciID"):
            abort(403)
        return fonksiyon(*args, **kwargs)

    return sarmalayici


def musteri_yetkisi(musteri_id):
    """Temsilci yalnizca kendi musterisine erisir; digerleri icin 404 (varligi da belli edilmez)."""
    if not yonetici_mi() and not veri.temsilcinin_musterisi_mi(
            session["kullanici"].get("SatisTemsilciID"), musteri_id):
        abort(404)


# ---------------------------------------------------------------- CSRF

def csrf_belirteci():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_urlsafe(32)
    return session["_csrf"]


def csrf_alani():
    return Markup('<input type="hidden" name="_csrf" value="{}">').format(csrf_belirteci())


def csrf_gecerli_mi():
    gelen = request.form.get("_csrf") or request.headers.get("X-CSRF", "")
    return bool(session.get("_csrf")) and secrets.compare_digest(
        gelen.encode("utf-8"), session["_csrf"].encode("utf-8"))


# ---------------------------------------------------------------- disa aktarma ve grafik

def csv_yaniti(dosya_adi, basliklar, satirlar):
    """Excel'in Turkce surumunde dogrudan acilan CSV (UTF-8 BOM, noktali virgul)."""
    def hucre(deger):
        if isinstance(deger, Decimal):
            return str(deger).replace(".", ",")
        if isinstance(deger, (date, datetime)):
            return tarih_bicimi(deger)
        metin = "" if deger is None else str(deger)
        # Excel'in formul sanmasini onler
        return "'" + metin if metin[:1] in ("=", "+", "-", "@", "\t", "\r") else metin

    tampon = io.StringIO()
    yazici = csv.writer(tampon, delimiter=";")
    yazici.writerow(basliklar)
    yazici.writerows([hucre(d) for d in satir] for satir in satirlar)
    return Response("\ufeff" + tampon.getvalue(), mimetype="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f"attachment; filename={dosya_adi}"})


def eksen(azami):
    """Grafik ekseni icin yuvarlak ust sinir ve isaretler: 8420 -> (10000, [0, 2500, 5000, 7500, 10000])."""
    azami = float(azami or 0)
    if azami <= 0:
        return 1, [0]
    adim = 10 ** (len(str(int(azami))) - 1)
    ust = next(k * adim for k in (1, 2, 4, 5, 8, 10) if k * adim >= azami)
    return ust, [ust * i / 4 for i in range(5)]


def kaydol(app):
    """Filtre ve sablon degiskenlerini uygulamaya ekler."""
    app.add_template_filter(para_bicimi, "para")
    app.add_template_filter(sayi_bicimi, "sayi")
    app.add_template_filter(tarih_bicimi, "tarih")
    app.add_template_filter(kategori_adi, "kategori")
    app.add_template_filter(kategori_ikonu, "kategori_ikonu")
    app.add_template_filter(urun_adi, "urun_adi")
    app.add_template_filter(bas_harfler, "bas_harfler")
    app.jinja_env.globals.update(
        ikon=ikon, csrf=csrf_alani, csrf_belirteci=csrf_belirteci, AZ_STOK=AZ_STOK, SAYFA_BOYU=SAYFA_BOYU,
        ZIYARET_SONUCLARI=ZIYARET_SONUCLARI, TAHSILAT_TURLERI=TAHSILAT_TURLERI, TALEP_TURLERI=TALEP_TURLERI,
        TALEP_DURUMLARI=TALEP_DURUMLARI, SIPARIS_DURUMLARI=SIPARIS_DURUMLARI,
        HAREKET_TURLERI=HAREKET_TURLERI, ROLLER=ROLLER,
    )

    @app.context_processor
    def oturum_degiskenleri():
        return {
            "kullanici": session.get("kullanici"),
            "taban": "yonetim/taban.html" if yonetici_mi() else "saha/taban.html",
        }
