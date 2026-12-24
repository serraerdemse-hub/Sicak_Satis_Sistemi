-- Proje: Sicak Satis Sistemi
-- Dosya: 09_create_field_sales_tables.sql
-- Aciklama: Sicak satisa ozgu tablolari olusturur ve mevcut tablolari saha
--           satisina uygun hale getirir. Olist bu bilgileri icermedigi icin
--           bu tablolar 11 numarali dosyada SIMULE EDILMIS test verisiyle doldurulur.
--
--   Kullanicilar, SatisTemsilcileri        : sisteme giris yapanlar ve saha personeli
--   Depolar, Araclar                       : stogun bulundugu yerler
--   Stoklar, StokHareketleri               : anlik stok ve her giris/cikis kaydi
--   Rotalar, RotaDuraklari                 : temsilcinin haftalik ziyaret plani
--   Ziyaretler                             : gerceklesen musteri ziyaretleri
--   Tahsilatlar                            : sahada alinan odemeler
--   MusteriTalepleri                       : istek, sikayet ve oneriler
--
--   Mevcut tablolarda yapilan degisiklikler:
--   Urunler          + UrunAdi, ListeFiyati
--   SiparisDetaylari + Miktar (Olist satirlari icin 1)
--   Siparisler       + SiparisKaynagi ('Olist' / 'Saha'), SatisTemsilciID, ZiyaretID
--                      OlistSiparisID artik bos olabilir (saha siparislerinde Olist kimligi yok)
--
-- Tablolar zaten varsa atlanir; dosya tekrar calistirilabilir.

USE SicakSatisDB;
GO

SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
GO

