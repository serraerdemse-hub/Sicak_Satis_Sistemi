-- Proje: Sicak Satis Sistemi
-- Dosya: 14_index_performance_test.sql
-- Aciklama: Bir indeksin sorgu performansina etkisini olcer.
--
--   Ayni sorgu once indeks olmadan, sonra indeksle calistirilir.
--   SSMS'te "Messages" sekmesindeki "logical reads" degerlerini karsilastirin.
--   Istenirse Query -> Include Actual Execution Plan (Ctrl+M) ile planlar da
--   karsilastirilabilir: once "Clustered Index Scan", sonra "Index Seek" gorulur.
--
--   Dosya tekrar calistirilabilir: test basinda indeks silinir, sonunda yeniden
--   olusturulur ve kalici olarak kalir.

USE SicakSatisDB;
GO

-- Test edilecek sorgu: 2018'de iptal edilen siparisleri musteriye gore say
-- (iptal analizi raporunda kullanilan sorgu)

IF EXISTS (SELECT 1 FROM sys.indexes
           WHERE name = N'IX_Siparisler_Durum_Tarih' AND object_id = OBJECT_ID(N'dbo.Siparisler'))
    DROP INDEX IX_Siparisler_Durum_Tarih ON dbo.Siparisler;
GO

PRINT N'========== 1) INDEKS YOKKEN ==========';
SET STATISTICS IO ON;
SET STATISTICS TIME ON;

SELECT MusteriID, COUNT(*) AS IptalSayisi
FROM dbo.Siparisler
WHERE SiparisDurumu = 'canceled'
  AND SiparisTarihi >= '2018-01-01' AND SiparisTarihi < '2019-01-01'
GROUP BY MusteriID;

SET STATISTICS TIME OFF;
SET STATISTICS IO OFF;
GO

-- Bilesik indeks: once esitlik kosulu (SiparisDurumu), sonra aralik kosulu (SiparisTarihi).
-- INCLUDE (MusteriID): sorgu tabloya hic donmeden yalnizca indeksten cevaplanir.
CREATE NONCLUSTERED INDEX IX_Siparisler_Durum_Tarih
    ON dbo.Siparisler (SiparisDurumu, SiparisTarihi)
    INCLUDE (MusteriID);
GO

PRINT N'========== 2) INDEKS VARKEN ==========';
SET STATISTICS IO ON;
SET STATISTICS TIME ON;

SELECT MusteriID, COUNT(*) AS IptalSayisi
FROM dbo.Siparisler
WHERE SiparisDurumu = 'canceled'
  AND SiparisTarihi >= '2018-01-01' AND SiparisTarihi < '2019-01-01'
GROUP BY MusteriID;

SET STATISTICS TIME OFF;
SET STATISTICS IO OFF;
GO

-- Projedeki tum indeksler
SELECT
    OBJECT_NAME(i.object_id) AS Tablo,
    i.name                   AS Indeks,
    i.type_desc              AS Tur,
    i.is_unique              AS TekilMi,
    i.has_filter             AS FiltreliMi,
    i.filter_definition      AS Filtre
FROM sys.indexes AS i
JOIN sys.tables  AS t ON t.object_id = i.object_id
WHERE SCHEMA_NAME(t.schema_id) = N'dbo' AND i.name IS NOT NULL
ORDER BY Tablo, Indeks;
GO
