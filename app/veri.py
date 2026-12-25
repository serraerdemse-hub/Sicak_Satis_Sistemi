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
    try:
        baglanti = pyodbc.connect(_baglanti_metni(), autocommit=False)
    except pyodbc.Error as hata:
        raise VeriHatasi(_hata_mesaji(hata)) from hata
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


def calistir(sql, *parametreler):
    with _islem() as imlec:
        imlec.execute("SET NOCOUNT ON; " + sql, parametreler)
        while imlec.nextset():   # sonraki adimlarda olusan hatalar da yakalansin
            pass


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
    sonuc = tek("EXEC dbo.sp_KullaniciGiris @KullaniciAdi = ?, @Sifre = ?", kullanici_adi, sifre)
    if sonuc:
        calistir("UPDATE dbo.Kullanicilar SET SonGirisTarihi = SYSDATETIME() WHERE KullaniciID = ?",
                 sonuc["KullaniciID"])
    return sonuc


def kullanici_aktif_mi(kullanici_id):
    return tek("SELECT 1 AS Var FROM dbo.Kullanicilar WHERE KullaniciID = ? AND AktifMi = 1",
               kullanici_id) is not None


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


def durak_bugun_ziyaret_edildi_mi(durak_id):
    """Ayni duragin ayni gun ikinci kez kaydedilmesini (cift tiklama vb.) onlemek icin."""
    return tek(
        """
        SELECT TOP 1 ZiyaretID FROM dbo.Ziyaretler
        WHERE RotaDurakID = ? AND ZiyaretTarihi >= CAST(SYSDATETIME() AS DATE)
        """,
        durak_id,
    ) is not None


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

def musteriler(arama=None, sayfa=1, temsilci_id=None, sayfa_boyu=25, borclu=False):
    """Rotadaki musteriler (arama yoksa) veya tum musterilerde arama.

    Arama: ad soyad, telefon, musteri numarasi, sehir veya posta kodu basi.
    """
    arama = (arama or "").strip() or None
    kayit_atla = (max(sayfa, 1) - 1) * sayfa_boyu
    return sorgu(
        """
        DECLARE @Arama NVARCHAR(100) = ?, @TemsilciID INT = ?, @Atla INT = ?, @Boyut INT = ?, @Borclu BIT = ?;

        SELECT
            M.MusteriID, M.AdSoyad, M.Telefon, M.Sehir, M.Eyalet, M.PostaKodu,
            ISNULL(B.Bakiye, 0) AS Bakiye, B.SonSatisTarihi,
            RT.RotaAdi, RT.AdSoyad AS Temsilci,
            COUNT(*) OVER () AS Toplam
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
              AND (@TemsilciID IS NULL OR R.SatisTemsilciID = @TemsilciID)
            ORDER BY R.RotaID
        ) AS RT
        WHERE
            (
                (@Arama IS NULL AND RT.RotaAdi IS NOT NULL)
                OR CAST(M.MusteriID AS NVARCHAR(12)) = REPLACE(@Arama, N'#', N'')
                OR M.AdSoyad LIKE N'%' + @Arama + N'%'
                OR M.Telefon LIKE N'%' + @Arama + N'%'
                OR M.Sehir LIKE @Arama + N'%'
                OR M.PostaKodu LIKE @Arama + N'%'
            )
            AND (@TemsilciID IS NULL OR RT.SatisTemsilciID IS NOT NULL)
            AND (@Borclu = 0 OR B.Bakiye > 0)
        ORDER BY CASE WHEN @Borclu = 1 THEN B.Bakiye END DESC,
                 CASE WHEN RT.RotaAdi IS NULL THEN 1 ELSE 0 END, RT.RotaAdi, M.MusteriID
        OFFSET @Atla ROWS FETCH NEXT @Boyut ROWS ONLY;
        """,
        arama, temsilci_id, kayit_atla, sayfa_boyu, borclu,
    )


