"""Uygulama testleri.

Veritabani ve internet gerektirmez: veri katmani sahte (fake) verilerle degistirilir;
sahtesi yazilmamis bir sorgu gercek veritabanina gitmek yerine testi dusurur.

Calistirma (app klasorunde):
    pip install -r requirements-dev.txt
    python -m pytest -q
"""

import html
import io
import os
import re
import sys
import time
from datetime import date, datetime
from decimal import Decimal

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app as uygulama  # noqa: E402
import ortak  # noqa: E402
import resim  # noqa: E402
import veri  # noqa: E402

BUGUN = date.today()
SIMDI = datetime.now().replace(microsecond=0)
D = Decimal
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 50

TEMSILCI = {"KullaniciID": 2, "KullaniciAdi": "temsilci1", "AdSoyad": "Elif Demir",
            "Rol": "SatisTemsilcisi", "SatisTemsilciID": 1}
YONETICI = {"KullaniciID": 1, "KullaniciAdi": "yonetici", "AdSoyad": "Proje Yoneticisi",
            "Rol": "Yonetici", "SatisTemsilciID": None}

STOK = [
    {"AracID": 1, "Plaka": "SIM-001", "UrunID": 10, "UrunAdi": "bed bath table #AAA111", "Kategori": "bed_bath_table",
     "ListeFiyati": D("25.50"), "Miktar": 40, "ResimDosyasi": "urun_10_00000000.png", "AktifMi": True},
    {"AracID": 1, "Plaka": "SIM-001", "UrunID": 11, "UrunAdi": "health beauty #BBB222", "Kategori": "health_beauty",
     "ListeFiyati": D("99.90"), "Miktar": 3, "ResimDosyasi": None, "AktifMi": True},
    {"AracID": 1, "Plaka": "SIM-001", "UrunID": 12, "UrunAdi": "toys #CCC333", "Kategori": "toys",
     "ListeFiyati": D("10"), "Miktar": 5, "ResimDosyasi": None, "AktifMi": False},
]
ARAC = {"AracID": 1, "Plaka": "SIM-001", "Marka": "Ford", "Model": "Transit", "ModelYili": 2023, "AktifMi": True,
        "BagliDepoID": 1, "DepoAdi": "Ana Depo", "SatisTemsilciID": 1, "Temsilci": "Elif Demir", "KullaniciID": 2,
        "Telefon": "0555", "UrunCesidi": 2, "ToplamAdet": 43, "AzalanUrun": 1, "StokDegeri": D("1319.70")}
KISI = {**TEMSILCI, "Eposta": None, "AktifMi": True, "KayitTarihi": SIMDI, "SonGirisTarihi": None, "Telefon": "0555",
        "Bolge": "Bolge 1", "AylikHedef": D("45000"), "IseBaslamaTarihi": BUGUN, "AracID": 1, "Plaka": "SIM-001",
        "Marka": "Ford", "Model": "Transit"}
MUSTERILER = {100: ("Ayşe Yılmaz", D("0")), 101: ("Burcu Tan", D("120.40")), 102: ("Yabancı Müşteri", D("50"))}
URUN = {"UrunID": 10, "UrunAdi": "bed bath table #AAA111", "Kategori": "bed_bath_table", "ListeFiyati": D("25.50"),
        "AktifMi": True, "ResimDosyasi": None, "ResimKaynagi": None, "AgirlikGram": 500, "UzunlukCM": 10,
        "GenislikCM": 10, "YukseklikCM": 10, "OlistUrunID": "abc", "DepoMiktari": 760, "AracMiktari": 40, "Toplam": 1}
TALEP = {"TalepID": 3, "MusteriID": 101, "MusteriAdi": "Burcu Tan", "MusteriTelefon": "0555 000 12 13",
         "Sehir": "sao paulo", "PostaKodu": "01002", "TalepTuru": "Sikayet", "Aciklama": "Koli hasarli",
         "Durum": "Acik", "OlusturmaTarihi": SIMDI, "CozumTarihi": None, "GuncellemeTarihi": None,
         "YoneticiNotu": None, "Temsilci": "Elif Demir", "SatisTemsilciID": 1, "TemsilciKullaniciID": 2,
         "Plaka": "SIM-001"}
SATIS = {"SiparisID": 555, "SiparisTarihi": SIMDI, "MusteriID": 101, "MusteriAdi": "Burcu Tan",
         "Temsilci": "Elif Demir", "UrunAdedi": 3, "SiparisToplami": D("76.50"), "TahsilatToplami": D("50"),
         "Kalan": D("26.50"), "Toplam": 60, "ToplamTutar": D("76.50"), "ToplamTahsilat": D("50")}


