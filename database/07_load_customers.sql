-- Proje: Sicak Satis Sistemi
-- Dosya: 07_load_customers.sql
-- Aciklama: Staging.OlistCustomers'taki ham kayitlari ana tablolara aktarir:
--             dbo.Musteriler            -> 96.096 tekil musteri
--             dbo.OlistMusteriKayitlari -> 99.441 kaynak kimlik (MusteriID'ye bagli)
--           Daha once aktarilmis kayitlar tekrar eklenmez (NOT EXISTS).
--           Islem bir TRANSACTION icindedir: hata olursa hicbir degisiklik kalmaz.
-- Onkosul: 02, 03, 04 calistirilmis ve Staging.OlistCustomers dolu olmali.

USE SicakSatisDB;
GO

SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
SET XACT_ABORT ON;
GO

-- Onceki yarim kalmis bir calistirmadan gecici tablo kaldiysa temizle
IF OBJECT_ID(N'tempdb..#KaynakMusteriler') IS NOT NULL DROP TABLE #KaynakMusteriler;
GO

BEGIN TRY
    BEGIN TRANSACTION;

    /* 1) Temizlenmis kaynak veriyi gecici tabloya al.
          NULLIF(LTRIM(RTRIM(...)), '') bos metinleri NULL yapar.
          REPLACE(..., CHAR(13), '') Windows satir sonundan kalabilecek
          gorunmez karakteri temizler. */
    SELECT
        LTRIM(RTRIM(customer_id))        AS OlistMusteriID,
        LTRIM(RTRIM(customer_unique_id)) AS OlistMusteriUniqueID,
        NULLIF(LTRIM(RTRIM(customer_city)), N'')                            AS Sehir,
        NULLIF(LTRIM(RTRIM(REPLACE(customer_state, CHAR(13), ''))), '')     AS Eyalet,
        NULLIF(LTRIM(RTRIM(customer_zip_code_prefix)), '')                  AS PostaKodu
    INTO #KaynakMusteriler
    FROM Staging.OlistCustomers;

    /* 2) Her tekil musteri icin tek bir adres sec (customer_id sirasina gore).
          Bu en guncel adres demek degildir; tum kaynak adresler 3. adimda
          OlistMusteriKayitlari tablosunda saklanir. */
    WITH TekilMusteriler AS
    (
        SELECT
            K.*,
            ROW_NUMBER() OVER (PARTITION BY K.OlistMusteriUniqueID
                               ORDER BY K.OlistMusteriID) AS SiraNo
        FROM #KaynakMusteriler AS K
    )
    INSERT INTO dbo.Musteriler (OlistMusteriUniqueID, Sehir, Eyalet, PostaKodu)
    SELECT T.OlistMusteriUniqueID, T.Sehir, T.Eyalet, T.PostaKodu
    FROM TekilMusteriler AS T
    WHERE T.SiraNo = 1
      AND NOT EXISTS (SELECT 1 FROM dbo.Musteriler AS M
                      WHERE M.OlistMusteriUniqueID = T.OlistMusteriUniqueID);

    PRINT N'Musteriler tablosuna eklenen: ' + CAST(@@ROWCOUNT AS NVARCHAR(20));

    /* Daha once Eyalet olmadan aktarilmis musteriler varsa eyaleti doldur. */
    WITH TekilMusteriler AS
    (
        SELECT
            K.OlistMusteriUniqueID, K.Eyalet,
            ROW_NUMBER() OVER (PARTITION BY K.OlistMusteriUniqueID
                               ORDER BY K.OlistMusteriID) AS SiraNo
        FROM #KaynakMusteriler AS K
    )
    UPDATE M
    SET M.Eyalet = T.Eyalet
    FROM dbo.Musteriler AS M
    JOIN TekilMusteriler AS T
      ON T.OlistMusteriUniqueID = M.OlistMusteriUniqueID AND T.SiraNo = 1
    WHERE M.Eyalet IS NULL AND T.Eyalet IS NOT NULL;

    /* 3) Her Olist customer_id kaydini MusteriID ile esle (1:N iliski). */
    INSERT INTO dbo.OlistMusteriKayitlari (OlistMusteriID, MusteriID, Sehir, Eyalet, PostaKodu)
    SELECT K.OlistMusteriID, M.MusteriID, K.Sehir, K.Eyalet, K.PostaKodu
    FROM #KaynakMusteriler AS K
    JOIN dbo.Musteriler AS M
      ON M.OlistMusteriUniqueID = K.OlistMusteriUniqueID
    WHERE NOT EXISTS (SELECT 1 FROM dbo.OlistMusteriKayitlari AS O
                      WHERE O.OlistMusteriID = K.OlistMusteriID);

    PRINT N'OlistMusteriKayitlari tablosuna eklenen: ' + CAST(@@ROWCOUNT AS NVARCHAR(20));

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    PRINT N'HATA: ' + ERROR_MESSAGE() + N' Hicbir degisiklik kaydedilmedi.';
    THROW;
END CATCH;
GO

IF OBJECT_ID(N'tempdb..#KaynakMusteriler') IS NOT NULL DROP TABLE #KaynakMusteriler;
GO

-- Kontrol
SELECT
    (SELECT COUNT(*) FROM dbo.Musteriler WHERE OlistMusteriUniqueID IS NOT NULL) AS TekilMusteri,          -- Beklenen: 96096
    (SELECT COUNT(*) FROM dbo.OlistMusteriKayitlari)                             AS OlistMusteriKaydi,     -- Beklenen: 99441
    (SELECT COUNT(*) FROM Staging.OlistCustomers)                                AS StagingKayit;          -- 99441

-- Ornek JOIN: en cok Olist kaydi olan 5 musteri
SELECT TOP 5
    M.MusteriID, M.Sehir, M.Eyalet,
    COUNT(O.OlistMusteriID) AS OlistKayitSayisi
FROM dbo.Musteriler AS M
JOIN dbo.OlistMusteriKayitlari AS O ON O.MusteriID = M.MusteriID
GROUP BY M.MusteriID, M.Sehir, M.Eyalet
ORDER BY OlistKayitSayisi DESC;
GO
