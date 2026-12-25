-- Proje: Sicak Satis Sistemi
-- Dosya: 16_admin_panel_updates.sql
-- Aciklama: Yonetim paneli ve yeni arayuz icin veritabanini genisletir.
--
--   Yeni sutunlar
--     Musteriler        + AdSoyad, Telefon
--     Urunler           + ResimDosyasi, ResimKaynagi
--     Kullanicilar      + Eposta, SonGirisTarihi
--     SatisTemsilcileri + AylikHedef
--     Araclar           + Marka, Model, ModelYili
--     MusteriTalepleri  + YoneticiNotu
--
--   Yeni procedure'ler
--     sp_PersonelEkle, sp_PersonelGuncelle, sp_SifreDegistir
--     sp_AracKaydet, sp_AracAta, sp_AractanIade
--     sp_GunlukRota (musteri adi ve telefonu eklendi; 10 yeniden calistirilirsa 16 da calistirilmali)
--
--   SIMULE VERI: Olist musteri adi vermez (veri anonimdir). Musteri adlari burada
--   uydurulur; gercek kisilerle ilgisi yoktur. Arac modelleri, aylik hedefler ve
--   telefonlar da simuledir. Yalnizca BOS alanlar doldurulur: panelden girilen
--   bilgiler bu dosya tekrar calistirilsa da degismez.
--
-- Onkosul: 01-12 arasi dosyalar. Tekrar calistirilabilir.
-- 99 + 11 ile saha verisi yeniden uretilirse bu dosyayi da yeniden calistirin.
-- Hata kodlari: 50040-50059.

USE SicakSatisDB;
GO

SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
SET NOCOUNT ON;
GO

/* ==================== 1) Yeni sutunlar ==================== */
IF COL_LENGTH(N'dbo.Musteriler', N'AdSoyad') IS NULL
    ALTER TABLE dbo.Musteriler ADD AdSoyad NVARCHAR(100) NULL;
IF COL_LENGTH(N'dbo.Musteriler', N'Telefon') IS NULL
    ALTER TABLE dbo.Musteriler ADD Telefon VARCHAR(20) NULL;

-- Resmin kendisi app/static/urun_resimleri klasorunde, burada yalnizca dosya adi durur.
IF COL_LENGTH(N'dbo.Urunler', N'ResimDosyasi') IS NULL
    ALTER TABLE dbo.Urunler ADD ResimDosyasi VARCHAR(100) NULL;
IF COL_LENGTH(N'dbo.Urunler', N'ResimKaynagi') IS NULL
    ALTER TABLE dbo.Urunler ADD ResimKaynagi NVARCHAR(400) NULL;

IF COL_LENGTH(N'dbo.Kullanicilar', N'Eposta') IS NULL
    ALTER TABLE dbo.Kullanicilar ADD Eposta NVARCHAR(120) NULL;
IF COL_LENGTH(N'dbo.Kullanicilar', N'SonGirisTarihi') IS NULL
    ALTER TABLE dbo.Kullanicilar ADD SonGirisTarihi DATETIME2(0) NULL;

IF COL_LENGTH(N'dbo.SatisTemsilcileri', N'AylikHedef') IS NULL
    ALTER TABLE dbo.SatisTemsilcileri ADD AylikHedef DECIMAL(12,2) NULL
        CONSTRAINT CK_SatisTemsilcileri_AylikHedef CHECK (AylikHedef IS NULL OR AylikHedef >= 0);

IF COL_LENGTH(N'dbo.Araclar', N'Marka') IS NULL
    ALTER TABLE dbo.Araclar ADD Marka NVARCHAR(50) NULL;
IF COL_LENGTH(N'dbo.Araclar', N'Model') IS NULL
    ALTER TABLE dbo.Araclar ADD Model NVARCHAR(50) NULL;
IF COL_LENGTH(N'dbo.Araclar', N'ModelYili') IS NULL
    ALTER TABLE dbo.Araclar ADD ModelYili SMALLINT NULL
        CONSTRAINT CK_Araclar_ModelYili CHECK (ModelYili IS NULL OR ModelYili BETWEEN 1980 AND 2100);

