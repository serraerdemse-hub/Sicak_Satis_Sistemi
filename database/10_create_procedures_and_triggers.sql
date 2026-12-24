-- Proje: Sicak Satis Sistemi
-- Dosya: 10_create_procedures_and_triggers.sql
-- Aciklama: Is kurallarini veritabaninda uygulayan fonksiyon, trigger ve
--           stored procedure'leri olusturur. CREATE OR ALTER kullanildigi icin
--           tekrar calistirilabilir (SQL Server 2016 SP1 ve sonrasi).
--
--   Fonksiyonlar
--     fn_HaftaGunu            : tarihin haftanin kacinci gunu oldugu (1 = Pazartesi)
--     fn_MusteriBakiye        : musterinin saha satislarindan kalan borcu
--   Trigger'lar
--     trg_StokHareketleri_StokGuncelle : her stok hareketini Stoklar tablosuna yansitir,
--                                        stok eksiye duserse islemi geri alir
--     trg_MusteriTalepleri_Guncelleme  : talep guncellenince tarihleri otomatik yazar
--   Procedure'ler
--     sp_KullaniciEkle, sp_KullaniciGiris
--     sp_DepoyaStokGirisi, sp_AracaStokYukle
--     sp_ZiyaretKaydet, sp_SatisYap, sp_SatisYapJson, sp_TahsilatYap
--     sp_TalepOlustur, sp_TalepDurumGuncelle
--     sp_GunlukRota, sp_GunlukTemsilciRaporu
--
-- Hata kodlari (THROW): 50001-50099 arasi bu projeye aittir.

USE SicakSatisDB;
GO

SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
GO

/* ====================================================================
   TABLO TIPI: satis kalemleri (procedure'e liste halinde parametre gecmek icin)
   Tip kullanimdayken degistirilemez; bu yuzden yalnizca yoksa olusturulur.
==================================================================== */
IF TYPE_ID(N'dbo.SatisKalemiTipi') IS NULL
    CREATE TYPE dbo.SatisKalemiTipi AS TABLE
    (
        UrunID     INT           NOT NULL PRIMARY KEY,
        Miktar     INT           NOT NULL CHECK (Miktar > 0),
        BirimFiyat DECIMAL(10,2) NULL      -- bos birakilirsa urunun liste fiyati kullanilir
    );
GO

/* ====================================================================
   FONKSIYONLAR
==================================================================== */

-- @@DATEFIRST ayarindan bagimsiz olarak Pazartesi = 1, Pazar = 7 dondurur.
CREATE OR ALTER FUNCTION dbo.fn_HaftaGunu (@Tarih DATE)
RETURNS TINYINT
AS
BEGIN
    RETURN CAST(((DATEPART(WEEKDAY, @Tarih) + @@DATEFIRST - 2) % 7) + 1 AS TINYINT);
END;
GO

-- Saha satislarinin toplam tutari - yapilan tahsilatlar = musterinin borcu
CREATE OR ALTER FUNCTION dbo.fn_MusteriBakiye (@MusteriID INT)
RETURNS DECIMAL(12,2)
AS
BEGIN
    DECLARE @Satis DECIMAL(12,2), @Tahsilat DECIMAL(12,2);

    SELECT @Satis = ISNULL(SUM(SD.BirimFiyat * SD.Miktar + SD.KargoUcreti), 0)
    FROM dbo.Siparisler AS S
    JOIN dbo.SiparisDetaylari AS SD ON SD.SiparisID = S.SiparisID
    WHERE S.MusteriID = @MusteriID
      AND S.SiparisKaynagi = 'Saha'
      AND S.SiparisDurumu <> 'canceled';

    SELECT @Tahsilat = ISNULL(SUM(Tutar), 0)
    FROM dbo.Tahsilatlar
    WHERE MusteriID = @MusteriID;

    RETURN @Satis - @Tahsilat;
END;
GO

