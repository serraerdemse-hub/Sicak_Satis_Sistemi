"""Veritabani erisim katmani.

Uygulamanin SQL Server ile konustugu tek yer burasidir. Is kurallari
(stok kontrolu, transaction, borc kontrolu) veritabanindaki stored
procedure'lerde oldugu icin buradaki fonksiyonlar cogunlukla procedure
cagirir ve sonucu sozluk (dict) listesi olarak dondurur.
"""

import json
import os
import re
from contextlib import contextmanager

import pyodbc

# Baglanti metni .env dosyasindan veya ortam degiskeninden okunur.
# TrustServerCertificate=yes yalnizca kendi bilgisayarindaki gelistirme
# sunucusu icindir (ODBC Driver 18 varsayilan olarak sertifika dogrular).
VARSAYILAN_BAGLANTI = (
    "DRIVER={ODBC Driver 18 for SQL Server};"
    "SERVER=localhost;"
    "DATABASE=SicakSatisDB;"
    "Trusted_Connection=yes;"
    "TrustServerCertificate=yes;"
)


class VeriHatasi(Exception):
    """Veritabanindan gelen ve kullaniciya gosterilebilecek hata."""


def _baglanti_metni():
    return os.environ.get("SICAKSATIS_DB", VARSAYILAN_BAGLANTI)


def _hata_mesaji(hata):
    """pyodbc hata metninden SQL Server'in asil mesajini ayiklar.

    Ornek: "[Microsoft][ODBC Driver 18 for SQL Server][SQL Server]Yetersiz stok. (50001) (SQLExecDirectW)"
    """
    metin = str(hata.args[1]) if len(hata.args) > 1 else str(hata)
    eslesme = re.search(r"\[SQL Server\](.*?)\s*\(\d+\)\s*\(SQL", metin, re.S)
    if eslesme:
        return eslesme.group(1).strip()
    return metin


@contextmanager
def _islem():
    """Tek bir transaction acar; hata olursa geri alir, yoksa kaydeder."""
    baglanti = pyodbc.connect(_baglanti_metni(), autocommit=False)
    try:
        imlec = baglanti.cursor()
        yield imlec
        baglanti.commit()
    except pyodbc.Error as hata:
        baglanti.rollback()
        raise VeriHatasi(_hata_mesaji(hata)) from hata
    finally:
        baglanti.close()


def _satirlar(imlec):
    if imlec.description is None:
        return []
    sutunlar = [s[0] for s in imlec.description]
    return [dict(zip(sutunlar, satir)) for satir in imlec.fetchall()]


def sorgu(sql, *parametreler):
    with _islem() as imlec:
        imlec.execute("SET NOCOUNT ON; " + sql, parametreler)
        while imlec.description is None and imlec.nextset():
            pass
        return _satirlar(imlec)


def tek(sql, *parametreler):
    satirlar = sorgu(sql, *parametreler)
    return satirlar[0] if satirlar else None


def _cikti_degeri(imlec, sql, *parametreler):
    """OUTPUT parametreli bir procedure'u calistirip donen degeri okur.

    pyodbc OUTPUT parametresini dogrudan desteklemedigi icin sql metni
    'DECLARE @Sonuc ...; EXEC ... @Sonuc OUTPUT; SELECT @Sonuc;' seklinde yazilir.
    """
    imlec.execute("SET NOCOUNT ON; " + sql, parametreler)
    while imlec.description is None:
        if not imlec.nextset():
            return None
    satir = imlec.fetchone()
    return satir[0] if satir else None


# ---------------------------------------------------------------- kullanici

def giris(kullanici_adi, sifre):
    return tek("EXEC dbo.sp_KullaniciGiris @KullaniciAdi = ?, @Sifre = ?", kullanici_adi, sifre)


def temsilciler():
    return sorgu(
        """
        SELECT ST.SatisTemsilciID, K.AdSoyad, ST.Bolge, A.Plaka
        FROM dbo.SatisTemsilcileri AS ST
        JOIN dbo.Kullanicilar AS K ON K.KullaniciID = ST.KullaniciID
        LEFT JOIN dbo.Araclar AS A ON A.SatisTemsilciID = ST.SatisTemsilciID
        WHERE ST.AktifMi = 1
        ORDER BY K.AdSoyad
        """
    )


# ---------------------------------------------------------------- rota ve ziyaret

def gunluk_rota(temsilci_id, tarih):
    return sorgu("EXEC dbo.sp_GunlukRota @SatisTemsilciID = ?, @Tarih = ?", temsilci_id, tarih)


