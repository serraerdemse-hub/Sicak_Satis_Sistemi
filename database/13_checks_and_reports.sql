-- Proje: Sicak Satis Sistemi
-- Dosya: 13_checks_and_reports.sql
-- Aciklama: 1. bolum veri butunlugunu kontrol eder, 2. bolum Olist verisinden,
--           3. bolum saha satisi verisinden ornek raporlar uretir.
--           Hicbir veriyi degistirmez.

USE SicakSatisDB;
GO

/* ====================== 1. BOLUM: KONTROLLER ====================== */

-- 1.1) Staging'den ana tabloya aktarilamayan Olist kaydi var mi? (Hepsi 0 olmali)
SELECT
    (SELECT COUNT(*) FROM Staging.OlistOrders AS O
      WHERE NOT EXISTS (SELECT 1 FROM dbo.Siparisler AS S
                        WHERE S.OlistSiparisID = LTRIM(RTRIM(O.order_id))))       AS AktarilmayanSiparis,
    (SELECT COUNT(*) FROM Staging.OlistProducts AS P
      WHERE NOT EXISTS (SELECT 1 FROM dbo.Urunler AS U
                        WHERE U.OlistUrunID = LTRIM(RTRIM(P.product_id))))       AS AktarilmayanUrun,
    (SELECT COUNT(*) FROM Staging.OlistOrderItems)
      - (SELECT COUNT(*) FROM dbo.SiparisDetaylari AS SD
         JOIN dbo.Siparisler AS S ON S.SiparisID = SD.SiparisID
         WHERE S.SiparisKaynagi = 'Olist')                                       AS EksikSiparisKalemi,
    (SELECT COUNT(*) FROM Staging.OlistOrderPayments)
      - (SELECT COUNT(*) FROM dbo.Odemeler)                                      AS EksikOdeme;

-- 1.2) Olist siparis tutari ile odeme tutari tutuyor mu?
--      Kucuk farklar (kupon, yuvarlama) Olist verisinde normaldir.
SELECT
    COUNT(*) AS ToplamSiparis,
    SUM(CASE WHEN ABS(SiparisToplami - OdemeToplami) <= 1 THEN 1 ELSE 0 END) AS Tutan,
    SUM(CASE WHEN ABS(SiparisToplami - OdemeToplami) >  1 THEN 1 ELSE 0 END) AS FarkliOlan
FROM dbo.vw_SiparisOzeti
WHERE SiparisKaynagi = 'Olist' AND KalemSayisi > 0;

-- 1.3) Kategorisi olmayan urun sayisi
SELECT COUNT(*) AS KategorisizUrun
FROM dbo.Urunler
WHERE KategoriID IS NULL;

-- 1.4) Stok tutarliligi: her stok satiri hareketlerinin toplamina esit olmali (bos donmeli)
SELECT S.UrunID, S.DepoID, S.AracID, S.Miktar, H.HareketToplami
FROM dbo.Stoklar AS S
CROSS APPLY
(
    SELECT SUM(Miktar) AS HareketToplami
    FROM dbo.StokHareketleri AS SH
    WHERE SH.UrunID = S.UrunID
      AND ((SH.DepoID = S.DepoID) OR (SH.DepoID IS NULL AND S.DepoID IS NULL))
      AND ((SH.AracID = S.AracID) OR (SH.AracID IS NULL AND S.AracID IS NULL))
) AS H
WHERE S.Miktar <> H.HareketToplami;

-- 1.5) Saha satisinda satilan miktar = aractan dusen miktar mi? (bos donmeli)
SELECT S.SiparisID, D.SatilanAdet, H.DusulenAdet
FROM dbo.Siparisler AS S
CROSS APPLY (SELECT SUM(Miktar) AS SatilanAdet FROM dbo.SiparisDetaylari WHERE SiparisID = S.SiparisID) AS D
CROSS APPLY (SELECT -SUM(Miktar) AS DusulenAdet FROM dbo.StokHareketleri
             WHERE SiparisID = S.SiparisID AND HareketTuru = 'Satis') AS H
WHERE S.SiparisKaynagi = 'Saha'
  AND ISNULL(D.SatilanAdet, 0) <> ISNULL(H.DusulenAdet, 0);

-- 1.6) Tahsilati borcundan fazla olan musteri var mi? (bos donmeli)
SELECT * FROM dbo.vw_MusteriBakiye WHERE Bakiye < 0;


/* ====================== 2. BOLUM: OLIST RAPORLARI ====================== */

-- 2.1) Aylik satis (yalnizca teslim edilen siparisler)
SELECT
    YEAR(SiparisTarihi)  AS Yil,
    MONTH(SiparisTarihi) AS Ay,
    COUNT(*)             AS SiparisSayisi,
    SUM(UrunToplami)     AS UrunCirosu