IF COL_LENGTH(N'dbo.MusteriTalepleri', N'YoneticiNotu') IS NULL
    ALTER TABLE dbo.MusteriTalepleri ADD YoneticiNotu NVARCHAR(1000) NULL;
GO

/* ==================== 2) Simule degerler (yalnizca bos alanlar) ==================== */
SET XACT_ABORT ON;
BEGIN TRANSACTION;

DECLARE @Adlar TABLE (No INT IDENTITY(0,1) PRIMARY KEY, Ad NVARCHAR(30));
INSERT INTO @Adlar (Ad) VALUES
    (N'Ahmet'), (N'Zeynep'), (N'Mehmet'), (N'Elif'), (N'Mustafa'), (N'Merve'), (N'Emre'), (N'Esra'),
    (N'Murat'), (N'Selin'), (N'Hakan'), (N'Derya'), (N'Kemal'), (N'Melis'), (N'Orhan'), (N'Ebru'),
    (N'Serkan'), (N'Pelin'), (N'Volkan'), (N'Sibel'), (N'Tolga'), (N'Nalan'), (N'Cem'), (N'Hande'),
    (N'Kerem'), (N'Burcu'), (N'Levent'), (N'Sevgi'), (N'Onur'), (N'Yasemin'), (N'Tamer'), (N'Leyla'),
    (N'Bora'), (N'Nihal'), (N'Erkan'), (N'Gamze'), (N'Sinan'), (N'Meral'), (N'Deniz'), (N'Aylin'),
    (N'Ferhat'), (N'Canan'), (N'Kaan'), (N'Nesrin'), (N'Umut'), (N'Defne'), (N'Selim');

DECLARE @Soyadlar TABLE (No INT IDENTITY(0,1) PRIMARY KEY, Soyad NVARCHAR(30));
INSERT INTO @Soyadlar (Soyad) VALUES
    (N'Demir'), (N'Kaya'), (N'Arslan'), (N'Polat'), (N'Aksoy'), (N'Tekin'), (N'Kaplan'), (N'Korkmaz'),
    (N'Erdem'), (N'Duman'), (N'Bulut'), (N'Toprak'), (N'Keskin'), (N'Turan'), (N'Uslu'), (N'Sezer'),
    (N'Karaca'), (N'Bozkurt'), (N'Aktan'), (N'Yaman'), (N'Durmaz'), (N'Ersoy'), (N'Kurt'), (N'Peker'),
    (N'Tuncer'), (N'Varol'), (N'Aslan'), (N'Eren'), (N'Kara'), (N'Bayram'), (N'Soylu'), (N'Akman'),
    (N'Dinler'), (N'Gezer'), (N'Orhon'), (N'Esen'), (N'Sevim'), (N'Tan'), (N'Balkan'), (N'Ural'),
    (N'Kocaman'), (N'Sarp'), (N'Denizci');

-- 47 ad x 43 soyad = 2021 farkli isim (47 ve 43 asal: ardisik numaralar farkli isim alir)
UPDATE M
SET M.AdSoyad = A.Ad + N' ' + S.Soyad
FROM dbo.Musteriler AS M
JOIN @Adlar    AS A ON A.No = M.MusteriID % 47
JOIN @Soyadlar AS S ON S.No = M.MusteriID % 43
WHERE M.AdSoyad IS NULL;
PRINT N'Simule adi yazilan musteri: ' + CAST(@@ROWCOUNT AS NVARCHAR(20));

-- Telefon yalnizca rotadaki musterilere yazilir (0555 000 .. .. : hayali numara)
WITH RotaMusterisi AS
(
    SELECT X.MusteriID, ROW_NUMBER() OVER (ORDER BY X.MusteriID) AS Rn
    FROM (SELECT DISTINCT MusteriID FROM dbo.RotaDuraklari) AS X
)
UPDATE M
SET M.Telefon = '0555 000 ' + STUFF(RIGHT('0000' + CAST(1000 + R.Rn AS VARCHAR(5)), 4), 3, 0, ' ')
FROM dbo.Musteriler AS M
JOIN RotaMusterisi AS R ON R.MusteriID = M.MusteriID
WHERE M.Telefon IS NULL AND R.Rn < 9000;