def musteri(musteri_id):
    return tek(
        """
        SELECT M.MusteriID, M.AdSoyad, M.Telefon, M.OlistMusteriUniqueID, M.Sehir, M.Mahalle, M.Eyalet,
               M.PostaKodu, M.AktifMi, dbo.fn_MusteriBakiye(M.MusteriID) AS Bakiye,
               RT.RotaAdi, RT.Temsilci, RT.KullaniciID AS TemsilciKullaniciID, RT.Plaka
        FROM dbo.Musteriler AS M
        OUTER APPLY
        (
            SELECT TOP 1 R.RotaAdi, K.AdSoyad AS Temsilci, K.KullaniciID, A.Plaka
            FROM dbo.RotaDuraklari AS RD
            JOIN dbo.Rotalar AS R ON R.RotaID = RD.RotaID
            JOIN dbo.SatisTemsilcileri AS ST ON ST.SatisTemsilciID = R.SatisTemsilciID
            JOIN dbo.Kullanicilar AS K ON K.KullaniciID = ST.KullaniciID
            LEFT JOIN dbo.Araclar AS A ON A.SatisTemsilciID = ST.SatisTemsilciID
            WHERE RD.MusteriID = M.MusteriID
            ORDER BY R.RotaID
        ) AS RT
        WHERE M.MusteriID = ?
        """,
        musteri_id,
    )


def temsilcinin_musterisi_mi(temsilci_id, musteri_id):
    """Musteri temsilcinin rotasindaysa veya temsilci ona daha once ugradiysa dogru."""
    return tek(
        """
        DECLARE @TemsilciID INT = ?, @MusteriID INT = ?;
        SELECT 1 AS Var
        WHERE EXISTS (SELECT 1 FROM dbo.RotaDuraklari AS RD
                      JOIN dbo.Rotalar AS R ON R.RotaID = RD.RotaID
                      WHERE RD.MusteriID = @MusteriID AND R.SatisTemsilciID = @TemsilciID)
           OR EXISTS (SELECT 1 FROM dbo.Ziyaretler
                      WHERE MusteriID = @MusteriID AND SatisTemsilciID = @TemsilciID);
        """,
        temsilci_id, musteri_id,
    ) is not None