class SahteVeri:
    """Gercek veri katmaninin yerine gecer; kayit yapan cagrilari saklar."""

    def __init__(self):
        self.cagrilar = []
        self.satis_hatasi = None
        self.pasif = set()
        self.resimsiz = []

    def kayit(self, ad):
        return [c for c in self.cagrilar if c[0] == ad]

    # giris
    def giris(self, kullanici_adi, sifre):
        return {"temsilci1": TEMSILCI, "yonetici": YONETICI}.get(kullanici_adi) if sifre == "Demo123!" else None

    def kullanici_aktif_mi(self, kullanici_id):
        return kullanici_id not in self.pasif

    # rota ve ziyaret
    def temsilciler(self):
        return [{"SatisTemsilciID": 1, "KullaniciID": 2, "AdSoyad": "Elif Demir", "Bolge": "Bolge 1", "Plaka": "SIM-001"},
                {"SatisTemsilciID": 2, "KullaniciID": 3, "AdSoyad": "Mert Kaya", "Bolge": "Bolge 2", "Plaka": None}]

    def gunluk_rota(self, temsilci_id, tarih):
        ortakalan = {"RotaID": 1, "RotaAdi": "Bolge 1 - Persembe", "Sehir": "sao paulo", "Mahalle": None}
        return [
            {**ortakalan, "RotaDurakID": 5, "SiraNo": 1, "MusteriID": 100, "AdSoyad": "Ayşe Yılmaz", "Telefon": None,
             "PostaKodu": "01001", "Bakiye": D("0"), "ZiyaretID": 900, "ZiyaretSonucu": "SatisYapildi",
             "ZiyaretTarihi": SIMDI},
            {**ortakalan, "RotaDurakID": 6, "SiraNo": 2, "MusteriID": 101, "AdSoyad": "Burcu Tan", "Telefon": "0555",
             "PostaKodu": "01002", "Bakiye": D("120.40"), "ZiyaretID": None, "ZiyaretSonucu": None,
             "ZiyaretTarihi": None}]

    def rota_duragi(self, durak_id):
        if durak_id not in (5, 6, 7):
            return None
        return {"RotaDurakID": durak_id, "MusteriID": {5: 100, 6: 101, 7: 102}[durak_id], "SiraNo": 1,
                "RotaAdi": "Bolge 1", "SatisTemsilciID": 2 if durak_id == 7 else 1}

    def durak_bugun_ziyaret_edildi_mi(self, durak_id):
        return durak_id == 5

    def ziyaret_ve_satis(self, **kw):
        self.cagrilar.append(("ziyaret_ve_satis", kw))
        if self.satis_hatasi:
            raise veri.VeriHatasi(self.satis_hatasi)
        return 901, (555 if kw["kalemler"] else None)

    # musteri
    def musteriler(self, arama=None, sayfa=1, temsilci_id=None, sayfa_boyu=25, borclu=False):
        self.cagrilar.append(("musteriler", arama, sayfa, temsilci_id, borclu))
        return [{**self.musteri(101), "SonSatisTarihi": SIMDI, "Toplam": 60}]

    def musteri(self, musteri_id):
        if musteri_id not in MUSTERILER:
            return None
        ad, bakiye = MUSTERILER[musteri_id]
        return {"MusteriID": musteri_id, "AdSoyad": ad, "Telefon": "0555", "Sehir": "sao paulo", "Mahalle": None,
                "Eyalet": "SP", "PostaKodu": "01002", "AktifMi": True, "Bakiye": bakiye, "RotaAdi": "Bolge 1",
                "Temsilci": "Elif Demir", "TemsilciKullaniciID": 2, "Plaka": "SIM-001"}

    def temsilcinin_musterisi_mi(self, temsilci_id, musteri_id):
        return musteri_id in (100, 101)

    def musteri_guncelle(self, *args):
        self.cagrilar.append(("musteri_guncelle", args))

    def musteri_siparisleri(self, musteri_id):
        return [{**SATIS, "SiparisKaynagi": "Saha", "SiparisDurumu": "delivered"},
                {**SATIS, "SiparisID": 7, "SiparisKaynagi": "Olist", "SiparisDurumu": "shipped"}]

    def musteri_ziyaretleri(self, musteri_id):
        return [{"ZiyaretID": 900, "ZiyaretTarihi": SIMDI, "Sonuc": "Kapali", "Notlar": None, "Temsilci": "Elif Demir"}]

    def musteri_tahsilatlari(self, musteri_id):
        return [{"TahsilatID": 1, "TahsilatTarihi": SIMDI, "Tutar": D("50"), "TahsilatTuru": "Nakit",
                 "SiparisID": 555, "Aciklama": None}]

    def siparis(self, siparis_id):
        # 555: kendi satisi, 556: baska temsilcinin baska musteriye satisi
        if siparis_id not in (555, 556):
            return None
        yabanci = siparis_id == 556
        return {**SATIS, "SiparisID": siparis_id, "SiparisKaynagi": "Saha", "SiparisDurumu": "delivered",
                "MusteriID": 102 if yabanci else 101, "SatisTemsilciID": 2 if yabanci else 1,
                "MusteriTelefon": "0555", "OdemeToplami": D("0"), "Plaka": "SIM-001"}

    def siparis_kalemleri(self, siparis_id):
        return [{"UrunID": 10, "UrunAdi": "bed bath table #AAA111", "Kategori": "bed_bath_table", "Miktar": 3,
                 "BirimFiyat": D("25.50"), "SatirTutari": D("76.50"), "KargoUcreti": D("0"), "ResimDosyasi": None}]

    def tahsilat_yap(self, *args):
        self.cagrilar.append(("tahsilat_yap", args))
        if args[2] > D("120.40"):
            raise veri.VeriHatasi("Tahsilat tutari musterinin borcundan buyuk olamaz. Guncel borc: 120.40")
        return 77

    # talep
    def talep_olustur(self, *args):
        self.cagrilar.append(("talep_olustur", args))
        return 9

    def talep_durum_guncelle(self, talep_id, durum, yonetici_notu):
        self.cagrilar.append(("talep_durum_guncelle", talep_id, durum, yonetici_notu))

    def talepler(self, durum=None, temsilci_id=None, musteri_id=None, arama=None):
        self.cagrilar.append(("talepler", durum, temsilci_id, musteri_id))
        return [TALEP]

    def talep(self, talep_id):
        return {3: TALEP, 4: {**TALEP, "TalepID": 4, "MusteriID": 102, "SatisTemsilciID": 2}}.get(talep_id)

    def talep_sayilari(self):
        return {"Acik": 12, "Reddedildi": 45}

    # stok ve arac
    def arac_stok(self, temsilci_id=None, arac_id=None):
        return STOK

    def depo_stok(self):
        return [{**URUN, "DepoID": 1, "DepoAdi": "Ana Depo", "Miktar": 760}]

    def depolar(self):
        return [{"DepoID": 1, "DepoAdi": "Ana Depo"}]

    def araclar(self, arac_id=None):
        return [ARAC]

    def arac(self, arac_id):
        return ARAC if arac_id == 1 else None

    def arac_kaydet(self, *args):
        self.cagrilar.append(("arac_kaydet", args))
        return args[0] or 1

    def arac_ata(self, *args):
        self.cagrilar.append(("arac_ata", args))

    def aractan_iade(self, *args):
        self.cagrilar.append(("aractan_iade", args))

    def araca_yukle(self, *args):
        self.cagrilar.append(("araca_yukle", args))
        if args[2] > 760:
            raise veri.VeriHatasi("Yetersiz stok. UrunID: 10, mevcut: 760, istenen: 1000")

    def depoya_giris(self, *args):
        self.cagrilar.append(("depoya_giris", args))

    def stok_hareketleri(self, tur=None, arac_id=None, urun_id=None, sayfa=1, sayfa_boyu=50):
        return [{"HareketTarihi": SIMDI, "HareketTuru": "Satis", "UrunID": 10, "UrunAdi": "toys #AAA111", "Miktar": -3,
                 "Plaka": "SIM-001", "DepoAdi": None, "Kullanici": "Elif Demir", "SiparisID": 555, "Toplam": 120}]

    # rapor
    def gunluk_ozet(self, tarih):
        return {"Ziyaret": 40, "Satis": 22, "Ciro": D("5120.30"), "Tahsilat": D("4100"), "AcikTalep": 12}

    def temsilci_ozeti(self, temsilci_id):
        return {"AylikHedef": D("45000"), "Plaka": "SIM-001", "Marka": "Ford", "Model": "Transit", "BugunZiyaret": 1,
                "BugunSatis": D("300"), "BugunTahsilat": D("0"), "AySatis": D("36000"), "AcikTalep": 2}

    def temsilci_gun_durumu(self, tarih):
        return [{"SatisTemsilciID": 1, "KullaniciID": 2, "AdSoyad": "Elif Demir", "Bolge": "Bolge 1",
                 "Plaka": "SIM-001", "AylikHedef": D("45000"), "PlanlananDurak": 12, "ZiyaretEdilen": 1,
                 "GunSatis": D("300"), "GunTahsilat": D("0"), "AySatis": D("36000")}]

    def gunluk_ciro(self, bas, son):
        return {son: D("5120.30")}

    def ziyaret_dagilimi(self, bas, son):
        return {"SatisYapildi": 5, "Kapali": 3}

    def en_cok_satan(self, bas, son, adet=5):
        return [{**URUN, "SatilanAdet": 5, "Ciro": D("127.50")}]

    def satislar(self, bas, son, temsilci_id=None, arama=None, sayfa=1, sayfa_boyu=25):
        self.cagrilar.append(("satislar", temsilci_id))
        return [SATIS]

    def tahsilatlar(self, bas, son, temsilci_id=None, tur=None, sayfa=1, sayfa_boyu=25):
        return [{"TahsilatID": 1, "TahsilatTarihi": SIMDI, "MusteriID": 101, "MusteriAdi": "=HYPERLINK(1)",
                 "Temsilci": "Elif Demir", "TahsilatTuru": "Nakit", "Tutar": D("50"), "SiparisID": 555,
                 "Aciklama": None, "Toplam": 1, "ToplamTutar": D("50")}]

    def temsilci_performans(self):
        return [{"SatisTemsilciID": 1, "AdSoyad": "Elif Demir", "Bolge": "Bolge 1", "ZiyaretSayisi": 240,
                 "SatisliZiyaret": 140, "DonusumOrani": D("58.33"), "SatisSayisi": 140, "SatisTutari": D("22000"),
                 "TahsilatTutari": D("19000"), "OrtalamaSepet": D("157.14")}]

    def gunluk_rapor(self, temsilci_id, tarih):
        return {"ziyaret": {"ToplamZiyaret": 12, "SatisYapilan": 7, "SatisYok": 3, "MusteriYok": 1, "Kapali": 1},
                "satis": {"SatisSayisi": 7, "SatilanAdet": 40, "SatisTutari": D("1500.25")},
                "tahsilat": [{"TahsilatTuru": "Nakit", "Adet": 4, "Tutar": D("800")},
                             {"TahsilatTuru": "KrediKarti", "Adet": 2, "Tutar": D("400.10")}],
                "azalan_stok": [{"UrunID": 11, "UrunAdi": "health beauty #BBB222", "Miktar": 3}]}

    # kullanici
    def kullanicilar(self, kullanici_id=None):
        return [KISI, {**YONETICI, "AktifMi": True}]

    def kullanici(self, kullanici_id):
        bos = {k: None for k in KISI}
        return {2: KISI, 1: {**bos, **YONETICI, "AktifMi": True, "KayitTarihi": SIMDI}}.get(kullanici_id)

    def personel_ekle(self, *args):
        self.cagrilar.append(("personel_ekle", args))
        return 2

    def personel_guncelle(self, *args):
        self.cagrilar.append(("personel_guncelle", args))

    def sifre_degistir(self, *args):
        self.cagrilar.append(("sifre_degistir", args))

    # urun
    def kategoriler(self):
        return [{"KategoriID": 1, "Kategori": "bed_bath_table"}, {"KategoriID": 2, "Kategori": "toys"}]

    def urunler(self, arama=None, kategori_idler=None, kategori_id=None, filtre="stokta", sayfa=1, sayfa_boyu=24):
        self.cagrilar.append(("urunler", arama, kategori_idler))
        return self.resimsiz if filtre == "resimsiz" else [URUN]

    def urun(self, urun_id):
        return URUN if urun_id == 10 else None

    def urun_konumlari(self, urun_id):
        return [{"DepoAdi": "Ana Depo", "Plaka": None, "AracID": None, "Temsilci": None, "Miktar": 760,
                 "SonGuncelleme": SIMDI}]

    def urun_guncelle(self, *args):
        self.cagrilar.append(("urun_guncelle", args))

    def urun_resmi_kaydet(self, *args):
        self.cagrilar.append(("urun_resmi_kaydet", args))

    def kullanilan_resim_kaynaklari(self):
        return {"kullanilmis"}


