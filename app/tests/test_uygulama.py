"""Uygulama testleri.

Veritabani gerektirmez: veri katmanindaki fonksiyonlar sahte (fake) verilerle
degistirilir. Boylece her sayfanin acildigi, formlarin dogru islendigi ve yetki
kontrollerinin calistigi test edilir.

Calistirma (app klasorunde):  python -m pytest -q
"""

import os
import sys
from datetime import date, datetime
from decimal import Decimal

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app as uygulama  # noqa: E402
import veri  # noqa: E402

BUGUN = date.today()
SIMDI = datetime.now().replace(microsecond=0)

TEMSILCI = {"KullaniciID": 2, "KullaniciAdi": "temsilci1", "AdSoyad": "Elif Demir",
            "Rol": "SatisTemsilcisi", "SatisTemsilciID": 1}
YONETICI = {"KullaniciID": 1, "KullaniciAdi": "yonetici", "AdSoyad": "Proje Yoneticisi",
            "Rol": "Yonetici", "SatisTemsilciID": None}

STOK = [
    {"AracID": 1, "Plaka": "SIM-001", "UrunID": 10, "UrunAdi": "bed bath table #AAA111",
     "ListeFiyati": Decimal("25.50"), "Miktar": 40},
    {"AracID": 1, "Plaka": "SIM-001", "UrunID": 11, "UrunAdi": "health beauty #BBB222",
     "ListeFiyati": Decimal("99.90"), "Miktar": 3},
]


