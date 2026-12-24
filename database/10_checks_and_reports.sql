-- Proje: Sicak Satis Sistemi
-- Dosya: 10_checks_and_reports.sql
-- Aciklama: 1. bolum veri butunlugunu kontrol eder, 2. bolum ornek satis raporlari uretir.
--           Hicbir veriyi degistirmez.

USE SicakSatisDB;
GO

/* ====================== 1. BOLUM: KONTROLLER ====================== */

-- 1.1) Staging'den ana tabloya aktarilamayan kayit var mi? (Hepsi 0 olmali)
SELECT
    (SELECT COUNT(*) FROM Staging.OlistOrders AS O
      WHERE NOT EXISTS (SELECT 1 FROM dbo.Siparisler AS S
                        WHERE S.OlistSiparisID = LTRIM(RTRIM(O.order_id))))      AS AktarilmayanSiparis,
    (SELECT COUNT(*) FROM Staging.OlistProducts AS P
      WHERE NOT EXISTS (SELECT 1 FROM dbo.Urunler AS U
                        WHERE U.OlistUrunID = LTRIM(RTRIM(P.product_id))))      AS AktarilmayanUrun,
    (SELECT COUNT(*) FROM Staging.OlistOrderItems)
      - (SELECT COUNT(*) FROM dbo.SiparisDetaylari)                             AS EksikSiparisKalemi,
    (SELECT COUNT(*) FROM Staging.OlistOrderPayments)
      - (SELECT COUNT(*) FROM dbo.Odemeler)                                     AS EksikOdeme;

-- 1.2) Siparis tutari ile odeme tutari tutuyor mu?
--      Kucuk farklar (kupon, yuvarlama) Olist verisinde normaldir.
SELECT
    COUNT(*) AS ToplamSiparis,
    SUM(CASE WHEN ABS(SiparisToplami - OdemeToplami) <= 1 THEN 1 ELSE 0 END) AS Tutan,
    SUM(CASE WHEN ABS(SiparisToplami - OdemeToplami) >  1 THEN 1 ELSE 0 END) AS FarkliOlan
FROM dbo.vw_SiparisOzeti
WHERE KalemSayisi > 0;

-- 1.3) Kategorisi olmayan urun sayisi (Olist'te kategori bilgisi eksik urunler)
SELECT COUNT(*) AS KategorisizUrun
FROM dbo.Urunler
WHERE KategoriID IS NULL;


/* ====================== 2. BOLUM: RAPORLAR ====================== */

-- 2.1) Aylik satis (yalnizca teslim edilen siparisler)
SELECT
    YEAR(SiparisTarihi)  AS Yil,
    MONTH(SiparisTarihi) AS Ay,
    COUNT(*)             AS SiparisSayisi,
    SUM(UrunToplami)     AS UrunCirosu
FROM dbo.vw_SiparisOzeti
WHERE SiparisDurumu = 'delivered'
GROUP BY YEAR(SiparisTarihi), MONTH(SiparisTarihi)
ORDER BY Yil, Ay;

-- 2.2) En cok ciro yapan 10 kategori
SELECT TOP 10
    Kategori,
    COUNT(*)        AS SatilanKalem,
    SUM(BirimFiyat) AS Ciro
FROM dbo.vw_SatisDetay
WHERE SiparisDurumu = 'delivered'
GROUP BY Kategori
ORDER BY Ciro DESC;

-- 2.3) En cok siparis gelen 10 sehir
SELECT TOP 10
    Sehir,
    Eyalet,
    COUNT(*)                  AS SiparisSayisi,
    COUNT(DISTINCT MusteriID) AS MusteriSayisi,
    SUM(SiparisToplami)       AS ToplamTutar
FROM dbo.vw_SiparisOzeti
GROUP BY Sehir, Eyalet
ORDER BY SiparisSayisi DESC;

-- 2.4) Odeme turu dagilimi ve ortalama taksit
SELECT
    OdemeTuru,
    COUNT(*)                                 AS OdemeSayisi,
    SUM(OdemeTutari)                         AS ToplamTutar,
    AVG(CAST(TaksitSayisi AS DECIMAL(5,2)))  AS OrtalamaTaksit
FROM dbo.Odemeler
GROUP BY OdemeTuru
ORDER BY OdemeSayisi DESC;

-- 2.5) Tekrar alisveris yapan musteriler (sadakat analizi)
SELECT
    SiparisAdedi,
    COUNT(*) AS MusteriSayisi
FROM
(
    SELECT MusteriID, COUNT(*) AS SiparisAdedi
    FROM dbo.Siparisler
    GROUP BY MusteriID
) AS X
GROUP BY SiparisAdedi
ORDER BY SiparisAdedi;

-- 2.6) Teslimat performansi: tahmini tarihten gec teslim edilen siparis orani
SELECT
    COUNT(*) AS TeslimEdilen,
    SUM(CASE WHEN TeslimTarihi > TahminiTeslimTarihi THEN 1 ELSE 0 END) AS GecTeslim,
    CAST(100.0 * SUM(CASE WHEN TeslimTarihi > TahminiTeslimTarihi THEN 1 ELSE 0 END)
         / NULLIF(COUNT(*), 0) AS DECIMAL(5,2)) AS GecTeslimYuzdesi
FROM dbo.Siparisler
WHERE SiparisDurumu = 'delivered'
  AND TeslimTarihi IS NOT NULL
  AND TahminiTeslimTarihi IS NOT NULL;
GO