@pytest.fixture
def sahte(monkeypatch, tmp_path):
    s = SahteVeri()
    for ad in [a for a in dir(s) if not a.startswith("_") and callable(getattr(s, a)) and a != "kayit"]:
        assert hasattr(veri, ad), f"veri.{ad} artik yok"
        monkeypatch.setattr(veri, ad, getattr(s, ad))

    def yasak(*_):
        raise AssertionError("Test gercek veritabanina veya internete gitmeye calisti")

    monkeypatch.setattr(veri, "_islem", yasak)
    monkeypatch.setattr(resim, "_indir", yasak)
    monkeypatch.setattr(resim, "KLASOR", str(tmp_path))
    resim._aramalar.clear()
    uygulama._hatali_girisler.clear()
    return s


@pytest.fixture
def istemci(sahte):
    uygulama.app.config.update(TESTING=True, CSRF_AKTIF=False)
    with uygulama.app.test_client() as c:
        yield c
    uygulama.app.config.update(CSRF_AKTIF=True)


def giris_yap(istemci, kim="temsilci1"):
    return istemci.post("/giris", data={"kullanici_adi": kim, "sifre": "Demo123!"})


def metin(yanit):
    return html.unescape(yanit.get_data(as_text=True))


# ---------------------------------------------------------------- giris ve yetki

