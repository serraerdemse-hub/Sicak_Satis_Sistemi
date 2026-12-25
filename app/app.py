"""Sicak Satis Sistemi - web uygulamasi.

Bu dosya: giris, temsilcinin saha sayfalari ve iki rolun ortak kullandigi kartlar
(musteri, siparis, talep). Yonetim paneli yonetim.py dosyasindadir (/yonetim).

Calistirma:
    pip install -r requirements.txt
    python app.py
Tarayicida: http://127.0.0.1:5000  (demo kullanicilar icin README'ye bakin)
"""

import os
import secrets
import time
from datetime import date
from decimal import Decimal

from flask import Flask, abort, flash, redirect, render_template, request, session, url_for

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # python-dotenv kurulu degilse ortam degiskenleri kullanilir
    pass

import ortak
import veri
from ortak import (SAYFA_BOYU, TAHSILAT_TURLERI, TALEP_DURUMLARI, TALEP_TURLERI, ZIYARET_SONUCLARI, giris_gerekli,
                   metin_alani, musteri_yetkisi, ondalik, para_bicimi, sayfa_no, tarih_araligi, tarih_parametresi,
                   temsilci_gerekli, yonetici_mi)
from yonetim import yonetim

app = Flask(__name__)


def gizli_anahtar():
    """Oturum cerezini imzalayan anahtar. Herkesin bildigi ornek deger asla kullanilmaz."""
    anahtar = os.environ.get("SICAKSATIS_GIZLI_ANAHTAR", "").strip()
    if len(anahtar) >= 16 and not anahtar.startswith("buraya-"):
        return anahtar
    print("UYARI: .env dosyasinda SICAKSATIS_GIZLI_ANAHTAR tanimli degil. Gecici bir anahtar uretildi; "
          "uygulama her yeniden basladiginda oturumlar kapanir.")
    return secrets.token_hex(32)


app.secret_key = gizli_anahtar()
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    MAX_CONTENT_LENGTH=6 * 1024 * 1024,   # 5 MB resim + form alanlari
    CSRF_AKTIF=True,
)
ortak.kaydol(app)
app.register_blueprint(yonetim)


@app.before_request
def csrf_kontrolu():
    if request.method == "POST" and app.config["CSRF_AKTIF"] and not ortak.csrf_gecerli_mi():
        flash("Oturumunuz yenilendi, lütfen işlemi tekrar deneyin.", "hata")
        if "kullanici" not in session:
            return redirect(url_for("giris"))
        return render_template("hata.html", mesaj="Güvenlik doğrulaması geçersiz. Sayfayı yenileyip tekrar deneyin."), 400


@app.after_request
def guvenlik_basliklari(yanit):
    yanit.headers.setdefault("X-Content-Type-Options", "nosniff")
    yanit.headers.setdefault("X-Frame-Options", "DENY")
    yanit.headers.setdefault("Referrer-Policy", "same-origin")
    return yanit


# ---------------------------------------------------------------- giris

DENEME_SINIRI, DENEME_SURESI = 5, 300   # 5 dakikada 5 hatali deneme
_hatali_girisler = {}                   # (ip, kullanici adi) -> hatali deneme zamanlari


def _son_denemeler(anahtar):
    simdi = time.monotonic()
    zamanlar = [z for z in _hatali_girisler.get(anahtar, []) if simdi - z < DENEME_SURESI]
    if zamanlar:
        _hatali_girisler[anahtar] = zamanlar
    else:
        _hatali_girisler.pop(anahtar, None)
    return zamanlar


@app.route("/")
def ana_sayfa():
    if "kullanici" not in session:
        return redirect(url_for("giris"))
    return redirect(url_for("yonetim.panel" if yonetici_mi() else "panel"))