def rota_duragi(durak_id):
    return tek(
        """
        SELECT RD.RotaDurakID, RD.MusteriID, RD.SiraNo, R.RotaAdi, R.SatisTemsilciID
        FROM dbo.RotaDuraklari AS RD
        JOIN dbo.Rotalar AS R ON R.RotaID = RD.RotaID
        WHERE RD.RotaDurakID = ?
        """,
        durak_id,
    )


def ziyaret_ve_satis(temsilci_id, musteri_id, sonuc, notlar, durak_id,
                     kalemler, tahsilat_tutari, tahsilat_turu, kullanici_id):
    """Ziyareti kaydeder; kalem varsa ayni transaction'da satisi yapar.

    Satis basarisiz olursa (orn. yetersiz stok) ziyaret de kaydedilmez.
    Donus: (ziyaret_id, siparis_id veya None)
    """
    with _islem() as imlec:
        ziyaret_id = _cikti_degeri(
            imlec,
            """
            DECLARE @ZiyaretID INT;
            EXEC dbo.sp_ZiyaretKaydet @SatisTemsilciID = ?, @MusteriID = ?, @Sonuc = ?,
                 @Notlar = ?, @RotaDurakID = ?, @ZiyaretID = @ZiyaretID OUTPUT;
            SELECT @ZiyaretID;
            """,
            temsilci_id, musteri_id, "SatisYok" if kalemler else sonuc, notlar or None, durak_id,
        )
        siparis_id = None
        if kalemler:
            siparis_id = _cikti_degeri(
                imlec,
                """
                DECLARE @SiparisID INT;
                EXEC dbo.sp_SatisYapJson @ZiyaretID = ?, @KalemlerJson = ?, @TahsilatTutari = ?,
                     @TahsilatTuru = ?, @KullaniciID = ?, @SiparisID = @SiparisID OUTPUT;
                SELECT @SiparisID;
                """,
                ziyaret_id, json.dumps(kalemler), tahsilat_tutari, tahsilat_turu, kullanici_id,
            )
        return ziyaret_id, siparis_id


# ---------------------------------------------------------------- musteri

def musteriler(arama=None, sayfa=1, temsilci_id=None, sayfa_boyu=25):
    """Rotadaki musteriler (arama yoksa) veya tum musterilerde arama.

    Arama: musteri numarasi, sehir veya posta kodu basi.
    """
    arama = (arama or "").strip() or None
    kayit_atla = (max(sayfa, 1) - 1) * sayfa_boyu
    return sorgu(
        """
        DECLARE @Arama NVARCHAR(100) = ?, @TemsilciID INT = ?, @Atla INT = ?, @Boyut INT = ?;

        SELECT
            M.MusteriID, M.Sehir, M.Eyalet, M.PostaKodu,
            ISNULL(B.Bakiye, 0) AS Bakiye,
            RT.RotaAdi, RT.AdSoyad AS Temsilci
        FROM dbo.Musteriler AS M
        LEFT JOIN dbo.vw_MusteriBakiye AS B ON B.MusteriID = M.MusteriID
        OUTER APPLY
        (
            SELECT TOP 1 R.RotaAdi, R.SatisTemsilciID, K.AdSoyad
            FROM dbo.RotaDuraklari AS RD
            JOIN dbo.Rotalar AS R ON R.RotaID = RD.RotaID
            JOIN dbo.SatisTemsilcileri AS ST ON ST.SatisTemsilciID = R.SatisTemsilciID
            JOIN dbo.Kullanicilar AS K ON K.KullaniciID = ST.KullaniciID
            WHERE RD.MusteriID = M.MusteriID
        ) AS RT
        WHERE
            (
                (@Arama IS NULL AND RT.RotaAdi IS NOT NULL)
                OR CAST(M.MusteriID AS NVARCHAR(12)) = @Arama
                OR M.Sehir LIKE @Arama + N'%'
                OR M.PostaKodu LIKE @Arama + N'%'
            )
            AND (@TemsilciID IS NULL OR RT.SatisTemsilciID = @TemsilciID)
        ORDER BY CASE WHEN RT.RotaAdi IS NULL THEN 1 ELSE 0 END, RT.RotaAdi, M.MusteriID
        OFFSET @Atla ROWS FETCH NEXT @Boyut ROWS ONLY;
        """,
        arama, temsilci_id, kayit_atla, sayfa_boyu,
    )


def musteri(musteri_id):
    return tek(
        """
        SELECT M.MusteriID, M.OlistMusteriUniqueID, M.Sehir, M.Mahalle, M.Eyalet,
               M.PostaKodu, M.AktifMi, dbo.fn_MusteriBakiye(M.MusteriID) AS Bakiye
        FROM dbo.Musteriler AS M
        WHERE M.MusteriID = ?
        """,
        musteri_id,
    )