def test_giris_yapmadan_sayfalar_acilmaz(istemci):
    for adres in ("/panel", "/rota", "/musteri/101", "/yonetim/", "/yonetim/kullanicilar"):
        yanit = istemci.get(adres)
        assert yanit.status_code == 302 and "/giris" in yanit.headers["Location"], adres


def test_yanlis_sifre_reddedilir(istemci):
    yanit = istemci.post("/giris", data={"kullanici_adi": "temsilci1", "sifre": "yanlis"})
    assert yanit.status_code == 401 and "hatalı" in metin(yanit)


def test_cok_fazla_hatali_giris_engellenir(istemci):
    for _ in range(5):
        istemci.post("/giris", data={"kullanici_adi": "temsilci1", "sifre": "yanlis"})
    assert giris_yap(istemci).status_code == 429
    assert giris_yap(istemci, "yonetici").status_code == 302   # baska kullanici etkilenmez


def test_roller_kendi_ekranina_gider(istemci):
    giris_yap(istemci)
    assert istemci.get("/").headers["Location"].endswith("/panel")
    giris_yap(istemci, "yonetici")
    assert istemci.get("/").headers["Location"].endswith("/yonetim/")
    istemci.get("/cikis")
    assert istemci.get("/panel").status_code == 302


def test_temsilci_yonetim_paneline_giremez(istemci, sahte):
    """Panele eklenen her yeni adres de bu testle kontrol edilir."""
    giris_yap(istemci)
    for kural in uygulama.app.url_map.iter_rules():
        if not kural.endpoint.startswith("yonetim."):
            continue
        adres = re.sub(r"<int:\w+>", "1", kural.rule).replace("<islem>", "yukle")
        for yontem in kural.methods & {"GET", "POST"}:
            assert istemci.open(adres, method=yontem).status_code == 403, (yontem, adres)


def test_pasif_yapilan_kullanicinin_oturumu_kapanir(istemci, sahte):
    giris_yap(istemci)
    sahte.pasif.add(2)
    assert "/giris" in istemci.get("/panel").headers["Location"]


@pytest.mark.parametrize("sonra", ["//kotu.site", "https://kotu.site", "/\\kotu.site"])
def test_dis_adrese_yonlendirme_yapilmaz(istemci, sonra):
    yanit = istemci.post("/giris", query_string={"sonra": sonra},
                         data={"kullanici_adi": "temsilci1", "sifre": "Demo123!"})
    assert yanit.headers["Location"] == "/"


def test_csrf_belirteci_olmayan_form_reddedilir(istemci, sahte):
    uygulama.app.config["CSRF_AKTIF"] = True
    belirtec = re.search(r'name="_csrf" value="([^"]+)"', istemci.get("/giris").get_data(as_text=True))[1]
    istemci.post("/giris", data={"kullanici_adi": "temsilci1", "sifre": "Demo123!", "_csrf": belirtec})
    veriler = {"tutar": "10", "tur": "Nakit"}
    assert istemci.post("/musteri/101/tahsilat", data=veriler).status_code == 400
    assert not sahte.kayit("tahsilat_yap")
    belirtec = re.search(r'name="_csrf" value="([^"]+)"', istemci.get("/musteri/101").get_data(as_text=True))[1]
    assert istemci.post("/musteri/101/tahsilat", data={**veriler, "_csrf": belirtec}).status_code == 302
    assert sahte.kayit("tahsilat_yap")


