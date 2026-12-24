-- Proje: Sicak Satis Sistemi
-- Dosya: 09_create_views.sql
-- Aciklama: Raporlamada tekrar tekrar yazilacak JOIN'leri VIEW olarak saklar.
--           CREATE OR ALTER kullanildigi icin tekrar calistirilabilir
--           (SQL Server 2016 SP1 ve sonrasi).

USE SicakSatisDB;
GO

SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
GO

/* Siparis basina tek satir: musteri bilgisi, kalem/urun/kargo toplamlari ve odeme toplami.
   Kalem ve odeme toplamlari ayri alt sorgularda hesaplanir; ikisi ayni JOIN'de
   birlestirilseydi satirlar cogalir ve toplamlar yanlis cikardi. */
CREATE OR ALTER VIEW dbo.vw_SiparisOzeti
AS
SELECT
    S.SiparisID,
    S.OlistSiparisID,
    S.SiparisTarihi,
    S.SiparisDurumu,
    M.MusteriID,
    M.Sehir,
    M.Eyalet,
    ISNULL(D.KalemSayisi, 0)  AS KalemSayisi,
    ISNULL(D.UrunToplami, 0)  AS UrunToplami,
    ISNULL(D.KargoToplami, 0) AS KargoToplami,
    ISNULL(D.UrunToplami, 0) + ISNULL(D.KargoToplami, 0) AS SiparisToplami,
    ISNULL(O.OdemeToplami, 0) AS OdemeToplami
FROM dbo.Siparisler AS S
JOIN dbo.Musteriler AS M ON M.MusteriID = S.MusteriID
LEFT JOIN
(
    SELECT
        SiparisID,
        COUNT(*)         AS KalemSayisi,
        SUM(BirimFiyat)  AS UrunToplami,
        SUM(KargoUcreti) AS KargoToplami
    FROM dbo.SiparisDetaylari
    GROUP BY SiparisID
) AS D ON D.SiparisID = S.SiparisID
LEFT JOIN
(
    SELECT SiparisID, SUM(OdemeTutari) AS OdemeToplami
    FROM dbo.Odemeler
    GROUP BY SiparisID
) AS O ON O.SiparisID = S.SiparisID;
GO

/* Siparis kalemi basina tek satir: urun ve kategori bilgisiyle. */
CREATE OR ALTER VIEW dbo.vw_SatisDetay
AS
SELECT
    SD.SiparisDetayID,
    S.SiparisID,
    S.SiparisTarihi,
    S.SiparisDurumu,
    S.MusteriID,
    U.UrunID,
    U.OlistUrunID,
    K.KategoriID,
    ISNULL(K.KategoriAdiIngilizce, K.KategoriAdi) AS Kategori,
    SD.BirimFiyat,
    SD.KargoUcreti
FROM dbo.SiparisDetaylari AS SD
JOIN dbo.Siparisler AS S ON S.SiparisID = SD.SiparisID
JOIN dbo.Urunler    AS U ON U.UrunID    = SD.UrunID
LEFT JOIN dbo.Kategoriler AS K ON K.KategoriID = U.KategoriID;
GO

-- Kontrol
SELECT TOP 10 * FROM dbo.vw_SiparisOzeti ORDER BY SiparisTarihi DESC;
SELECT TOP 10 * FROM dbo.vw_SatisDetay   ORDER BY SiparisTarihi DESC;
GO
