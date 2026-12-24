-- Proje: Sicak Satis Sistemi
-- Dosya: 12_create_views.sql
-- Aciklama: Raporlamada ve uygulamada tekrar tekrar yazilacak JOIN'leri VIEW
--           olarak saklar. CREATE OR ALTER kullanildigi icin tekrar
--           calistirilabilir (SQL Server 2016 SP1 ve sonrasi).
--
--   vw_SiparisOzeti      : siparis basina tutar, odeme ve tahsilat ozeti
--   vw_SatisDetay        : kalem basina urun ve kategori bilgisi
--   vw_MusteriBakiye     : saha satisi yapilan musterilerin borc durumu
--   vw_TemsilciPerformans: temsilci basina ziyaret, satis ve tahsilat ozeti
--   vw_AracStok          : araclardaki anlik stok
--   vw_DepoStok          : depolardaki anlik stok

USE SicakSatisDB;
GO

SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
GO

/* Siparis basina tek satir. Kalem, odeme ve tahsilat toplamlari ayri alt
   sorgularda hesaplanir; ayni JOIN'de birlestirilseydi satirlar cogalir ve
   toplamlar yanlis cikardi. */
CREATE OR ALTER VIEW dbo.vw_SiparisOzeti
AS
SELECT
    S.SiparisID,
    S.OlistSiparisID,
    S.SiparisKaynagi,
    S.SiparisTarihi,
    S.SiparisDurumu,
    S.SatisTemsilciID,
    S.ZiyaretID,
    M.MusteriID,
    M.Sehir,
    M.Eyalet,
    ISNULL(D.KalemSayisi, 0)  AS KalemSayisi,
    ISNULL(D.UrunAdedi, 0)    AS UrunAdedi,
    ISNULL(D.UrunToplami, 0)  AS UrunToplami,
    ISNULL(D.KargoToplami, 0) AS KargoToplami,
    ISNULL(D.UrunToplami, 0) + ISNULL(D.KargoToplami, 0) AS SiparisToplami,
    ISNULL(O.OdemeToplami, 0)    AS OdemeToplami,      -- Olist e-ticaret odemeleri
    ISNULL(T.TahsilatToplami, 0) AS TahsilatToplami    -- saha satisinda bu siparise bagli tahsilat
FROM dbo.Siparisler AS S
JOIN dbo.Musteriler AS M ON M.MusteriID = S.MusteriID
LEFT JOIN
(
    SELECT
        SiparisID,
        COUNT(*)                 AS KalemSayisi,
        SUM(Miktar)              AS UrunAdedi,
        SUM(BirimFiyat * Miktar) AS UrunToplami,
        SUM(KargoUcreti)         AS KargoToplami
    FROM dbo.SiparisDetaylari
    GROUP BY SiparisID
) AS D ON D.SiparisID = S.SiparisID
LEFT JOIN
(
    SELECT SiparisID, SUM(OdemeTutari) AS OdemeToplami
    FROM dbo.Odemeler
    GROUP BY SiparisID
) AS O ON O.SiparisID = S.SiparisID
LEFT JOIN
(
    SELECT SiparisID, SUM(Tutar) AS TahsilatToplami
    FROM dbo.Tahsilatlar
    WHERE SiparisID IS NOT NULL
    GROUP BY SiparisID
) AS T ON T.SiparisID = S.SiparisID;
GO

/* Siparis kalemi basina tek satir: urun ve kategori bilgisiyle */
CREATE OR ALTER VIEW dbo.vw_SatisDetay
AS
SELECT
    SD.SiparisDetayID,
    S.SiparisID,
    S.SiparisKaynagi,
    S.SiparisTarihi,
    S.SiparisDurumu,
    S.MusteriID,
    S.SatisTemsilciID,
    U.UrunID,
    U.OlistUrunID,
    U.UrunAdi,
    K.KategoriID,
    ISNULL(K.KategoriAdiIngilizce, K.KategoriAdi) AS Kategori,
    SD.Miktar,
    SD.BirimFiyat,
    SD.BirimFiyat * SD.Miktar AS SatirTutari,
    SD.KargoUcreti
FROM dbo.SiparisDetaylari AS SD
JOIN dbo.Siparisler AS S ON S.SiparisID = SD.SiparisID
JOIN dbo.Urunler    AS U ON U.UrunID    = SD.UrunID
LEFT JOIN dbo.Kategoriler AS K ON K.KategoriID = U.KategoriID;
GO

/* Saha satisi yapilmis musterilerin borcu (fn_MusteriBakiye'nin kume tabanli hali) */
CREATE OR ALTER VIEW dbo.vw_MusteriBakiye
AS
SELECT
    M.MusteriID,
    M.Sehir,
    M.Mahalle,
    M.PostaKodu,
    ISNULL(S.SatisToplami, 0)    AS SatisToplami,
    ISNULL(T.TahsilatToplami, 0) AS TahsilatToplami,
    ISNULL(S.SatisToplami, 0) - ISNULL(T.TahsilatToplami, 0) AS Bakiye,
    S.SonSatisTarihi,
    T.SonTahsilatTarihi