@pytest.mark.parametrize("deger", ["", "buraya-rastgele-uzun-bir-metin-yazin", "kisa"])
def test_ornek_gizli_anahtar_kullanilmaz(monkeypatch, deger):
    monkeypatch.setenv("SICAKSATIS_GIZLI_ANAHTAR", deger)
    assert uygulama.gizli_anahtar() != deger and len(uygulama.gizli_anahtar()) == 64


def test_temsilci_baska_temsilcinin_kaydini_goremez(istemci, sahte):
    giris_yap(istemci)
    for adres in ("/musteri/102", "/siparis/556", "/siparis/556/fis", "/talep/4", "/ziyaret?musteri=102",
                  "/ziyaret?durak=7"):
        assert istemci.get(adres).status_code == 404, adres
    assert istemci.post("/musteri/102/tahsilat", data={"tutar": "10", "tur": "Nakit"}).status_code == 404
    assert istemci.post("/musteri/102/talep", data={"tur": "Istek", "aciklama": "x"}).status_code == 404
    assert istemci.post("/ziyaret", data={"musteri": 102, "sonuc": "Kapali"}).status_code == 404
    assert not sahte.kayit("tahsilat_yap") and not sahte.kayit("talep_olustur")
    assert not sahte.kayit("ziyaret_ve_satis")
    giris_yap(istemci, "yonetici")
    assert istemci.get("/musteri/102").status_code == 200


# ---------------------------------------------------------------- sayfalar

@pytest.mark.parametrize("kim,adresler", [
    ("temsilci1", ["/panel", "/rota", "/rota?tarih=2026-12-01", "/ziyaret?durak=6", "/ziyaret?musteri=101",
                   "/musteriler?q=sao&sayfa=2", "/satislarim", "/stok", "/gun-sonu", "/talepler?durum=Acik",
                   "/musteri/101", "/siparis/555", "/siparis/555/fis", "/talep/3"]),
    ("yonetici", ["", "rotalar?temsilci=2", "satislar?q=burcu", "tahsilatlar?tur=Nakit", "raporlar", "musteriler",
                  "musteri/101/duzenle", "talepler?durum=Acik", "kullanicilar", "kullanicilar/yeni", "kullanici/1",
                  "kullanici/2", "kullanici/2/duzenle", "araclar", "arac/1", "stok?urun=10", "stok-hareketleri?arac=1",
                  "urunler?q=yatak", "urun/10", "urun/10/resim", "../musteri/101", "../siparis/555", "../talep/3"]),
])
def test_sayfalar_acilir(istemci, kim, adresler):
    giris_yap(istemci, kim)
    for adres in adresler:
        if kim == "yonetici":
            adres = adres[2:] if adres.startswith("..") else "/yonetim/" + adres
        yanit = istemci.get(adres)
        assert yanit.status_code == 200, adres
        assert "Bir sorun oluştu" not in metin(yanit), adres


@pytest.mark.parametrize("kim,adres", [
    ("temsilci1", "/rota"), ("temsilci1", "/talepler"), ("temsilci1", "/musteriler"), ("yonetici", "/yonetim/talepler"),
    ("yonetici", "/yonetim/"), ("yonetici", "/yonetim/satislar"), ("yonetici", "/yonetim/rotalar"),
    ("yonetici", "/talep/3")])
def test_musteriler_adiyla_gorunur(istemci, kim, adres):
    giris_yap(istemci, kim)
    assert "Burcu Tan" in metin(istemci.get(adres))


def test_kullanici_karti_arac_ve_plaka_gosterir(istemci):
    giris_yap(istemci, "yonetici")
    for adres in ("/yonetim/kullanicilar", "/yonetim/kullanici/2"):
        sayfa = metin(istemci.get(adres))
        assert "Elif Demir" in sayfa and "SIM-001" in sayfa and "Ford Transit" in sayfa


def test_olmayan_kayit_404(istemci):
    giris_yap(istemci, "yonetici")
    for adres in ("/musteri/999", "/siparis/1", "/talep/99", "/yonetim/urun/9", "/yonetim/arac/9", "/yonetim/kullanici/9"):
        assert istemci.get(adres).status_code == 404, adres


def test_temsilci_listeleri_kendisiyle_sinirli(istemci, sahte):
    giris_yap(istemci)
    istemci.get("/musteriler?q=0100&temsilci=2")
    istemci.get("/satislarim?temsilci=2")
    istemci.get("/talepler?temsilci=2")
    assert ("musteriler", "0100", 1, 1, False) in sahte.cagrilar
    assert ("satislar", 1) in sahte.cagrilar and ("talepler", None, 1, None) in sahte.cagrilar


def test_csv_ciktisi_formul_calistirmaz(istemci):
    giris_yap(istemci, "yonetici")
    yanit = istemci.get("/yonetim/tahsilatlar?bicim=csv")
    assert yanit.mimetype == "text/csv"
    icerik = yanit.get_data().decode("utf-8-sig")
    assert "HYPERLINK" in icerik and not re.search(r'(^|;)"?=', icerik, re.M)


# ---------------------------------------------------------------- ziyaret ve satis

