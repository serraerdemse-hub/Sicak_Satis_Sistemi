-- Proje: Sicak Satis Sistemi
-- Dosya: 05_import_csv_files.sql
-- Aciklama: Olist CSV dosyalarini BULK INSERT ile Staging tablolarina aktarir.
--
-- KULLANIM:
--   1) Kaggle'dan Olist veri setini indirip ZIP'i bir klasore cikarin.
--      Oneri: C:\OlistVeri\ gibi kisa ve Turkce karakter icermeyen bir klasor.
--   2) Asagidaki @Klasor degiskenine kendi klasor yolunuzu yazin
--      (sonunda \ olmali).
--   3) Dosyanin tamamini calistirin (F5).
--
-- Notlar:
--   * Dolu bir Staging tablosuna tekrar veri eklenmez; ayni veri iki kez yuklenmez.
--     Bastan yuklemek isterseniz once ilgili tabloyu TRUNCATE TABLE ile bosaltin.
--   * BULK INSERT dosyayi SQL Server HIZMETININ hesabiyla okur. "Operating system
--     error code 5 (Access is denied)" alirsaniz CSV'leri C:\OlistVeri\ gibi bir
--     klasore tasiyin.
--   * Veri seti: Olist Brazilian E-Commerce Public Dataset (Kaggle), CC BY-NC-SA 4.0

USE SicakSatisDB;
GO

DECLARE @Klasor NVARCHAR(260) = N'C:\OlistVeri\';   -- <<< KENDI KLASORUNUZU YAZIN

DECLARE @Dosyalar TABLE
(
    Sira      INT,
    TabloAdi  NVARCHAR(128),
    DosyaAdi  NVARCHAR(128)
);

INSERT INTO @Dosyalar (Sira, TabloAdi, DosyaAdi)
VALUES
    (1, N'Staging.OlistCustomers',           N'olist_customers_dataset.csv'),
    (2, N'Staging.OlistOrders',              N'olist_orders_dataset.csv'),
    (3, N'Staging.OlistOrderItems',          N'olist_order_items_dataset.csv'),
    (4, N'Staging.OlistProducts',            N'olist_products_dataset.csv'),
    (5, N'Staging.OlistOrderPayments',       N'olist_order_payments_dataset.csv'),
    (6, N'Staging.OlistCategoryTranslation', N'product_category_name_translation.csv');

DECLARE @Sira INT = 1,
        @TabloAdi NVARCHAR(128),
        @DosyaAdi NVARCHAR(128),
        @KayitSayisi INT,
        @Sql NVARCHAR(MAX);

WHILE @Sira <= 6
BEGIN
    SELECT @TabloAdi = TabloAdi, @DosyaAdi = DosyaAdi
    FROM @Dosyalar
    WHERE Sira = @Sira;

    -- Tablo dolu mu?
    SET @Sql = N'SELECT @Sayi = COUNT(*) FROM ' + @TabloAdi + N';';
    EXEC sys.sp_executesql @Sql, N'@Sayi INT OUTPUT', @Sayi = @KayitSayisi OUTPUT;

    IF @KayitSayisi > 0
    BEGIN
        PRINT @TabloAdi + N' zaten dolu (' + CAST(@KayitSayisi AS NVARCHAR(20))
            + N' satir). Atlandi.';
    END
    ELSE
    BEGIN
        SET @Sql = N'BULK INSERT ' + @TabloAdi + N'
            FROM ''' + REPLACE(@Klasor + @DosyaAdi, N'''', N'''''') + N'''
            WITH
            (
                FORMAT = ''CSV'',
                FIRSTROW = 2,
                FIELDQUOTE = ''"'',
                FIELDTERMINATOR = '','',
                ROWTERMINATOR = ''0x0a'',
                CODEPAGE = ''65001'',
                TABLOCK
            );';

        BEGIN TRY
            EXEC sys.sp_executesql @Sql;

            SET @Sql = N'SELECT @Sayi = COUNT(*) FROM ' + @TabloAdi + N';';
            EXEC sys.sp_executesql @Sql, N'@Sayi INT OUTPUT', @Sayi = @KayitSayisi OUTPUT;

            PRINT @TabloAdi + N' yuklendi: ' + CAST(@KayitSayisi AS NVARCHAR(20)) + N' satir.';
        END TRY
        BEGIN CATCH
            PRINT N'HATA - ' + @TabloAdi + N' (' + @DosyaAdi + N'): ' + ERROR_MESSAGE();
        END CATCH;
    END;

    SET @Sira += 1;
END;
GO

-- Kontrol: yuklenen satir sayilari ve beklenen degerler
SELECT N'Staging.OlistCustomers' AS Tablo, COUNT(*) AS SatirSayisi, 99441 AS Beklenen FROM Staging.OlistCustomers
UNION ALL SELECT N'Staging.OlistOrders',              COUNT(*), 99441  FROM Staging.OlistOrders
UNION ALL SELECT N'Staging.OlistOrderItems',          COUNT(*), 112650 FROM Staging.OlistOrderItems
UNION ALL SELECT N'Staging.OlistProducts',            COUNT(*), 32951  FROM Staging.OlistProducts
UNION ALL SELECT N'Staging.OlistOrderPayments',       COUNT(*), 103886 FROM Staging.OlistOrderPayments
UNION ALL SELECT N'Staging.OlistCategoryTranslation', COUNT(*), 71     FROM Staging.OlistCategoryTranslation;
GO