class SahteVeri:
    """Gercek veri katmaninin yerine gecer; cagrilari kaydeder."""

    def __init__(self):
        self.cagrilar = []
        self.satis_hatasi = None

    def giris(self, kullanici_adi, sifre):
        if sifre != "Demo123!":
            return None
        return {"temsilci1": TEMSILCI, "yonetici": YONETICI}.get(kullanici_adi)

    def temsilciler(self):
        return [{"SatisTemsilciID": 1, "AdSoyad": "Elif Demir", "Bolge": "Bolge 1", "Plaka": "SIM-001"},
                {"SatisTemsilciID": 2, "AdSoyad": "Mert Kaya", "Bolge": "Bolge 2", "Plaka": "SIM-002"}]

    def gunluk_rota(self, temsilci_id, tarih):
        return [
            {"RotaID": 1, "RotaAdi": "Bolge 1 - Persembe", "RotaDurakID": 5, "SiraNo": 1, "MusteriID": 100,
             "Sehir": "sao paulo", "Mahalle": None, "PostaKodu": "01001", "Bakiye": Decimal("0"),
             "ZiyaretID": 900, "ZiyaretSonucu": "SatisYapildi", "ZiyaretTarihi": SIMDI},
            {"RotaID": 1, "RotaAdi": "Bolge 1 - Persembe", "RotaDurakID": 6, "SiraNo": 2, "MusteriID": 101,
             "Sehir": "sao paulo", "Mahalle": None, "PostaKodu": "01002", "Bakiye": Decimal("120.40"),
             "ZiyaretID": None, "ZiyaretSonucu": None, "ZiyaretTarihi": None},
        ]

    def gunluk_ozet(self, tarih):
        return {"Ziyaret": 40, "Satis": 22, "Ciro": Decimal("5120.30"), "Tahsilat": Decimal("4100"), "AcikTalep": 3}

    def rota_duragi(self, durak_id):
        if durak_id not in (5, 6):
            return None
        return {"RotaDurakID": durak_id, "MusteriID": 100 if durak_id == 5 else 101, "SiraNo": 1,
                "RotaAdi": "Bolge 1", "SatisTemsilciID": 1}

    def musteri(self, musteri_id):
        if musteri_id not in (100, 101):
            return None
        return {"MusteriID": musteri_id, "OlistMusteriUniqueID": "abc123", "Sehir": "sao paulo",
                "Mahalle": None, "Eyalet": "SP", "PostaKodu": "01002", "AktifMi": True,
                "Bakiye": Decimal("120.40") if musteri_id == 101 else Decimal("0")}

    def arac_stok(self, temsilci_id):
        return STOK

    def ziyaret_ve_satis(self, **kw):
        self.cagrilar.append(("ziyaret_ve_satis", kw))
        if self.satis_hatasi:
            raise veri.VeriHatasi(self.satis_hatasi)
        return 901, (555 if kw["kalemler"] else None)

    def musteriler(self, arama=None, sayfa=1, temsilci_id=None, sayfa_boyu=25):
        self.cagrilar.append(("musteriler", arama, sayfa, temsilci_id))
        return [{"MusteriID": 101, "Sehir": "sao paulo", "Eyalet": "SP", "PostaKodu": "01002",
                 "Bakiye": Decimal("120.40"), "RotaAdi": "Bolge 1 - Persembe", "Temsilci": "Elif Demir"}]

    def musteri_siparisleri(self, musteri_id):
        return [{"SiparisID": 555, "OlistSiparisID": None, "SiparisKaynagi": "Saha", "SiparisTarihi": SIMDI,
                 "SiparisDurumu": "delivered", "UrunAdedi": 3, "SiparisToplami": Decimal("76.50"),
                 "TahsilatToplami": Decimal("50")},
                {"SiparisID": 7, "OlistSiparisID": "x", "SiparisKaynagi": "Olist", "SiparisTarihi": SIMDI,
                 "SiparisDurumu": "shipped", "UrunAdedi": 1, "SiparisToplami": Decimal("30"),
                 "TahsilatToplami": Decimal("0")}]

    def musteri_ziyaretleri(self, musteri_id):
        return [{"ZiyaretID": 900, "ZiyaretTarihi": SIMDI, "Sonuc": "Kapali", "Notlar": None, "Temsilci": "Elif Demir"}]

    def musteri_tahsilatlari(self, musteri_id):
        return [{"TahsilatID": 1, "TahsilatTarihi": SIMDI, "Tutar": Decimal("50"), "TahsilatTuru": "Nakit",
                 "SiparisID": 555, "Aciklama": None}]

    def talepler(self, durum=None, temsilci_id=None, musteri_id=None):
        self.cagrilar.append(("talepler", durum, temsilci_id, musteri_id))
        return [{"TalepID": 3, "MusteriID": 101, "TalepTuru": "Sikayet", "Aciklama": "Koli hasarli",
                 "Durum": "Acik", "OlusturmaTarihi": SIMDI, "CozumTarihi": None, "Temsilci": "Elif Demir"}]

    def siparis(self, siparis_id):
        if siparis_id != 555:
            return None
        return {"SiparisID": 555, "SiparisKaynagi": "Saha", "SiparisTarihi": SIMDI, "SiparisDurumu": "delivered",
                "MusteriID": 101, "SiparisToplami": Decimal("76.50"), "TahsilatToplami": Decimal("50"),
                "OdemeToplami": Decimal("0")}

    def siparis_kalemleri(self, siparis_id):
        return [{"UrunID": 10, "UrunAdi": "bed bath table #AAA111", "Kategori": "bed_bath_table", "Miktar": 3,
                 "BirimFiyat": Decimal("25.50"), "SatirTutari": Decimal("76.50"), "KargoUcreti": Decimal("0")}]

    def tahsilat_yap(self, *args):
        self.cagrilar.append(("tahsilat_yap", args))
        if args[2] > Decimal("120.40"):
            raise veri.VeriHatasi("Tahsilat tutari musterinin borcundan buyuk olamaz. Guncel borc: 120.40")
        return 77

    def talep_olustur(self, *args):
        self.cagrilar.append(("talep_olustur", args))
        return 9

    def talep_durum_guncelle(self, talep_id, durum):
        self.cagrilar.append(("talep_durum_guncelle", talep_id, durum))

    def tum_arac_stoklari(self):
        return [{"Plaka": "SIM-001", "TemsilciAdi": "Elif Demir", "UrunCesidi": 60, "ToplamAdet": 1800, "AzalanUrun": 2}]

    def depo_stok(self):
        return [{"DepoID": 1, "DepoAdi": "Ana Depo", "UrunID": 10, "UrunAdi": "bed bath table #AAA111",
                 "ListeFiyati": Decimal("25.50"), "Miktar": 760}]

    def araclar(self):
        return [{"AracID": 1, "Plaka": "SIM-001", "Temsilci": "Elif Demir"}]

    def araca_yukle(self, *args):
        self.cagrilar.append(("araca_yukle", args))
        if args[2] > 760:
            raise veri.VeriHatasi("Yetersiz stok. UrunID: 10, mevcut: 760, istenen: 1000")

    def depoya_giris(self, *args):
        self.cagrilar.append(("depoya_giris", args))

    def temsilci_performans(self):
        return [{"SatisTemsilciID": 1, "AdSoyad": "Elif Demir", "Bolge": "Bolge 1", "ZiyaretSonucu": None,
                 "ZiyaretSayisi": 240, "SatisliZiyaret": 140, "DonusumOrani": Decimal("58.33"),
                 "SatisSayisi": 140, "SatisTutari": Decimal("22000"), "TahsilatTutari": Decimal("19000"),
                 "OrtalamaSepet": Decimal("157.14")}]

    def gunluk_rapor(self, temsilci_id, tarih):
        return {"ziyaret": {"ToplamZiyaret": 12, "SatisYapilan": 7, "SatisYok": 3, "MusteriYok": 1, "Kapali": 1},
                "satis": {"SatisSayisi": 7, "SatilanAdet": 40, "SatisTutari": Decimal("1500.25")},
                "tahsilat": [{"TahsilatTuru": "Nakit", "Adet": 4, "Tutar": Decimal("800")},
                             {"TahsilatTuru": "KrediKarti", "Adet": 2, "Tutar": Decimal("400.10")}],
                "azalan_stok": [{"UrunID": 11, "UrunAdi": "health beauty #BBB222", "Miktar": 3}]}