def satis(istemci, **alanlar):
    return istemci.post("/ziyaret?durak=6", data={"musteri": 101, "durak": 6, **alanlar})


def test_ziyaret_formu_satilabilir_stogu_gosterir(istemci):
    giris_yap(istemci)
    sayfa = metin(istemci.get("/ziyaret?durak=6"))
    assert "Yatak, banyo ve sofra #AAA111" in sayfa and 'name="adet_10"' in sayfa
    assert "urun_10_00000000.png" in sayfa      # urun resmi
    assert 'name="adet_12"' not in sayfa        # satisa kapali urun


def test_satis_kaydedilir(istemci, sahte):
    giris_yap(istemci)
    yanit = satis(istemci, adet_10="3", adet_11="", sonuc="SatisYapildi", tahsilat_tutari="1.050,00",
                  tahsilat_turu="Nakit", notlar="ilk satis")
    assert yanit.status_code == 302 and yanit.headers["Location"].endswith("/siparis/555")
    _, kw = sahte.kayit("ziyaret_ve_satis")[0]
    assert kw["kalemler"] == [{"UrunID": 10, "Miktar": 3}]
    assert kw["tahsilat_tutari"] == D("1050") and kw["tahsilat_turu"] == "Nakit"
    assert kw["durak_id"] == 6 and kw["musteri_id"] == 101 and kw["kullanici_id"] == 2


def test_satissiz_ziyaret_kaydedilir(istemci, sahte):
    giris_yap(istemci)
    yanit = satis(istemci, sonuc="Kapali", tahsilat_tutari="100", tahsilat_turu="Nakit")
    assert yanit.headers["Location"].endswith("/rota")
    _, kw = sahte.kayit("ziyaret_ve_satis")[0]
    assert kw["kalemler"] == [] and kw["sonuc"] == "Kapali"
    assert kw["tahsilat_tutari"] == 0 and kw["tahsilat_turu"] is None


@pytest.mark.parametrize("alanlar", [
    {"sonuc": "SatisYapildi"},                                    # urunsuz satis
    {"sonuc": "Kapali", "adet_10": "2"},                          # kapali dukkana satis
    {"sonuc": "MusteriYok", "adet_10": "2"},
    {"adet_10": "2"},                                             # sonuc secilmemis
    {"sonuc": "SatisYapildi", "adet_10": "1,5"},
    {"sonuc": "SatisYapildi", "adet_10": "-1"},
    {"sonuc": "SatisYapildi", "adet_12": "1"},                    # satisa kapali urun
    {"sonuc": "SatisYapildi", "adet_10": "1", "tahsilat_tutari": "10"},                             # tur yok
    {"sonuc": "SatisYapildi", "adet_10": "1", "tahsilat_tutari": "nan", "tahsilat_turu": "Nakit"},
])
def test_celiskili_veya_gecersiz_ziyaret_reddedilir(istemci, sahte, alanlar):
    giris_yap(istemci)
    yanit = satis(istemci, notlar="korunan not", **alanlar)
    assert yanit.status_code == 400 and "korunan not" in metin(yanit)   # girilenler kaybolmaz
    assert not sahte.kayit("ziyaret_ve_satis")


def test_arac_disi_urun_satilamaz(istemci, sahte):
    giris_yap(istemci)
    satis(istemci, adet_10="1", adet_999="5", sonuc="SatisYapildi")
    assert sahte.kayit("ziyaret_ve_satis")[0][1]["kalemler"] == [{"UrunID": 10, "Miktar": 1}]


def test_ziyaret_edilmis_durak_tekrar_kaydedilmez(istemci, sahte):
    giris_yap(istemci)
    assert istemci.post("/ziyaret", data={"durak": 5, "sonuc": "Kapali"}).headers["Location"].endswith("/rota")
    assert not sahte.kayit("ziyaret_ve_satis")


def test_yonetici_ziyaret_kaydedemez(istemci, sahte):
    giris_yap(istemci, "yonetici")
    assert satis(istemci, sonuc="Kapali").status_code == 302
    assert not sahte.kayit("ziyaret_ve_satis")


def test_veritabani_hatasi_kullaniciya_gosterilir(istemci, sahte):
    sahte.satis_hatasi = "Yetersiz stok. UrunID: 11, mevcut: 3, istenen: 5"
    giris_yap(istemci)
    assert "Yetersiz stok" in metin(satis(istemci, adet_11="5", sonuc="SatisYapildi"))


# ---------------------------------------------------------------- tahsilat, talep, stok

def test_tahsilat_ve_borctan_fazla_tahsilat(istemci):
    giris_yap(istemci)
    yanit = istemci.post("/musteri/101/tahsilat", data={"tutar": "100,40", "tur": "Havale"}, follow_redirects=True)
    assert "R$ 100,40 tahsil edildi" in metin(yanit)
    yanit = istemci.post("/musteri/101/tahsilat", data={"tutar": "1.234", "tur": "Nakit"}, follow_redirects=True)
    assert "borcundan buyuk" in metin(yanit)      # 1.234 artik 1,23 sayilmaz


@pytest.mark.parametrize("tutar", ["abc", "-5", "0", "", "nan", "inf", "1e5"])
def test_gecersiz_tahsilat_tutari(istemci, sahte, tutar):
    giris_yap(istemci)
    assert istemci.post("/musteri/101/tahsilat", data={"tutar": tutar, "tur": "Nakit"}).status_code == 302
    assert not sahte.kayit("tahsilat_yap")