FROM dbo.Musteriler AS M
JOIN
(
    SELECT
        S.MusteriID,
        SUM(SD.BirimFiyat * SD.Miktar + SD.KargoUcreti) AS SatisToplami,
        MAX(S.SiparisTarihi) AS SonSatisTarihi
    FROM dbo.Siparisler AS S
    JOIN dbo.SiparisDetaylari AS SD ON SD.SiparisID = S.SiparisID
    WHERE S.SiparisKaynagi = 'Saha' AND S.SiparisDurumu <> 'canceled'
    GROUP BY S.MusteriID
) AS S ON S.MusteriID = M.MusteriID
LEFT JOIN
(
    SELECT MusteriID, SUM(Tutar) AS TahsilatToplami, MAX(TahsilatTarihi) AS SonTahsilatTarihi
    FROM dbo.Tahsilatlar
    GROUP BY MusteriID
) AS T ON T.MusteriID = M.MusteriID;
GO

/* Temsilci basina tum zamanlarin ozeti */
CREATE OR ALTER VIEW dbo.vw_TemsilciPerformans
AS
SELECT
    ST.SatisTemsilciID,
    K.AdSoyad,
    ST.Bolge,
    ISNULL(Z.ZiyaretSayisi, 0)  AS ZiyaretSayisi,
    ISNULL(Z.SatisliZiyaret, 0) AS SatisliZiyaret,
    CAST(100.0 * ISNULL(Z.SatisliZiyaret, 0) / NULLIF(Z.ZiyaretSayisi, 0) AS DECIMAL(5,2)) AS DonusumOrani,
    ISNULL(S.SatisSayisi, 0)    AS SatisSayisi,
    ISNULL(S.SatisTutari, 0)    AS SatisTutari,
    ISNULL(T.TahsilatTutari, 0) AS TahsilatTutari,
    CAST(ISNULL(S.SatisTutari, 0) / NULLIF(S.SatisSayisi, 0) AS DECIMAL(10,2)) AS OrtalamaSepet
FROM dbo.SatisTemsilcileri AS ST
JOIN dbo.Kullanicilar AS K ON K.KullaniciID = ST.KullaniciID
LEFT JOIN
(
    SELECT SatisTemsilciID,
           COUNT(*) AS ZiyaretSayisi,
           SUM(CASE WHEN Sonuc = 'SatisYapildi' THEN 1 ELSE 0 END) AS SatisliZiyaret
    FROM dbo.Ziyaretler
    GROUP BY SatisTemsilciID
) AS Z ON Z.SatisTemsilciID = ST.SatisTemsilciID
LEFT JOIN
(
    SELECT S.SatisTemsilciID,
           COUNT(DISTINCT S.SiparisID)       AS SatisSayisi,
           SUM(SD.BirimFiyat * SD.Miktar)    AS SatisTutari
    FROM dbo.Siparisler AS S
    JOIN dbo.SiparisDetaylari AS SD ON SD.SiparisID = S.SiparisID
    WHERE S.SiparisKaynagi = 'Saha'
    GROUP BY S.SatisTemsilciID
) AS S ON S.SatisTemsilciID = ST.SatisTemsilciID
LEFT JOIN
(
    SELECT SatisTemsilciID, SUM(Tutar) AS TahsilatTutari
    FROM dbo.Tahsilatlar
    GROUP BY SatisTemsilciID
) AS T ON T.SatisTemsilciID = ST.SatisTemsilciID;
GO

CREATE OR ALTER VIEW dbo.vw_AracStok
AS
SELECT
    A.AracID,
    A.Plaka,
    A.SatisTemsilciID,
    K.AdSoyad AS TemsilciAdi,
    U.UrunID,
    U.UrunAdi,
    U.ListeFiyati,
    S.Miktar,
    S.SonGuncelleme
FROM dbo.Stoklar AS S
JOIN dbo.Araclar AS A ON A.AracID = S.AracID
JOIN dbo.Urunler AS U ON U.UrunID = S.UrunID
LEFT JOIN dbo.SatisTemsilcileri AS ST ON ST.SatisTemsilciID = A.SatisTemsilciID
LEFT JOIN dbo.Kullanicilar AS K ON K.KullaniciID = ST.KullaniciID;
GO

CREATE OR ALTER VIEW dbo.vw_DepoStok
AS
SELECT
    D.DepoID,
    D.DepoAdi,
    U.UrunID,
    U.UrunAdi,
    U.ListeFiyati,
    S.Miktar,
    S.SonGuncelleme
FROM dbo.Stoklar AS S
JOIN dbo.Depolar AS D ON D.DepoID = S.DepoID
JOIN dbo.Urunler AS U ON U.UrunID = S.UrunID;
GO

-- Kontrol
SELECT TOP 10 * FROM dbo.vw_SiparisOzeti WHERE SiparisKaynagi = 'Saha' ORDER BY SiparisTarihi DESC;
SELECT TOP 10 * FROM dbo.vw_MusteriBakiye ORDER BY Bakiye DESC;
SELECT * FROM dbo.vw_TemsilciPerformans ORDER BY SatisTutari DESC;
GO