UPDATE A
SET A.Marka = V.Marka, A.Model = V.Model, A.ModelYili = V.Yil
FROM dbo.Araclar AS A
JOIN (VALUES ('SIM-001', N'Ford', N'Transit', 2023), ('SIM-002', N'Fiat', N'Ducato', 2022),
             ('SIM-003', N'Mercedes-Benz', N'Sprinter', 2024), ('SIM-004', N'Volkswagen', N'Crafter', 2021),
             ('SIM-005', N'Renault', N'Master', 2023), ('SIM-006', N'Peugeot', N'Boxer', 2022))
     AS V (Plaka, Marka, Model, Yil) ON V.Plaka = A.Plaka
WHERE A.Marka IS NULL;

UPDATE dbo.SatisTemsilcileri SET AylikHedef = 45000 WHERE AylikHedef IS NULL;

COMMIT TRANSACTION;
SET XACT_ABORT OFF;
GO

/* ==================== 3) Procedure'ler ==================== */

-- Araci bir temsilciye atar. Temsilcinin eski araci ve aracin eski temsilcisi
-- ayni transaction icinde bosa cikarilir (bir temsilci = en fazla bir arac).
-- @SatisTemsilciID bos verilirse arac bosa cikarilir. Aractaki stok aracla kalir.
CREATE OR ALTER PROCEDURE dbo.sp_AracAta
    @AracID          INT,
    @SatisTemsilciID INT = NULL
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    IF NOT EXISTS (SELECT 1 FROM dbo.Araclar WHERE AracID = @AracID AND AktifMi = 1)
        THROW 50040, N'Arac bulunamadi veya aktif degil.', 1;

    IF @SatisTemsilciID IS NOT NULL
       AND NOT EXISTS (SELECT 1 FROM dbo.SatisTemsilcileri WHERE SatisTemsilciID = @SatisTemsilciID AND AktifMi = 1)
        THROW 50041, N'Temsilci bulunamadi veya aktif degil.', 1;

    BEGIN TRANSACTION;
        UPDATE dbo.Araclar SET SatisTemsilciID = NULL
        WHERE SatisTemsilciID = @SatisTemsilciID AND AracID <> @AracID;

        UPDATE dbo.Araclar SET SatisTemsilciID = @SatisTemsilciID WHERE AracID = @AracID;
    COMMIT TRANSACTION;
END;
GO

-- @AracID bos ise yeni arac ekler, doluysa gunceller.
CREATE OR ALTER PROCEDURE dbo.sp_AracKaydet
    @AracID      INT,
    @Plaka       VARCHAR(15),
    @Marka       NVARCHAR(50) = NULL,
    @Model       NVARCHAR(50) = NULL,
    @ModelYili   SMALLINT = NULL,
    @BagliDepoID INT,
    @AktifMi     BIT = 1,
    @YeniAracID  INT OUTPUT
AS
BEGIN
    SET NOCOUNT ON;

    SET @Plaka = UPPER(LTRIM(RTRIM(@Plaka)));

    IF LEN(ISNULL(@Plaka, '')) < 3
        THROW 50042, N'Plaka en az 3 karakter olmali.', 1;

    IF EXISTS (SELECT 1 FROM dbo.Araclar WHERE Plaka = @Plaka AND AracID <> ISNULL(@AracID, 0))
        THROW 50043, N'Bu plaka baska bir araca kayitli.', 1;

    IF @AracID IS NULL
    BEGIN
        INSERT INTO dbo.Araclar (Plaka, Marka, Model, ModelYili, BagliDepoID, AktifMi)
        VALUES (@Plaka, @Marka, @Model, @ModelYili, @BagliDepoID, @AktifMi);
        SET @YeniAracID = SCOPE_IDENTITY();
        RETURN;
    END;

    -- Kullanim disi birakilan arac temsilciden de alinir.
    UPDATE dbo.Araclar
    SET Plaka = @Plaka, Marka = @Marka, Model = @Model, ModelYili = @ModelYili,
        BagliDepoID = @BagliDepoID, AktifMi = @AktifMi,
        SatisTemsilciID = CASE WHEN @AktifMi = 1 THEN SatisTemsilciID END
    WHERE AracID = @AracID;

    IF @@ROWCOUNT = 0
        THROW 50040, N'Arac bulunamadi veya aktif degil.', 1;

    SET @YeniAracID = @AracID;