def test_talep_eklenir(istemci, sahte):
    giris_yap(istemci)
    istemci.post("/musteri/101/talep", data={"tur": "Sikayet", "aciklama": "Koli ezik geldi"})
    assert ("talep_olustur", (101, "Sikayet", "Koli ezik geldi", 1)) in sahte.cagrilar


def test_yonetici_talebi_yanitlar(istemci, sahte):
    giris_yap(istemci, "yonetici")
    istemci.post("/yonetim/talepler/3/durum", data={"durum": "Cozuldu", "yonetici_notu": "Yenisi gonderildi"})
    istemci.post("/yonetim/talepler/3/durum", data={"durum": "Uydurma"})
    assert sahte.kayit("talep_durum_guncelle") == [("talep_durum_guncelle", 3, "Cozuldu", "Yenisi gonderildi")]


def test_stok_islemleri(istemci, sahte):
    giris_yap(istemci, "yonetici")

    def islem(ad, **alanlar):
        return metin(istemci.post(f"/yonetim/stok/{ad}", data={"urun": 10, **alanlar}, follow_redirects=True))

    assert "Araca yükleme yapıldı" in islem("yukle", arac=1, miktar=20)
    assert "Yetersiz stok" in islem("yukle", arac=1, miktar=1000)
    assert "geri alındı" in islem("iade", arac=1, miktar=2, donus="arac")
    assert "stok girişi yapıldı" in islem("giris", depo=1, miktar=5)
    assert "sıfırdan büyük" in islem("giris", depo=1, miktar=-5)
    assert len(sahte.kayit("depoya_giris")) == 1


# ---------------------------------------------------------------- yonetim: kullanici, arac, musteri, urun

YENI = {"rol": "SatisTemsilcisi", "kullanici_adi": "temsilci7", "ad_soyad": "Can Ak", "sifre": "Gizli123",
        "hedef": "45.000", "arac": "1"}


def test_kullanici_eklenir(istemci, sahte):
    giris_yap(istemci, "yonetici")
    assert istemci.post("/yonetim/kullanicilar/yeni", data=YENI).status_code == 302
    assert sahte.kayit("personel_ekle")[0][1] == ("temsilci7", "Gizli123", "Can Ak", "SatisTemsilcisi", None, None,
                                                  None, D("45000"), 1)


@pytest.mark.parametrize("degisen", [{"sifre": "123"}, {"rol": "Patron"}, {"ad_soyad": " "}, {"kullanici_adi": "a b"},
                                     {"hedef": "çok"}, {"eposta": "adres"}])
def test_gecersiz_kullanici_eklenmez(istemci, sahte, degisen):
    giris_yap(istemci, "yonetici")
    yanit = istemci.post("/yonetim/kullanicilar/yeni", data={**YENI, **degisen})
    assert yanit.status_code == 400 and not sahte.kayit("personel_ekle")
    assert "Gizli123" not in metin(yanit)


def test_yonetici_kendini_pasif_yapamaz(istemci, sahte):
    giris_yap(istemci, "yonetici")
    istemci.post("/yonetim/kullanici/1/duzenle", data={"ad_soyad": "Yonetici"})
    assert not sahte.kayit("personel_guncelle")
    istemci.post("/yonetim/kullanici/2/duzenle", data={"ad_soyad": "Elif Demir", "arac": ""})
    assert sahte.kayit("personel_guncelle")[0][1] == (2, "Elif Demir", None, False, None, None, None, None)


def test_sifre_degistirme(istemci, sahte):
    giris_yap(istemci, "yonetici")
    istemci.post("/yonetim/kullanici/2/sifre", data={"sifre": "Yeni1234", "sifre_tekrar": "Baska123"})
    assert not sahte.kayit("sifre_degistir")
    istemci.post("/yonetim/kullanici/2/sifre", data={"sifre": "Yeni1234", "sifre_tekrar": "Yeni1234"})
    assert sahte.kayit("sifre_degistir") == [("sifre_degistir", (2, "Yeni1234"))]


def test_arac_kaydi_ve_atama(istemci, sahte):
    giris_yap(istemci, "yonetici")
    istemci.post("/yonetim/araclar", data={"plaka": "34 ABC 123", "depo": 1, "marka": "Ford", "yil": "1900"})
    assert not sahte.kayit("arac_kaydet")
    istemci.post("/yonetim/araclar", data={"plaka": "34 ABC 123", "depo": 1, "marka": "Ford", "yil": "2024"})
    assert sahte.kayit("arac_kaydet")[0][1] == (None, "34 ABC 123", "Ford", None, 2024, 1, True)
    istemci.post("/yonetim/arac/1/ata", data={"temsilci": ""})
    assert sahte.kayit("arac_ata")[0][1] == (1, None)


def test_musteri_ve_urun_duzenleme(istemci, sahte):
    giris_yap(istemci, "yonetici")
    istemci.post("/yonetim/musteri/101/duzenle", data={"ad_soyad": "Burcu Can", "telefon": "0555 1", "aktif": "on"})
    assert sahte.kayit("musteri_guncelle")[0][1] == (101, "Burcu Can", "0555 1", None, None, None, True)
    istemci.post("/yonetim/urun/10", data={"ad": "Yatak, banyo ve sofra #AAA111", "fiyat": "1.234,50", "aktif": "on"})
    assert sahte.kayit("urun_guncelle")[0][1] == (10, "bed bath table #AAA111", D("1234.50"), True)
    istemci.post("/yonetim/urun/10", data={"ad": "Havlu", "fiyat": "0"})
    assert len(sahte.kayit("urun_guncelle")) == 1


# ---------------------------------------------------------------- urun resimleri