@app.route("/giris", methods=["GET", "POST"])
def giris():
    if request.method == "POST":
        kullanici_adi = request.form.get("kullanici_adi", "").strip()[:50]
        anahtar = (request.remote_addr, kullanici_adi.lower())
        if len(_son_denemeler(anahtar)) >= DENEME_SINIRI:
            flash("Çok fazla hatalı deneme yapıldı. 5 dakika sonra tekrar deneyin.", "hata")
            return render_template("giris.html"), 429
        try:
            sonuc = veri.giris(kullanici_adi, request.form.get("sifre", ""))
        except veri.VeriHatasi as hata:
            flash(f"Veritabanına bağlanılamadı: {hata}", "hata")
            return render_template("giris.html"), 503
        if not sonuc:
            if len(_hatali_girisler) > 10000:
                _hatali_girisler.clear()
            _hatali_girisler.setdefault(anahtar, []).append(time.monotonic())
            flash("Kullanıcı adı veya şifre hatalı.", "hata")
            return render_template("giris.html"), 401
        _hatali_girisler.pop(anahtar, None)
        session.clear()
        session["kullanici"] = sonuc
        flash(f"Hoş geldin, {sonuc['AdSoyad']}.", "bilgi")
        sonra = request.args.get("sonra", "")
        ic_adres = sonra.startswith("/") and not sonra.startswith("//") and "\\" not in sonra
        return redirect(sonra if ic_adres else url_for("ana_sayfa"))
    return render_template("giris.html")


@app.route("/cikis")
def cikis():
    session.clear()
    return redirect(url_for("giris"))


# ---------------------------------------------------------------- temsilci: ana sayfa ve rota

@app.route("/panel")
@temsilci_gerekli
def panel():
    temsilci_id = session["kullanici"]["SatisTemsilciID"]
    duraklar = veri.gunluk_rota(temsilci_id, date.today())
    return render_template(
        "saha/panel.html",
        ozet=veri.temsilci_ozeti(temsilci_id),
        duraklar=duraklar,
        ziyaret_edilen=sum(1 for d in duraklar if d["ZiyaretID"]),
        siradaki=next((d for d in duraklar if not d["ZiyaretID"]), None),
        bugun=date.today(),
    )


@app.route("/rota")
@temsilci_gerekli
def rota():
    tarih = tarih_parametresi()
    duraklar = veri.gunluk_rota(session["kullanici"]["SatisTemsilciID"], tarih)
    return render_template(
        "saha/rota.html",
        tarih=tarih,
        duraklar=duraklar,
        ziyaret_edilen=sum(1 for d in duraklar if d["ZiyaretID"]),
        bugun_mu=(tarih == date.today()),
    )