def musteri_guncelle(musteri_id, ad_soyad, telefon, sehir, mahalle, posta_kodu, aktif):
    calistir(
        """
        UPDATE dbo.Musteriler
        SET AdSoyad = ?, Telefon = ?, Sehir = ?, Mahalle = ?, PostaKodu = ?, AktifMi = ?
        WHERE MusteriID = ?
        """,
        ad_soyad, telefon, sehir, mahalle, posta_kodu, aktif, musteri_id,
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
    return tek(
        """
        SELECT O.*, M.AdSoyad AS MusteriAdi, M.Telefon AS MusteriTelefon, M.PostaKodu,
               K.AdSoyad AS Temsilci, A.Plaka
        FROM dbo.vw_SiparisOzeti AS O
        JOIN dbo.Musteriler AS M ON M.MusteriID = O.MusteriID
        LEFT JOIN dbo.SatisTemsilcileri AS ST ON ST.SatisTemsilciID = O.SatisTemsilciID
        LEFT JOIN dbo.Kullanicilar AS K ON K.KullaniciID = ST.KullaniciID
        OUTER APPLY (SELECT TOP 1 AR.Plaka FROM dbo.StokHareketleri AS SH
                     JOIN dbo.Araclar AS AR ON AR.AracID = SH.AracID
                     WHERE SH.SiparisID = O.SiparisID) AS A
        WHERE O.SiparisID = ?
        """,
        siparis_id,
    )


def siparis_kalemleri(siparis_id):
    return sorgu(
        """
        SELECT D.UrunID, D.UrunAdi, D.Kategori, D.Miktar, D.BirimFiyat, D.SatirTutari, D.KargoUcreti,
               U.ResimDosyasi
        FROM dbo.vw_SatisDetay AS D
        JOIN dbo.Urunler AS U ON U.UrunID = D.UrunID
        WHERE D.SiparisID = ?
        ORDER BY D.SiparisDetayID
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


def talep_durum_guncelle(talep_id, durum, yonetici_notu):
    """Durum ve yonetici notu tek transaction'da kaydedilir (bos not, notu siler)."""
    with _islem() as imlec:
        imlec.execute("EXEC dbo.sp_TalepDurumGuncelle @TalepID = ?, @Durum = ?", talep_id, durum)
        imlec.execute("UPDATE dbo.MusteriTalepleri SET YoneticiNotu = ? WHERE TalepID = ?",
                      yonetici_notu, talep_id)


_TALEP_SORGUSU = """
        SELECT TOP 200 T.TalepID, T.MusteriID, T.TalepTuru, T.Aciklama, T.Durum, T.YoneticiNotu,
               T.OlusturmaTarihi, T.GuncellemeTarihi, T.CozumTarihi, T.SatisTemsilciID,
               M.AdSoyad AS MusteriAdi, M.Telefon AS MusteriTelefon, M.Sehir, M.PostaKodu,
               K.AdSoyad AS Temsilci, K.KullaniciID AS TemsilciKullaniciID, A.Plaka
        FROM dbo.MusteriTalepleri AS T
        JOIN dbo.Musteriler AS M ON M.MusteriID = T.MusteriID
        LEFT JOIN dbo.SatisTemsilcileri AS ST ON ST.SatisTemsilciID = T.SatisTemsilciID
        LEFT JOIN dbo.Kullanicilar AS K ON K.KullaniciID = ST.KullaniciID
        LEFT JOIN dbo.Araclar AS A ON A.SatisTemsilciID = ST.SatisTemsilciID
"""


def talepler(durum=None, temsilci_id=None, musteri_id=None, arama=None):
    return sorgu(
        "DECLARE @Durum VARCHAR(20) = ?, @TemsilciID INT = ?, @MusteriID INT = ?, @Arama NVARCHAR(100) = ?;"
        + _TALEP_SORGUSU +
        """
        WHERE (@Durum IS NULL OR T.Durum = @Durum)
          AND (@TemsilciID IS NULL OR T.SatisTemsilciID = @TemsilciID)
          AND (@MusteriID IS NULL OR T.MusteriID = @MusteriID)
          AND (@Arama IS NULL OR M.AdSoyad LIKE N'%' + @Arama + N'%' OR T.Aciklama LIKE N'%' + @Arama + N'%')
        ORDER BY T.OlusturmaTarihi DESC;
        """,
        durum, temsilci_id, musteri_id, arama or None,
    )


def talep(talep_id):
    return tek(_TALEP_SORGUSU + " WHERE T.TalepID = ?", talep_id)


def talep_sayilari():
    return {s["Durum"]: s["Adet"] for s in
            sorgu("SELECT Durum, COUNT(*) AS Adet FROM dbo.MusteriTalepleri GROUP BY Durum")}


# ---------------------------------------------------------------- stok

_URUN_SUTUNLARI = """U.UrunID, U.UrunAdi, U.ListeFiyati, U.ResimDosyasi, U.AktifMi,
               ISNULL(KT.KategoriAdiIngilizce, KT.KategoriAdi) AS Kategori"""


def arac_stok(temsilci_id=None, arac_id=None):
    """Temsilcinin aracindaki veya verilen aractaki stok."""
    return sorgu(
        f"""
        DECLARE @TemsilciID INT = ?, @AracID INT = ?;
        SELECT A.AracID, A.Plaka, S.Miktar, {_URUN_SUTUNLARI}
        FROM dbo.Araclar AS A
        JOIN dbo.Stoklar AS S ON S.AracID = A.AracID
        JOIN dbo.Urunler AS U ON U.UrunID = S.UrunID
        LEFT JOIN dbo.Kategoriler AS KT ON KT.KategoriID = U.KategoriID
        WHERE A.SatisTemsilciID = @TemsilciID OR A.AracID = @AracID
        ORDER BY CASE WHEN S.Miktar = 0 THEN 1 ELSE 0 END, Kategori, U.UrunAdi
        """,
        temsilci_id, arac_id,
    )


def depo_stok():
    return sorgu(
        f"""
        SELECT D.DepoID, D.DepoAdi, S.Miktar, {_URUN_SUTUNLARI}
        FROM dbo.Stoklar AS S
        JOIN dbo.Depolar AS D ON D.DepoID = S.DepoID
        JOIN dbo.Urunler AS U ON U.UrunID = S.UrunID
        LEFT JOIN dbo.Kategoriler AS KT ON KT.KategoriID = U.KategoriID
        ORDER BY Kategori, U.UrunAdi
        """
    )


def depolar():
    return sorgu("SELECT DepoID, DepoAdi, Sehir FROM dbo.Depolar WHERE AktifMi = 1 ORDER BY DepoAdi")


def araclar(arac_id=None):
    """Araclar, kullanan temsilci ve stok ozeti (kullanim disi araclar dahil)."""
    return sorgu(
        """
        DECLARE @AracID INT = ?;
        SELECT A.AracID, A.Plaka, A.Marka, A.Model, A.ModelYili, A.AktifMi, A.BagliDepoID, D.DepoAdi,
               A.SatisTemsilciID, K.KullaniciID, K.AdSoyad AS Temsilci, ST.Telefon, ST.Bolge,
               ISNULL(S.UrunCesidi, 0) AS UrunCesidi, ISNULL(S.ToplamAdet, 0) AS ToplamAdet,
               ISNULL(S.AzalanUrun, 0) AS AzalanUrun, ISNULL(S.StokDegeri, 0) AS StokDegeri
        FROM dbo.Araclar AS A
        JOIN dbo.Depolar AS D ON D.DepoID = A.BagliDepoID
        LEFT JOIN dbo.SatisTemsilcileri AS ST ON ST.SatisTemsilciID = A.SatisTemsilciID
        LEFT JOIN dbo.Kullanicilar AS K ON K.KullaniciID = ST.KullaniciID
        LEFT JOIN
        (
            SELECT X.AracID, COUNT(*) AS UrunCesidi, SUM(X.Miktar) AS ToplamAdet,
                   SUM(CASE WHEN X.Miktar < 10 THEN 1 ELSE 0 END) AS AzalanUrun,
                   SUM(X.Miktar * U.ListeFiyati) AS StokDegeri
            FROM dbo.Stoklar AS X
            JOIN dbo.Urunler AS U ON U.UrunID = X.UrunID
            WHERE X.AracID IS NOT NULL
            GROUP BY X.AracID
        ) AS S ON S.AracID = A.AracID
        WHERE @AracID IS NULL OR A.AracID = @AracID
        ORDER BY A.AktifMi DESC, A.Plaka
        """,
        arac_id,
    )


def arac(arac_id):
    satirlar = araclar(arac_id)
    return satirlar[0] if satirlar else None


def arac_kaydet(arac_id, plaka, marka, model, yil, depo_id, aktif=True):
    with _islem() as imlec:
        return _cikti_degeri(
            imlec,
            """
            DECLARE @YeniID INT;
            EXEC dbo.sp_AracKaydet @AracID = ?, @Plaka = ?, @Marka = ?, @Model = ?, @ModelYili = ?,
                 @BagliDepoID = ?, @AktifMi = ?, @YeniAracID = @YeniID OUTPUT;
            SELECT @YeniID;
            """,
            arac_id, plaka, marka, model, yil, depo_id, aktif,
        )


def arac_ata(arac_id, temsilci_id):
    calistir("EXEC dbo.sp_AracAta @AracID = ?, @SatisTemsilciID = ?", arac_id, temsilci_id)


def aractan_iade(arac_id, urun_id, miktar, kullanici_id):
    calistir("EXEC dbo.sp_AractanIade @AracID = ?, @UrunID = ?, @Miktar = ?, @KullaniciID = ?",
             arac_id, urun_id, miktar, kullanici_id)


def stok_hareketleri(tur=None, arac_id=None, urun_id=None, sayfa=1, sayfa_boyu=50):
    return sorgu(
        """
        DECLARE @Tur VARCHAR(20) = ?, @AracID INT = ?, @UrunID INT = ?;
        SELECT H.StokHareketID, H.HareketTarihi, H.HareketTuru, H.Miktar, H.SiparisID, H.Aciklama,
               U.UrunID, U.UrunAdi, A.AracID, A.Plaka, D.DepoAdi, K.AdSoyad AS Kullanici,
               COUNT(*) OVER () AS Toplam
        FROM dbo.StokHareketleri AS H
        JOIN dbo.Urunler AS U ON U.UrunID = H.UrunID
        LEFT JOIN dbo.Araclar AS A ON A.AracID = H.AracID
        LEFT JOIN dbo.Depolar AS D ON D.DepoID = H.DepoID
        LEFT JOIN dbo.Kullanicilar AS K ON K.KullaniciID = H.KullaniciID
        WHERE (@Tur IS NULL OR H.HareketTuru = @Tur)
          AND (@AracID IS NULL OR H.AracID = @AracID)
          AND (@UrunID IS NULL OR H.UrunID = @UrunID)
        ORDER BY H.HareketTarihi DESC, H.StokHareketID DESC
        OFFSET ? ROWS FETCH NEXT ? ROWS ONLY;
        """,
        tur, arac_id, urun_id, (max(sayfa, 1) - 1) * sayfa_boyu, sayfa_boyu,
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


def temsilci_ozeti(temsilci_id):
    """Temsilcinin ana sayfasi ve kullanici karti: bugun, bu ay ve hedef."""
    return tek(
        """
        DECLARE @T INT = ?;
        DECLARE @Bugun DATE = CAST(SYSDATETIME() AS DATE);
        DECLARE @AyBasi DATE = DATEFROMPARTS(YEAR(@Bugun), MONTH(@Bugun), 1);

        SELECT ST.AylikHedef, ST.Bolge, ST.Telefon, A.AracID, A.Plaka, A.Marka, A.Model,
            (SELECT COUNT(*) FROM dbo.Ziyaretler
              WHERE SatisTemsilciID = @T AND ZiyaretTarihi >= @Bugun)                            AS BugunZiyaret,
            (SELECT ISNULL(SUM(SD.Miktar * SD.BirimFiyat), 0) FROM dbo.Siparisler AS S
              JOIN dbo.SiparisDetaylari AS SD ON SD.SiparisID = S.SiparisID
              WHERE S.SatisTemsilciID = @T AND S.SiparisTarihi >= @Bugun)                        AS BugunSatis,
            (SELECT ISNULL(SUM(Tutar), 0) FROM dbo.Tahsilatlar
              WHERE SatisTemsilciID = @T AND TahsilatTarihi >= @Bugun)                           AS BugunTahsilat,
            (SELECT ISNULL(SUM(SD.Miktar * SD.BirimFiyat), 0) FROM dbo.Siparisler AS S
              JOIN dbo.SiparisDetaylari AS SD ON SD.SiparisID = S.SiparisID
              WHERE S.SatisTemsilciID = @T AND S.SiparisTarihi >= @AyBasi)                       AS AySatis,
            (SELECT COUNT(*) FROM dbo.MusteriTalepleri
              WHERE SatisTemsilciID = @T AND Durum IN ('Acik', 'Inceleniyor'))                   AS AcikTalep
        FROM dbo.SatisTemsilcileri AS ST
        LEFT JOIN dbo.Araclar AS A ON A.SatisTemsilciID = ST.SatisTemsilciID
        WHERE ST.SatisTemsilciID = @T
        """,
        temsilci_id,
    )


def temsilci_gun_durumu(tarih):
    """Yonetim paneli: her temsilcinin araci, o gunku rota ilerlemesi, satisi ve ay toplami."""
    return sorgu(
        """
        DECLARE @Bas DATE = ?;
        DECLARE @Son DATE = DATEADD(DAY, 1, @Bas);
        DECLARE @AyBasi DATE = DATEFROMPARTS(YEAR(@Bas), MONTH(@Bas), 1);

        SELECT ST.SatisTemsilciID, K.KullaniciID, K.AdSoyad, ST.Bolge, ST.AylikHedef, A.Plaka,
            (SELECT COUNT(*) FROM dbo.RotaDuraklari AS RD JOIN dbo.Rotalar AS R ON R.RotaID = RD.RotaID
              WHERE R.SatisTemsilciID = ST.SatisTemsilciID AND R.AktifMi = 1
                AND R.HaftaninGunu = dbo.fn_HaftaGunu(@Bas))                                     AS PlanlananDurak,
            (SELECT COUNT(DISTINCT RotaDurakID) FROM dbo.Ziyaretler
              WHERE SatisTemsilciID = ST.SatisTemsilciID
                AND ZiyaretTarihi >= @Bas AND ZiyaretTarihi < @Son)                              AS ZiyaretEdilen,
            (SELECT ISNULL(SUM(SD.Miktar * SD.BirimFiyat), 0) FROM dbo.Siparisler AS S
              JOIN dbo.SiparisDetaylari AS SD ON SD.SiparisID = S.SiparisID
              WHERE S.SatisTemsilciID = ST.SatisTemsilciID
                AND S.SiparisTarihi >= @Bas AND S.SiparisTarihi < @Son)                          AS GunSatis,
            (SELECT ISNULL(SUM(Tutar), 0) FROM dbo.Tahsilatlar
              WHERE SatisTemsilciID = ST.SatisTemsilciID
                AND TahsilatTarihi >= @Bas AND TahsilatTarihi < @Son)                            AS GunTahsilat,
            (SELECT ISNULL(SUM(SD.Miktar * SD.BirimFiyat), 0) FROM dbo.Siparisler AS S
              JOIN dbo.SiparisDetaylari AS SD ON SD.SiparisID = S.SiparisID
              WHERE S.SatisTemsilciID = ST.SatisTemsilciID
                AND S.SiparisTarihi >= @AyBasi AND S.SiparisTarihi < @Son)                       AS AySatis
        FROM dbo.SatisTemsilcileri AS ST
        JOIN dbo.Kullanicilar AS K ON K.KullaniciID = ST.KullaniciID
        LEFT JOIN dbo.Araclar AS A ON A.SatisTemsilciID = ST.SatisTemsilciID
        WHERE ST.AktifMi = 1
        ORDER BY AySatis DESC
        """,
        tarih,
    )


def gunluk_ciro(bas, son):
    """Aralikta satis olan gunlerin saha cirosu: {tarih: tutar}"""
    return {s["Gun"]: s["Ciro"] for s in sorgu(
        """
        SELECT CAST(S.SiparisTarihi AS DATE) AS Gun, SUM(SD.Miktar * SD.BirimFiyat) AS Ciro
        FROM dbo.Siparisler AS S
        JOIN dbo.SiparisDetaylari AS SD ON SD.SiparisID = S.SiparisID
        WHERE S.SiparisKaynagi = 'Saha' AND S.SiparisTarihi >= ? AND S.SiparisTarihi < DATEADD(DAY, 1, CAST(? AS DATE))
        GROUP BY CAST(S.SiparisTarihi AS DATE)
        """,
        bas, son,
    )}


def ziyaret_dagilimi(bas, son):
    return {s["Sonuc"]: s["Adet"] for s in sorgu(
        """
        SELECT Sonuc, COUNT(*) AS Adet FROM dbo.Ziyaretler
        WHERE ZiyaretTarihi >= ? AND ZiyaretTarihi < DATEADD(DAY, 1, CAST(? AS DATE))
        GROUP BY Sonuc
        """,
        bas, son,
    )}


def en_cok_satan(bas, son, adet=5):
    return sorgu(
        f"""
        SELECT TOP (?) X.SatilanAdet, X.Ciro, {_URUN_SUTUNLARI}
        FROM
        (
            SELECT SD.UrunID, SUM(SD.Miktar) AS SatilanAdet, SUM(SD.Miktar * SD.BirimFiyat) AS Ciro
            FROM dbo.Siparisler AS S
            JOIN dbo.SiparisDetaylari AS SD ON SD.SiparisID = S.SiparisID
            WHERE S.SiparisKaynagi = 'Saha' AND S.SiparisTarihi >= ?
              AND S.SiparisTarihi < DATEADD(DAY, 1, CAST(? AS DATE))
            GROUP BY SD.UrunID
        ) AS X
        JOIN dbo.Urunler AS U ON U.UrunID = X.UrunID
        LEFT JOIN dbo.Kategoriler AS KT ON KT.KategoriID = U.KategoriID
        ORDER BY X.Ciro DESC
        """,
        adet, bas, son,
    )


# ---------------------------------------------------------------- satis ve tahsilat listeleri

def satislar(bas, son, temsilci_id=None, arama=None, sayfa=1, sayfa_boyu=25):
    """Saha satislari. ToplamTutar / Toplam sutunlari tum sonucun ozetidir (sayfanin degil)."""
    return sorgu(
        """
        DECLARE @Bas DATE = ?, @Son DATE = ?, @TemsilciID INT = ?, @Arama NVARCHAR(100) = ?;
        SELECT O.SiparisID, O.SiparisTarihi, O.UrunAdedi, O.SiparisToplami, O.TahsilatToplami,
               O.SiparisToplami - O.TahsilatToplami AS Kalan,
               M.MusteriID, M.AdSoyad AS MusteriAdi, K.AdSoyad AS Temsilci,
               COUNT(*) OVER () AS Toplam, SUM(O.SiparisToplami) OVER () AS ToplamTutar,
               SUM(O.TahsilatToplami) OVER () AS ToplamTahsilat
        FROM dbo.vw_SiparisOzeti AS O
        JOIN dbo.Musteriler AS M ON M.MusteriID = O.MusteriID
        JOIN dbo.SatisTemsilcileri AS ST ON ST.SatisTemsilciID = O.SatisTemsilciID
        JOIN dbo.Kullanicilar AS K ON K.KullaniciID = ST.KullaniciID
        WHERE O.SiparisKaynagi = 'Saha'
          AND O.SiparisTarihi >= @Bas AND O.SiparisTarihi < DATEADD(DAY, 1, @Son)
          AND (@TemsilciID IS NULL OR O.SatisTemsilciID = @TemsilciID)
          AND (@Arama IS NULL OR M.AdSoyad LIKE N'%' + @Arama + N'%'
               OR CAST(O.SiparisID AS NVARCHAR(12)) = REPLACE(@Arama, N'#', N''))
        ORDER BY O.SiparisTarihi DESC, O.SiparisID DESC
        OFFSET ? ROWS FETCH NEXT ? ROWS ONLY;
        """,
        bas, son, temsilci_id, arama or None, (max(sayfa, 1) - 1) * sayfa_boyu, sayfa_boyu,
    )


def tahsilatlar(bas, son, temsilci_id=None, tur=None, sayfa=1, sayfa_boyu=25):
    return sorgu(
        """
        DECLARE @Bas DATE = ?, @Son DATE = ?, @TemsilciID INT = ?, @Tur VARCHAR(20) = ?;
        SELECT T.TahsilatID, T.TahsilatTarihi, T.Tutar, T.TahsilatTuru, T.SiparisID, T.Aciklama,
               M.MusteriID, M.AdSoyad AS MusteriAdi, K.AdSoyad AS Temsilci,
               COUNT(*) OVER () AS Toplam, SUM(T.Tutar) OVER () AS ToplamTutar
        FROM dbo.Tahsilatlar AS T
        JOIN dbo.Musteriler AS M ON M.MusteriID = T.MusteriID
        LEFT JOIN dbo.SatisTemsilcileri AS ST ON ST.SatisTemsilciID = T.SatisTemsilciID
        LEFT JOIN dbo.Kullanicilar AS K ON K.KullaniciID = ST.KullaniciID
        WHERE T.TahsilatTarihi >= @Bas AND T.TahsilatTarihi < DATEADD(DAY, 1, @Son)
          AND (@TemsilciID IS NULL OR T.SatisTemsilciID = @TemsilciID)
          AND (@Tur IS NULL OR T.TahsilatTuru = @Tur)
        ORDER BY T.TahsilatTarihi DESC, T.TahsilatID DESC
        OFFSET ? ROWS FETCH NEXT ? ROWS ONLY;
        """,
        bas, son, temsilci_id, tur, (max(sayfa, 1) - 1) * sayfa_boyu, sayfa_boyu,
    )


# ---------------------------------------------------------------- personel

def kullanicilar(kullanici_id=None):
    """Kullanicilar, temsilci bilgileri ve kullandiklari arac. Sifre ozeti bilerek okunmaz."""
    return sorgu(
        """
        DECLARE @ID INT = ?;
        SELECT K.KullaniciID, K.KullaniciAdi, K.AdSoyad, K.Rol, K.AktifMi, K.Eposta, K.KayitTarihi,
               K.SonGirisTarihi, ST.SatisTemsilciID, ST.Telefon, ST.Bolge, ST.IseBaslamaTarihi, ST.AylikHedef,
               A.AracID, A.Plaka, A.Marka, A.Model, A.ModelYili, D.DepoAdi
        FROM dbo.Kullanicilar AS K
        LEFT JOIN dbo.SatisTemsilcileri AS ST ON ST.KullaniciID = K.KullaniciID
        LEFT JOIN dbo.Araclar AS A ON A.SatisTemsilciID = ST.SatisTemsilciID
        LEFT JOIN dbo.Depolar AS D ON D.DepoID = A.BagliDepoID
        WHERE @ID IS NULL OR K.KullaniciID = @ID
        ORDER BY K.AktifMi DESC, K.Rol DESC, K.AdSoyad
        """,
        kullanici_id,
    )


def kullanici(kullanici_id):
    satirlar = kullanicilar(kullanici_id)
    return satirlar[0] if satirlar else None


def personel_ekle(kullanici_adi, sifre, ad_soyad, rol, eposta, telefon, bolge, hedef, arac_id):
    with _islem() as imlec:
        return _cikti_degeri(
            imlec,
            """
            DECLARE @ID INT;
            EXEC dbo.sp_PersonelEkle @KullaniciAdi = ?, @Sifre = ?, @AdSoyad = ?, @Rol = ?, @Eposta = ?,
                 @Telefon = ?, @Bolge = ?, @AylikHedef = ?, @AracID = ?, @KullaniciID = @ID OUTPUT;
            SELECT @ID;
            """,
            kullanici_adi, sifre, ad_soyad, rol, eposta, telefon, bolge, hedef, arac_id,
        )


def personel_guncelle(kullanici_id, ad_soyad, eposta, aktif, telefon, bolge, hedef, arac_id):
    calistir(
        "EXEC dbo.sp_PersonelGuncelle @KullaniciID = ?, @AdSoyad = ?, @Eposta = ?, @AktifMi = ?, "
        "@Telefon = ?, @Bolge = ?, @AylikHedef = ?, @AracID = ?",
        kullanici_id, ad_soyad, eposta, aktif, telefon, bolge, hedef, arac_id,
    )


def sifre_degistir(kullanici_id, yeni_sifre):
    calistir("EXEC dbo.sp_SifreDegistir @KullaniciID = ?, @YeniSifre = ?", kullanici_id, yeni_sifre)


# ---------------------------------------------------------------- urunler

def kategoriler():
    return sorgu(
        """
        SELECT KategoriID, ISNULL(KategoriAdiIngilizce, KategoriAdi) AS Kategori
        FROM dbo.Kategoriler
        """
    )


def urunler(arama=None, kategori_idler=None, kategori_id=None, filtre="stokta", sayfa=1, sayfa_boyu=24):
    """filtre: stokta (depo veya araclarda kaydi olan), resimsiz (stokta ama resmi yok), hepsi.

    kategori_idler: arama metninin Turkce kategori adiyla eslestigi kategoriler.
    """
    return sorgu(
        f"""
        DECLARE @Arama NVARCHAR(100) = ?, @Kategoriler NVARCHAR(MAX) = ?, @KategoriID INT = ?, @Filtre VARCHAR(10) = ?;
        SELECT {_URUN_SUTUNLARI}, ISNULL(S.Depo, 0) AS DepoMiktari, ISNULL(S.Arac, 0) AS AracMiktari,
               COUNT(*) OVER () AS Toplam
        FROM dbo.Urunler AS U
        LEFT JOIN dbo.Kategoriler AS KT ON KT.KategoriID = U.KategoriID
        LEFT JOIN
        (
            SELECT UrunID, SUM(CASE WHEN DepoID IS NOT NULL THEN Miktar ELSE 0 END) AS Depo,
                   SUM(CASE WHEN AracID IS NOT NULL THEN Miktar ELSE 0 END) AS Arac
            FROM dbo.Stoklar GROUP BY UrunID
        ) AS S ON S.UrunID = U.UrunID
        WHERE (@Filtre = 'hepsi' OR S.UrunID IS NOT NULL)
          AND (@Filtre <> 'resimsiz' OR U.ResimDosyasi IS NULL)
          AND (@KategoriID IS NULL OR U.KategoriID = @KategoriID)
          AND (@Arama IS NULL OR U.UrunAdi LIKE N'%' + @Arama + N'%'
               OR CAST(U.UrunID AS NVARCHAR(12)) = REPLACE(@Arama, N'#', N'')
               OR U.KategoriID IN (SELECT CAST(value AS INT) FROM OPENJSON(@Kategoriler)))
        ORDER BY CASE WHEN S.UrunID IS NULL THEN 1 ELSE 0 END, Kategori, U.UrunAdi, U.UrunID
        OFFSET ? ROWS FETCH NEXT ? ROWS ONLY;
        """,
        arama or None, json.dumps(kategori_idler or []), kategori_id, filtre,
        (max(sayfa, 1) - 1) * sayfa_boyu, sayfa_boyu,
    )


def urun(urun_id):
    return tek(
        f"""
        SELECT {_URUN_SUTUNLARI}, U.OlistUrunID, U.AgirlikGram, U.UzunlukCM, U.YukseklikCM, U.GenislikCM,
               U.ResimKaynagi
        FROM dbo.Urunler AS U
        LEFT JOIN dbo.Kategoriler AS KT ON KT.KategoriID = U.KategoriID
        WHERE U.UrunID = ?
        """,
        urun_id,
    )


def urun_konumlari(urun_id):
    """Urunun bulundugu depo ve araclar."""
    return sorgu(
        """
        SELECT D.DepoAdi, A.AracID, A.Plaka, K.AdSoyad AS Temsilci, S.Miktar, S.SonGuncelleme
        FROM dbo.Stoklar AS S
        LEFT JOIN dbo.Depolar AS D ON D.DepoID = S.DepoID
        LEFT JOIN dbo.Araclar AS A ON A.AracID = S.AracID
        LEFT JOIN dbo.SatisTemsilcileri AS ST ON ST.SatisTemsilciID = A.SatisTemsilciID
        LEFT JOIN dbo.Kullanicilar AS K ON K.KullaniciID = ST.KullaniciID
        WHERE S.UrunID = ?
        ORDER BY CASE WHEN S.DepoID IS NULL THEN 1 ELSE 0 END, A.Plaka
        """,
        urun_id,
    )


def urun_guncelle(urun_id, ad, fiyat, aktif):
    calistir("UPDATE dbo.Urunler SET UrunAdi = ?, ListeFiyati = ?, AktifMi = ? WHERE UrunID = ?",
             ad, fiyat, aktif, urun_id)


def urun_resmi_kaydet(urun_id, dosya, kaynak):
    calistir("UPDATE dbo.Urunler SET ResimDosyasi = ?, ResimKaynagi = ? WHERE UrunID = ?",
             dosya, kaynak, urun_id)


def kullanilan_resim_kaynaklari():
    return {s["ResimKaynagi"] for s in
            sorgu("SELECT ResimKaynagi FROM dbo.Urunler WHERE ResimKaynagi IS NOT NULL")}