@pytest.fixture
def sahte(monkeypatch):
    s = SahteVeri()
    for ad in [a for a in dir(s) if not a.startswith("_") and callable(getattr(s, a))]:
        if hasattr(veri, ad):
            monkeypatch.setattr(veri, ad, getattr(s, ad))
    return s


@pytest.fixture
def istemci(sahte):
    uygulama.app.config.update(TESTING=True)
    with uygulama.app.test_client() as c:
        yield c


def giris_yap(istemci, kim="temsilci1"):
    return istemci.post("/giris", data={"kullanici_adi": kim, "sifre": "Demo123!"})


# ---------------------------------------------------------------- giris ve yetki

def test_giris_yapmadan_panel_girise_yonlendirir(istemci):
    yanit = istemci.get("/panel")
    assert yanit.status_code == 302 and "/giris" in yanit.headers["Location"]


def test_yanlis_sifre_reddedilir(istemci):
    yanit = istemci.post("/giris", data={"kullanici_adi": "temsilci1", "sifre": "yanlis"})
    assert yanit.status_code == 401
    assert "hatalı" in yanit.get_data(as_text=True)


def test_giris_ve_cikis(istemci):
    assert giris_yap(istemci).status_code == 302
    assert istemci.get("/panel").status_code == 200
    istemci.get("/cikis")
    assert istemci.get("/panel").status_code == 302


def test_temsilci_yonetici_islemi_yapamaz(istemci):
    giris_yap(istemci)
    assert istemci.post("/stok/yukle", data={"arac": 1, "urun": 10, "miktar": 5}).status_code == 403
    assert istemci.post("/talepler/3/durum", data={"durum": "Cozuldu"}).status_code == 403


def test_yonetici_ziyaret_kaydedemez(istemci, sahte):
    giris_yap(istemci, "yonetici")
    yanit = istemci.get("/ziyaret?durak=6")
    assert yanit.status_code == 302
    assert not [c for c in sahte.cagrilar if c[0] == "ziyaret_ve_satis"]


def test_dis_adrese_yonlendirme_yapilmaz(istemci):
    yanit = istemci.post("/giris?sonra=//kotu.site", data={"kullanici_adi": "temsilci1", "sifre": "Demo123!"})
    assert yanit.headers["Location"].endswith("/panel")


# ---------------------------------------------------------------- sayfalar