/* ==================== 1) Kullanicilar ==================== */
-- Sifreler acik metin olarak tutulmaz: rastgele tuz + SHA2_256 ozeti saklanir.
IF OBJECT_ID(N'dbo.Kullanicilar', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.Kullanicilar
    (
        KullaniciID  INT IDENTITY(1,1) NOT NULL,
        KullaniciAdi VARCHAR(50)    NOT NULL,
        SifreHash    VARBINARY(32)  NOT NULL,
        SifreTuzu    VARBINARY(16)  NOT NULL,
        AdSoyad      NVARCHAR(100)  NOT NULL,
        Rol          VARCHAR(20)    NOT NULL,
        AktifMi      BIT            NOT NULL CONSTRAINT DF_Kullanicilar_AktifMi DEFAULT (1),
        KayitTarihi  DATETIME2(0)   NOT NULL CONSTRAINT DF_Kullanicilar_KayitTarihi DEFAULT (SYSDATETIME()),

        CONSTRAINT PK_Kullanicilar PRIMARY KEY CLUSTERED (KullaniciID),
        CONSTRAINT UQ_Kullanicilar_KullaniciAdi UNIQUE (KullaniciAdi),
        CONSTRAINT CK_Kullanicilar_Rol CHECK (Rol IN ('Yonetici', 'SatisTemsilcisi'))
    );
END;
GO

/* ==================== 2) SatisTemsilcileri ==================== */
-- Ad soyad Kullanicilar tablosunda tutulur (tekrar etmemesi icin - 3NF).
IF OBJECT_ID(N'dbo.SatisTemsilcileri', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.SatisTemsilcileri
    (
        SatisTemsilciID  INT IDENTITY(1,1) NOT NULL,
        KullaniciID      INT           NOT NULL,
        Telefon          VARCHAR(20)   NULL,
        Bolge            NVARCHAR(100) NULL,
        IseBaslamaTarihi DATE          NULL,
        AktifMi          BIT           NOT NULL CONSTRAINT DF_SatisTemsilcileri_AktifMi DEFAULT (1),

        CONSTRAINT PK_SatisTemsilcileri PRIMARY KEY CLUSTERED (SatisTemsilciID),
        CONSTRAINT UQ_SatisTemsilcileri_KullaniciID UNIQUE (KullaniciID),
        CONSTRAINT FK_SatisTemsilcileri_Kullanicilar
            FOREIGN KEY (KullaniciID) REFERENCES dbo.Kullanicilar (KullaniciID)
    );
END;
GO

/* ==================== 3) Depolar ==================== */
IF OBJECT_ID(N'dbo.Depolar', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.Depolar
    (
        DepoID  INT IDENTITY(1,1) NOT NULL,
        DepoAdi NVARCHAR(100) NOT NULL,
        Sehir   NVARCHAR(100) NULL,
        Adres   NVARCHAR(250) NULL,
        AktifMi BIT NOT NULL CONSTRAINT DF_Depolar_AktifMi DEFAULT (1),

        CONSTRAINT PK_Depolar PRIMARY KEY CLUSTERED (DepoID),
        CONSTRAINT UQ_Depolar_DepoAdi UNIQUE (DepoAdi)
    );
END;
GO

/* ==================== 4) Araclar ==================== */
-- Her aracin bagli oldugu bir depo vardir; araca yukleme bu depodan yapilir.
-- Bir temsilciye en fazla bir arac atanabilir (filtreli UNIQUE indeks).
IF OBJECT_ID(N'dbo.Araclar', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.Araclar
    (
        AracID          INT IDENTITY(1,1) NOT NULL,
        Plaka           VARCHAR(15) NOT NULL,
        SatisTemsilciID INT         NULL,
        BagliDepoID     INT         NOT NULL,
        AktifMi         BIT         NOT NULL CONSTRAINT DF_Araclar_AktifMi DEFAULT (1),

        CONSTRAINT PK_Araclar PRIMARY KEY CLUSTERED (AracID),
        CONSTRAINT UQ_Araclar_Plaka UNIQUE (Plaka),
        CONSTRAINT FK_Araclar_SatisTemsilcileri
            FOREIGN KEY (SatisTemsilciID) REFERENCES dbo.SatisTemsilcileri (SatisTemsilciID),
        CONSTRAINT FK_Araclar_Depolar
            FOREIGN KEY (BagliDepoID) REFERENCES dbo.Depolar (DepoID)
    );

    CREATE UNIQUE NONCLUSTERED INDEX UX_Araclar_SatisTemsilciID
        ON dbo.Araclar (SatisTemsilciID)
        WHERE SatisTemsilciID IS NOT NULL;
END;
GO

/* ==================== 5) Stoklar ==================== */
-- Bir stok satiri ya bir depoya ya da bir araca aittir (ikisine birden degil).
-- Miktar hicbir zaman eksiye dusemez (CHECK). Bu tabloya dogrudan yazilmaz:
-- StokHareketleri'ne eklenen her kayit, trigger ile buraya yansitilir (dosya 10).
IF OBJECT_ID(N'dbo.Stoklar', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.Stoklar
    (
        StokID        INT IDENTITY(1,1) NOT NULL,
        UrunID        INT          NOT NULL,
        DepoID        INT          NULL,
        AracID        INT          NULL,
        Miktar        INT          NOT NULL CONSTRAINT DF_Stoklar_Miktar DEFAULT (0),
        SonGuncelleme DATETIME2(0) NOT NULL CONSTRAINT DF_Stoklar_SonGuncelleme DEFAULT (SYSDATETIME()),

        CONSTRAINT PK_Stoklar PRIMARY KEY CLUSTERED (StokID),
        CONSTRAINT FK_Stoklar_Urunler  FOREIGN KEY (UrunID) REFERENCES dbo.Urunler (UrunID),
        CONSTRAINT FK_Stoklar_Depolar  FOREIGN KEY (DepoID) REFERENCES dbo.Depolar (DepoID),
        CONSTRAINT FK_Stoklar_Araclar  FOREIGN KEY (AracID) REFERENCES dbo.Araclar (AracID),
        CONSTRAINT CK_Stoklar_Miktar   CHECK (Miktar >= 0),
        CONSTRAINT CK_Stoklar_Konum    CHECK ((DepoID IS NOT NULL AND AracID IS NULL)
                                           OR (DepoID IS NULL AND AracID IS NOT NULL))
    );

    CREATE UNIQUE NONCLUSTERED INDEX UX_Stoklar_Depo_Urun
        ON dbo.Stoklar (DepoID, UrunID) WHERE DepoID IS NOT NULL;

    CREATE UNIQUE NONCLUSTERED INDEX UX_Stoklar_Arac_Urun
        ON dbo.Stoklar (AracID, UrunID) WHERE AracID IS NOT NULL;
END;
GO

/* ==================== 6) Rotalar ==================== */
-- HaftaninGunu: 1 = Pazartesi ... 7 = Pazar. Temsilci basina gunde bir rota.
IF OBJECT_ID(N'dbo.Rotalar', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.Rotalar
    (
        RotaID          INT IDENTITY(1,1) NOT NULL,
        RotaAdi         NVARCHAR(100) NOT NULL,
        SatisTemsilciID INT           NOT NULL,
        HaftaninGunu    TINYINT       NOT NULL,
        AktifMi         BIT           NOT NULL CONSTRAINT DF_Rotalar_AktifMi DEFAULT (1),

        CONSTRAINT PK_Rotalar PRIMARY KEY CLUSTERED (RotaID),
        CONSTRAINT FK_Rotalar_SatisTemsilcileri
            FOREIGN KEY (SatisTemsilciID) REFERENCES dbo.SatisTemsilcileri (SatisTemsilciID),
        CONSTRAINT UQ_Rotalar_Temsilci_Gun UNIQUE (SatisTemsilciID, HaftaninGunu),
        CONSTRAINT CK_Rotalar_HaftaninGunu CHECK (HaftaninGunu BETWEEN 1 AND 7)
    );
END;
GO

/* ==================== 7) RotaDuraklari ==================== */
IF OBJECT_ID(N'dbo.RotaDuraklari', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.RotaDuraklari
    (
        RotaDurakID INT IDENTITY(1,1) NOT NULL,
        RotaID      INT NOT NULL,
        MusteriID   INT NOT NULL,
        SiraNo      INT NOT NULL,

        CONSTRAINT PK_RotaDuraklari PRIMARY KEY CLUSTERED (RotaDurakID),
        CONSTRAINT FK_RotaDuraklari_Rotalar    FOREIGN KEY (RotaID)    REFERENCES dbo.Rotalar (RotaID),
        CONSTRAINT FK_RotaDuraklari_Musteriler FOREIGN KEY (MusteriID) REFERENCES dbo.Musteriler (MusteriID),
        CONSTRAINT UQ_RotaDuraklari_Rota_Sira    UNIQUE (RotaID, SiraNo),
        CONSTRAINT UQ_RotaDuraklari_Rota_Musteri UNIQUE (RotaID, MusteriID),
        CONSTRAINT CK_RotaDuraklari_SiraNo CHECK (SiraNo > 0)
    );

    CREATE NONCLUSTERED INDEX IX_RotaDuraklari_MusteriID ON dbo.RotaDuraklari (MusteriID);
END;
GO

/* ==================== 8) Ziyaretler ==================== */
IF OBJECT_ID(N'dbo.Ziyaretler', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.Ziyaretler
    (
        ZiyaretID       INT IDENTITY(1,1) NOT NULL,
        SatisTemsilciID INT           NOT NULL,
        MusteriID       INT           NOT NULL,
        RotaDurakID     INT           NULL,      -- rota disi ziyaretlerde bos
        ZiyaretTarihi   DATETIME2(0)  NOT NULL CONSTRAINT DF_Ziyaretler_ZiyaretTarihi DEFAULT (SYSDATETIME()),
        Sonuc           VARCHAR(20)   NOT NULL,
        Notlar          NVARCHAR(500) NULL,

        CONSTRAINT PK_Ziyaretler PRIMARY KEY CLUSTERED (ZiyaretID),
        CONSTRAINT FK_Ziyaretler_SatisTemsilcileri
            FOREIGN KEY (SatisTemsilciID) REFERENCES dbo.SatisTemsilcileri (SatisTemsilciID),
        CONSTRAINT FK_Ziyaretler_Musteriler
            FOREIGN KEY (MusteriID) REFERENCES dbo.Musteriler (MusteriID),
        CONSTRAINT FK_Ziyaretler_RotaDuraklari
            FOREIGN KEY (RotaDurakID) REFERENCES dbo.RotaDuraklari (RotaDurakID),
        CONSTRAINT CK_Ziyaretler_Sonuc CHECK (Sonuc IN ('SatisYapildi', 'SatisYok', 'MusteriYok', 'Kapali'))
    );

    CREATE NONCLUSTERED INDEX IX_Ziyaretler_Temsilci_Tarih
        ON dbo.Ziyaretler (SatisTemsilciID, ZiyaretTarihi);

    CREATE NONCLUSTERED INDEX IX_Ziyaretler_MusteriID ON dbo.Ziyaretler (MusteriID);
END;
GO

/* ==================== 9) Mevcut tablolara eklenen sutunlar ==================== */

-- Urunler: Olist urun adi ve fiyati vermez. UrunAdi kategoriden turetilir,
-- ListeFiyati Olist'teki gercek satis fiyatlarinin ortalamasindan hesaplanir (dosya 11).
IF COL_LENGTH(N'dbo.Urunler', N'UrunAdi') IS NULL
    ALTER TABLE dbo.Urunler ADD UrunAdi NVARCHAR(150) NULL;
GO

IF COL_LENGTH(N'dbo.Urunler', N'ListeFiyati') IS NULL
    ALTER TABLE dbo.Urunler ADD ListeFiyati DECIMAL(10,2) NULL
        CONSTRAINT CK_Urunler_ListeFiyati CHECK (ListeFiyati IS NULL OR ListeFiyati >= 0);
GO

-- SiparisDetaylari: saha satisinda ayni urunden birden fazla adet tek satirda tutulur.
-- Olist satirlari her zaman 1 adettir (WITH VALUES mevcut satirlara 1 yazar).
IF COL_LENGTH(N'dbo.SiparisDetaylari', N'Miktar') IS NULL
    ALTER TABLE dbo.SiparisDetaylari ADD Miktar INT NOT NULL
        CONSTRAINT DF_SiparisDetaylari_Miktar DEFAULT (1) WITH VALUES
        CONSTRAINT CK_SiparisDetaylari_Miktar CHECK (Miktar > 0);
GO

-- Siparisler: siparisin nereden geldigi ve saha satisinda kimin, hangi ziyarette sattigi
IF COL_LENGTH(N'dbo.Siparisler', N'SiparisKaynagi') IS NULL
    ALTER TABLE dbo.Siparisler ADD SiparisKaynagi VARCHAR(10) NOT NULL
        CONSTRAINT DF_Siparisler_SiparisKaynagi DEFAULT ('Olist') WITH VALUES
        CONSTRAINT CK_Siparisler_SiparisKaynagi CHECK (SiparisKaynagi IN ('Olist', 'Saha'));
GO

IF COL_LENGTH(N'dbo.Siparisler', N'SatisTemsilciID') IS NULL
    ALTER TABLE dbo.Siparisler ADD SatisTemsilciID INT NULL
        CONSTRAINT FK_Siparisler_SatisTemsilcileri
            REFERENCES dbo.SatisTemsilcileri (SatisTemsilciID);
GO

IF COL_LENGTH(N'dbo.Siparisler', N'ZiyaretID') IS NULL
    ALTER TABLE dbo.Siparisler ADD ZiyaretID INT NULL
        CONSTRAINT FK_Siparisler_Ziyaretler REFERENCES dbo.Ziyaretler (ZiyaretID);
GO

-- OlistSiparisID: UNIQUE kisit yerine filtreli UNIQUE indeks, sutun bos olabilir
IF OBJECT_ID(N'dbo.UQ_Siparisler_OlistSiparisID', N'UQ') IS NOT NULL
    ALTER TABLE dbo.Siparisler DROP CONSTRAINT UQ_Siparisler_OlistSiparisID;
GO

IF COLUMNPROPERTY(OBJECT_ID(N'dbo.Siparisler'), N'OlistSiparisID', 'AllowsNull') = 0
    ALTER TABLE dbo.Siparisler ALTER COLUMN OlistSiparisID VARCHAR(32) NULL;
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes
               WHERE name = N'UX_Siparisler_OlistSiparisID'
                 AND object_id = OBJECT_ID(N'dbo.Siparisler'))
    CREATE UNIQUE NONCLUSTERED INDEX UX_Siparisler_OlistSiparisID
        ON dbo.Siparisler (OlistSiparisID) WHERE OlistSiparisID IS NOT NULL;
GO

-- Olist siparislerinde Olist kimligi zorunlu, saha siparislerinde temsilci zorunlu
IF OBJECT_ID(N'dbo.CK_Siparisler_KaynakAlanlari', N'C') IS NULL
    ALTER TABLE dbo.Siparisler ADD CONSTRAINT CK_Siparisler_KaynakAlanlari CHECK
    (
           (SiparisKaynagi = 'Olist' AND OlistSiparisID IS NOT NULL)
        OR (SiparisKaynagi = 'Saha'  AND SatisTemsilciID IS NOT NULL)
    );
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes
               WHERE name = N'IX_Siparisler_SatisTemsilciID'
                 AND object_id = OBJECT_ID(N'dbo.Siparisler'))
    CREATE NONCLUSTERED INDEX IX_Siparisler_SatisTemsilciID
        ON dbo.Siparisler (SatisTemsilciID) WHERE SatisTemsilciID IS NOT NULL;
GO

/* ==================== 10) StokHareketleri ==================== */
-- Miktar isaretlidir: giris (+), cikis (-). Araca yukleme iki satirdir:
-- depodan (-) ve araca (+).
IF OBJECT_ID(N'dbo.StokHareketleri', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.StokHareketleri
    (
        StokHareketID INT IDENTITY(1,1) NOT NULL,
        UrunID        INT           NOT NULL,
        DepoID        INT           NULL,
        AracID        INT           NULL,
        Miktar        INT           NOT NULL,
        HareketTuru   VARCHAR(20)   NOT NULL,
        SiparisID     INT           NULL,
        KullaniciID   INT           NULL,
        Aciklama      NVARCHAR(200) NULL,
        HareketTarihi DATETIME2(0)  NOT NULL CONSTRAINT DF_StokHareketleri_HareketTarihi DEFAULT (SYSDATETIME()),

        CONSTRAINT PK_StokHareketleri PRIMARY KEY CLUSTERED (StokHareketID),
        CONSTRAINT FK_StokHareketleri_Urunler     FOREIGN KEY (UrunID)      REFERENCES dbo.Urunler (UrunID),
        CONSTRAINT FK_StokHareketleri_Depolar     FOREIGN KEY (DepoID)      REFERENCES dbo.Depolar (DepoID),
        CONSTRAINT FK_StokHareketleri_Araclar     FOREIGN KEY (AracID)      REFERENCES dbo.Araclar (AracID),
        CONSTRAINT FK_StokHareketleri_Siparisler  FOREIGN KEY (SiparisID)   REFERENCES dbo.Siparisler (SiparisID),
        CONSTRAINT FK_StokHareketleri_Kullanicilar FOREIGN KEY (KullaniciID) REFERENCES dbo.Kullanicilar (KullaniciID),
        CONSTRAINT CK_StokHareketleri_Miktar CHECK (Miktar <> 0),
        CONSTRAINT CK_StokHareketleri_Konum  CHECK ((DepoID IS NOT NULL AND AracID IS NULL)
                                                 OR (DepoID IS NULL AND AracID IS NOT NULL)),
        CONSTRAINT CK_StokHareketleri_Tur CHECK (HareketTuru IN
            ('DepoGiris', 'AracaYukleme', 'AractanIade', 'Satis', 'SayimDuzeltme'))
    );

    CREATE NONCLUSTERED INDEX IX_StokHareketleri_Urun_Tarih
        ON dbo.StokHareketleri (UrunID, HareketTarihi);

    CREATE NONCLUSTERED INDEX IX_StokHareketleri_SiparisID
        ON dbo.StokHareketleri (SiparisID) WHERE SiparisID IS NOT NULL;
END;
GO

/* ==================== 11) Tahsilatlar ==================== */
-- Olist'teki Odemeler e-ticaret odemesidir; Tahsilatlar ise saha temsilcisinin
-- musteriden fiilen aldigi paradir. Bir satisin bir kismi pesin, kalani sonra
-- tahsil edilebilir (vadeli satis).
IF OBJECT_ID(N'dbo.Tahsilatlar', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.Tahsilatlar
    (
        TahsilatID      INT IDENTITY(1,1) NOT NULL,
        MusteriID       INT           NOT NULL,
        SatisTemsilciID INT           NULL,
        SiparisID       INT           NULL,
        ZiyaretID       INT           NULL,
        Tutar           DECIMAL(10,2) NOT NULL,
        TahsilatTuru    VARCHAR(20)   NOT NULL,
        TahsilatTarihi  DATETIME2(0)  NOT NULL CONSTRAINT DF_Tahsilatlar_TahsilatTarihi DEFAULT (SYSDATETIME()),
        Aciklama        NVARCHAR(200) NULL,

        CONSTRAINT PK_Tahsilatlar PRIMARY KEY CLUSTERED (TahsilatID),
        CONSTRAINT FK_Tahsilatlar_Musteriler        FOREIGN KEY (MusteriID)       REFERENCES dbo.Musteriler (MusteriID),
        CONSTRAINT FK_Tahsilatlar_SatisTemsilcileri FOREIGN KEY (SatisTemsilciID) REFERENCES dbo.SatisTemsilcileri (SatisTemsilciID),
        CONSTRAINT FK_Tahsilatlar_Siparisler        FOREIGN KEY (SiparisID)       REFERENCES dbo.Siparisler (SiparisID),
        CONSTRAINT FK_Tahsilatlar_Ziyaretler        FOREIGN KEY (ZiyaretID)       REFERENCES dbo.Ziyaretler (ZiyaretID),
        CONSTRAINT CK_Tahsilatlar_Tutar CHECK (Tutar > 0),
        CONSTRAINT CK_Tahsilatlar_Tur   CHECK (TahsilatTuru IN ('Nakit', 'KrediKarti', 'Havale'))
    );

    CREATE NONCLUSTERED INDEX IX_Tahsilatlar_MusteriID ON dbo.Tahsilatlar (MusteriID);
    CREATE NONCLUSTERED INDEX IX_Tahsilatlar_Temsilci_Tarih ON dbo.Tahsilatlar (SatisTemsilciID, TahsilatTarihi);
END;
GO

/* ==================== 12) MusteriTalepleri ==================== */
IF OBJECT_ID(N'dbo.MusteriTalepleri', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.MusteriTalepleri
    (
        TalepID          INT IDENTITY(1,1) NOT NULL,
        MusteriID        INT            NOT NULL,
        SatisTemsilciID  INT            NULL,
        ZiyaretID        INT            NULL,
        TalepTuru        VARCHAR(20)    NOT NULL,
        Aciklama         NVARCHAR(1000) NOT NULL,
        Durum            VARCHAR(20)    NOT NULL CONSTRAINT DF_MusteriTalepleri_Durum DEFAULT ('Acik'),
        OlusturmaTarihi  DATETIME2(0)   NOT NULL CONSTRAINT DF_MusteriTalepleri_OlusturmaTarihi DEFAULT (SYSDATETIME()),
        GuncellemeTarihi DATETIME2(0)   NULL,
        CozumTarihi      DATETIME2(0)   NULL,

        CONSTRAINT PK_MusteriTalepleri PRIMARY KEY CLUSTERED (TalepID),
        CONSTRAINT FK_MusteriTalepleri_Musteriler        FOREIGN KEY (MusteriID)       REFERENCES dbo.Musteriler (MusteriID),
        CONSTRAINT FK_MusteriTalepleri_SatisTemsilcileri FOREIGN KEY (SatisTemsilciID) REFERENCES dbo.SatisTemsilcileri (SatisTemsilciID),
        CONSTRAINT FK_MusteriTalepleri_Ziyaretler        FOREIGN KEY (ZiyaretID)       REFERENCES dbo.Ziyaretler (ZiyaretID),
        CONSTRAINT CK_MusteriTalepleri_Tur   CHECK (TalepTuru IN ('Istek', 'Sikayet', 'Oneri', 'UrunTalebi')),
        CONSTRAINT CK_MusteriTalepleri_Durum CHECK (Durum IN ('Acik', 'Inceleniyor', 'Cozuldu', 'Reddedildi'))
    );

    CREATE NONCLUSTERED INDEX IX_MusteriTalepleri_MusteriID ON dbo.MusteriTalepleri (MusteriID);
    CREATE NONCLUSTERED INDEX IX_MusteriTalepleri_Durum ON dbo.MusteriTalepleri (Durum);
END;
GO

-- Kontrol: veritabanindaki tum tablolar ve satir sayilari
SELECT
    SCHEMA_NAME(t.schema_id) AS SemaAdi,
    t.name                   AS TabloAdi,
    SUM(p.rows)              AS SatirSayisi
FROM sys.tables AS t
JOIN sys.partitions AS p ON p.object_id = t.object_id AND p.index_id IN (0, 1)
GROUP BY t.schema_id, t.name
ORDER BY SemaAdi, TabloAdi;
GO