FROM dbo.vw_SiparisOzeti
WHERE SiparisKaynagi = 'Olist' AND SiparisDurumu = 'delivered'
GROUP BY YEAR(SiparisTarihi), MONTH(SiparisTarihi)
ORDER BY Yil, Ay;

-- 2.2) En cok ciro yapan 10 kategori
SELECT TOP 10
    Kategori,
    SUM(Miktar)      AS SatilanAdet,
    SUM(SatirTutari) AS Ciro
FROM dbo.vw_SatisDetay
WHERE SiparisKaynagi = 'Olist' AND SiparisDurumu = 'delivered'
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
WHERE SiparisKaynagi = 'Olist'
GROUP BY Sehir, Eyalet
ORDER BY SiparisSayisi DESC;

-- 2.4) Odeme turu dagilimi ve ortalama taksit
SELECT
    OdemeTuru,
    COUNT(*)                                AS OdemeSayisi,
    SUM(OdemeTutari)                        AS ToplamTutar,
    AVG(CAST(TaksitSayisi AS DECIMAL(5,2))) AS OrtalamaTaksit
FROM dbo.Odemeler
GROUP BY OdemeTuru
ORDER BY OdemeSayisi DESC;

-- 2.5) Tekrar alisveris yapan musteriler (sadakat analizi)
SELECT SiparisAdedi, COUNT(*) AS MusteriSayisi
FROM
(
    SELECT MusteriID, COUNT(*) AS SiparisAdedi
    FROM dbo.Siparisler
    WHERE SiparisKaynagi = 'Olist'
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
WHERE SiparisKaynagi = 'Olist'
  AND SiparisDurumu = 'delivered'
  AND TeslimTarihi IS NOT NULL
  AND TahminiTeslimTarihi IS NOT NULL;


/* ====================== 3. BOLUM: SAHA SATISI RAPORLARI ====================== */

-- 3.1) Temsilci performansi
SELECT * FROM dbo.vw_TemsilciPerformans ORDER BY SatisTutari DESC;

-- 3.2) Gunluk satis ve tahsilat (tum temsilciler)
SELECT
    CAST(S.SiparisTarihi AS DATE) AS Gun,
    COUNT(*)                      AS SatisSayisi,
    SUM(S.UrunToplami)            AS SatisTutari,
    SUM(S.TahsilatToplami)        AS PesinTahsilat
FROM dbo.vw_SiparisOzeti AS S
WHERE S.SiparisKaynagi = 'Saha'
GROUP BY CAST(S.SiparisTarihi AS DATE)
ORDER BY Gun;

-- 3.3) Ziyaret sonuclarinin dagilimi
SELECT Sonuc, COUNT(*) AS Adet,
       CAST(100.0 * COUNT(*) / SUM(COUNT(*)) OVER () AS DECIMAL(5,2)) AS Yuzde
FROM dbo.Ziyaretler
GROUP BY Sonuc
ORDER BY Adet DESC;

-- 3.4) Sahada en cok satan 10 urun
SELECT TOP 10 UrunID, UrunAdi, SUM(Miktar) AS SatilanAdet, SUM(SatirTutari) AS Ciro
FROM dbo.vw_SatisDetay
WHERE SiparisKaynagi = 'Saha'
GROUP BY UrunID, UrunAdi
ORDER BY SatilanAdet DESC;

-- 3.5) En cok borcu olan 10 musteri
SELECT TOP 10 * FROM dbo.vw_MusteriBakiye WHERE Bakiye > 0 ORDER BY Bakiye DESC;

-- 3.6) Tahsilat turu dagilimi
SELECT TahsilatTuru, COUNT(*) AS Adet, SUM(Tutar) AS Tutar
FROM dbo.Tahsilatlar
GROUP BY TahsilatTuru
ORDER BY Tutar DESC;

-- 3.7) Acik musteri talepleri (en eskiden yeniye)
SELECT T.TalepID, T.OlusturmaTarihi, T.TalepTuru, T.Durum, T.MusteriID, K.AdSoyad AS Temsilci, T.Aciklama
FROM dbo.MusteriTalepleri AS T
LEFT JOIN dbo.SatisTemsilcileri AS ST ON ST.SatisTemsilciID = T.SatisTemsilciID
LEFT JOIN dbo.Kullanicilar AS K ON K.KullaniciID = ST.KullaniciID
WHERE T.Durum IN ('Acik', 'Inceleniyor')
ORDER BY T.OlusturmaTarihi;

-- 3.8) Araclarda 10 adetin altina dusen urunler (yukleme ihtiyaci)
SELECT Plaka, TemsilciAdi, UrunID, UrunAdi, Miktar
FROM dbo.vw_AracStok
WHERE Miktar < 10
ORDER BY Plaka, Miktar;
GO
