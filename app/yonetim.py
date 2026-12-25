"""Yonetim paneli (/yonetim). Tum sayfalar yalnizca Yonetici rolune aciktir."""

from datetime import date, timedelta
from functools import wraps

from flask import Blueprint, abort, flash, jsonify, redirect, render_template, request, session, url_for

import ortak
import resim
import veri
from ortak import (HAREKET_TURLERI, ROLLER, SAYFA_BOYU, TAHSILAT_TURLERI, TALEP_DURUMLARI, ZIYARET_SONUCLARI,
                   giris_gerekli, metin_alani, ondalik, sayfa_no, tarih_araligi, tarih_parametresi, yonetici_mi)

yonetim = Blueprint("yonetim", __name__, url_prefix="/yonetim")

CSV_SINIRI = 100000


@yonetim.before_request
@giris_gerekli
def yalnizca_yonetici():
    """Yetki tek yerde: panele eklenen yeni sayfalar da otomatik korunur."""
    if not yonetici_mi():
        abort(403)


@yonetim.app_context_processor
def menu_sayaclari():
    """Menudeki bekleyen talep sayisi (ortak kartlar da panel menusunu gosterir)."""
    if not yonetici_mi():
        return {}
    try:
        sayilar = veri.talep_sayilari()
    except veri.VeriHatasi:   # hata sayfasi veritabani yokken de acilabilmeli
        return {}
    return {"acik_talep": sayilar.get("Acik", 0) + sayilar.get("Inceleniyor", 0)}


def hatayi_goster(fonksiyon):
    """Kayit islemlerinde veritabani / resim hatasini mesaj olarak gosterip geldigi sayfaya doner."""
    @wraps(fonksiyon)
    def sarmalayici(*args, **kwargs):
        try:
            return fonksiyon(*args, **kwargs)
        except (veri.VeriHatasi, resim.ResimHatasi) as hata:
            if request.method != "POST":   # sayfanin kendisi acilamiyorsa genel hata sayfasi
                raise
            flash(f"İşlem yapılamadı: {hata}", "hata")
            return redirect(request.path)
    return sarmalayici


# ---------------------------------------------------------------- kontrol paneli ve rotalar

@yonetim.route("/")
def panel():
    son = date.today()
    bas = son - timedelta(days=29)
    ciro = veri.gunluk_ciro(bas, son)
    gunler = [{"tarih": bas + timedelta(days=i), "ciro": ciro.get(bas + timedelta(days=i), 0)} for i in range(30)]
    ust, isaretler = ortak.eksen(max(g["ciro"] for g in gunler))
    dagilim = veri.ziyaret_dagilimi(bas, son)
    return render_template(
        "yonetim/panel.html",
        ozet=veri.gunluk_ozet(son),
        temsilciler=veri.temsilci_gun_durumu(son),
        gunler=gunler, eksen_ust=ust, isaretler=isaretler,
        toplam_ciro=sum(g["ciro"] for g in gunler),
        dagilim=[{"ad": ad, "adet": dagilim.get(kod, 0)} for kod, ad in ZIYARET_SONUCLARI.items()],
        dagilim_toplam=sum(dagilim.values()),
        urunler=veri.en_cok_satan(bas, son),
        talepler=veri.talepler("Acik")[:5],
        araclar=[a for a in veri.araclar() if a["AktifMi"]],
        bugun=son,
    )


@yonetim.route("/rotalar")
def rotalar():
    tarih = tarih_parametresi()
    temsilciler = veri.temsilciler()
    temsilci_id = request.args.get("temsilci", type=int) or (temsilciler[0]["SatisTemsilciID"] if temsilciler else None)
    duraklar = veri.gunluk_rota(temsilci_id, tarih) if temsilci_id else []
    return render_template(
        "yonetim/rotalar.html", tarih=tarih, temsilciler=temsilciler, temsilci_id=temsilci_id, duraklar=duraklar,
        secili=next((t for t in temsilciler if t["SatisTemsilciID"] == temsilci_id), None),
        ziyaret_edilen=sum(1 for d in duraklar if d["ZiyaretID"]),
    )


# ---------------------------------------------------------------- satis, tahsilat, rapor