/* ====================================================================
   TRIGGER: stok hareketi -> Stoklar
   Stoklar tablosu yalnizca bu trigger ile degisir. Boylece her stok
   degisikliginin bir hareket kaydi (kim, ne zaman, neden) olur.
   Birden fazla satir ayni anda eklendiginde de dogru calisir.
==================================================================== */
CREATE OR ALTER TRIGGER dbo.trg_StokHareketleri_StokGuncelle
ON dbo.StokHareketleri
AFTER INSERT
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @Degisim TABLE
    (
        UrunID INT NOT NULL,
        DepoID INT NULL,
        AracID INT NULL,
        Miktar INT NOT NULL
    );

    INSERT INTO @Degisim (UrunID, DepoID, AracID, Miktar)
    SELECT UrunID, DepoID, AracID, SUM(Miktar)
    FROM inserted
    GROUP BY UrunID, DepoID, AracID;

    -- Stok eksiye dusecek mi? Dusecekse anlasilir bir hata ver ve islemi geri al.
    IF EXISTS
    (
        SELECT 1
        FROM @Degisim AS D
        LEFT JOIN dbo.Stoklar AS S
          ON S.UrunID = D.UrunID
         AND ((S.DepoID = D.DepoID) OR (S.DepoID IS NULL AND D.DepoID IS NULL))
         AND ((S.AracID = D.AracID) OR (S.AracID IS NULL AND D.AracID IS NULL))
        WHERE ISNULL(S.Miktar, 0) + D.Miktar < 0
    )
    BEGIN
        DECLARE @Mesaj NVARCHAR(400);

        SELECT TOP 1 @Mesaj = N'Yetersiz stok. UrunID: ' + CAST(D.UrunID AS NVARCHAR(10))
            + N', mevcut: ' + CAST(ISNULL(S.Miktar, 0) AS NVARCHAR(10))
            + N', istenen: ' + CAST(-D.Miktar AS NVARCHAR(10))
        FROM @Degisim AS D
        LEFT JOIN dbo.Stoklar AS S
          ON S.UrunID = D.UrunID
         AND ((S.DepoID = D.DepoID) OR (S.DepoID IS NULL AND D.DepoID IS NULL))
         AND ((S.AracID = D.AracID) OR (S.AracID IS NULL AND D.AracID IS NULL))
        WHERE ISNULL(S.Miktar, 0) + D.Miktar < 0;

        THROW 50001, @Mesaj, 1;
    END;

    -- Var olan stok satirlarini guncelle
    UPDATE S
    SET S.Miktar = S.Miktar + D.Miktar,
        S.SonGuncelleme = SYSDATETIME()
    FROM dbo.Stoklar AS S
    JOIN @Degisim AS D
      ON S.UrunID = D.UrunID
     AND ((S.DepoID = D.DepoID) OR (S.DepoID IS NULL AND D.DepoID IS NULL))
     AND ((S.AracID = D.AracID) OR (S.AracID IS NULL AND D.AracID IS NULL));

    -- Ilk kez stoga giren urunler icin yeni satir ac
    INSERT INTO dbo.Stoklar (UrunID, DepoID, AracID, Miktar)
    SELECT D.UrunID, D.DepoID, D.AracID, D.Miktar
    FROM @Degisim AS D
    WHERE NOT EXISTS
    (
        SELECT 1 FROM dbo.Stoklar AS S
        WHERE S.UrunID = D.UrunID
          AND ((S.DepoID = D.DepoID) OR (S.DepoID IS NULL AND D.DepoID IS NULL))
          AND ((S.AracID = D.AracID) OR (S.AracID IS NULL AND D.AracID IS NULL))
    );
END;
GO

/* ====================================================================
   TRIGGER: talep guncellenince tarihleri otomatik doldur
==================================================================== */
CREATE OR ALTER TRIGGER dbo.trg_MusteriTalepleri_Guncelleme
ON dbo.MusteriTalepleri
AFTER UPDATE
AS
BEGIN
    SET NOCOUNT ON;
    IF TRIGGER_NESTLEVEL() > 1 RETURN;

    UPDATE T
    SET T.GuncellemeTarihi = SYSDATETIME(),
        T.CozumTarihi = CASE
                            WHEN i.Durum IN ('Cozuldu', 'Reddedildi') AND d.Durum <> i.Durum
                                THEN SYSDATETIME()
                            WHEN i.Durum IN ('Acik', 'Inceleniyor')
                                THEN NULL
                            ELSE T.CozumTarihi
                        END
    FROM dbo.MusteriTalepleri AS T
    JOIN inserted AS i ON i.TalepID = T.TalepID
    JOIN deleted  AS d ON d.TalepID = T.TalepID;
