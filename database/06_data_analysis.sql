-- Proje: Sicak Satis Sistemi
-- Dosya: 06_data_analysis.sql
-- Aciklama: Staging tablolarindaki ham Olist verisini inceler.
--           Hicbir veriyi degistirmez; yalnizca SELECT sorgulari icerir.
--           Sorgulari tek tek secip calistirarak sonuclari yorumlayin.

USE SicakSatisDB;
GO

/* ==================== MUSTERILER ==================== */

-- 1) Toplam kayit, farkli customer_id, tekil musteri
--    Beklenen: 99.441 / 99.441 / 96.096
SELECT
    COUNT(*)                           AS ToplamKayit,
    COUNT(DISTINCT customer_id)        AS FarkliMusteriKaydi,
    COUNT(DISTINCT customer_unique_id) AS TekilMusteriSayisi
FROM Staging.OlistCustomers;

-- 2) En cok kaydi olan (birden fazla siparis vermis) musteriler
SELECT TOP 10
    customer_unique_id,
    COUNT(*) AS KayitSayisi
FROM Staging.OlistCustomers
GROUP BY customer_unique_id
HAVING COUNT(*) > 1
ORDER BY KayitSayisi DESC;

-- 3) Eksik veri kontrolu
SELECT
    SUM(CASE WHEN customer_id IS NULL THEN 1 ELSE 0 END)        AS BosCustomerID,
    SUM(CASE WHEN customer_unique_id IS NULL THEN 1 ELSE 0 END) AS BosUniqueID,
    SUM(CASE WHEN customer_city IS NULL
              OR LTRIM(RTRIM(customer_city)) = N'' THEN 1 ELSE 0 END) AS BosSehir,
    SUM(CASE WHEN customer_zip_code_prefix IS NULL
              OR LTRIM(RTRIM(customer_zip_code_prefix)) = '' THEN 1 ELSE 0 END) AS BosPostaKodu
FROM Staging.OlistCustomers;

-- 4) Birden fazla farkli adresi olan tekil musteri sayisi
--    (Musteriler tablosuna neden tek adres sectigimizi gosterir.)
SELECT COUNT(*) AS FarkliAdresliMusteri
FROM
(
    SELECT customer_unique_id
    FROM Staging.OlistCustomers
    GROUP BY customer_unique_id
    HAVING COUNT(DISTINCT CONCAT(customer_city, N'|', customer_zip_code_prefix)) > 1
) AS X;

-- 5) En cok musterisi olan 10 sehir
SELECT TOP 10
    customer_city                      AS Sehir,
    COUNT(DISTINCT customer_unique_id) AS MusteriSayisi
FROM Staging.OlistCustomers
GROUP BY customer_city
ORDER BY MusteriSayisi DESC;


/* ==================== SIPARISLER ==================== */

-- 6) Siparis durumlarinin dagilimi
SELECT order_status AS SiparisDurumu, COUNT(*) AS SiparisSayisi
FROM Staging.OlistOrders
GROUP BY order_status
ORDER BY SiparisSayisi DESC;

-- 7) Siparis tarih araligi
SELECT
    MIN(TRY_CONVERT(DATETIME2(0), order_purchase_timestamp, 120)) AS IlkSiparis,
    MAX(TRY_CONVERT(DATETIME2(0), order_purchase_timestamp, 120)) AS SonSiparis
FROM Staging.OlistOrders;

-- 8) Musteri kaydi bulunmayan siparis var mi? (Beklenen: 0)
SELECT COUNT(*) AS MusterisiOlmayanSiparis
FROM Staging.OlistOrders AS O
WHERE NOT EXISTS (SELECT 1 FROM Staging.OlistCustomers AS C
                  WHERE C.customer_id = O.customer_id);

-- 9) Teslim tarihi bos olan siparislerin durumlari
SELECT order_status, COUNT(*) AS Sayi
FROM Staging.OlistOrders
WHERE NULLIF(LTRIM(RTRIM(order_delivered_customer_date)), '') IS NULL
GROUP BY order_status
ORDER BY Sayi DESC;


/* ==================== URUNLER VE KATEGORILER ==================== */

-- 10) Kategorisi bos olan urunler
SELECT COUNT(*) AS KategorisizUrun
FROM Staging.OlistProducts
WHERE NULLIF(LTRIM(RTRIM(product_category_name)), N'') IS NULL;

-- 11) Ingilizce cevirisi olmayan kategoriler
SELECT DISTINCT P.product_category_name
FROM Staging.OlistProducts AS P
WHERE NULLIF(LTRIM(RTRIM(P.product_category_name)), N'') IS NOT NULL
  AND NOT EXISTS (SELECT 1 FROM Staging.OlistCategoryTranslation AS T
                  WHERE T.product_category_name = P.product_category_name);


/* ==================== SIPARIS KALEMLERI VE ODEMELER ==================== */

-- 12) Bir sipariste en fazla kac kalem var?
SELECT TOP 10 order_id, COUNT(*) AS KalemSayisi
FROM Staging.OlistOrderItems
GROUP BY order_id
ORDER BY KalemSayisi DESC;

-- 13) Odeme turlerinin dagilimi
SELECT
    payment_type AS OdemeTuru,
    COUNT(*) AS OdemeSayisi,
    SUM(TRY_CONVERT(DECIMAL(12,2), REPLACE(payment_value, CHAR(13), ''))) AS ToplamTutar
FROM Staging.OlistOrderPayments
GROUP BY payment_type
ORDER BY OdemeSayisi DESC;

-- 14) Odeme kaydi olmayan siparisler
SELECT COUNT(*) AS OdemesiOlmayanSiparis
FROM Staging.OlistOrders AS O
WHERE NOT EXISTS (SELECT 1 FROM Staging.OlistOrderPayments AS P
                  WHERE P.order_id = O.order_id);
GO