END;
GO

-- Kullanici, temsilci kaydi ve arac atamasi tek transaction'da yapilir.
CREATE OR ALTER PROCEDURE dbo.sp_PersonelEkle
    @KullaniciAdi VARCHAR(50),
    @Sifre        NVARCHAR(100),
    @AdSoyad      NVARCHAR(100),
    @Rol          VARCHAR(20),
    @Eposta       NVARCHAR(120) = NULL,
    @Telefon      VARCHAR(20) = NULL,
    @Bolge        NVARCHAR(100) = NULL,
    @AylikHedef   DECIMAL(12,2) = NULL,
    @AracID       INT = NULL,
    @KullaniciID  INT OUTPUT
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    IF EXISTS (SELECT 1 FROM dbo.Kullanicilar WHERE KullaniciAdi = @KullaniciAdi)
        THROW 50044, N'Bu kullanici adi zaten kullaniliyor.', 1;

    BEGIN TRANSACTION;
        EXEC dbo.sp_KullaniciEkle @KullaniciAdi = @KullaniciAdi, @Sifre = @Sifre,
             @AdSoyad = @AdSoyad, @Rol = @Rol, @KullaniciID = @KullaniciID OUTPUT;

        UPDATE dbo.Kullanicilar SET Eposta = @Eposta WHERE KullaniciID = @KullaniciID;

        IF @Rol = 'SatisTemsilcisi'
        BEGIN
            INSERT INTO dbo.SatisTemsilcileri (KullaniciID, Telefon, Bolge, IseBaslamaTarihi, AylikHedef)
            VALUES (@KullaniciID, @Telefon, @Bolge, CAST(SYSDATETIME() AS DATE), @AylikHedef);

            DECLARE @TemsilciID INT = SCOPE_IDENTITY();
            IF @AracID IS NOT NULL
                EXEC dbo.sp_AracAta @AracID = @AracID, @SatisTemsilciID = @TemsilciID;
        END;
    COMMIT TRANSACTION;
END;
GO

-- Pasif yapilan kullanici giris yapamaz ve araci bosa cikar. Son aktif yonetici
-- pasif yapilamaz: yapilabilseydi panele kimse giremezdi.
CREATE OR ALTER PROCEDURE dbo.sp_PersonelGuncelle
    @KullaniciID INT,
    @AdSoyad     NVARCHAR(100),
    @Eposta      NVARCHAR(120) = NULL,
    @AktifMi     BIT,
    @Telefon     VARCHAR(20) = NULL,
    @Bolge       NVARCHAR(100) = NULL,
    @AylikHedef  DECIMAL(12,2) = NULL,
    @AracID      INT = NULL
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    DECLARE @Rol VARCHAR(20), @TemsilciID INT;
    SELECT @Rol = K.Rol, @TemsilciID = ST.SatisTemsilciID
    FROM dbo.Kullanicilar AS K
    LEFT JOIN dbo.SatisTemsilcileri AS ST ON ST.KullaniciID = K.KullaniciID
    WHERE K.KullaniciID = @KullaniciID;

    IF @Rol IS NULL
        THROW 50045, N'Kullanici bulunamadi.', 1;

    IF @Rol = 'Yonetici' AND @AktifMi = 0
       AND NOT EXISTS (SELECT 1 FROM dbo.Kullanicilar
                       WHERE Rol = 'Yonetici' AND AktifMi = 1 AND KullaniciID <> @KullaniciID)
        THROW 50046, N'Son aktif yonetici pasif yapilamaz.', 1;

    BEGIN TRANSACTION;
        UPDATE dbo.Kullanicilar
        SET AdSoyad = @AdSoyad, Eposta = @Eposta, AktifMi = @AktifMi
        WHERE KullaniciID = @KullaniciID;

        IF @TemsilciID IS NOT NULL
        BEGIN
            UPDATE dbo.SatisTemsilcileri
            SET Telefon = @Telefon, Bolge = @Bolge, AylikHedef = @AylikHedef, AktifMi = @AktifMi
            WHERE SatisTemsilciID = @TemsilciID;

            IF @AktifMi = 1 AND @AracID IS NOT NULL
                EXEC dbo.sp_AracAta @AracID = @AracID, @SatisTemsilciID = @TemsilciID;
            ELSE
                UPDATE dbo.Araclar SET SatisTemsilciID = NULL WHERE SatisTemsilciID = @TemsilciID;
        END;
    COMMIT TRANSACTION;