@pytest.mark.parametrize("kim", ["temsilci1", "yonetici"])
@pytest.mark.parametrize("adres", ["/panel", "/panel?tarih=2026-12-01", "/musteriler", "/musteriler?q=sao&sayfa=2",
                                   "/musteri/101", "/siparis/555", "/stok", "/raporlar", "/talepler",
                                   "/talepler?durum=Acik"])
def test_sayfalar_acilir(istemci, kim, adres):
    giris_yap(istemci, kim)
    yanit = istemci.get(adres)
    assert yanit.status_code == 200, adres
    assert "Bir sorun oluştu" not in yanit.get_data(as_text=True)


def test_panel_rota_ve_borc_gosterir(istemci):
    giris_yap(istemci)
    sayfa = istemci.get("/panel").get_data(as_text=True)
    assert "Müşteri #101" in sayfa and "R$ 120,40" in sayfa and "Ziyaret et" in sayfa


def test_yonetici_paneli_ozet_kartlari(istemci):
    giris_yap(istemci, "yonetici")
    sayfa = istemci.get("/panel?temsilci=2").get_data(as_text=True)
    assert "R$ 5.120,30" in sayfa and "Mert Kaya" in sayfa


def test_olmayan_kayit_404(istemci):
    giris_yap(istemci)
    assert istemci.get("/musteri/999").status_code == 404
    assert istemci.get("/siparis/1").status_code == 404
    assert istemci.get("/ziyaret?durak=999").status_code == 404


def test_temsilci_musteri_listesi_kendi_rotasiyla_sinirli(istemci, sahte):
    giris_yap(istemci)
    istemci.get("/musteriler?q=0100")
    assert ("musteriler", "0100", 1, 1) in sahte.cagrilar


# ---------------------------------------------------------------- ziyaret ve satis

def test_ziyaret_formu_arac_stogunu_gosterir(istemci):
    giris_yap(istemci)
    sayfa = istemci.get("/ziyaret?durak=6").get_data(as_text=True)
    assert "bed bath table #AAA111" in sayfa and 'name="adet_10"' in sayfa


def test_satis_kaydedilir(istemci, sahte):
    giris_yap(istemci)
    yanit = istemci.post("/ziyaret?durak=6", data={
        "musteri": 101, "durak": 6, "adet_10": "3", "adet_11": "", "sonuc": "SatisYapildi",
        "tahsilat_tutari": "50,00", "tahsilat_turu": "Nakit", "notlar": "ilk satis"})
    assert yanit.status_code == 302 and yanit.headers["Location"].endswith("/siparis/555")
    _, kw = [c for c in sahte.cagrilar if c[0] == "ziyaret_ve_satis"][0]
    assert kw["kalemler"] == [{"UrunID": 10, "Miktar": 3}]
    assert kw["tahsilat_tutari"] == Decimal("50.00") and kw["tahsilat_turu"] == "Nakit"
    assert kw["durak_id"] == 6 and kw["musteri_id"] == 101 and kw["kullanici_id"] == 2


def test_satissiz_ziyaret_kaydedilir(istemci, sahte):
    giris_yap(istemci)
    yanit = istemci.post("/ziyaret?durak=6", data={"musteri": 101, "durak": 6, "sonuc": "Kapali",
                                                     "tahsilat_tutari": "100", "tahsilat_turu": "Nakit"})
    assert yanit.headers["Location"].endswith("/panel")
    _, kw = [c for c in sahte.cagrilar if c[0] == "ziyaret_ve_satis"][0]
    assert kw["kalemler"] == [] and kw["sonuc"] == "Kapali"
    assert kw["tahsilat_tutari"] == 0 and kw["tahsilat_turu"] is None


def test_satis_secilip_urun_girilmezse_reddedilir(istemci, sahte):
    giris_yap(istemci)
    istemci.post("/ziyaret?durak=6", data={"musteri": 101, "sonuc": "SatisYapildi"})
    assert not [c for c in sahte.cagrilar if c[0] == "ziyaret_ve_satis"]