@app.route("/ziyaret", methods=["GET", "POST"])
@giris_gerekli
def ziyaret():
    kullanici = session["kullanici"]
    if yonetici_mi():
        flash("Ziyaret ve satış kaydını yalnızca satış temsilcileri yapabilir.", "hata")
        return redirect(url_for("yonetim.panel"))

    temsilci_id = kullanici["SatisTemsilciID"]
    musteri_id = request.values.get("musteri", type=int)
    durak_id = request.values.get("durak", type=int)

    if durak_id:
        durak = veri.rota_duragi(durak_id)
        if not durak or durak["SatisTemsilciID"] != temsilci_id:
            abort(404)
        musteri_id = durak["MusteriID"]
        if veri.durak_bugun_ziyaret_edildi_mi(durak_id):
            flash("Bu durak bugün zaten ziyaret edildi.", "bilgi")
            return redirect(url_for("rota"))
    elif musteri_id:
        musteri_yetkisi(musteri_id)

    musteri = veri.musteri(musteri_id) if musteri_id else None
    if not musteri:
        abort(404)

    stok = [s for s in veri.arac_stok(temsilci_id) if s["AktifMi"] and s["ListeFiyati"]]

    if request.method == "POST":
        # Hatada form, girilen degerler korunarak yeniden gosterilir
        def tekrar(mesaj):
            flash(mesaj, "hata")
            return render_template("saha/ziyaret.html", musteri=musteri, durak_id=durak_id, stok=stok,
                                   form=request.form), 400

        kalemler = []
        stok_sozluk = {s["UrunID"]: s for s in stok}
        for anahtar, deger in request.form.items():
            if anahtar.startswith("adet_") and deger.strip():
                try:
                    adet = int(deger)
                    urun_id = int(anahtar[5:])
                except ValueError:
                    return tekrar("Adetler tam sayı olmalı.")
                if adet < 0:
                    return tekrar("Adet eksi olamaz.")
                if adet > 0 and urun_id in stok_sozluk:
                    kalemler.append({"UrunID": urun_id, "Miktar": adet})

        sonuc = request.form.get("sonuc", "")
        if sonuc not in ZIYARET_SONUCLARI:
            return tekrar("Ziyaret sonucunu seçin.")
        if sonuc == "SatisYapildi" and not kalemler:
            return tekrar("Satış yapıldı seçildiyse en az bir ürün girilmeli.")
        if sonuc != "SatisYapildi" and kalemler:
            return tekrar(f"Sepette ürün var ama sonuç \"{ZIYARET_SONUCLARI[sonuc]}\" seçili. "
                          "Satış için \"Satış yapıldı\" seçin veya sepeti boşaltın.")

        tahsilat_tutari = ondalik(request.form.get("tahsilat_tutari"))
        tahsilat_turu = request.form.get("tahsilat_turu") or None
        if not kalemler:
            tahsilat_tutari, tahsilat_turu = Decimal("0"), None
        if tahsilat_tutari is None:
            return tekrar("Tahsilat tutarı geçersiz. Örnek: 1.234,50")
        if tahsilat_tutari > 0 and tahsilat_turu not in TAHSILAT_TURLERI:
            return tekrar("Tahsilat türünü seçin.")

        try:
            _, siparis_id = veri.ziyaret_ve_satis(
                temsilci_id=temsilci_id,
                musteri_id=musteri["MusteriID"],
                sonuc=sonuc,
                notlar=(request.form.get("notlar") or "").strip()[:500],
                durak_id=durak_id,
                kalemler=kalemler,
                tahsilat_tutari=tahsilat_tutari,
                tahsilat_turu=tahsilat_turu if tahsilat_tutari > 0 else None,
                kullanici_id=kullanici["KullaniciID"],
            )
        except veri.VeriHatasi as hata:
            return tekrar(f"Kaydedilemedi: {hata}")

        if siparis_id:
            flash(f"Satış kaydedildi (sipariş #{siparis_id}). Araç stoğu güncellendi.", "basari")
            return redirect(url_for("siparis_detay", siparis_id=siparis_id))
        flash("Ziyaret kaydedildi.", "basari")
        return redirect(url_for("rota"))

    return render_template("saha/ziyaret.html", musteri=musteri, durak_id=durak_id, stok=stok, form={})


# ---------------------------------------------------------------- temsilci: listeler

@app.route("/musteriler")
@temsilci_gerekli
def musteriler():
    arama = request.args.get("q", "").strip()[:100]
    borclu = request.args.get("borclu") == "1"
    sayfa = sayfa_no()
    liste = veri.musteriler(arama or None, sayfa, session["kullanici"]["SatisTemsilciID"], SAYFA_BOYU, borclu)
    return render_template("saha/musteriler.html", liste=liste, arama=arama, borclu=borclu, sayfa=sayfa)


@app.route("/satislarim")
@temsilci_gerekli
def satislarim():
    bas, son = tarih_araligi()
    sayfa = sayfa_no()
    return render_template("saha/satislarim.html", bas=bas, son=son, sayfa=sayfa,
                           liste=veri.satislar(bas, son, session["kullanici"]["SatisTemsilciID"], sayfa=sayfa))


@app.route("/stok")
@temsilci_gerekli
def stok():
    return render_template("saha/stok.html", stok=veri.arac_stok(session["kullanici"]["SatisTemsilciID"]))


@app.route("/gun-sonu")
@temsilci_gerekli
def gun_sonu():
    tarih = tarih_parametresi()
    return render_template("saha/gun_sonu.html", tarih=tarih,
                           rapor=veri.gunluk_rapor(session["kullanici"]["SatisTemsilciID"], tarih))


@app.route("/talepler")
@temsilci_gerekli
def talepler():
    durum = request.args.get("durum")
    durum = durum if durum in TALEP_DURUMLARI else None
    return render_template("saha/talepler.html", durum=durum,
                           liste=veri.talepler(durum, session["kullanici"]["SatisTemsilciID"]))


