-- Proje: Sicak Satis Sistemi
-- Dosya: 03_create_staging_tables.sql
-- Aciklama: Olist CSV dosyalarinin ham haliyle aktarilacagi Staging tablolarini olusturur.
--           Sutun adlari CSV'deki orijinal (Ingilizce) adlarla aynidir.
--           Sayi ve tarih alanlari bilerek metin olarak tutulur; donusum ve
--           temizlik 07 ve 08 numarali dosyalarda TRY_CONVERT ile yapilir.
--           Tablolar zaten varsa atlanir; dosya tekrar calistirilabilir.

USE SicakSatisDB;
GO

IF SCHEMA_ID(N'Staging') IS NULL
BEGIN
    EXEC(N'CREATE SCHEMA Staging');
END;
GO

-- olist_customers_dataset.csv  (beklenen: 99.441 satir)
IF OBJECT_ID(N'Staging.OlistCustomers', N'U') IS NULL
BEGIN
    CREATE TABLE Staging.OlistCustomers
    (
        customer_id              VARCHAR(32)   NOT NULL,
        customer_unique_id       VARCHAR(32)   NOT NULL,
        customer_zip_code_prefix VARCHAR(10)   NULL,
        customer_city            NVARCHAR(150) NULL,
        customer_state           VARCHAR(10)   NULL
    );
END;
GO

-- olist_orders_dataset.csv  (beklenen: 99.441 satir)
IF OBJECT_ID(N'Staging.OlistOrders', N'U') IS NULL
BEGIN
    CREATE TABLE Staging.OlistOrders
    (
        order_id                      VARCHAR(32) NOT NULL,
        customer_id                   VARCHAR(32) NOT NULL,
        order_status                  VARCHAR(20) NULL,
        order_purchase_timestamp      VARCHAR(30) NULL,
        order_approved_at             VARCHAR(30) NULL,
        order_delivered_carrier_date  VARCHAR(30) NULL,
        order_delivered_customer_date VARCHAR(30) NULL,
        order_estimated_delivery_date VARCHAR(30) NULL
    );
END;
GO

-- olist_order_items_dataset.csv  (beklenen: 112.650 satir)
IF OBJECT_ID(N'Staging.OlistOrderItems', N'U') IS NULL
BEGIN
    CREATE TABLE Staging.OlistOrderItems
    (
        order_id            VARCHAR(32) NOT NULL,
        order_item_id       VARCHAR(10) NOT NULL,
        product_id          VARCHAR(32) NOT NULL,
        seller_id           VARCHAR(32) NULL,
        shipping_limit_date VARCHAR(30) NULL,
        price               VARCHAR(20) NULL,
        freight_value       VARCHAR(20) NULL
    );
END;
GO

-- olist_products_dataset.csv  (beklenen: 32.951 satir)
-- Not: "lenght" yazim hatasi Olist'in orijinal sutun adinda boyledir.
IF OBJECT_ID(N'Staging.OlistProducts', N'U') IS NULL
BEGIN
    CREATE TABLE Staging.OlistProducts
    (
        product_id                 VARCHAR(32)   NOT NULL,
        product_category_name      NVARCHAR(100) NULL,
        product_name_lenght        VARCHAR(20)   NULL,
        product_description_lenght VARCHAR(20)   NULL,
        product_photos_qty         VARCHAR(20)   NULL,
        product_weight_g           VARCHAR(20)   NULL,
        product_length_cm          VARCHAR(20)   NULL,
        product_height_cm          VARCHAR(20)   NULL,
        product_width_cm           VARCHAR(20)   NULL
    );
END;
GO

-- olist_order_payments_dataset.csv  (beklenen: 103.886 satir)
IF OBJECT_ID(N'Staging.OlistOrderPayments', N'U') IS NULL
BEGIN
    CREATE TABLE Staging.OlistOrderPayments
    (
        order_id             VARCHAR(32) NOT NULL,
        payment_sequential   VARCHAR(10) NULL,
        payment_type         VARCHAR(20) NULL,
        payment_installments VARCHAR(10) NULL,
        payment_value        VARCHAR(20) NULL
    );
END;
GO

-- product_category_name_translation.csv  (beklenen: 71 satir)
IF OBJECT_ID(N'Staging.OlistCategoryTranslation', N'U') IS NULL
BEGIN
    CREATE TABLE Staging.OlistCategoryTranslation
    (
        product_category_name         NVARCHAR(100) NOT NULL,
        product_category_name_english NVARCHAR(100) NULL
    );
END;
GO

-- Kontrol: Staging tablolari
SELECT SCHEMA_NAME(schema_id) AS SemaAdi, name AS TabloAdi
FROM sys.tables
WHERE SCHEMA_NAME(schema_id) = N'Staging'
ORDER BY name;
GO