def musteri_siparisleri(musteri_id):
    return sorgu(
        """
        SELECT TOP 50 SiparisID, OlistSiparisID, SiparisKaynagi, SiparisTarihi, SiparisDurumu,
               UrunAdedi, SiparisToplami, TahsilatToplami
        FROM dbo.vw_SiparisOzeti
        WHERE MusteriID = ?
        ORDER BY SiparisTarihi DESC
        """,
        musteri_id,
    )


def musteri_ziyaretleri(musteri_id):
    return sorgu(
        """
        SELECT TOP 20 Z.ZiyaretID, Z.ZiyaretTarihi, Z.Sonuc, Z.Notlar, K.AdSoyad AS Temsilci
        FROM dbo.Ziyaretler AS Z
        JOIN dbo.SatisTemsilcileri AS ST ON ST.SatisTemsilciID = Z.SatisTemsilciID
        JOIN dbo.Kullanicilar AS K ON K.KullaniciID = ST.KullaniciID
        WHERE Z.MusteriID = ?
        ORDER BY Z.ZiyaretTarihi DESC
        """,
        musteri_id,
    )


def musteri_tahsilatlari(musteri_id):
    return sorgu(
        """
        SELECT TOP 20 TahsilatID, TahsilatTarihi, Tutar, TahsilatTuru, SiparisID, Aciklama
        FROM dbo.Tahsilatlar
        WHERE MusteriID = ?
        ORDER BY TahsilatTarihi DESC
        """,
        musteri_id,
    )


def siparis(siparis_id):
    return tek("SELECT * FROM dbo.vw_SiparisOzeti WHERE SiparisID = ?", siparis_id)


def siparis_kalemleri(siparis_id):
    return sorgu(
        """
        SELECT UrunID, UrunAdi, Kategori, Miktar, BirimFiyat, SatirTutari, KargoUcreti
        FROM dbo.vw_SatisDetay
        WHERE SiparisID = ?
        ORDER BY SiparisDetayID
        """,
        siparis_id,
    )


# ---------------------------------------------------------------- tahsilat ve talep

def tahsilat_yap(musteri_id, temsilci_id, tutar, tur, aciklama):
    with _islem() as imlec:
        return _cikti_degeri(
            imlec,
            """
            DECLARE @TahsilatID INT;
            EXEC dbo.sp_TahsilatYap @MusteriID = ?, @SatisTemsilciID = ?, @Tutar = ?,
                 @TahsilatTuru = ?, @Aciklama = ?, @TahsilatID = @TahsilatID OUTPUT;
            SELECT @TahsilatID;
            """,
            musteri_id, temsilci_id, tutar, tur, aciklama or None,
        )


def talep_olustur(musteri_id, tur, aciklama, temsilci_id):
    with _islem() as imlec:
        return _cikti_degeri(
            imlec,
            """
            DECLARE @TalepID INT;
            EXEC dbo.sp_TalepOlustur @MusteriID = ?, @TalepTuru = ?, @Aciklama = ?,
                 @SatisTemsilciID = ?, @TalepID = @TalepID OUTPUT;
            SELECT @TalepID;
            """,
            musteri_id, tur, aciklama, temsilci_id,
        )


def talep_durum_guncelle(talep_id, durum):
    with _islem() as imlec:
        imlec.execute("EXEC dbo.sp_TalepDurumGuncelle @TalepID = ?, @Durum = ?", talep_id, durum)


def talepler(durum=None, temsilci_id=None, musteri_id=None):
    return sorgu(
        """
        DECLARE @Durum VARCHAR(20) = ?, @TemsilciID INT = ?, @MusteriID INT = ?;

        SELECT TOP 200 T.TalepID, T.MusteriID, T.TalepTuru, T.Aciklama, T.Durum,
               T.OlusturmaTarihi, T.CozumTarihi, K.AdSoyad AS Temsilci
        FROM dbo.MusteriTalepleri AS T
        LEFT JOIN dbo.SatisTemsilcileri AS ST ON ST.SatisTemsilciID = T.SatisTemsilciID
        LEFT JOIN dbo.Kullanicilar AS K ON K.KullaniciID = ST.KullaniciID
        WHERE (@Durum IS NULL OR T.Durum = @Durum)
          AND (@TemsilciID IS NULL OR T.SatisTemsilciID = @TemsilciID)
          AND (@MusteriID IS NULL OR T.MusteriID = @MusteriID)
        ORDER BY T.OlusturmaTarihi DESC;
        """,
        durum, temsilci_id, musteri_id,
    )


# ---------------------------------------------------------------- stok