END;
GO

/* ====================================================================
   KULLANICI ISLEMLERI
==================================================================== */
CREATE OR ALTER PROCEDURE dbo.sp_KullaniciEkle
    @KullaniciAdi VARCHAR(50),
    @Sifre        NVARCHAR(100),
    @AdSoyad      NVARCHAR(100),
    @Rol          VARCHAR(20),
    @KullaniciID  INT OUTPUT
AS
BEGIN
    SET NOCOUNT ON;

    IF LEN(@Sifre) < 6
        THROW 50002, N'Sifre en az 6 karakter olmali.', 1;

    DECLARE @Tuz VARBINARY(16) = CRYPT_GEN_RANDOM(16);

    INSERT INTO dbo.Kullanicilar (KullaniciAdi, SifreHash, SifreTuzu, AdSoyad, Rol)
    VALUES (@KullaniciAdi,
            HASHBYTES('SHA2_256', @Tuz + CAST(@Sifre AS VARBINARY(200))),
            @Tuz, @AdSoyad, @Rol);

    SET @KullaniciID = SCOPE_IDENTITY();
END;
GO

-- Sifre dogruysa kullanicinin bilgilerini dondurur, yanlissa bos sonuc doner.
CREATE OR ALTER PROCEDURE dbo.sp_KullaniciGiris
    @KullaniciAdi VARCHAR(50),
    @Sifre        NVARCHAR(100)
AS
BEGIN
    SET NOCOUNT ON;

    SELECT
        K.KullaniciID,
        K.KullaniciAdi,
        K.AdSoyad,
        K.Rol,
        ST.SatisTemsilciID
    FROM dbo.Kullanicilar AS K
    LEFT JOIN dbo.SatisTemsilcileri AS ST ON ST.KullaniciID = K.KullaniciID AND ST.AktifMi = 1
    WHERE K.KullaniciAdi = @KullaniciAdi
      AND K.AktifMi = 1
      AND K.SifreHash = HASHBYTES('SHA2_256', K.SifreTuzu + CAST(@Sifre AS VARBINARY(200)));
END;
GO

/* ====================================================================
   STOK ISLEMLERI
   Procedure'ler yalnizca StokHareketleri'ne yazar; Stoklar'i trigger gunceller.
==================================================================== */
CREATE OR ALTER PROCEDURE dbo.sp_DepoyaStokGirisi
    @DepoID      INT,
    @UrunID      INT,
    @Miktar      INT,
    @KullaniciID INT = NULL,
    @Aciklama    NVARCHAR(200) = NULL
AS
BEGIN
    SET NOCOUNT ON;

    IF @Miktar <= 0
        THROW 50003, N'Miktar sifirdan buyuk olmali.', 1;

    INSERT INTO dbo.StokHareketleri (UrunID, DepoID, Miktar, HareketTuru, KullaniciID, Aciklama)
    VALUES (@UrunID, @DepoID, @Miktar, 'DepoGiris', @KullaniciID, @Aciklama);
END;
GO

-- Aracin bagli oldugu depodan araca urun yukler. Iki hareket tek INSERT'te
-- eklenir; depoda yeterli stok yoksa trigger hata verir ve ikisi de geri alinir.
CREATE OR ALTER PROCEDURE dbo.sp_AracaStokYukle
    @AracID      INT,
    @UrunID      INT,
    @Miktar      INT,
    @KullaniciID INT = NULL
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    IF @Miktar <= 0
        THROW 50003, N'Miktar sifirdan buyuk olmali.', 1;

    DECLARE @DepoID INT = (SELECT BagliDepoID FROM dbo.Araclar WHERE AracID = @AracID AND AktifMi = 1);

    IF @DepoID IS NULL
        THROW 50004, N'Arac bulunamadi veya aktif degil.', 1;

    INSERT INTO dbo.StokHareketleri (UrunID, DepoID, AracID, Miktar, HareketTuru, KullaniciID)
    VALUES
        (@UrunID, @DepoID, NULL,    -@Miktar, 'AracaYukleme', @KullaniciID),
        (@UrunID, NULL,    @AracID,  @Miktar, 'AracaYukleme', @KullaniciID);
END;
GO