def test_resim_yuklenir(istemci, sahte, tmp_path):
    giris_yap(istemci, "yonetici")
    istemci.post("/yonetim/urun/10/resim", data={"islem": "yukle", "dosya": (io.BytesIO(PNG), "../../a.html")})
    _, (urun_id, ad, _) = sahte.kayit("urun_resmi_kaydet")[0]
    assert urun_id == 10 and re.fullmatch(r"urun_10_[0-9a-f]{8}\.png", ad)   # dosya adi kullanicidan alinmaz
    assert (tmp_path / ad).read_bytes() == PNG


def test_resim_olmayan_dosya_reddedilir(istemci, sahte, tmp_path):
    giris_yap(istemci, "yonetici")
    for icerik in (b"<script>alert(1)</script>", b"<svg onload='x'/>", b"", PNG + b"0" * resim.AZAMI_BOYUT):
        istemci.post("/yonetim/urun/10/resim", data={"islem": "yukle", "dosya": (io.BytesIO(icerik), "a.png")})
    assert not sahte.kayit("urun_resmi_kaydet") and not list(tmp_path.iterdir())


def commons_yaniti(*idler):
    import json
    return json.dumps({"query": {"pages": [
        {"pageid": i, "index": i, "title": f"File:Havlu {i}.jpg", "imageinfo": [{
            "thumburl": f"https://upload.wikimedia.org/{i}.jpg",
            "extmetadata": {"Artist": {"value": "<a href='x'>Ali &amp; Co</a>"}, "LicenseShortName": {"value": "CC0"}}}]}
        for i in idler]}}).encode()


def test_internette_arama_ve_secme(istemci, sahte, monkeypatch):
    istekler = []

    def indir(adres, azami=None):
        istekler.append(adres)
        return PNG if adres.startswith("https://upload.") else commons_yaniti(7, 8)

    monkeypatch.setattr(resim, "_indir", indir)
    giris_yap(istemci, "yonetici")
    for _ in range(2):
        assert "Havlu 7" in metin(istemci.get("/yonetim/urun/10/resim?q=towel"))
    assert len(istekler) == 1       # ayni arama servise bir kez sorulur
    istemci.post("/yonetim/urun/10/resim", data={"islem": "internet", "resim_id": "8"})
    kaynak = sahte.kayit("urun_resmi_kaydet")[0][1][2]
    assert "Ali & Co" in kaynak and "CC0" in kaynak and "curid=8" in kaynak


def test_toplu_resim_bir_urun_isler(istemci, sahte, monkeypatch):
    monkeypatch.setattr(resim, "_indir",
                        lambda adres, azami=None: PNG if adres.startswith("https://upload.") else commons_yaniti(7))
    sahte.resimsiz = [URUN]
    giris_yap(istemci, "yonetici")
    yanit = istemci.post("/yonetim/urunler/toplu-resim").get_json()
    assert yanit["basarili"] and yanit["kalan"] == 0
    assert istemci.post("/yonetim/urunler/toplu-resim", data={"atla": "10"}).get_json() == {"bitti": True}


def test_istek_siniri_beklenir(monkeypatch):
    yogun = b'{"error": {"code": "cirrussearch-too-busy-error"}}'
    cevaplar, beklenen = [resim.SinirHatasi(2), yogun, b'{"query": {}}'], []

    def indir(_):
        c = cevaplar.pop(0)
        if isinstance(c, Exception):
            raise c
        return c

    monkeypatch.setattr(resim, "_indir", indir)
    monkeypatch.setattr(time, "sleep", beklenen.append)
    assert resim._sabirla(resim._json, "x") == {"query": {}} and beklenen == [3, 5]
    cevaplar[:] = [resim.SinirHatasi(86400)]        # uzun sure beklenmez, kullaniciya soylenir
    with pytest.raises(resim.SinirHatasi):
        resim._sabirla(resim._json, "x")


@pytest.mark.parametrize("adres", ["http://127.0.0.1:9/a.png", "http://localhost:9/a.png", "file:///c:/x", "ftp://a/b", ""])
def test_yerel_ag_adreslerinden_resim_alinmaz(adres):
    with pytest.raises(resim.ResimHatasi):
        resim.adresten_indir(adres)


# ---------------------------------------------------------------- yardimcilar

@pytest.mark.parametrize("girdi,sonuc", [
    ("1.234", D("1234")), ("1.234,50", D("1234.50")), ("1234,5", D("1234.5")), ("1234.50", D("1234.50")),
    ("12.345.678,90", D("12345678.90")), ("0,99", D("0.99")), ("", D("0")), (None, D("0")), ("  50 ", D("50")),
    ("nan", None), ("inf", None), ("1e5", None), ("-5", None), ("1.23.4", None), ("1,234,5", None), ("abc", None),
    ("999999999", None)])
def test_ondalik(girdi, sonuc):
    assert ortak.ondalik(girdi) == sonuc


def test_para_bicimi():
    assert uygulama.para_bicimi(D("1234.5")) == "R$ 1.234,50"
    assert uygulama.para_bicimi(None) == "R$ 0,00"


def test_hata_mesaji_ayiklanir():
    class SahteHata(Exception):
        pass

    hata = SahteHata("42000", "[Microsoft][ODBC Driver 18 for SQL Server][SQL Server]Yetersiz stok. "
                              "UrunID: 5, mevcut: 2, istenen: 4 (50001) (SQLExecDirectW)")
    assert veri._hata_mesaji(hata) == "Yetersiz stok. UrunID: 5, mevcut: 2, istenen: 4"
