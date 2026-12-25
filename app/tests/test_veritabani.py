"""Gercek SQL Server uzerinde kayit islemleri. Butun degisiklikler test sonunda geri alinir.

Yalnizca istenince calisir (PowerShell):
    $env:SICAKSATIS_DB_TESTI = "1"; python -m pytest -q tests/test_veritabani.py
"""

import os
import sys
from contextlib import contextmanager
from datetime import date, timedelta
from decimal import Decimal

import pyodbc
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app  # noqa: E402,F401  (.env ayarlarini yukler)
import veri  # noqa: E402

pytestmark = pytest.mark.skipif(os.environ.get("SICAKSATIS_DB_TESTI") != "1", reason="SICAKSATIS_DB_TESTI=1 degil")


@pytest.fixture
def db(monkeypatch):
    """Tum cagrilar tek baglantiyi kullanir ve commit edilmez."""
    baglanti = pyodbc.connect(veri._baglanti_metni(), autocommit=False)

    @contextmanager
    def islem():
        try:
            yield baglanti.cursor()
        except pyodbc.Error as hata:
            raise veri.VeriHatasi(veri._hata_mesaji(hata)) from hata

    monkeypatch.setattr(veri, "_islem", islem)
    yield
    baglanti.rollback()
    baglanti.close()


def _miktar(arac_id, urun_id):
    return next(s["Miktar"] for s in veri.arac_stok(arac_id=arac_id) if s["UrunID"] == urun_id)


def test_personel_ve_arac_atama(db):
    arac = next(a for a in veri.araclar() if a["SatisTemsilciID"])
    kisi_id = veri.personel_ekle("deneme_kisi", "Deneme123", "Deneme Kişi", "SatisTemsilcisi", "d@example.com",
                                 "0555", "Bölge 9", Decimal("1000"), arac["AracID"])
    kisi = veri.kullanici(kisi_id)
    assert (kisi["AdSoyad"], kisi["Plaka"]) == ("Deneme Kişi", arac["Plaka"])
    assert veri.temsilci_ozeti(arac["SatisTemsilciID"])["Plaka"] is None      # arac eski kullanicidan alindi
    assert veri.giris("deneme_kisi", "Deneme123")["KullaniciID"] == kisi_id
    veri.sifre_degistir(kisi_id, "Yeni12345")
    assert not veri.giris("deneme_kisi", "Deneme123") and veri.giris("deneme_kisi", "Yeni12345")
    veri.personel_guncelle(kisi_id, "Deneme İki", None, False, None, None, None, None)
    kisi = veri.kullanici(kisi_id)
    assert kisi["AdSoyad"] == "Deneme İki" and not kisi["AktifMi"] and kisi["Plaka"] is None
    assert not veri.giris("deneme_kisi", "Yeni12345") and not veri.kullanici_aktif_mi(kisi_id)


def test_ayni_kullanici_adi_eklenemez(db):
    with pytest.raises(veri.VeriHatasi):
        veri.personel_ekle("temsilci1", "Deneme123", "X", "SatisTemsilcisi", None, None, None, None, None)


def test_arac_kaydi(db):
    arac_id = veri.arac_kaydet(None, "34 TST 999", "Ford", "Transit", 2024, 1)
    veri.arac_kaydet(arac_id, "34 TST 998", "Ford", "Courier", 2025, 1, True)
    temsilci = veri.temsilciler()[0]["SatisTemsilciID"]
    veri.arac_ata(arac_id, temsilci)
    arac = veri.arac(arac_id)
    assert (arac["Plaka"], arac["Model"], arac["SatisTemsilciID"]) == ("34 TST 998", "Courier", temsilci)
    veri.arac_ata(arac_id, None)
    assert veri.arac(arac_id)["SatisTemsilciID"] is None


def test_yukleme_ve_iade_stogu_tasir(db):
    arac_id = veri.araclar()[0]["AracID"]
    urun = next(d for d in veri.depo_stok() if d["Miktar"] > 10)["UrunID"]
    veri.araca_yukle(arac_id, urun, 5, 1)
    once = _miktar(arac_id, urun)
    veri.aractan_iade(arac_id, urun, 5, 1)
    assert _miktar(arac_id, urun) == once - 5
    assert veri.stok_hareketleri(arac_id=arac_id, urun_id=urun)[0]["Miktar"] == -5


def test_aractakinden_fazla_iade_edilemez(db):
    stok = veri.arac_stok(arac_id=veri.araclar()[0]["AracID"])[0]
    with pytest.raises(veri.VeriHatasi):
        veri.aractan_iade(stok["AracID"], stok["UrunID"], stok["Miktar"] + 1, 1)


def test_satis_stoktan_duser_ve_borca_yazilir(db):
    temsilci = next(a for a in veri.araclar() if a["SatisTemsilciID"])
    musteri = veri.musteriler(temsilci_id=temsilci["SatisTemsilciID"])[0]
    urun = next(s for s in veri.arac_stok(arac_id=temsilci["AracID"]) if s["Miktar"] >= 2 and s["AktifMi"])
    _, siparis_id = veri.ziyaret_ve_satis(temsilci["SatisTemsilciID"], musteri["MusteriID"], "SatisYapildi", "test",
                                          None, [{"UrunID": urun["UrunID"], "Miktar": 2}], Decimal("1"), "Nakit", 1)
    assert _miktar(temsilci["AracID"], urun["UrunID"]) == urun["Miktar"] - 2
    beklenen = musteri["Bakiye"] + 2 * urun["ListeFiyati"] - 1
    assert veri.musteri(musteri["MusteriID"])["Bakiye"] == beklenen
    assert veri.siparis(siparis_id)["MusteriAdi"] == musteri["AdSoyad"]


def test_musteri_urun_ve_talep_kaydi(db):
    musteri = veri.musteriler()[0]["MusteriID"]
    veri.musteri_guncelle(musteri, "Çağrı Öztürk", "0555 1", "sao paulo", None, "01001", True)
    assert veri.musteri(musteri)["AdSoyad"] == "Çağrı Öztürk"
    urun = veri.urunler()[0]["UrunID"]
    veri.urun_guncelle(urun, "Şamdan", Decimal("12.50"), True)
    veri.urun_resmi_kaydet(urun, "a.png", "kaynak ğ")
    kayit = veri.urun(urun)
    assert (kayit["UrunAdi"], kayit["ListeFiyati"], kayit["ResimDosyasi"]) == ("Şamdan", Decimal("12.50"), "a.png")
    talep = veri.talep_olustur(musteri, "Istek", "Deneme talebi", None)
    veri.talep_durum_guncelle(talep, "Inceleniyor", "Bakıyoruz")
    kayit = veri.talep(talep)
    assert (kayit["MusteriAdi"], kayit["Durum"], kayit["YoneticiNotu"]) == ("Çağrı Öztürk", "Inceleniyor", "Bakıyoruz")


def test_liste_ve_rapor_toplamlari_tutar(db):
    bas, son = date.today() - timedelta(days=60), date.today()
    satislar = veri.satislar(bas, son, sayfa_boyu=100000)
    assert satislar[0]["Toplam"] == len(satislar)
    assert satislar[0]["ToplamTutar"] == sum(s["SiparisToplami"] for s in satislar) == sum(veri.gunluk_ciro(bas, son).values())