/* ====================================================================
   ZIYARET
==================================================================== */
CREATE OR ALTER PROCEDURE dbo.sp_ZiyaretKaydet
    @SatisTemsilciID INT,
    @MusteriID       INT,
    @Sonuc           VARCHAR(20),
    @Notlar          NVARCHAR(500) = NULL,
    @RotaDurakID     INT = NULL,
    @ZiyaretTarihi   DATETIME2(0) = NULL,
    @ZiyaretID       INT OUTPUT
AS
BEGIN
    SET NOCOUNT ON;

    -- Rota duragi verildiyse gercekten bu musteriye ve bu temsilcinin rotasina ait olmali
    IF @RotaDurakID IS NOT NULL AND NOT EXISTS
    (
        SELECT 1
        FROM dbo.RotaDuraklari AS RD
        JOIN dbo.Rotalar AS R ON R.RotaID = RD.RotaID
        WHERE RD.RotaDurakID = @RotaDurakID
          AND RD.MusteriID = @MusteriID
          AND R.SatisTemsilciID = @SatisTemsilciID
    )
        THROW 50005, N'Rota duragi bu musteri ve temsilciyle eslesmiyor.', 1;

    INSERT INTO dbo.Ziyaretler (SatisTemsilciID, MusteriID, RotaDurakID, ZiyaretTarihi, Sonuc, Notlar)
    VALUES (@SatisTemsilciID, @MusteriID, @RotaDurakID,
            ISNULL(@ZiyaretTarihi, SYSDATETIME()), @Sonuc, @Notlar);

    SET @ZiyaretID = SCOPE_IDENTITY();
END;
GO

/* ====================================================================
   SATIS (projenin ana islemi)
   Tek bir TRANSACTION icinde:
     1) Siparis olusturulur (kaynak = 'Saha')
     2) Siparis kalemleri eklenir
     3) Temsilcinin aracindan stok dusulur (trigger yetersiz stokta hata verir)
     4) Ziyaret sonucu 'SatisYapildi' yapilir
     5) Pesin odeme varsa tahsilat kaydedilir
   Herhangi bir adim basarisiz olursa hicbiri kaydedilmez.
==================================================================== */
CREATE OR ALTER PROCEDURE dbo.sp_SatisYap
    @ZiyaretID      INT,
    @Kalemler       dbo.SatisKalemiTipi READONLY,
    @TahsilatTutari DECIMAL(10,2) = 0,
    @TahsilatTuru   VARCHAR(20) = NULL,
    @KullaniciID    INT = NULL,
    @SiparisID      INT OUTPUT
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    DECLARE @TemsilciID INT, @MusteriID INT, @Tarih DATETIME2(0), @AracID INT, @Toplam DECIMAL(12,2);

    SELECT @TemsilciID = SatisTemsilciID, @MusteriID = MusteriID, @Tarih = ZiyaretTarihi
    FROM dbo.Ziyaretler
    WHERE ZiyaretID = @ZiyaretID;

    IF @TemsilciID IS NULL
        THROW 50010, N'Ziyaret bulunamadi.', 1;

    IF EXISTS (SELECT 1 FROM dbo.Siparisler WHERE ZiyaretID = @ZiyaretID)
        THROW 50011, N'Bu ziyaret icin zaten satis kaydedilmis.', 1;

    SELECT @AracID = AracID FROM dbo.Araclar
    WHERE SatisTemsilciID = @TemsilciID AND AktifMi = 1;

    IF @AracID IS NULL
        THROW 50012, N'Temsilciye atanmis aktif arac yok.', 1;

    IF NOT EXISTS (SELECT 1 FROM @Kalemler)
        THROW 50013, N'Satista en az bir urun olmali.', 1;

    IF EXISTS (SELECT 1 FROM @Kalemler AS K
               LEFT JOIN dbo.Urunler AS U ON U.UrunID = K.UrunID
               WHERE U.UrunID IS NULL OR COALESCE(K.BirimFiyat, U.ListeFiyati) IS NULL)
        THROW 50014, N'Urun bulunamadi veya fiyati tanimli degil.', 1;

    SELECT @Toplam = SUM(K.Miktar * COALESCE(K.BirimFiyat, U.ListeFiyati))
    FROM @Kalemler AS K
    JOIN dbo.Urunler AS U ON U.UrunID = K.UrunID;

    SET @TahsilatTutari = ISNULL(@TahsilatTutari, 0);

    IF @TahsilatTutari < 0 OR @TahsilatTutari > @Toplam
        THROW 50015, N'Pesin tahsilat 0 ile satis tutari arasinda olmali.', 1;

    IF @TahsilatTutari > 0 AND @TahsilatTuru IS NULL
        THROW 50016, N'Tahsilat turu secilmeli.', 1;

    BEGIN TRY
        BEGIN TRANSACTION;

        INSERT INTO dbo.Siparisler
            (OlistSiparisID, MusteriID, OlistMusteriID, SiparisDurumu, SiparisTarihi,
             OnayTarihi, TeslimTarihi, SiparisKaynagi, SatisTemsilciID, ZiyaretID)
        VALUES
            (NULL, @MusteriID, NULL, 'delivered', @Tarih,
             @Tarih, @Tarih, 'Saha', @TemsilciID, @ZiyaretID);

        SET @SiparisID = SCOPE_IDENTITY();

        INSERT INTO dbo.SiparisDetaylari
            (SiparisID, SiparisKalemNo, UrunID, BirimFiyat, KargoUcreti, Miktar)
        SELECT
            @SiparisID,
            ROW_NUMBER() OVER (ORDER BY K.UrunID),
            K.UrunID,
            COALESCE(K.BirimFiyat, U.ListeFiyati),
            0,
            K.Miktar
        FROM @Kalemler AS K
        JOIN dbo.Urunler AS U ON U.UrunID = K.UrunID;

        -- Stoktan dus (yetersizse trigger 50001 hatasi verir)
        INSERT INTO dbo.StokHareketleri (UrunID, AracID, Miktar, HareketTuru, SiparisID, KullaniciID, HareketTarihi)
        SELECT K.UrunID, @AracID, -K.Miktar, 'Satis', @SiparisID, @KullaniciID, @Tarih
        FROM @Kalemler AS K;

        UPDATE dbo.Ziyaretler SET Sonuc = 'SatisYapildi' WHERE ZiyaretID = @ZiyaretID;

        IF @TahsilatTutari > 0
            INSERT INTO dbo.Tahsilatlar
                (MusteriID, SatisTemsilciID, SiparisID, ZiyaretID, Tutar, TahsilatTuru, TahsilatTarihi)
            VALUES
                (@MusteriID, @TemsilciID, @SiparisID, @ZiyaretID, @TahsilatTutari, @TahsilatTuru, @Tarih);

        COMMIT TRANSACTION;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        THROW;
    END CATCH;