def test_arac_disi_urun_satilamaz(istemci, sahte):
    giris_yap(istemci)
    istemci.post("/ziyaret?durak=6", data={"musteri": 101, "adet_10": "1", "adet_999": "5", "sonuc": "SatisYapildi"})
    _, kw = [c for c in sahte.cagrilar if c[0] == "ziyaret_ve_satis"][0]
    assert kw["kalemler"] == [{"UrunID": 10, "Miktar": 1}]


def test_tahsilat_turu_secilmezse_reddedilir(istemci, sahte):
    giris_yap(istemci)
    istemci.post("/ziyaret?durak=6", data={"musteri": 101, "adet_10": "1", "sonuc": "SatisYapildi",
                                          "tahsilat_tutari": "10"})
    assert not [c for c in sahte.cagrilar if c[0] == "ziyaret_ve_satis"]


def test_veritabani_hatasi_kullaniciya_gosterilir(istemci, sahte):
    sahte.satis_hatasi = "Yetersiz stok. UrunID: 11, mevcut: 3, istenen: 5"
    giris_yap(istemci)
    yanit = istemci.post("/ziyaret?durak=6", data={"musteri": 101, "durak": 6, "adet_11": "5",
                                                     "sonuc": "SatisYapildi"}, follow_redirects=True)
    assert "Yetersiz stok" in yanit.get_data(as_text=True)


# ---------------------------------------------------------------- tahsilat, talep, stok

def test_tahsilat_ve_borctan_fazla_tahsilat(istemci, sahte):
    giris_yap(istemci)
    yanit = istemci.post("/musteri/101/tahsilat", data={"tutar": "100,40", "tur": "Havale"}, follow_redirects=True)
    assert "R$ 100,40 tahsil edildi" in yanit.get_data(as_text=True)
    yanit = istemci.post("/musteri/101/tahsilat", data={"tutar": "500", "tur": "Nakit"}, follow_redirects=True)
    assert "borcundan buyuk" in yanit.get_data(as_text=True)


def test_gecersiz_tahsilat_tutari(istemci, sahte):
    giris_yap(istemci)
    istemci.post("/musteri/101/tahsilat", data={"tutar": "abc", "tur": "Nakit"})
    istemci.post("/musteri/101/tahsilat", data={"tutar": "-5", "tur": "Nakit"})
    assert not [c for c in sahte.cagrilar if c[0] == "tahsilat_yap"]


def test_talep_eklenir(istemci, sahte):
    giris_yap(istemci)
    istemci.post("/musteri/101/talep", data={"tur": "Sikayet", "aciklama": "Koli ezik geldi"})
    assert ("talep_olustur", (101, "Sikayet", "Koli ezik geldi", 1)) in sahte.cagrilar


def test_yonetici_talep_durumu_gunceller(istemci, sahte):
    giris_yap(istemci, "yonetici")
    istemci.post("/talepler/3/durum", data={"durum": "Cozuldu"})
    assert ("talep_durum_guncelle", 3, "Cozuldu") in sahte.cagrilar


def test_yonetici_araca_yukler_ve_yetersiz_stok_hatasi(istemci, sahte):
    giris_yap(istemci, "yonetici")
    yanit = istemci.post("/stok/yukle", data={"arac": 1, "urun": 10, "miktar": 20}, follow_redirects=True)
    assert "Araca yükleme yapıldı" in yanit.get_data(as_text=True)
    yanit = istemci.post("/stok/yukle", data={"arac": 1, "urun": 10, "miktar": 1000}, follow_redirects=True)
    assert "Yetersiz stok" in yanit.get_data(as_text=True)


# ---------------------------------------------------------------- yardimcilar

def test_para_bicimi():
    assert uygulama.para_bicimi(Decimal("1234.5")) == "R$ 1.234,50"
    assert uygulama.para_bicimi(None) == "R$ 0,00"


def test_hata_mesaji_ayiklanir():
    class SahteHata(Exception):
        pass

    hata = SahteHata("42000", "[Microsoft][ODBC Driver 18 for SQL Server][SQL Server]Yetersiz stok. "
                              "UrunID: 5, mevcut: 2, istenen: 4 (50001) (SQLExecDirectW)")
    assert veri._hata_mesaji(hata) == "Yetersiz stok. UrunID: 5, mevcut: 2, istenen: 4"