@yonetim.route("/satislar")
def satislar():
    bas, son = tarih_araligi()
    temsilci_id = request.args.get("temsilci", type=int)
    arama = request.args.get("q", "").strip()[:100]
    if request.args.get("bicim") == "csv":
        liste = veri.satislar(bas, son, temsilci_id, arama, 1, CSV_SINIRI)
        return ortak.csv_yaniti(
            f"satislar_{bas}_{son}.csv",
            ["Sipariş No", "Tarih", "Müşteri No", "Müşteri", "Temsilci", "Adet", "Tutar", "Peşin tahsilat", "Kalan"],
            [(s["SiparisID"], s["SiparisTarihi"], s["MusteriID"], s["MusteriAdi"], s["Temsilci"], s["UrunAdedi"],
              s["SiparisToplami"], s["TahsilatToplami"], s["Kalan"]) for s in liste])
    sayfa = sayfa_no()
    return render_template("yonetim/satislar.html", bas=bas, son=son, temsilci_id=temsilci_id, arama=arama,
                           sayfa=sayfa, temsilciler=veri.temsilciler(),
                           liste=veri.satislar(bas, son, temsilci_id, arama, sayfa))


@yonetim.route("/tahsilatlar")
def tahsilatlar():
    bas, son = tarih_araligi()
    temsilci_id = request.args.get("temsilci", type=int)
    tur = request.args.get("tur")
    tur = tur if tur in TAHSILAT_TURLERI else None
    if request.args.get("bicim") == "csv":
        liste = veri.tahsilatlar(bas, son, temsilci_id, tur, 1, CSV_SINIRI)
        return ortak.csv_yaniti(
            f"tahsilatlar_{bas}_{son}.csv",
            ["Tahsilat No", "Tarih", "Müşteri No", "Müşteri", "Temsilci", "Tür", "Tutar", "Sipariş No", "Açıklama"],
            [(t["TahsilatID"], t["TahsilatTarihi"], t["MusteriID"], t["MusteriAdi"], t["Temsilci"],
              TAHSILAT_TURLERI[t["TahsilatTuru"]], t["Tutar"], t["SiparisID"], t["Aciklama"]) for t in liste])
    sayfa = sayfa_no()
    return render_template("yonetim/tahsilatlar.html", bas=bas, son=son, temsilci_id=temsilci_id, tur=tur,
                           sayfa=sayfa, temsilciler=veri.temsilciler(),
                           liste=veri.tahsilatlar(bas, son, temsilci_id, tur, sayfa))


@yonetim.route("/raporlar")
def raporlar():
    tarih = tarih_parametresi()
    temsilciler = veri.temsilciler()
    temsilci_id = request.args.get("temsilci", type=int) or (temsilciler[0]["SatisTemsilciID"] if temsilciler else None)
    return render_template(
        "yonetim/raporlar.html", tarih=tarih, temsilci_id=temsilci_id, temsilciler=temsilciler,
        performans=veri.temsilci_performans(),
        rapor=veri.gunluk_rapor(temsilci_id, tarih) if temsilci_id else None)


# ---------------------------------------------------------------- musteriler ve talepler

@yonetim.route("/musteriler")
def musteriler():
    arama = request.args.get("q", "").strip()[:100]
    temsilci_id = request.args.get("temsilci", type=int)
    borclu = request.args.get("borclu") == "1"
    sayfa = sayfa_no()
    return render_template("yonetim/musteriler.html", arama=arama, temsilci_id=temsilci_id, borclu=borclu, sayfa=sayfa,
                           temsilciler=veri.temsilciler(),
                           liste=veri.musteriler(arama or None, sayfa, temsilci_id, SAYFA_BOYU, borclu))


@yonetim.route("/musteri/<int:musteri_id>/duzenle", methods=["GET", "POST"])
@hatayi_goster
def musteri_duzenle(musteri_id):
    musteri = veri.musteri(musteri_id)
    if not musteri:
        abort(404)
    if request.method == "POST":
        ad_soyad = metin_alani("ad_soyad", 100)
        if not ad_soyad:
            flash("Ad soyad zorunlu.", "hata")
            return redirect(request.path)
        veri.musteri_guncelle(musteri_id, ad_soyad, metin_alani("telefon", 20), metin_alani("sehir", 100),
                              metin_alani("mahalle", 100), metin_alani("posta_kodu", 10), "aktif" in request.form)
        flash("Müşteri bilgileri kaydedildi.", "basari")
        return redirect(url_for("musteri_detay", musteri_id=musteri_id))
    return render_template("yonetim/musteri_duzenle.html", musteri=musteri)