END;
GO

-- Uygulamadan cagirmak icin: kalemler JSON metni olarak gelir.
-- Ornek: N'[{"UrunID":12,"Miktar":3},{"UrunID":40,"Miktar":1,"BirimFiyat":25.50}]'
CREATE OR ALTER PROCEDURE dbo.sp_SatisYapJson
    @ZiyaretID      INT,
    @KalemlerJson   NVARCHAR(MAX),
    @TahsilatTutari DECIMAL(10,2) = 0,
    @TahsilatTuru   VARCHAR(20) = NULL,
    @KullaniciID    INT = NULL,
    @SiparisID      INT OUTPUT
AS
BEGIN
    SET NOCOUNT ON;

    IF ISJSON(@KalemlerJson) <> 1
        THROW 50017, N'Kalem listesi gecerli bir JSON degil.', 1;

    DECLARE @Kalemler dbo.SatisKalemiTipi;

    -- Ayni urun iki kez gonderildiyse miktarlari topla
    INSERT INTO @Kalemler (UrunID, Miktar, BirimFiyat)
    SELECT UrunID, SUM(Miktar), MAX(BirimFiyat)
    FROM OPENJSON(@KalemlerJson)
         WITH (UrunID INT '$.UrunID', Miktar INT '$.Miktar', BirimFiyat DECIMAL(10,2) '$.BirimFiyat')
    WHERE UrunID IS NOT NULL AND Miktar > 0
    GROUP BY UrunID;

    EXEC dbo.sp_SatisYap
        @ZiyaretID      = @ZiyaretID,
        @Kalemler       = @Kalemler,
        @TahsilatTutari = @TahsilatTutari,
        @TahsilatTuru   = @TahsilatTuru,
        @KullaniciID    = @KullaniciID,
        @SiparisID      = @SiparisID OUTPUT;
