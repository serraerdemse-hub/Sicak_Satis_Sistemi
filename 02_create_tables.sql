-- Proje: Sicak Satis Sistemi
-- Dosya: 02_create_tables.sql
-- Aciklama: Uygulamanin kullandigi ana (dbo) tablolari olusturur.
--           Tablolar zaten varsa atlanir; dosya tekrar calistirilabilir.
-- Calistirma sirasi: 01 -> 02 -> 03 -> 04 -> 05 -> ...

USE SicakSatisDB;
GO

SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
GO

/* ------------------------------------------------------------------
   1) Musteriler
   Tekil musteriler. Olist'teki customer_unique_id burada tutulur.
   OlistMusteriUniqueID icin filtreli UNIQUE indeks kullaniyoruz:
   ileride uygulamadan eklenecek (Olist kimligi olmayan) birden fazla
   musteri NULL degerle kaydedilebilsin diye.
------------------------------------------------------------------- */
IF OBJECT_ID(N'dbo.Musteriler', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.Musteriler
    (
        MusteriID            INT IDENTITY(1,1) NOT NULL,
        OlistMusteriUniqueID VARCHAR(32)   NULL,
        Sehir                NVARCHAR(100) NULL,
        Mahalle              NVARCHAR(100) NULL,
        PostaKodu            VARCHAR(10)   NULL,
        AktifMi              BIT NOT NULL
            CONSTRAINT DF_Musteriler_AktifMi DEFAULT (1),
        Eyalet               NVARCHAR(10)  NULL,

        CONSTRAINT PK_Musteriler PRIMARY KEY CLUSTERED (MusteriID)
    );
END;
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes
               WHERE name = N'UX_Musteriler_OlistMusteriUniqueID'
                 AND object_id = OBJECT_ID(N'dbo.Musteriler'))
BEGIN
    CREATE UNIQUE NONCLUSTERED INDEX UX_Musteriler_OlistMusteriUniqueID
        ON dbo.Musteriler (OlistMusteriUniqueID)
        WHERE OlistMusteriUniqueID IS NOT NULL;
END;
GO