@yonetim.route("/talepler")
def talepler():
    durum = request.args.get("durum")
    durum = durum if durum in TALEP_DURUMLARI else None
    arama = request.args.get("q", "").strip()[:100]
    return render_template("yonetim/talepler.html", durum=durum, arama=arama, sayilar=veri.talep_sayilari(),
                           liste=veri.talepler(durum, arama=arama))


@yonetim.route("/talepler/<int:talep_id>/durum", methods=["POST"])
def talep_durum(talep_id):
    durum = request.form.get("durum")
    if durum not in TALEP_DURUMLARI:
        flash("Geçersiz talep durumu.", "hata")
    else:
        try:
            veri.talep_durum_guncelle(talep_id, durum, metin_alani("yonetici_notu", 1000))
            flash(f"Talep #{talep_id}: {TALEP_DURUMLARI[durum]}", "basari")
        except veri.VeriHatasi as hata:
            flash(f"Güncellenemedi: {hata}", "hata")
    return redirect(url_for("talep_detay", talep_id=talep_id))


# ---------------------------------------------------------------- kullanicilar

def _personel_formu():
    """Formu okur. Donus: (alanlar, hata mesaji)"""
    hedef = ondalik(request.form.get("hedef"))
    alanlar = {
        "ad_soyad": metin_alani("ad_soyad", 100), "eposta": metin_alani("eposta", 120),
        "telefon": metin_alani("telefon", 20), "bolge": metin_alani("bolge", 100),
        "hedef": hedef or None, "arac_id": request.form.get("arac", type=int),
    }
    if not alanlar["ad_soyad"]:
        return alanlar, "Ad soyad zorunlu."
    if alanlar["eposta"] and "@" not in alanlar["eposta"]:
        return alanlar, "E-posta adresi geçersiz."
    if hedef is None:
        return alanlar, "Aylık hedef geçersiz. Örnek: 45.000"
    return alanlar, None


def _aktif_araclar():
    return [a for a in veri.araclar() if a["AktifMi"]]


@yonetim.route("/kullanicilar")
def kullanicilar():
    return render_template("yonetim/kullanicilar.html", liste=veri.kullanicilar())


@yonetim.route("/kullanicilar/yeni", methods=["GET", "POST"])
def kullanici_yeni():
    if request.method == "POST":
        alanlar, hata = _personel_formu()
        kullanici_adi = metin_alani("kullanici_adi", 50)
        rol = request.form.get("rol")
        sifre = request.form.get("sifre", "")
        if not hata and (not kullanici_adi or " " in kullanici_adi):
            hata = "Kullanıcı adı zorunlu ve boşluk içeremez."
        if not hata and rol not in ROLLER:
            hata = "Rol seçin."
        if not hata and not 6 <= len(sifre) <= 100:
            hata = "Şifre en az 6 karakter olmalı."
        if not hata:
            try:
                yeni_id = veri.personel_ekle(kullanici_adi, sifre, alanlar["ad_soyad"], rol, alanlar["eposta"],
                                             alanlar["telefon"], alanlar["bolge"], alanlar["hedef"],
                                             alanlar["arac_id"])
                flash(f"{alanlar['ad_soyad']} eklendi.", "basari")
                return redirect(url_for("yonetim.kullanici_detay", kullanici_id=yeni_id))
            except veri.VeriHatasi as e:
                hata = str(e)
        flash(hata, "hata")
        return render_template("yonetim/kullanici_form.html", kisi=None, form=request.form,
                               araclar=_aktif_araclar()), 400
    return render_template("yonetim/kullanici_form.html", kisi=None, form={}, araclar=_aktif_araclar())


@yonetim.route("/kullanici/<int:kullanici_id>")
def kullanici_detay(kullanici_id):
    kisi = veri.kullanici(kullanici_id)
    if not kisi:
        abort(404)
    temsilci_id = kisi["SatisTemsilciID"]
    bas, son = tarih_araligi()
    return render_template(
        "yonetim/kullanici.html", kisi=kisi,
        ozet=veri.temsilci_ozeti(temsilci_id) if temsilci_id else None,
        arac=veri.arac(kisi["AracID"]) if kisi["AracID"] else None,
        duraklar=veri.gunluk_rota(temsilci_id, date.today()) if temsilci_id else [],
        satislar=veri.satislar(bas, son, temsilci_id, sayfa_boyu=10) if temsilci_id else [],
        performans=next((p for p in veri.temsilci_performans() if p["SatisTemsilciID"] == temsilci_id), None)
        if temsilci_id else None,
    )