END;
GO

/* ====================================================================
   TAHSILAT (onceki satislardan kalan borcun tahsili)
==================================================================== */
CREATE OR ALTER PROCEDURE dbo.sp_TahsilatYap
    @MusteriID       INT,
    @SatisTemsilciID INT,
    @Tutar           DECIMAL(10,2),
    @TahsilatTuru    VARCHAR(20),
    @ZiyaretID       INT = NULL,
    @Aciklama        NVARCHAR(200) = NULL,
    @TahsilatTarihi  DATETIME2(0) = NULL,
    @TahsilatID      INT OUTPUT
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @Bakiye DECIMAL(12,2) = dbo.fn_MusteriBakiye(@MusteriID);

    IF @Tutar <= 0
        THROW 50020, N'Tahsilat tutari sifirdan buyuk olmali.', 1;

    IF @Tutar > @Bakiye
    BEGIN
        DECLARE @Mesaj NVARCHAR(200) = N'Tahsilat tutari musterinin borcundan buyuk olamaz. Guncel borc: '
            + CAST(@Bakiye AS NVARCHAR(20));
        THROW 50021, @Mesaj, 1;
    END;

    INSERT INTO dbo.Tahsilatlar
        (MusteriID, SatisTemsilciID, ZiyaretID, Tutar, TahsilatTuru, TahsilatTarihi, Aciklama)
    VALUES
        (@MusteriID, @SatisTemsilciID, @ZiyaretID, @Tutar, @TahsilatTuru,
         ISNULL(@TahsilatTarihi, SYSDATETIME()), @Aciklama);

    SET @TahsilatID = SCOPE_IDENTITY();
END;
GO

/* ====================================================================
   MUSTERI TALEPLERI
==================================================================== */
CREATE OR ALTER PROCEDURE dbo.sp_TalepOlustur
    @MusteriID       INT,
    @TalepTuru       VARCHAR(20),
    @Aciklama        NVARCHAR(1000),
    @SatisTemsilciID INT = NULL,
    @ZiyaretID       INT = NULL,
    @TalepID         INT OUTPUT
AS
BEGIN
    SET NOCOUNT ON;

    IF LEN(LTRIM(RTRIM(ISNULL(@Aciklama, N'')))) = 0
        THROW 50030, N'Talep aciklamasi bos olamaz.', 1;

    INSERT INTO dbo.MusteriTalepleri (MusteriID, SatisTemsilciID, ZiyaretID, TalepTuru, Aciklama)
    VALUES (@MusteriID, @SatisTemsilciID, @ZiyaretID, @TalepTuru, LTRIM(RTRIM(@Aciklama)));

    SET @TalepID = SCOPE_IDENTITY();
END;
GO

CREATE OR ALTER PROCEDURE dbo.sp_TalepDurumGuncelle
    @TalepID INT,
    @Durum   VARCHAR(20)
AS
BEGIN
    SET NOCOUNT ON;

    UPDATE dbo.MusteriTalepleri SET Durum = @Durum WHERE TalepID = @TalepID;

    IF @@ROWCOUNT = 0
        THROW 50031, N'Talep bulunamadi.', 1;
END;
GO

/* ====================================================================
   RAPORLAR
==================================================================== */

-- Temsilcinin verilen gundeki rotasi: duraklar, musteri bilgisi, o gun ziyaret
-- edilip edilmedigi ve musterinin guncel borcu
CREATE OR ALTER PROCEDURE dbo.sp_GunlukRota
    @SatisTemsilciID INT,
    @Tarih           DATE = NULL
