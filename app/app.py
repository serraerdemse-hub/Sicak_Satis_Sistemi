"""Sicak Satis Sistemi - web uygulamasi.

Calistirma:
    pip install -r requirements.txt
    python app.py
Tarayicida: http://127.0.0.1:5000  (demo kullanicilar icin README'ye bakin)
"""

import os
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from functools import wraps

from flask import Flask, abort, flash, redirect, render_template, request, session, url_for

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # python-dotenv kurulu degilse ortam degiskenleri kullanilir
    pass

import veri

app = Flask(__name__)
app.secret_key = os.environ.get("SICAKSATIS_GIZLI_ANAHTAR", "gelistirme-icin-gizli-anahtar")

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


# ---------------------------------------------------------------- yardimcilar

@app.template_filter("para")
def para_bicimi(deger):
    """1234.5 -> 'R$ 1.234,50' (Olist fiyatlari Brezilya reali cinsindendir)."""
    if deger is None:
        deger = 0
    metin = f"{Decimal(deger):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {metin}"


@app.template_filter("tarih")
def tarih_bicimi(deger, saat=True):
    if not deger:
        return "-"
    if isinstance(deger, datetime):
        return deger.strftime("%d.%m.%Y %H:%M" if saat else "%d.%m.%Y")
    return deger.strftime("%d.%m.%Y")


@app.context_processor
def sablon_degiskenleri():
    return {
        "kullanici": session.get("kullanici"),
        "ZIYARET_SONUCLARI": ZIYARET_SONUCLARI,
        "TAHSILAT_TURLERI": TAHSILAT_TURLERI,
        "TALEP_TURLERI": TALEP_TURLERI,
        "TALEP_DURUMLARI": TALEP_DURUMLARI,
        "SIPARIS_DURUMLARI": SIPARIS_DURUMLARI,
    }


def giris_gerekli(fonksiyon):
    @wraps(fonksiyon)
    def sarmalayici(*args, **kwargs):
        if "kullanici" not in session:
            return redirect(url_for("giris", sonra=request.path))
        return fonksiyon(*args, **kwargs)

    return sarmalayici


def yonetici_gerekli(fonksiyon):
    @wraps(fonksiyon)
    @giris_gerekli
    def sarmalayici(*args, **kwargs):
        if session["kullanici"]["Rol"] != "Yonetici":
            abort(403)
        return fonksiyon(*args, **kwargs)

    return sarmalayici


def yonetici_mi():
    return session.get("kullanici", {}).get("Rol") == "Yonetici"


def aktif_temsilci_id():
    """Temsilci kendi kimligini kullanir; yonetici ?temsilci= ile secer."""
    kullanici = session["kullanici"]
    if kullanici["Rol"] == "SatisTemsilcisi":
        return kullanici["SatisTemsilciID"]
    secilen = request.args.get("temsilci", type=int)
    if secilen:
        return secilen
    liste = veri.temsilciler()
    return liste[0]["SatisTemsilciID"] if liste else None


def tarih_parametresi(ad="tarih"):
    metin = request.args.get(ad)
    try:
        return datetime.strptime(metin, "%Y-%m-%d").date() if metin else date.today()
    except ValueError:
        return date.today()


def ondalik(metin, varsayilan=Decimal("0")):
    try:
        deger = Decimal((metin or "").replace(",", ".").strip() or "0")
    except InvalidOperation:
        return None
    return deger if deger >= 0 else None


# ---------------------------------------------------------------- giris

@app.route("/")
def ana_sayfa():
    return redirect(url_for("panel" if "kullanici" in session else "giris"))


@app.route("/giris", methods=["GET", "POST"])
def giris():
    if request.method == "POST":
        try:
            sonuc = veri.giris(request.form.get("kullanici_adi", "").strip(), request.form.get("sifre", ""))
        except veri.VeriHatasi as hata:
            flash(f"Veritabanına bağlanılamadı: {hata}", "hata")
            return render_template("giris.html"), 503
        if not sonuc:
            flash("Kullanıcı adı veya şifre hatalı.", "hata")
            return render_template("giris.html"), 401
        session.clear()
        session["kullanici"] = sonuc
        flash(f"Hoş geldin, {sonuc['AdSoyad']}.", "bilgi")
        sonra = request.args.get("sonra")
        return redirect(sonra if sonra and sonra.startswith("/") and not sonra.startswith("//") else url_for("panel"))
    return render_template("giris.html")


@app.route("/cikis")
def cikis():
    session.clear()
    return redirect(url_for("giris"))


# ---------------------------------------------------------------- panel ve rota

@app.route("/panel")
@giris_gerekli
def panel():
    tarih = tarih_parametresi()
    temsilci_id = aktif_temsilci_id()
    duraklar = veri.gunluk_rota(temsilci_id, tarih) if temsilci_id else []
    return render_template(
        "panel.html",
        tarih=tarih,
        temsilci_id=temsilci_id,
        temsilciler=veri.temsilciler() if yonetici_mi() else [],
        duraklar=duraklar,
        ziyaret_edilen=sum(1 for d in duraklar if d["ZiyaretID"]),
        ozet=veri.gunluk_ozet(tarih) if yonetici_mi() else None,
        bugun_mu=(tarih == date.today()),
    )