@yonetim.route("/kullanici/<int:kullanici_id>/duzenle", methods=["GET", "POST"])
@hatayi_goster
def kullanici_duzenle(kullanici_id):
    kisi = veri.kullanici(kullanici_id)
    if not kisi:
        abort(404)
    if request.method == "POST":
        alanlar, hata = _personel_formu()
        aktif = "aktif" in request.form
        if not hata and not aktif and kullanici_id == session["kullanici"]["KullaniciID"]:
            hata = "Kendi hesabınızı pasif yapamazsınız."
        if hata:
            flash(hata, "hata")
            return redirect(request.path)
        veri.personel_guncelle(kullanici_id, alanlar["ad_soyad"], alanlar["eposta"], aktif, alanlar["telefon"],
                               alanlar["bolge"], alanlar["hedef"], alanlar["arac_id"])
        if kullanici_id == session["kullanici"]["KullaniciID"]:
            session["kullanici"] = {**session["kullanici"], "AdSoyad": alanlar["ad_soyad"]}
        flash("Kullanıcı bilgileri kaydedildi.", "basari")
        return redirect(url_for("yonetim.kullanici_detay", kullanici_id=kullanici_id))
    return render_template("yonetim/kullanici_form.html", kisi=kisi, form={}, araclar=_aktif_araclar())


@yonetim.route("/kullanici/<int:kullanici_id>/sifre", methods=["POST"])
def kullanici_sifre(kullanici_id):
    sifre = request.form.get("sifre", "")
    if not 6 <= len(sifre) <= 100:
        flash("Şifre en az 6 karakter olmalı.", "hata")
    elif sifre != request.form.get("sifre_tekrar"):
        flash("Şifreler birbiriyle aynı değil.", "hata")
    else:
        try:
            veri.sifre_degistir(kullanici_id, sifre)
            flash("Şifre değiştirildi.", "basari")
        except veri.VeriHatasi as hata:
            flash(f"Şifre değiştirilemedi: {hata}", "hata")
    return redirect(url_for("yonetim.kullanici_duzenle", kullanici_id=kullanici_id))


# ---------------------------------------------------------------- araclar

def _arac_kaydet(arac_id=None):
    """Formu kaydeder. Donus: arac_id veya (hata durumunda) None"""
    plaka = metin_alani("plaka", 15)
    depo_id = request.form.get("depo", type=int)
    yil_metni = request.form.get("yil", "").strip()
    yil = request.form.get("yil", type=int)
    if not plaka or not depo_id:
        flash("Plaka ve bağlı depo zorunlu.", "hata")
        return None
    if yil_metni and not (yil and 1980 <= yil <= date.today().year + 1):
        flash("Model yılı geçersiz.", "hata")
        return None
    try:
        kayit_id = veri.arac_kaydet(arac_id, plaka, metin_alani("marka", 50), metin_alani("model", 50), yil,
                                    depo_id, arac_id is None or "aktif" in request.form)
        flash("Araç kaydedildi.", "basari")
        return kayit_id
    except veri.VeriHatasi as hata:
        flash(f"Araç kaydedilemedi: {hata}", "hata")
        return None


@yonetim.route("/araclar", methods=["GET", "POST"])
def araclar():
    if request.method == "POST":
        yeni_id = _arac_kaydet()
        return redirect(url_for("yonetim.arac_detay", arac_id=yeni_id) if yeni_id else url_for("yonetim.araclar"))
    return render_template("yonetim/araclar.html", liste=veri.araclar(), depolar=veri.depolar())


@yonetim.route("/arac/<int:arac_id>", methods=["GET", "POST"])
def arac_detay(arac_id):
    arac = veri.arac(arac_id)
    if not arac:
        abort(404)
    if request.method == "POST":
        _arac_kaydet(arac_id)
        return redirect(request.path)
    return render_template("yonetim/arac.html", arac=arac, stok=veri.arac_stok(arac_id=arac_id),
                           depolar=veri.depolar(), temsilciler=veri.temsilciler(),
                           hareketler=veri.stok_hareketleri(arac_id=arac_id, sayfa_boyu=10))