AS
BEGIN
    SET NOCOUNT ON;

    SET @Tarih = ISNULL(@Tarih, CAST(SYSDATETIME() AS DATE));

    SELECT
        R.RotaID,
        R.RotaAdi,
        RD.RotaDurakID,
        RD.SiraNo,
        M.MusteriID,
        M.Sehir,
        M.Mahalle,
        M.PostaKodu,
        dbo.fn_MusteriBakiye(M.MusteriID) AS Bakiye,
        Z.ZiyaretID,
        Z.Sonuc AS ZiyaretSonucu,
        Z.ZiyaretTarihi
    FROM dbo.Rotalar AS R
    JOIN dbo.RotaDuraklari AS RD ON RD.RotaID = R.RotaID
    JOIN dbo.Musteriler AS M ON M.MusteriID = RD.MusteriID
    OUTER APPLY
    (
        SELECT TOP 1 ZiyaretID, Sonuc, ZiyaretTarihi
        FROM dbo.Ziyaretler AS Z
        WHERE Z.RotaDurakID = RD.RotaDurakID
          AND Z.ZiyaretTarihi >= @Tarih
          AND Z.ZiyaretTarihi <  DATEADD(DAY, 1, @Tarih)
        ORDER BY Z.ZiyaretTarihi DESC
    ) AS Z
    WHERE R.SatisTemsilciID = @SatisTemsilciID
      AND R.AktifMi = 1
      AND R.HaftaninGunu = dbo.fn_HaftaGunu(@Tarih)
    ORDER BY RD.SiraNo;
END;
GO

-- Gun sonu raporu: 4 sonuc kumesi dondurur
--   1) ziyaret ozeti  2) satis ozeti  3) tahsilat ozeti  4) aracta azalan stok
CREATE OR ALTER PROCEDURE dbo.sp_GunlukTemsilciRaporu
    @SatisTemsilciID INT,
    @Tarih           DATE = NULL
AS
BEGIN
    SET NOCOUNT ON;

    SET @Tarih = ISNULL(@Tarih, CAST(SYSDATETIME() AS DATE));
    DECLARE @Bitis DATE = DATEADD(DAY, 1, @Tarih);

    -- 1) Ziyaretler
    SELECT
        COUNT(*) AS ToplamZiyaret,
        SUM(CASE WHEN Sonuc = 'SatisYapildi' THEN 1 ELSE 0 END) AS SatisYapilan,
        SUM(CASE WHEN Sonuc = 'SatisYok'     THEN 1 ELSE 0 END) AS SatisYok,
        SUM(CASE WHEN Sonuc = 'MusteriYok'   THEN 1 ELSE 0 END) AS MusteriYok,
        SUM(CASE WHEN Sonuc = 'Kapali'       THEN 1 ELSE 0 END) AS Kapali
    FROM dbo.Ziyaretler
    WHERE SatisTemsilciID = @SatisTemsilciID
      AND ZiyaretTarihi >= @Tarih AND ZiyaretTarihi < @Bitis;

    -- 2) Satislar
    SELECT
        COUNT(DISTINCT S.SiparisID)                     AS SatisSayisi,
        ISNULL(SUM(SD.Miktar), 0)                       AS SatilanAdet,
        ISNULL(SUM(SD.Miktar * SD.BirimFiyat), 0)       AS SatisTutari
    FROM dbo.Siparisler AS S
    JOIN dbo.SiparisDetaylari AS SD ON SD.SiparisID = S.SiparisID
    WHERE S.SatisTemsilciID = @SatisTemsilciID
      AND S.SiparisKaynagi = 'Saha'
      AND S.SiparisTarihi >= @Tarih AND S.SiparisTarihi < @Bitis;

    -- 3) Tahsilatlar (ture gore)
    SELECT TahsilatTuru, COUNT(*) AS Adet, SUM(Tutar) AS Tutar
    FROM dbo.Tahsilatlar
    WHERE SatisTemsilciID = @SatisTemsilciID
      AND TahsilatTarihi >= @Tarih AND TahsilatTarihi < @Bitis
    GROUP BY TahsilatTuru
    ORDER BY TahsilatTuru;

    -- 4) Aracta 10 adetin altina dusen urunler
    SELECT U.UrunID, U.UrunAdi, ST.Miktar
    FROM dbo.Araclar AS A
    JOIN dbo.Stoklar AS ST ON ST.AracID = A.AracID
    JOIN dbo.Urunler AS U  ON U.UrunID  = ST.UrunID
    WHERE A.SatisTemsilciID = @SatisTemsilciID
      AND ST.Miktar < 10
    ORDER BY ST.Miktar, U.UrunID;
END;
GO

-- Kontrol: olusan programlanabilir nesneler
SELECT name AS NesneAdi, type_desc AS Tur
FROM sys.objects
WHERE type IN ('P', 'FN', 'TR')
  AND is_ms_shipped = 0
ORDER BY type_desc, name;
GO