def arac_stok(temsilci_id):
    return sorgu(
        """
        SELECT AracID, Plaka, UrunID, UrunAdi, ListeFiyati, Miktar
        FROM dbo.vw_AracStok
        WHERE SatisTemsilciID = ?
        ORDER BY UrunAdi
        """,
        temsilci_id,
    )


def tum_arac_stoklari():
    return sorgu(
        """
        SELECT Plaka, TemsilciAdi, COUNT(*) AS UrunCesidi, SUM(Miktar) AS ToplamAdet,
               SUM(CASE WHEN Miktar < 10 THEN 1 ELSE 0 END) AS AzalanUrun
        FROM dbo.vw_AracStok
        GROUP BY AracID, Plaka, TemsilciAdi
        ORDER BY Plaka
        """
    )


def depo_stok():
    return sorgu(
        "SELECT DepoID, DepoAdi, UrunID, UrunAdi, ListeFiyati, Miktar FROM dbo.vw_DepoStok ORDER BY UrunAdi"
    )


def araclar():
    return sorgu(
        """
        SELECT A.AracID, A.Plaka, K.AdSoyad AS Temsilci
        FROM dbo.Araclar AS A
        LEFT JOIN dbo.SatisTemsilcileri AS ST ON ST.SatisTemsilciID = A.SatisTemsilciID
        LEFT JOIN dbo.Kullanicilar AS K ON K.KullaniciID = ST.KullaniciID
        WHERE A.AktifMi = 1
        ORDER BY A.Plaka
        """
    )


def araca_yukle(arac_id, urun_id, miktar, kullanici_id):
    with _islem() as imlec:
        imlec.execute(
            "EXEC dbo.sp_AracaStokYukle @AracID = ?, @UrunID = ?, @Miktar = ?, @KullaniciID = ?",
            arac_id, urun_id, miktar, kullanici_id,
        )


def depoya_giris(depo_id, urun_id, miktar, kullanici_id):
    with _islem() as imlec:
        imlec.execute(
            "EXEC dbo.sp_DepoyaStokGirisi @DepoID = ?, @UrunID = ?, @Miktar = ?, @KullaniciID = ?, "
            "@Aciklama = N'Uygulamadan stok girisi'",
            depo_id, urun_id, miktar, kullanici_id,
        )


# ---------------------------------------------------------------- raporlar

def temsilci_performans():
    return sorgu("SELECT * FROM dbo.vw_TemsilciPerformans ORDER BY SatisTutari DESC")


def gunluk_rapor(temsilci_id, tarih):
    """sp_GunlukTemsilciRaporu'nun 4 sonuc kumesini okur."""
    with _islem() as imlec:
        imlec.execute("EXEC dbo.sp_GunlukTemsilciRaporu @SatisTemsilciID = ?, @Tarih = ?", temsilci_id, tarih)
        kumeler = []
        while True:
            if imlec.description is not None:
                kumeler.append(_satirlar(imlec))
            if not imlec.nextset():
                break
    kumeler += [[]] * (4 - len(kumeler))
    return {
        "ziyaret": kumeler[0][0] if kumeler[0] else {},
        "satis": kumeler[1][0] if kumeler[1] else {},
        "tahsilat": kumeler[2],
        "azalan_stok": kumeler[3],
    }


def gunluk_ozet(tarih):
    """Yonetici paneli: verilen gunun tum temsilciler icin ozeti."""
    return tek(
        """
        DECLARE @Bas DATE = ?;
        DECLARE @Son DATE = DATEADD(DAY, 1, @Bas);

        SELECT
            (SELECT COUNT(*) FROM dbo.Ziyaretler
              WHERE ZiyaretTarihi >= @Bas AND ZiyaretTarihi < @Son)                     AS Ziyaret,
            (SELECT COUNT(*) FROM dbo.Siparisler
              WHERE SiparisKaynagi = 'Saha'
                AND SiparisTarihi >= @Bas AND SiparisTarihi < @Son)                     AS Satis,
            (SELECT ISNULL(SUM(UrunToplami), 0) FROM dbo.vw_SiparisOzeti
              WHERE SiparisKaynagi = 'Saha'
                AND SiparisTarihi >= @Bas AND SiparisTarihi < @Son)                     AS Ciro,
            (SELECT ISNULL(SUM(Tutar), 0) FROM dbo.Tahsilatlar
              WHERE TahsilatTarihi >= @Bas AND TahsilatTarihi < @Son)                   AS Tahsilat,
            (SELECT COUNT(*) FROM dbo.MusteriTalepleri
              WHERE Durum IN ('Acik', 'Inceleniyor'))                                   AS AcikTalep;
        """,
        tarih,
    )