@yonetim.route("/arac/<int:arac_id>/ata", methods=["POST"])
def arac_ata(arac_id):
    try:
        veri.arac_ata(arac_id, request.form.get("temsilci", type=int))
        flash("Araç ataması güncellendi.", "basari")
    except veri.VeriHatasi as hata:
        flash(f"Araç atanamadı: {hata}", "hata")
    return redirect(url_for("yonetim.arac_detay", arac_id=arac_id))


# ---------------------------------------------------------------- stok

@yonetim.route("/stok")
def stok():
    return render_template("yonetim/stok.html", depo=veri.depo_stok(), araclar=_aktif_araclar(),
                           depolar=veri.depolar(), secili_urun=request.args.get("urun", type=int),
                           secili_arac=request.args.get("arac", type=int))


@yonetim.route("/stok/<islem>", methods=["POST"])
def stok_islemi(islem):
    if islem not in ("yukle", "giris", "iade"):
        abort(404)
    konum = request.form.get("depo" if islem == "giris" else "arac", type=int)
    urun_id = request.form.get("urun", type=int)
    miktar = request.form.get("miktar", type=int)
    kullanici_id = session["kullanici"]["KullaniciID"]
    if not konum or not urun_id or not miktar or miktar < 1:
        flash("Konum, ürün ve sıfırdan büyük bir miktar girin.", "hata")
        return redirect(url_for("yonetim.stok"))
    try:
        if islem == "yukle":
            veri.araca_yukle(konum, urun_id, miktar, kullanici_id)
            flash("Araca yükleme yapıldı.", "basari")
        elif islem == "iade":
            veri.aractan_iade(konum, urun_id, miktar, kullanici_id)
            flash("Ürün araçtan depoya geri alındı.", "basari")
        else:
            veri.depoya_giris(konum, urun_id, miktar, kullanici_id)
            flash("Depoya stok girişi yapıldı.", "basari")
    except veri.VeriHatasi as hata:
        flash(f"Stok işlemi yapılamadı: {hata}", "hata")
    if islem != "giris" and request.form.get("donus") == "arac":
        return redirect(url_for("yonetim.arac_detay", arac_id=konum))
    return redirect(url_for("yonetim.stok"))


@yonetim.route("/stok-hareketleri")
def stok_hareketleri():
    tur = request.args.get("tur")
    tur = tur if tur in HAREKET_TURLERI else None
    arac_id = request.args.get("arac", type=int)
    urun_id = request.args.get("urun", type=int)
    sayfa = sayfa_no()
    return render_template("yonetim/stok_hareketleri.html", tur=tur, arac_id=arac_id, urun_id=urun_id, sayfa=sayfa,
                           araclar=veri.araclar(), liste=veri.stok_hareketleri(tur, arac_id, urun_id, sayfa))


# ---------------------------------------------------------------- urunler ve resimler

@yonetim.route("/urunler")
def urunler():
    arama = request.args.get("q", "").strip()[:100]
    kategori_id = request.args.get("kategori", type=int)
    filtre = request.args.get("filtre")
    filtre = filtre if filtre in ("stokta", "resimsiz", "hepsi") else "stokta"
    sayfa = sayfa_no()
    kategoriler = [{"KategoriID": k["KategoriID"], "Ad": ortak.kategori_adi(k["Kategori"])}
                   for k in veri.kategoriler()]
    # Ekranda Turkce kategori adi gorundugu icin arama da Turkce adla eslestirilir
    eslesen = [k["KategoriID"] for k in kategoriler if arama and arama.casefold() in k["Ad"].casefold()]
    resimsiz = veri.urunler(filtre="resimsiz", sayfa_boyu=1)
    return render_template("yonetim/urunler.html", arama=arama, kategori_id=kategori_id, filtre=filtre, sayfa=sayfa,
                           kategoriler=sorted(kategoriler, key=lambda k: k["Ad"]),
                           resimsiz_sayisi=resimsiz[0]["Toplam"] if resimsiz else 0,
                           liste=veri.urunler(arama, eslesen, kategori_id, filtre, sayfa))


def _urun_veya_404(urun_id):
    urun = veri.urun(urun_id)
    if not urun:
        abort(404)
    return urun