# ---------------------------------------------------------------- iki rolun ortak kartlari

@app.route("/musteri/<int:musteri_id>")
@giris_gerekli
def musteri_detay(musteri_id):
    musteri_yetkisi(musteri_id)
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
    musteri_yetkisi(musteri_id)
    tutar = ondalik(request.form.get("tutar"))
    tur = request.form.get("tur")
    if not tutar or tur not in TAHSILAT_TURLERI:
        flash("Geçerli bir tutar (örnek: 1.234,50) ve tahsilat türü girin.", "hata")
    else:
        try:
            veri.tahsilat_yap(musteri_id, session["kullanici"].get("SatisTemsilciID"), tutar, tur,
                              metin_alani("aciklama", 200))
            flash(f"{para_bicimi(tutar)} tahsil edildi.", "basari")
        except veri.VeriHatasi as hata:
            flash(f"Tahsilat yapılamadı: {hata}", "hata")
    return redirect(url_for("musteri_detay", musteri_id=musteri_id))


@app.route("/musteri/<int:musteri_id>/talep", methods=["POST"])
@giris_gerekli
def talep_ekle(musteri_id):
    musteri_yetkisi(musteri_id)
    tur = request.form.get("tur")
    aciklama = metin_alani("aciklama", 1000)
    if tur not in TALEP_TURLERI or not aciklama:
        flash("Talep türü ve açıklama zorunlu.", "hata")
    else:
        try:
            veri.talep_olustur(musteri_id, tur, aciklama, session["kullanici"].get("SatisTemsilciID"))
            flash("Talep kaydedildi.", "basari")
        except veri.VeriHatasi as hata:
            flash(f"Talep kaydedilemedi: {hata}", "hata")
    return redirect(url_for("musteri_detay", musteri_id=musteri_id))


def _yetkili_siparis(siparis_id):
    siparis = veri.siparis(siparis_id)
    if not siparis:
        abort(404)
    if siparis["SatisTemsilciID"] is None or siparis["SatisTemsilciID"] != session["kullanici"]["SatisTemsilciID"]:
        musteri_yetkisi(siparis["MusteriID"])
    return siparis


@app.route("/siparis/<int:siparis_id>")
@giris_gerekli
def siparis_detay(siparis_id):
    return render_template("siparis.html", siparis=_yetkili_siparis(siparis_id),
                           kalemler=veri.siparis_kalemleri(siparis_id))


@app.route("/siparis/<int:siparis_id>/fis")
@giris_gerekli
def siparis_fisi(siparis_id):
    """Yazdirilabilir satis fisi (80 mm yaziciya da uygun)."""
    return render_template("fis.html", siparis=_yetkili_siparis(siparis_id),
                           kalemler=veri.siparis_kalemleri(siparis_id))


@app.route("/talep/<int:talep_id>")
@giris_gerekli
def talep_detay(talep_id):
    talep = veri.talep(talep_id)
    if not talep:
        abort(404)
    if talep["SatisTemsilciID"] is None or talep["SatisTemsilciID"] != session["kullanici"]["SatisTemsilciID"]:
        musteri_yetkisi(talep["MusteriID"])
    return render_template("talep.html", talep=talep, musteri=veri.musteri(talep["MusteriID"]))


# ---------------------------------------------------------------- hatalar

@app.errorhandler(veri.VeriHatasi)
def veritabani_hatasi(hata):
    return render_template("hata.html", mesaj=f"Veritabanı hatası: {hata}"), 500


@app.errorhandler(403)
def yetkisiz(_):
    return render_template("hata.html", mesaj="Bu sayfa için yetkiniz yok."), 403


@app.errorhandler(404)
def bulunamadi(_):
    return render_template("hata.html", mesaj="Aradığınız kayıt bulunamadı."), 404


@app.errorhandler(413)
def cok_buyuk(_):
    return render_template("hata.html", mesaj="Gönderilen dosya çok büyük. Resim en fazla 5 MB olabilir."), 413


if __name__ == "__main__":
    app.run(port=int(os.environ.get("PORT") or 5000), debug=os.environ.get("FLASK_DEBUG") == "1")
