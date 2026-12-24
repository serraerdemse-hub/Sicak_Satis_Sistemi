-- Proje: Sicak Satis Sistemi
-- Dosya: 04_update_existing_database.sql
-- Aciklama: Daha once olusturulmus dbo.Musteriler tablosunu guncel tasarima getirir.
--           Yeni kurulumda (02 dosyasi tabloyu zaten dogru olusturdugu icin)
--           bu dosya hicbir sey degistirmez. Tekrar calistirilabilir.
--
-- Yapilan duzeltmeler:
--   1) Mahalle sutunu NVARCHAR(10) -> NVARCHAR(100)
--      (Eyalet sutunu sp_rename ile Mahalle yapildiginda eski uzunluk kalmisti.)
--   2) Eyalet sutunu yeniden eklenir. Olist'te mahalle bilgisi yok ama eyalet
--      bilgisi var; gercek veriyi kaybetmemek icin ikisini de tutuyoruz.
--   3) OlistMusteriUniqueID uzerindeki UNIQUE kisit, filtreli UNIQUE indeksle
--      degistirilir. Normal UNIQUE kisit yalnizca BIR tane NULL degere izin verir;
--      ileride uygulamadan eklenecek ve Olist kimligi olmayan ikinci musteri
--      hata verirdi.
--   4) SQL Server'in otomatik verdigi PK ve DEFAULT kisit adlari okunabilir
--      adlarla degistirilir (PK_Musteriler, DF_Musteriler_AktifMi).

USE SicakSatisDB;
GO

SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
GO

-- 1) Mahalle uzunlugu (COL_LENGTH bayt dondurur: NVARCHAR(100) = 200 bayt)
IF COL_LENGTH(N'dbo.Musteriler', N'Mahalle') IS NOT NULL
   AND COL_LENGTH(N'dbo.Musteriler', N'Mahalle') < 200
BEGIN
    ALTER TABLE dbo.Musteriler ALTER COLUMN Mahalle NVARCHAR(100) NULL;
    PRINT N'Mahalle sutunu NVARCHAR(100) yapildi.';
END;
GO

-- 2) Eyalet sutunu
IF COL_LENGTH(N'dbo.Musteriler', N'Eyalet') IS NULL
BEGIN
    ALTER TABLE dbo.Musteriler ADD Eyalet NVARCHAR(10) NULL;
    PRINT N'Eyalet sutunu eklendi.';
END;
GO

-- 3) Otomatik adli UNIQUE kisiti kaldir, filtreli UNIQUE indeks olustur
DECLARE @UniqueKisit SYSNAME =
(
    SELECT TOP 1 kc.name
    FROM sys.key_constraints AS kc
    JOIN sys.index_columns   AS ic
      ON ic.object_id = kc.parent_object_id AND ic.index_id = kc.unique_index_id
    WHERE kc.parent_object_id = OBJECT_ID(N'dbo.Musteriler')
      AND kc.type = 'UQ'
      AND COL_NAME(ic.object_id, ic.column_id) = N'OlistMusteriUniqueID'
);

IF @UniqueKisit IS NOT NULL
BEGIN
    DECLARE @Komut NVARCHAR(400) =
        N'ALTER TABLE dbo.Musteriler DROP CONSTRAINT ' + QUOTENAME(@UniqueKisit) + N';';
    EXEC sys.sp_executesql @Komut;
    PRINT N'Eski UNIQUE kisit kaldirildi: ' + @UniqueKisit;
END;
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes
               WHERE name = N'UX_Musteriler_OlistMusteriUniqueID'
                 AND object_id = OBJECT_ID(N'dbo.Musteriler'))
BEGIN
    CREATE UNIQUE NONCLUSTERED INDEX UX_Musteriler_OlistMusteriUniqueID
        ON dbo.Musteriler (OlistMusteriUniqueID)
        WHERE OlistMusteriUniqueID IS NOT NULL;
    PRINT N'Filtreli UNIQUE indeks olusturuldu.';
END;
GO

-- 4a) Otomatik adli PRIMARY KEY'i yeniden adlandir
DECLARE @PkAdi SYSNAME =
(
    SELECT name FROM sys.key_constraints
    WHERE parent_object_id = OBJECT_ID(N'dbo.Musteriler')
      AND type = 'PK' AND is_system_named = 1
);

IF @PkAdi IS NOT NULL AND OBJECT_ID(N'dbo.PK_Musteriler') IS NULL
BEGIN
    DECLARE @EskiPk NVARCHAR(300) = N'dbo.' + QUOTENAME(@PkAdi);
    EXEC sys.sp_rename @objname = @EskiPk, @newname = N'PK_Musteriler', @objtype = N'OBJECT';
END;
GO

-- 4b) Otomatik adli DEFAULT kisitini yeniden adlandir
DECLARE @DfAdi SYSNAME =
(
    SELECT dc.name FROM sys.default_constraints AS dc
    WHERE dc.parent_object_id = OBJECT_ID(N'dbo.Musteriler')
      AND dc.parent_column_id = COLUMNPROPERTY(OBJECT_ID(N'dbo.Musteriler'), N'AktifMi', 'ColumnId')
      AND dc.is_system_named = 1
);

IF @DfAdi IS NOT NULL AND OBJECT_ID(N'dbo.DF_Musteriler_AktifMi') IS NULL
BEGIN
    DECLARE @EskiDf NVARCHAR(300) = N'dbo.' + QUOTENAME(@DfAdi);
    EXEC sys.sp_rename @objname = @EskiDf, @newname = N'DF_Musteriler_AktifMi', @objtype = N'OBJECT';
END;
GO

-- Kontrol: Musteriler tablosunun son hali
SELECT
    COLUMN_NAME              AS SutunAdi,
    DATA_TYPE                AS VeriTipi,
    CHARACTER_MAXIMUM_LENGTH AS Uzunluk,
    IS_NULLABLE              AS BosOlabilirMi
FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_SCHEMA = N'dbo' AND TABLE_NAME = N'Musteriler'
ORDER BY ORDINAL_POSITION;

SELECT name AS KisitVeyaIndeks, type_desc AS Tur
FROM sys.objects
WHERE parent_object_id = OBJECT_ID(N'dbo.Musteriler')
UNION ALL
SELECT name, type_desc
FROM sys.indexes
WHERE object_id = OBJECT_ID(N'dbo.Musteriler') AND is_unique_constraint = 0 AND is_primary_key = 0
  AND name IS NOT NULL;
GO