@app.route("/ziyaret", methods=["GET", "POST"])
@giris_gerekli
def ziyaret():
    kullanici = session["kullanici"]
    if kullanici["Rol"] != "SatisTemsilcisi":
        flash("Ziyaret ve satış kaydını yalnızca satış temsilcileri yapabilir.", "hata")
        return redirect(url_for("panel"))

    temsilci_id = kullanici["SatisTemsilciID"]
    musteri_id = request.values.get("musteri", type=int)
    durak_id = request.values.get("durak", type=int)

    if durak_id:
        durak = veri.rota_duragi(durak_id)
        if not durak or durak["SatisTemsilciID"] != temsilci_id:
            abort(404)
        musteri_id = durak["MusteriID"]

    musteri = veri.musteri(musteri_id) if musteri_id else None
    if not musteri:
        abort(404)

    stok = veri.arac_stok(temsilci_id)

    if request.method == "POST":
        kalemler = []
        stok_sozluk = {s["UrunID"]: s for s in stok}
        for anahtar, deger in request.form.items():
            if anahtar.startswith("adet_") and deger.strip():
                try:
                    adet = int(deger)
                    urun_id = int(anahtar[5:])
                except ValueError:
                    flash("Adetler tam sayı olmalı.", "hata")
                    return redirect(request.full_path)
                if adet > 0 and urun_id in stok_sozluk:
                    kalemler.append({"UrunID": urun_id, "Miktar": adet})

        sonuc = request.form.get("sonuc", "SatisYok")
        if sonuc not in ZIYARET_SONUCLARI or (sonuc == "SatisYapildi" and not kalemler):
            flash("Satış yapıldı seçildiyse en az bir ürün girilmeli.", "hata")
            return redirect(request.full_path)

        tahsilat = ondalik(request.form.get("tahsilat_tutari"))
        tahsilat_turu = request.form.get("tahsilat_turu") or None
        if tahsilat is None:
            flash("Tahsilat tutarı geçerli bir sayı olmalı.", "hata")
            return redirect(request.full_path)
        if tahsilat > 0 and tahsilat_turu not in TAHSILAT_TURLERI:
            flash("Tahsilat türünü seçin.", "hata")
            return redirect(request.full_path)

        try:
            _, siparis_id = veri.ziyaret_ve_satis(
                temsilci_id=temsilci_id,
                musteri_id=musteri["MusteriID"],
                sonuc=sonuc,
                notlar=request.form.get("notlar", "").strip(),
                durak_id=durak_id,
                kalemler=kalemler,
                tahsilat_tutari=tahsilat if kalemler else Decimal("0"),
                tahsilat_turu=tahsilat_turu if kalemler and tahsilat > 0 else None,
                kullanici_id=kullanici["KullaniciID"],
            )
        except veri.VeriHatasi as hata:
            flash(f"Kaydedilemedi: {hata}", "hata")
            return redirect(request.full_path)

        if siparis_id:
            flash(f"Satış kaydedildi (sipariş #{siparis_id}). Araç stoğu güncellendi.", "basari")
            return redirect(url_for("siparis_detay", siparis_id=siparis_id))
        flash("Ziyaret kaydedildi.", "basari")
        return redirect(url_for("panel"))

    return render_template("ziyaret.html", musteri=musteri, durak_id=durak_id, stok=stok)


# ---------------------------------------------------------------- musteriler

@app.route("/musteriler")
@giris_gerekli
def musteriler():
    arama = request.args.get("q", "").strip()
    sayfa = max(request.args.get("sayfa", 1, type=int), 1)
    temsilci_id = None if yonetici_mi() else session["kullanici"]["SatisTemsilciID"]
    liste = veri.musteriler(arama or None, sayfa, temsilci_id)
    return render_template("musteriler.html", liste=liste, arama=arama, sayfa=sayfa)


@app.route("/musteri/<int:musteri_id>")
@giris_gerekli
def musteri_detay(musteri_id):
    musteri = veri.musteri(musteri_id)
    if not musteri:
        abort(404)
    return render_template(
        "musteri.html",
        musteri=musteri,
        siparisler=veri.musteri_siparisleri(musteri_id),
        ziyaretler=veri.musteri_ziyaretleri(musteri_id),
        tahsilatlar=veri.musteri_tahsilatlari(musteri_id),
        talepler=veri.talepler(musteri_id=musteri_id),
    )


@app.route("/musteri/<int:musteri_id>/tahsilat", methods=["POST"])
@giris_gerekli
def tahsilat(musteri_id):
    kullanici = session["kullanici"]
    tutar = ondalik(request.form.get("tutar"))
    tur = request.form.get("tur")
    if not tutar or tur not in TAHSILAT_TURLERI:
        flash("Geçerli bir tutar ve tahsilat türü girin.", "hata")
    else:
        try:
            veri.tahsilat_yap(musteri_id, kullanici.get("SatisTemsilciID"), tutar, tur,
                              request.form.get("aciklama", "").strip())
            flash(f"{para_bicimi(tutar)} tahsil edildi.", "basari")
        except veri.VeriHatasi as hata:
            flash(f"Tahsilat yapılamadı: {hata}", "hata")
    return redirect(url_for("musteri_detay", musteri_id=musteri_id))