/* ------------------------------------------------------------------
   2) OlistMusteriKayitlari
   Olist'te her sipariste ayri bir customer_id var. Bu tablo her
   customer_id'yi bizim tekil MusteriID'mize baglar (1:N iliski).
------------------------------------------------------------------- */
IF OBJECT_ID(N'dbo.OlistMusteriKayitlari', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.OlistMusteriKayitlari
    (
        OlistMusteriID VARCHAR(32)   NOT NULL,
        MusteriID      INT           NOT NULL,
        Sehir          NVARCHAR(100) NULL,
        Eyalet         NVARCHAR(10)  NULL,
        PostaKodu      VARCHAR(10)   NULL,

        CONSTRAINT PK_OlistMusteriKayitlari PRIMARY KEY CLUSTERED (OlistMusteriID),
        CONSTRAINT FK_OlistMusteriKayitlari_Musteriler
            FOREIGN KEY (MusteriID) REFERENCES dbo.Musteriler (MusteriID)
    );

    CREATE NONCLUSTERED INDEX IX_OlistMusteriKayitlari_MusteriID
        ON dbo.OlistMusteriKayitlari (MusteriID);
END;
GO

/* ------------------------------------------------------------------
   3) Kategoriler
------------------------------------------------------------------- */
IF OBJECT_ID(N'dbo.Kategoriler', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.Kategoriler
    (
        KategoriID           INT IDENTITY(1,1) NOT NULL,
        KategoriAdi          NVARCHAR(100) NOT NULL,  -- Olist'teki orijinal (Portekizce) ad
        KategoriAdiIngilizce NVARCHAR(100) NULL,

        CONSTRAINT PK_Kategoriler PRIMARY KEY CLUSTERED (KategoriID),
        CONSTRAINT UQ_Kategoriler_KategoriAdi UNIQUE (KategoriAdi)
    );
END;
GO

/* ------------------------------------------------------------------
   4) Urunler
   Not: Olist urun adini vermez, yalnizca ad uzunlugunu verir.
------------------------------------------------------------------- */
IF OBJECT_ID(N'dbo.Urunler', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.Urunler
    (
        UrunID           INT IDENTITY(1,1) NOT NULL,
        OlistUrunID      VARCHAR(32) NOT NULL,
        KategoriID       INT NULL,
        UrunAdiUzunlugu  INT NULL,
        AciklamaUzunlugu INT NULL,
        FotografSayisi   INT NULL,
        AgirlikGram      INT NULL,
        UzunlukCM        INT NULL,
        YukseklikCM      INT NULL,
        GenislikCM       INT NULL,
        AktifMi          BIT NOT NULL
            CONSTRAINT DF_Urunler_AktifMi DEFAULT (1),

        CONSTRAINT PK_Urunler PRIMARY KEY CLUSTERED (UrunID),
        CONSTRAINT UQ_Urunler_OlistUrunID UNIQUE (OlistUrunID),
        CONSTRAINT FK_Urunler_Kategoriler
            FOREIGN KEY (KategoriID) REFERENCES dbo.Kategoriler (KategoriID),
        CONSTRAINT CK_Urunler_Olculer CHECK
        (
                (AgirlikGram IS NULL OR AgirlikGram >= 0)
            AND (UzunlukCM   IS NULL OR UzunlukCM   >= 0)
            AND (YukseklikCM IS NULL OR YukseklikCM >= 0)
            AND (GenislikCM  IS NULL OR GenislikCM  >= 0)
        )
    );

    CREATE NONCLUSTERED INDEX IX_Urunler_KategoriID
        ON dbo.Urunler (KategoriID);
END;
GO

/* ------------------------------------------------------------------
   5) Siparisler
   SiparisDurumu Olist'teki orijinal kodlari tutar.
------------------------------------------------------------------- */
IF OBJECT_ID(N'dbo.Siparisler', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.Siparisler
    (
        SiparisID            INT IDENTITY(1,1) NOT NULL,
        OlistSiparisID       VARCHAR(32)  NOT NULL,
        MusteriID            INT          NOT NULL,
        OlistMusteriID       VARCHAR(32)  NULL,
        SiparisDurumu        VARCHAR(20)  NOT NULL,
        SiparisTarihi        DATETIME2(0) NOT NULL,
        OnayTarihi           DATETIME2(0) NULL,
        KargoyaVerilmeTarihi DATETIME2(0) NULL,
        TeslimTarihi         DATETIME2(0) NULL,
        TahminiTeslimTarihi  DATETIME2(0) NULL,

        CONSTRAINT PK_Siparisler PRIMARY KEY CLUSTERED (SiparisID),
        CONSTRAINT UQ_Siparisler_OlistSiparisID UNIQUE (OlistSiparisID),
        CONSTRAINT FK_Siparisler_Musteriler
            FOREIGN KEY (MusteriID) REFERENCES dbo.Musteriler (MusteriID),
        CONSTRAINT FK_Siparisler_OlistMusteriKayitlari
            FOREIGN KEY (OlistMusteriID) REFERENCES dbo.OlistMusteriKayitlari (OlistMusteriID),
        CONSTRAINT CK_Siparisler_SiparisDurumu CHECK (SiparisDurumu IN
            ('created', 'approved', 'invoiced', 'processing',
             'shipped', 'delivered', 'canceled', 'unavailable'))
    );

    CREATE NONCLUSTERED INDEX IX_Siparisler_MusteriID
        ON dbo.Siparisler (MusteriID);

    CREATE NONCLUSTERED INDEX IX_Siparisler_SiparisTarihi
        ON dbo.Siparisler (SiparisTarihi);
END;
GO

/* ------------------------------------------------------------------
   6) SiparisDetaylari
   Olist'te miktar sutunu yok: ayni urunden 2 adet alindiysa
   iki ayri kalem satiri bulunur. Miktar = COUNT(*) ile bulunur.
------------------------------------------------------------------- */
IF OBJECT_ID(N'dbo.SiparisDetaylari', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.SiparisDetaylari
    (
        SiparisDetayID     INT IDENTITY(1,1) NOT NULL,
        SiparisID          INT           NOT NULL,
        SiparisKalemNo     INT           NOT NULL,
        UrunID             INT           NOT NULL,
        OlistSaticiID      VARCHAR(32)   NULL,
        KargolamaSonTarihi DATETIME2(0)  NULL,
        BirimFiyat         DECIMAL(10,2) NOT NULL,
        KargoUcreti        DECIMAL(10,2) NOT NULL,

        CONSTRAINT PK_SiparisDetaylari PRIMARY KEY CLUSTERED (SiparisDetayID),
        CONSTRAINT UQ_SiparisDetaylari_Siparis_Kalem UNIQUE (SiparisID, SiparisKalemNo),
        CONSTRAINT FK_SiparisDetaylari_Siparisler
            FOREIGN KEY (SiparisID) REFERENCES dbo.Siparisler (SiparisID),
        CONSTRAINT FK_SiparisDetaylari_Urunler
            FOREIGN KEY (UrunID) REFERENCES dbo.Urunler (UrunID),
        CONSTRAINT CK_SiparisDetaylari_Tutarlar CHECK (BirimFiyat >= 0 AND KargoUcreti >= 0),
        CONSTRAINT CK_SiparisDetaylari_KalemNo CHECK (SiparisKalemNo > 0)
    );

    CREATE NONCLUSTERED INDEX IX_SiparisDetaylari_UrunID
        ON dbo.SiparisDetaylari (UrunID);
END;
GO

/* ------------------------------------------------------------------
   7) Odemeler
   Bir siparis birden fazla odemeyle (ornegin kart + kupon) kapanabilir.
------------------------------------------------------------------- */
IF OBJECT_ID(N'dbo.Odemeler', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.Odemeler
    (
        OdemeID      INT IDENTITY(1,1) NOT NULL,
        SiparisID    INT           NOT NULL,
        OdemeSiraNo  INT           NOT NULL,
        OdemeTuru    VARCHAR(20)   NOT NULL,
        TaksitSayisi INT           NOT NULL,
        OdemeTutari  DECIMAL(10,2) NOT NULL,

        CONSTRAINT PK_Odemeler PRIMARY KEY CLUSTERED (OdemeID),
        CONSTRAINT UQ_Odemeler_Siparis_Sira UNIQUE (SiparisID, OdemeSiraNo),
        CONSTRAINT FK_Odemeler_Siparisler
            FOREIGN KEY (SiparisID) REFERENCES dbo.Siparisler (SiparisID),
        CONSTRAINT CK_Odemeler_OdemeTuru CHECK (OdemeTuru IN
            ('credit_card', 'boleto', 'voucher', 'debit_card', 'not_defined')),
        CONSTRAINT CK_Odemeler_Degerler CHECK (TaksitSayisi >= 0 AND OdemeTutari >= 0)
    );
END;
GO

-- Kontrol: olusan tablolar
SELECT SCHEMA_NAME(schema_id) AS SemaAdi, name AS TabloAdi
FROM sys.tables
WHERE SCHEMA_NAME(schema_id) = N'dbo'
ORDER BY name;
GO