END;
GO

CREATE OR ALTER PROCEDURE dbo.sp_SifreDegistir
    @KullaniciID INT,
    @YeniSifre   NVARCHAR(100)
AS
BEGIN
    SET NOCOUNT ON;

    IF LEN(@YeniSifre) < 6
        THROW 50002, N'Sifre en az 6 karakter olmali.', 1;

    DECLARE @Tuz VARBINARY(16) = CRYPT_GEN_RANDOM(16);

    UPDATE dbo.Kullanicilar
    SET SifreTuzu = @Tuz,
        SifreHash = HASHBYTES('SHA2_256', @Tuz + CAST(@YeniSifre AS VARBINARY(200)))
    WHERE KullaniciID = @KullaniciID;

    IF @@ROWCOUNT = 0
        THROW 50045, N'Kullanici bulunamadi.', 1;
END;
GO

-- Araca yuklemenin tersi: satilmayan urunu aracin bagli oldugu depoya geri alir.
CREATE OR ALTER PROCEDURE dbo.sp_AractanIade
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

    DECLARE @DepoID INT = (SELECT BagliDepoID FROM dbo.Araclar WHERE AracID = @AracID);

    IF @DepoID IS NULL
        THROW 50040, N'Arac bulunamadi veya aktif degil.', 1;

    INSERT INTO dbo.StokHareketleri (UrunID, DepoID, AracID, Miktar, HareketTuru, KullaniciID)
    VALUES
        (@UrunID, NULL,    @AracID, -@Miktar, 'AractanIade', @KullaniciID),
        (@UrunID, @DepoID, NULL,     @Miktar, 'AractanIade', @KullaniciID);
END;
GO

-- 10 numarali dosyadaki rota listesinin musteri adi ve telefonu iceren hali.
CREATE OR ALTER PROCEDURE dbo.sp_GunlukRota
    @SatisTemsilciID INT,
    @Tarih           DATE = NULL
AS
BEGIN
    SET NOCOUNT ON;

    SET @Tarih = ISNULL(@Tarih, CAST(SYSDATETIME() AS DATE));

    SELECT
        R.RotaID, R.RotaAdi, RD.RotaDurakID, RD.SiraNo,
        M.MusteriID, M.AdSoyad, M.Telefon, M.Sehir, M.Mahalle, M.PostaKodu,
        dbo.fn_MusteriBakiye(M.MusteriID) AS Bakiye,
        Z.ZiyaretID, Z.Sonuc AS ZiyaretSonucu, Z.ZiyaretTarihi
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

-- Kontrol
SELECT K.KullaniciAdi, K.AdSoyad, K.Rol, ST.Bolge, ST.AylikHedef, A.Plaka, A.Marka, A.Model
FROM dbo.Kullanicilar AS K
LEFT JOIN dbo.SatisTemsilcileri AS ST ON ST.KullaniciID = K.KullaniciID
LEFT JOIN dbo.Araclar AS A ON A.SatisTemsilciID = ST.SatisTemsilciID
ORDER BY K.KullaniciID;

SELECT COUNT(*) AS AdiOlmayanMusteri FROM dbo.Musteriler WHERE AdSoyad IS NULL;   -- Beklenen: 0
GO