@app.route("/musteri/<int:musteri_id>/talep", methods=["POST"])
@giris_gerekli
def talep_ekle(musteri_id):
    tur = request.form.get("tur")
    aciklama = request.form.get("aciklama", "").strip()
    if tur not in TALEP_TURLERI or not aciklama:
        flash("Talep türü ve açıklama zorunlu.", "hata")
    else:
        try:
            veri.talep_olustur(musteri_id, tur, aciklama, session["kullanici"].get("SatisTemsilciID"))
            flash("Talep kaydedildi.", "basari")
        except veri.VeriHatasi as hata:
            flash(f"Talep kaydedilemedi: {hata}", "hata")
    return redirect(url_for("musteri_detay", musteri_id=musteri_id))


@app.route("/siparis/<int:siparis_id>")
@giris_gerekli
def siparis_detay(siparis_id):
    siparis = veri.siparis(siparis_id)
    if not siparis:
        abort(404)
    return render_template("siparis.html", siparis=siparis, kalemler=veri.siparis_kalemleri(siparis_id))


# ---------------------------------------------------------------- stok

@app.route("/stok")
@giris_gerekli
def stok():
    if yonetici_mi():
        return render_template(
            "stok_yonetici.html",
            depo=veri.depo_stok(),
            araclar=veri.araclar(),
            arac_ozet=veri.tum_arac_stoklari(),
        )
    return render_template("stok.html", stok=veri.arac_stok(session["kullanici"]["SatisTemsilciID"]))


@app.route("/stok/yukle", methods=["POST"])
@yonetici_gerekli
def stok_yukle():
    try:
        arac_id = int(request.form["arac"])
        urun_id = int(request.form["urun"])
        miktar = int(request.form["miktar"])
    except (KeyError, ValueError):
        flash("Araç, ürün ve miktar seçin.", "hata")
        return redirect(url_for("stok"))
    try:
        veri.araca_yukle(arac_id, urun_id, miktar, session["kullanici"]["KullaniciID"])
        flash("Araca yükleme yapıldı.", "basari")
    except veri.VeriHatasi as hata:
        flash(f"Yükleme yapılamadı: {hata}", "hata")
    return redirect(url_for("stok"))


@app.route("/stok/giris", methods=["POST"])
@yonetici_gerekli
def stok_giris():
    try:
        depo_id = int(request.form["depo"])
        urun_id = int(request.form["urun"])
        miktar = int(request.form["miktar"])
    except (KeyError, ValueError):
        flash("Ürün ve miktar girin.", "hata")
        return redirect(url_for("stok"))
    try:
        veri.depoya_giris(depo_id, urun_id, miktar, session["kullanici"]["KullaniciID"])
        flash("Depoya stok girişi yapıldı.", "basari")
    except veri.VeriHatasi as hata:
        flash(f"Stok girişi yapılamadı: {hata}", "hata")
    return redirect(url_for("stok"))


# ---------------------------------------------------------------- raporlar ve talepler

@app.route("/raporlar")
@giris_gerekli
def raporlar():
    tarih = tarih_parametresi()
    temsilci_id = aktif_temsilci_id()
    return render_template(
        "raporlar.html",
        tarih=tarih,
        temsilci_id=temsilci_id,
        temsilciler=veri.temsilciler() if yonetici_mi() else [],
        performans=veri.temsilci_performans() if yonetici_mi() else [],
        rapor=veri.gunluk_rapor(temsilci_id, tarih) if temsilci_id else None,
    )


@app.route("/talepler")
@giris_gerekli
def talepler():
    durum = request.args.get("durum") or None
    if durum not in TALEP_DURUMLARI:
        durum = None
    temsilci_id = None if yonetici_mi() else session["kullanici"]["SatisTemsilciID"]
    return render_template("talepler.html", liste=veri.talepler(durum, temsilci_id), durum=durum)


@app.route("/talepler/<int:talep_id>/durum", methods=["POST"])
@yonetici_gerekli
def talep_durum(talep_id):
    durum = request.form.get("durum")
    if durum in TALEP_DURUMLARI:
        try:
            veri.talep_durum_guncelle(talep_id, durum)
            flash(f"Talep #{talep_id}: {TALEP_DURUMLARI[durum]}", "basari")
        except veri.VeriHatasi as hata:
            flash(f"Güncellenemedi: {hata}", "hata")
    return redirect(url_for("talepler", durum=request.args.get("durum")))


@app.errorhandler(veri.VeriHatasi)
def veritabani_hatasi(hata):
    return render_template("hata.html", mesaj=f"Veritabanı hatası: {hata}"), 500


@app.errorhandler(403)
def yetkisiz(_):
    return render_template("hata.html", mesaj="Bu sayfa için yetkiniz yok."), 403


@app.errorhandler(404)
def bulunamadi(_):
    return render_template("hata.html", mesaj="Aradığınız kayıt bulunamadı."), 404


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
