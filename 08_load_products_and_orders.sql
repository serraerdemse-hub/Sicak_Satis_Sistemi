-- Proje: Sicak Satis Sistemi
-- Dosya: 08_load_products_and_orders.sql
-- Aciklama: Staging tablolarindaki urun, siparis, siparis kalemi ve odeme
--           verilerini temizleyip ana tablolara aktarir. Sira onemlidir:
--             Kategoriler -> Urunler -> Siparisler -> SiparisDetaylari -> Odemeler
--           Daha once aktarilmis kayitlar tekrar eklenmez (NOT EXISTS).
--           Tum islem tek bir TRANSACTION icindedir: hata olursa hicbir
--           degisiklik kalmaz.
-- Onkosul: 07_load_customers.sql calistirilmis olmali (Siparisler musterilere baglanir).
--
-- Kullanilan temizlik kaliplari:
--   NULLIF(LTRIM(RTRIM(x)), '')      -> bos metni NULL yapar
--   REPLACE(x, CHAR(13), '')         -> satir sonundaki gorunmez karakteri siler
--                                       (yalnizca CSV'nin son sutununda gerekir)
--   TRY_CONVERT(DATETIME2(0), x, 120) -> 'yyyy-mm-dd hh:mi:ss' metnini tarihe cevirir;
--                                       cevrilemezse hata vermek yerine NULL dondurur

USE SicakSatisDB;
GO

SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
SET XACT_ABORT ON;
GO

BEGIN TRY
    BEGIN TRANSACTION;

    /* ---------------- 1) Kategoriler ---------------- */
    INSERT INTO dbo.Kategoriler (KategoriAdi, KategoriAdiIngilizce)
    SELECT C.KategoriAdi, T.KategoriAdiIngilizce
    FROM
    (
        SELECT DISTINCT NULLIF(LTRIM(RTRIM(product_category_name)), N'') AS KategoriAdi
        FROM Staging.OlistProducts
    ) AS C
    LEFT JOIN
    (
        SELECT
            LTRIM(RTRIM(product_category_name)) AS KategoriAdi,
            NULLIF(LTRIM(RTRIM(REPLACE(product_category_name_english, CHAR(13), ''))), N'')
                AS KategoriAdiIngilizce
        FROM Staging.OlistCategoryTranslation
    ) AS T
      ON T.KategoriAdi = C.KategoriAdi
    WHERE C.KategoriAdi IS NOT NULL
      AND NOT EXISTS (SELECT 1 FROM dbo.Kategoriler AS K
                      WHERE K.KategoriAdi = C.KategoriAdi);

    PRINT N'Kategoriler: ' + CAST(@@ROWCOUNT AS NVARCHAR(20)) + N' kayit eklendi.';

    /* ---------------- 2) Urunler ---------------- */
    INSERT INTO dbo.Urunler
    (
        OlistUrunID, KategoriID, UrunAdiUzunlugu, AciklamaUzunlugu, FotografSayisi,
        AgirlikGram, UzunlukCM, YukseklikCM, GenislikCM
    )
    SELECT
        P.OlistUrunID,
        K.KategoriID,
        TRY_CONVERT(INT, TRY_CONVERT(DECIMAL(18,2), P.AdUzunlugu)),
        TRY_CONVERT(INT, TRY_CONVERT(DECIMAL(18,2), P.AciklamaUzunlugu)),
        TRY_CONVERT(INT, TRY_CONVERT(DECIMAL(18,2), P.Fotograf)),
        TRY_CONVERT(INT, TRY_CONVERT(DECIMAL(18,2), P.Agirlik)),
        TRY_CONVERT(INT, TRY_CONVERT(DECIMAL(18,2), P.Uzunluk)),
        TRY_CONVERT(INT, TRY_CONVERT(DECIMAL(18,2), P.Yukseklik)),
        TRY_CONVERT(INT, TRY_CONVERT(DECIMAL(18,2), P.Genislik))
    FROM
    (
        SELECT
            LTRIM(RTRIM(product_id))                                    AS OlistUrunID,
            NULLIF(LTRIM(RTRIM(product_category_name)), N'')            AS KategoriAdi,
            NULLIF(LTRIM(RTRIM(product_name_lenght)), '')               AS AdUzunlugu,
            NULLIF(LTRIM(RTRIM(product_description_lenght)), '')        AS AciklamaUzunlugu,
            NULLIF(LTRIM(RTRIM(product_photos_qty)), '')                AS Fotograf,
            NULLIF(LTRIM(RTRIM(product_weight_g)), '')                  AS Agirlik,
            NULLIF(LTRIM(RTRIM(product_length_cm)), '')                 AS Uzunluk,
            NULLIF(LTRIM(RTRIM(product_height_cm)), '')                 AS Yukseklik,
            NULLIF(LTRIM(RTRIM(REPLACE(product_width_cm, CHAR(13), ''))), '') AS Genislik
        FROM Staging.OlistProducts
    ) AS P
    LEFT JOIN dbo.Kategoriler AS K
      ON K.KategoriAdi = P.KategoriAdi
    WHERE NOT EXISTS (SELECT 1 FROM dbo.Urunler AS U
                      WHERE U.OlistUrunID = P.OlistUrunID);

    PRINT N'Urunler: ' + CAST(@@ROWCOUNT AS NVARCHAR(20)) + N' kayit eklendi.';

    /* ---------------- 3) Siparisler ----------------
       Olist siparisindeki customer_id -> OlistMusteriKayitlari -> MusteriID */
    INSERT INTO dbo.Siparisler
    (
        OlistSiparisID, MusteriID, OlistMusteriID, SiparisDurumu, SiparisTarihi,
        OnayTarihi, KargoyaVerilmeTarihi, TeslimTarihi, TahminiTeslimTarihi
    )
    SELECT
        S.OlistSiparisID, OMK.MusteriID, S.OlistMusteriID, S.SiparisDurumu, S.SiparisTarihi,
        S.OnayTarihi, S.KargoyaVerilmeTarihi, S.TeslimTarihi, S.TahminiTeslimTarihi
    FROM
    (
        SELECT
            LTRIM(RTRIM(order_id))     AS OlistSiparisID,
            LTRIM(RTRIM(customer_id))  AS OlistMusteriID,
            LTRIM(RTRIM(order_status)) AS SiparisDurumu,
            TRY_CONVERT(DATETIME2(0), NULLIF(LTRIM(RTRIM(order_purchase_timestamp)), ''), 120)      AS SiparisTarihi,
            TRY_CONVERT(DATETIME2(0), NULLIF(LTRIM(RTRIM(order_approved_at)), ''), 120)             AS OnayTarihi,
            TRY_CONVERT(DATETIME2(0), NULLIF(LTRIM(RTRIM(order_delivered_carrier_date)), ''), 120)  AS KargoyaVerilmeTarihi,
            TRY_CONVERT(DATETIME2(0), NULLIF(LTRIM(RTRIM(order_delivered_customer_date)), ''), 120) AS TeslimTarihi,
            TRY_CONVERT(DATETIME2(0),
                NULLIF(LTRIM(RTRIM(REPLACE(order_estimated_delivery_date, CHAR(13), ''))), ''), 120) AS TahminiTeslimTarihi
        FROM Staging.OlistOrders
    ) AS S
    JOIN dbo.OlistMusteriKayitlari AS OMK
      ON OMK.OlistMusteriID = S.OlistMusteriID
    WHERE S.SiparisTarihi IS NOT NULL
      AND NOT EXISTS (SELECT 1 FROM dbo.Siparisler AS X
                      WHERE X.OlistSiparisID = S.OlistSiparisID);

    PRINT N'Siparisler: ' + CAST(@@ROWCOUNT AS NVARCHAR(20)) + N' kayit eklendi.';

    /* ---------------- 4) SiparisDetaylari ---------------- */
    INSERT INTO dbo.SiparisDetaylari
    (
        SiparisID, SiparisKalemNo, UrunID, OlistSaticiID,
        KargolamaSonTarihi, BirimFiyat, KargoUcreti
    )
    SELECT
        SP.SiparisID, D.SiparisKalemNo, U.UrunID, D.OlistSaticiID,
        D.KargolamaSonTarihi, D.BirimFiyat, D.KargoUcreti
    FROM
    (
        SELECT
            LTRIM(RTRIM(order_id))                                   AS OlistSiparisID,
            TRY_CONVERT(INT, LTRIM(RTRIM(order_item_id)))            AS SiparisKalemNo,
            LTRIM(RTRIM(product_id))                                 AS OlistUrunID,
            NULLIF(LTRIM(RTRIM(seller_id)), '')                      AS OlistSaticiID,
            TRY_CONVERT(DATETIME2(0), NULLIF(LTRIM(RTRIM(shipping_limit_date)), ''), 120) AS KargolamaSonTarihi,
            TRY_CONVERT(DECIMAL(10,2), NULLIF(LTRIM(RTRIM(price)), ''))                    AS BirimFiyat,
            TRY_CONVERT(DECIMAL(10,2),
                NULLIF(LTRIM(RTRIM(REPLACE(freight_value, CHAR(13), ''))), ''))            AS KargoUcreti
        FROM Staging.OlistOrderItems
    ) AS D
    JOIN dbo.Siparisler AS SP ON SP.OlistSiparisID = D.OlistSiparisID
    JOIN dbo.Urunler    AS U  ON U.OlistUrunID     = D.OlistUrunID
    WHERE D.SiparisKalemNo IS NOT NULL
      AND D.BirimFiyat IS NOT NULL
      AND D.KargoUcreti IS NOT NULL
      AND NOT EXISTS (SELECT 1 FROM dbo.SiparisDetaylari AS X
                      WHERE X.SiparisID = SP.SiparisID
                        AND X.SiparisKalemNo = D.SiparisKalemNo);

    PRINT N'SiparisDetaylari: ' + CAST(@@ROWCOUNT AS NVARCHAR(20)) + N' kayit eklendi.';

    /* ---------------- 5) Odemeler ---------------- */
    INSERT INTO dbo.Odemeler (SiparisID, OdemeSiraNo, OdemeTuru, TaksitSayisi, OdemeTutari)
    SELECT SP.SiparisID, O.OdemeSiraNo, O.OdemeTuru, O.TaksitSayisi, O.OdemeTutari
    FROM
    (
        SELECT
            LTRIM(RTRIM(order_id))                                  AS OlistSiparisID,
            TRY_CONVERT(INT, LTRIM(RTRIM(payment_sequential)))      AS OdemeSiraNo,
            LTRIM(RTRIM(payment_type))                              AS OdemeTuru,
            TRY_CONVERT(INT, LTRIM(RTRIM(payment_installments)))    AS TaksitSayisi,
            TRY_CONVERT(DECIMAL(10,2),
                NULLIF(LTRIM(RTRIM(REPLACE(payment_value, CHAR(13), ''))), '')) AS OdemeTutari
        FROM Staging.OlistOrderPayments
    ) AS O
    JOIN dbo.Siparisler AS SP ON SP.OlistSiparisID = O.OlistSiparisID
    WHERE O.OdemeSiraNo IS NOT NULL
      AND O.TaksitSayisi IS NOT NULL
      AND O.OdemeTutari IS NOT NULL
      AND NOT EXISTS (SELECT 1 FROM dbo.Odemeler AS X
                      WHERE X.SiparisID = SP.SiparisID
                        AND X.OdemeSiraNo = O.OdemeSiraNo);

    PRINT N'Odemeler: ' + CAST(@@ROWCOUNT AS NVARCHAR(20)) + N' kayit eklendi.';

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    PRINT N'HATA: ' + ERROR_MESSAGE() + N' Hicbir degisiklik kaydedilmedi.';
    THROW;
END CATCH;
GO

-- Kontrol: aktarilan ve beklenen kayit sayilari
SELECT N'Kategoriler' AS Tablo, COUNT(*) AS Aktarilan, 73 AS Beklenen FROM dbo.Kategoriler
UNION ALL SELECT N'Urunler',          COUNT(*), 32951  FROM dbo.Urunler
UNION ALL SELECT N'Siparisler',       COUNT(*), 99441  FROM dbo.Siparisler
UNION ALL SELECT N'SiparisDetaylari', COUNT(*), 112650 FROM dbo.SiparisDetaylari
UNION ALL SELECT N'Odemeler',         COUNT(*), 103886 FROM dbo.Odemeler;
GO