@yonetim.route("/urun/<int:urun_id>", methods=["GET", "POST"])
@hatayi_goster
def urun_detay(urun_id):
    urun = _urun_veya_404(urun_id)
    if request.method == "POST":
        ad = metin_alani("ad", 150)
        fiyat = ondalik(request.form.get("fiyat"))
        if not ad or not fiyat:
            flash("Ürün adı ve sıfırdan büyük geçerli bir fiyat girin. Örnek: 1.234,50", "hata")
        else:
            # Ad degistirilmediyse ekrandaki Turkce karsiligi degil, kayitli ad korunur
            if ad == ortak.urun_adi(urun["UrunAdi"], urun_id):
                ad = urun["UrunAdi"] or ad
            veri.urun_guncelle(urun_id, ad, fiyat, "aktif" in request.form)
            flash("Ürün kaydedildi.", "basari")
        return redirect(request.path)
    return render_template("yonetim/urun.html", urun=urun, konumlar=veri.urun_konumlari(urun_id))


def _resmi_degistir(urun, icerik, kaynak):
    """Yeni resmi yazar, kaydi gunceller; eski dosya ancak kayit basariliysa silinir."""
    dosya = resim.kaydet(urun["UrunID"], icerik)
    try:
        veri.urun_resmi_kaydet(urun["UrunID"], dosya, (kaynak or "")[:400] or None)
    except veri.VeriHatasi:
        resim.sil(dosya)
        raise
    resim.sil(urun["ResimDosyasi"])


@yonetim.route("/urun/<int:urun_id>/resim", methods=["GET", "POST"])
@hatayi_goster
def urun_resmi(urun_id):
    urun = _urun_veya_404(urun_id)
    if request.method == "POST":
        islem = request.form.get("islem")
        if islem == "yukle":
            dosya = request.files.get("dosya")
            if not dosya or not dosya.filename:
                raise resim.ResimHatasi("Önce bir resim dosyası seçin.")
            _resmi_degistir(urun, dosya.read(resim.AZAMI_BOYUT + 1), None)
        elif islem == "adres":
            adres = request.form.get("adres", "").strip()
            _resmi_degistir(urun, resim.adresten_indir(adres), adres)
        elif islem == "internet":
            icerik, kaynak = resim.internetten_indir(request.form.get("resim_id"))
            _resmi_degistir(urun, icerik, kaynak)
        elif islem == "sil":
            veri.urun_resmi_kaydet(urun_id, None, None)
            resim.sil(urun["ResimDosyasi"])
            flash("Resim kaldırıldı.", "basari")
            return redirect(url_for("yonetim.urun_detay", urun_id=urun_id))
        else:
            abort(400)
        flash("Ürün resmi güncellendi.", "basari")
        return redirect(url_for("yonetim.urun_detay", urun_id=urun_id))

    arama = request.args.get("q", "").strip()[:100]
    sonuclar = []
    if arama:
        try:
            sonuclar = resim.internette_ara(arama, min(sayfa_no(), 10))
        except resim.ResimHatasi as hata:
            flash(str(hata), "hata")
    return render_template("yonetim/urun_resmi.html", urun=urun, arama=arama, sonuclar=sonuclar, sayfa=sayfa_no(),
                           oneri=resim.arama_metni(urun["Kategori"]))


@yonetim.route("/urunler/toplu-resim", methods=["POST"])
def toplu_resim():
    """Stoktaki resimsiz urunlerden BIRINE internetten resim bulur; sayfa bitene kadar tekrar cagirir."""
    atla = {int(x) for x in request.form.get("atla", "").split(",") if x.isdigit()}
    adaylar = [u for u in veri.urunler(filtre="resimsiz", sayfa_boyu=1000) if u["UrunID"] not in atla]
    if not adaylar:
        return jsonify(bitti=True)
    urun = adaylar[0]
    yanit = {"bitti": False, "kalan": len(adaylar) - 1, "urun_id": urun["UrunID"],
             "urun": ortak.urun_adi(urun["UrunAdi"], urun["UrunID"])}
    try:
        kullanilan = veri.kullanilan_resim_kaynaklari()
        metin = resim.arama_metni(urun["Kategori"])
        for sayfa in (1, 2, 3):
            sonuc = next((s for s in resim.internette_ara(metin, sayfa) if s["kaynak"] not in kullanilan), None)
            if sonuc:
                break
        else:
            raise resim.ResimHatasi("uygun resim bulunamadı")
        icerik, kaynak = resim.internetten_indir(sonuc["id"])
        _resmi_degistir(urun, icerik, kaynak)
        yanit["basarili"] = True
    except (resim.ResimHatasi, veri.VeriHatasi) as hata:
        yanit.update(basarili=False, hata=str(hata))
    return jsonify(yanit)
