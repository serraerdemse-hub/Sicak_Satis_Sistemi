-- Proje: Sicak Satis Sistemi
-- Dosya: 11_load_field_sales_test_data.sql
-- Aciklama: Sicak satis modullerini SIMULE EDILMIS test verisiyle doldurur.
--
--   GERCEK veri (Olist): musteriler, urunler, kategoriler, urun fiyatlari
--   SIMULE veri        : kullanicilar, temsilciler, depo, araclar, stoklar,
--                        rotalar, ziyaretler, saha satislari, tahsilatlar, talepler
--
--   Kisi adlari, plakalar ve telefonlar hayalidir. Rotalar gercek Sao Paulo
--   musterilerinden posta koduna gore siralanarak olusturulur. Satislar dogrudan
--   tabloya yazilmaz; gercek bir temsilci gibi sp_SatisYap ile yapilir. Boylece
--   procedure, trigger ve transaction'lar veri uretilirken de calismis olur.
--
--   Uretilen donem: bugunden onceki 4 haftanin is gunleri (bugun bos birakilir,
--   uygulamada canli denemek icin).
--
--   Demo giris bilgileri (tum kullanicilar icin sifre: Demo123!)
--     yonetici            -> Yonetici
--     temsilci1..temsilci6 -> Satis temsilcisi
--
-- Onkosul: 01-10 arasi dosyalar calistirilmis ve Olist verisi yuklenmis olmali.
-- Kullanicilar tablosu doluysa veri tekrar uretilmez. Bastan uretmek icin once
-- 99_reset_field_sales_data.sql dosyasini calistirin.

USE SicakSatisDB;
GO

SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
SET NOCOUNT ON;
GO

/* ====================================================================
   1) Urun adi ve liste fiyati (Olist verisinden turetilir)
   UrunAdi  : "<kategori> #<Olist urun kodunun ilk 6 hanesi>"
   ListeFiyati: urunun Olist'teki gercek satis fiyatlarinin ortalamasi
==================================================================== */
UPDATE U
SET U.UrunAdi = ISNULL(U.UrunAdi,
        CONCAT(REPLACE(COALESCE(K.KategoriAdiIngilizce, K.KategoriAdi, N'urun'), N'_', N' '),
               N' #', UPPER(LEFT(U.OlistUrunID, 6)))),
    U.ListeFiyati = ISNULL(U.ListeFiyati, F.OrtalamaFiyat)
FROM dbo.Urunler AS U
LEFT JOIN dbo.Kategoriler AS K ON K.KategoriID = U.KategoriID
LEFT JOIN
(
    SELECT SD.UrunID, CAST(AVG(SD.BirimFiyat) AS DECIMAL(10,2)) AS OrtalamaFiyat
    FROM dbo.SiparisDetaylari AS SD
    JOIN dbo.Siparisler AS S ON S.SiparisID = SD.SiparisID
    WHERE S.SiparisKaynagi = 'Olist'
    GROUP BY SD.UrunID
) AS F ON F.UrunID = U.UrunID
WHERE U.UrunAdi IS NULL OR U.ListeFiyati IS NULL;

PRINT N'Urun adi / fiyati guncellenen urun: ' + CAST(@@ROWCOUNT AS NVARCHAR(20));
GO

/* ====================================================================
   2-9) Saha verisi (tek batch: degiskenler tum adimlarda kullanilir)
==================================================================== */
IF OBJECT_ID(N'tempdb..#Temsilci') IS NOT NULL DROP TABLE #Temsilci;
IF OBJECT_ID(N'tempdb..#StokluUrun') IS NOT NULL DROP TABLE #StokluUrun;
IF OBJECT_ID(N'tempdb..#Gunler') IS NOT NULL DROP TABLE #Gunler;
GO

IF EXISTS (SELECT 1 FROM dbo.Kullanicilar)
BEGIN
    PRINT N'Kullanicilar tablosu dolu: saha test verisi zaten uretilmis. Atlandi.';
    RETURN;
END;

IF (SELECT COUNT(*) FROM dbo.SiparisDetaylari) = 0
   OR (SELECT COUNT(*) FROM dbo.Musteriler WHERE Sehir = N'sao paulo') < 360
BEGIN
    PRINT N'HATA: Once Olist verisini yukleyin (05, 07 ve 08 numarali dosyalar).';
    RETURN;
END;

DECLARE @Bugun     DATE = CAST(SYSDATETIME() AS DATE);
DECLARE @Baslangic DATE = DATEADD(DAY, -28, @Bugun);
DECLARE @YoneticiID INT, @KulID INT, @DepoID INT, @Sira INT, @Id INT;

/* ---------- 2) Kullanicilar ve satis temsilcileri ---------- */
EXEC dbo.sp_KullaniciEkle
    @KullaniciAdi = 'yonetici', @Sifre = N'Demo123!', @AdSoyad = N'Proje Yoneticisi',
    @Rol = 'Yonetici', @KullaniciID = @YoneticiID OUTPUT;

DECLARE @Kisiler TABLE (Sira INT, KullaniciAdi VARCHAR(50), AdSoyad NVARCHAR(100), Telefon VARCHAR(20));
INSERT INTO @Kisiler VALUES
    (1, 'temsilci1', N'Elif Demir',   '0555 000 00 01'),
    (2, 'temsilci2', N'Mert Kaya',    '0555 000 00 02'),
    (3, 'temsilci3', N'Deniz Arslan', '0555 000 00 03'),
    (4, 'temsilci4', N'Burak Polat',  '0555 000 00 04'),
    (5, 'temsilci5', N'Selin Aksoy',  '0555 000 00 05'),
    (6, 'temsilci6', N'Kerem Tekin',  '0555 000 00 06');

CREATE TABLE #Temsilci (Sira INT PRIMARY KEY, KullaniciID INT, SatisTemsilciID INT, AracID INT);

INSERT INTO dbo.Depolar (DepoAdi, Sehir, Adres)
VALUES (N'Ana Depo', N'sao paulo', N'Simule adres - Sao Paulo merkez');
SET @DepoID = SCOPE_IDENTITY();

SET @Sira = 1;
WHILE @Sira <= 6
BEGIN
    DECLARE @Ad VARCHAR(50), @AdSoyad NVARCHAR(100), @Tel VARCHAR(20);
    SELECT @Ad = KullaniciAdi, @AdSoyad = AdSoyad, @Tel = Telefon FROM @Kisiler WHERE Sira = @Sira;

    EXEC dbo.sp_KullaniciEkle
        @KullaniciAdi = @Ad, @Sifre = N'Demo123!', @AdSoyad = @AdSoyad,
        @Rol = 'SatisTemsilcisi', @KullaniciID = @KulID OUTPUT;

    INSERT INTO dbo.SatisTemsilcileri (KullaniciID, Telefon, Bolge, IseBaslamaTarihi)
    VALUES (@KulID, @Tel, CONCAT(N'Sao Paulo - Bolge ', @Sira), DATEADD(MONTH, -6 * @Sira, @Bugun));
    SET @Id = SCOPE_IDENTITY();

    INSERT INTO dbo.Araclar (Plaka, SatisTemsilciID, BagliDepoID)
    VALUES (CONCAT('SIM-', RIGHT(CONCAT('000', @Sira), 3)), @Id, @DepoID);

    INSERT INTO #Temsilci (Sira, KullaniciID, SatisTemsilciID, AracID)
    VALUES (@Sira, @KulID, @Id, SCOPE_IDENTITY());

    SET @Sira += 1;
END;

PRINT N'Kullanici, temsilci, depo ve araclar olusturuldu.';

/* ---------- 3) Stok: en cok satan 60 urun depoya girer, her araca 40'ar adet yuklenir ---------- */
CREATE TABLE #StokluUrun (Sira INT PRIMARY KEY, UrunID INT NOT NULL);

INSERT INTO #StokluUrun (Sira, UrunID)
SELECT TOP 60
    ROW_NUMBER() OVER (ORDER BY COUNT(*) DESC, U.UrunID),
    U.UrunID
FROM dbo.Urunler AS U
JOIN dbo.SiparisDetaylari AS SD ON SD.UrunID = U.UrunID
WHERE U.ListeFiyati BETWEEN 5 AND 300
GROUP BY U.UrunID
ORDER BY COUNT(*) DESC, U.UrunID;

-- Depo girisi (cok satirli INSERT: trigger hepsini tek seferde Stoklar'a yansitir)
INSERT INTO dbo.StokHareketleri (UrunID, DepoID, Miktar, HareketTuru, KullaniciID, Aciklama, HareketTarihi)
SELECT UrunID, @DepoID, 1000, 'DepoGiris', @YoneticiID, N'Acilis stogu (simule)',
       DATEADD(HOUR, 7, CAST(DATEADD(DAY, -1, @Baslangic) AS DATETIME2(0)))
FROM #StokluUrun;

-- Araca yukleme: depodan (-) ve araca (+) iki hareket
INSERT INTO dbo.StokHareketleri (UrunID, DepoID, AracID, Miktar, HareketTuru, KullaniciID, HareketTarihi)
SELECT SU.UrunID, @DepoID, NULL, -40, 'AracaYukleme', @YoneticiID,
       DATEADD(HOUR, 8, CAST(DATEADD(DAY, -1, @Baslangic) AS DATETIME2(0)))
FROM #StokluUrun AS SU CROSS JOIN #Temsilci AS T
UNION ALL
SELECT SU.UrunID, NULL, T.AracID, 40, 'AracaYukleme', @YoneticiID,
       DATEADD(HOUR, 8, CAST(DATEADD(DAY, -1, @Baslangic) AS DATETIME2(0)))
FROM #StokluUrun AS SU CROSS JOIN #Temsilci AS T;

PRINT N'Depo ve arac stoklari olusturuldu.';

/* ---------- 4) Rotalar: her temsilciye Pazartesi-Cuma 5 rota, her rotada 12 durak ---------- */
INSERT INTO dbo.Rotalar (RotaAdi, SatisTemsilciID, HaftaninGunu)
SELECT CONCAT(N'Bolge ', T.Sira, N' - ', G.GunAdi), T.SatisTemsilciID, G.Gun
FROM #Temsilci AS T
CROSS JOIN (VALUES (1, N'Pazartesi'), (2, N'Sali'), (3, N'Carsamba'),
                   (4, N'Persembe'), (5, N'Cuma')) AS G (Gun, GunAdi);

-- 360 gercek Sao Paulo musterisi posta koduna gore siralanir; yakin posta
-- kodlari ayni rotaya duser (gercekci bir rota icin).
WITH SiraliMusteri AS
(
    SELECT TOP 360
        MusteriID,
        ROW_NUMBER() OVER (ORDER BY PostaKodu, MusteriID) AS Rn
    FROM dbo.Musteriler
    WHERE Sehir = N'sao paulo' AND OlistMusteriUniqueID IS NOT NULL
    ORDER BY PostaKodu, MusteriID
)
INSERT INTO dbo.RotaDuraklari (RotaID, MusteriID, SiraNo)
SELECT R.RotaID, SM.MusteriID, ((SM.Rn - 1) % 12) + 1
FROM SiraliMusteri AS SM
JOIN #Temsilci AS T ON T.Sira = ((SM.Rn - 1) / 60) + 1
JOIN dbo.Rotalar AS R
  ON R.SatisTemsilciID = T.SatisTemsilciID
 AND R.HaftaninGunu = (((SM.Rn - 1) % 60) / 12) + 1;

PRINT N'Rotalar ve rota duraklari olusturuldu.';

/* ---------- 5) Ziyaretler: son 4 haftanin is gunleri ---------- */
CREATE TABLE #Gunler (Tarih DATE PRIMARY KEY, Gun TINYINT);

INSERT INTO #Gunler (Tarih, Gun)
SELECT D.Tarih, dbo.fn_HaftaGunu(D.Tarih)
FROM
(
    SELECT TOP 28 DATEADD(DAY, ROW_NUMBER() OVER (ORDER BY (SELECT NULL)) - 1, @Baslangic) AS Tarih
    FROM sys.all_objects
) AS D
WHERE dbo.fn_HaftaGunu(D.Tarih) <= 5;

-- Sonuc dagilimi (deterministik): %60 satis, %20 satis yok, %10 musteri yok, %10 kapali.
-- Satis planlanan ziyaretler once 'SatisYok' olarak eklenir; sp_SatisYap basarili
-- olursa sonucu 'SatisYapildi' yapar.
INSERT INTO dbo.Ziyaretler (SatisTemsilciID, MusteriID, RotaDurakID, ZiyaretTarihi, Sonuc, Notlar)
SELECT
    R.SatisTemsilciID,
    RD.MusteriID,
    RD.RotaDurakID,
    DATEADD(MINUTE, 30 * RD.SiraNo, DATEADD(HOUR, 9, CAST(G.Tarih AS DATETIME2(0)))),
    CASE
        WHEN X.Zar <= 7 THEN 'SatisYok'
        WHEN X.Zar = 8  THEN 'MusteriYok'
        ELSE 'Kapali'
    END,
    CASE
        WHEN X.Zar IN (6, 7) THEN N'Stogu yeterli, gelecek hafta tekrar ugranacak.'
        WHEN X.Zar = 8       THEN N'Yetkili kisi yoktu.'
        WHEN X.Zar = 9       THEN N'Is yeri kapaliydi.'
        ELSE NULL
    END
FROM #Gunler AS G
JOIN dbo.Rotalar AS R ON R.HaftaninGunu = G.Gun
JOIN dbo.RotaDuraklari AS RD ON RD.RotaID = R.RotaID
CROSS APPLY (SELECT ABS(CHECKSUM(RD.RotaDurakID, G.Tarih)) % 10 AS Zar) AS X;

PRINT N'Ziyaretler olusturuldu: ' + CAST(@@ROWCOUNT AS NVARCHAR(20));

/* ---------- 6) Saha satislari: her biri sp_SatisYap ile ---------- */
DECLARE @Kalemler dbo.SatisKalemiTipi;
DECLARE @ZiyaretID INT, @TemsilciKulID INT, @Toplam DECIMAL(12,2), @Tutar DECIMAL(10,2),
        @Tur VARCHAR(20), @OdemeZar INT, @SiparisID INT,
        @Basarili INT = 0, @Basarisiz INT = 0;

DECLARE SatisImleci CURSOR LOCAL FAST_FORWARD FOR
    SELECT Z.ZiyaretID, T.KullaniciID
    FROM dbo.Ziyaretler AS Z
    JOIN #Temsilci AS T ON T.SatisTemsilciID = Z.SatisTemsilciID
    WHERE ABS(CHECKSUM(Z.RotaDurakID, CAST(Z.ZiyaretTarihi AS DATE))) % 10 <= 5
    ORDER BY Z.ZiyaretTarihi, Z.ZiyaretID;

OPEN SatisImleci;
FETCH NEXT FROM SatisImleci INTO @ZiyaretID, @TemsilciKulID;

WHILE @@FETCH_STATUS = 0
BEGIN
    DELETE FROM @Kalemler;

    -- 1-3 farkli urun, her birinden 1-5 adet
    INSERT INTO @Kalemler (UrunID, Miktar)
    SELECT SU.UrunID, SUM(1 + ABS(CHECKSUM(@ZiyaretID, K.No, 13)) % 5)
    FROM (VALUES (1), (2), (3)) AS K (No)
    JOIN #StokluUrun AS SU ON SU.Sira = ABS(CHECKSUM(@ZiyaretID, K.No, 7)) % 60 + 1
    WHERE K.No <= 1 + ABS(CHECKSUM(@ZiyaretID, 1)) % 3
    GROUP BY SU.UrunID;

    SELECT @Toplam = SUM(K.Miktar * U.ListeFiyati)
    FROM @Kalemler AS K JOIN dbo.Urunler AS U ON U.UrunID = K.UrunID;

    -- Odeme: %70 tamami pesin, %20 yarisi pesin, %10 tamamen vadeli
    SET @OdemeZar = ABS(CHECKSUM(@ZiyaretID, 99)) % 10;
    SET @Tutar = CASE WHEN @OdemeZar <= 6 THEN @Toplam
                      WHEN @OdemeZar <= 8 THEN ROUND(@Toplam / 2, 2)
                      ELSE 0 END;
    SET @Tur = CASE WHEN @Tutar = 0 THEN NULL
                    WHEN @OdemeZar % 2 = 0 THEN 'Nakit'
                    ELSE 'KrediKarti' END;

    BEGIN TRY
        EXEC dbo.sp_SatisYap
            @ZiyaretID = @ZiyaretID, @Kalemler = @Kalemler,
            @TahsilatTutari = @Tutar, @TahsilatTuru = @Tur,
            @KullaniciID = @TemsilciKulID, @SiparisID = @SiparisID OUTPUT;
        SET @Basarili += 1;
    END TRY
    BEGIN CATCH
        -- Ornegin aracta stok bittiyse satis geri alinir; ziyaret 'SatisYok' kalir.
        UPDATE dbo.Ziyaretler
        SET Notlar = LEFT(N'Satis yapilamadi: ' + ERROR_MESSAGE(), 500)
        WHERE ZiyaretID = @ZiyaretID;
        SET @Basarisiz += 1;
    END CATCH;

    FETCH NEXT FROM SatisImleci INTO @ZiyaretID, @TemsilciKulID;
END;

CLOSE SatisImleci;
DEALLOCATE SatisImleci;

PRINT N'Saha satisi - basarili: ' + CAST(@Basarili AS NVARCHAR(10))
    + N', geri alinan (yetersiz stok vb.): ' + CAST(@Basarisiz AS NVARCHAR(10));

/* ---------- 7) Sonradan tahsilat: borcu olan musterilerin yaklasik yarisi havale ile oder ---------- */
DECLARE @MusteriID INT, @TemsilciID INT, @Borc DECIMAL(12,2), @TahsilatTarihi DATETIME2(0), @TahsilatID INT;

DECLARE TahsilatImleci CURSOR LOCAL FAST_FORWARD FOR
    SELECT S.MusteriID, MAX(S.SatisTemsilciID), DATEADD(DAY, 3, MAX(S.SiparisTarihi))
    FROM dbo.Siparisler AS S
    WHERE S.SiparisKaynagi = 'Saha'
      AND ABS(CHECKSUM(S.MusteriID, 5)) % 2 = 0
    GROUP BY S.MusteriID
    HAVING DATEADD(DAY, 3, MAX(S.SiparisTarihi)) < @Bugun;

OPEN TahsilatImleci;
FETCH NEXT FROM TahsilatImleci INTO @MusteriID, @TemsilciID, @TahsilatTarihi;

WHILE @@FETCH_STATUS = 0
BEGIN
    SET @Borc = dbo.fn_MusteriBakiye(@MusteriID);

    IF @Borc > 0
        EXEC dbo.sp_TahsilatYap
            @MusteriID = @MusteriID, @SatisTemsilciID = @TemsilciID, @Tutar = @Borc,
            @TahsilatTuru = 'Havale', @Aciklama = N'Vadeli satis odemesi (simule)',
            @TahsilatTarihi = @TahsilatTarihi, @TahsilatID = @TahsilatID OUTPUT;

    FETCH NEXT FROM TahsilatImleci INTO @MusteriID, @TemsilciID, @TahsilatTarihi;
END;

CLOSE TahsilatImleci;
DEALLOCATE TahsilatImleci;

PRINT N'Sonradan tahsilatlar olusturuldu.';

/* ---------- 8) Musteri talepleri: ziyaretlerin yaklasik 1/25'inde ---------- */
INSERT INTO dbo.MusteriTalepleri
    (MusteriID, SatisTemsilciID, ZiyaretID, TalepTuru, Aciklama, Durum,
     OlusturmaTarihi, GuncellemeTarihi, CozumTarihi)
SELECT
    Z.MusteriID,
    Z.SatisTemsilciID,
    Z.ZiyaretID,
    S.TalepTuru,
    S.Aciklama,
    D.Durum,
    Z.ZiyaretTarihi,
    CASE WHEN D.Durum <> 'Acik' THEN DATEADD(DAY, 2, Z.ZiyaretTarihi) END,
    CASE WHEN D.Durum IN ('Cozuldu', 'Reddedildi') THEN DATEADD(DAY, 2, Z.ZiyaretTarihi) END
FROM dbo.Ziyaretler AS Z
CROSS APPLY (SELECT ABS(CHECKSUM(Z.ZiyaretID, 3)) AS Zar) AS X
JOIN
(
    VALUES
        (0, 'UrunTalebi', N'Icecek cesitlerinin artirilmasini istiyor.'),
        (1, 'Sikayet',    N'Son teslimatta bir koli hasarliydi.'),
        (2, 'Istek',      N'Ziyaret saatinin ogleden sonraya alinmasini istiyor.'),
        (3, 'Oneri',      N'Kampanyali urunlerin onceden bildirilmesini oneriyor.'),
        (4, 'UrunTalebi', N'Daha kucuk paket boylarini sormak istiyor.'),
        (5, 'Sikayet',    N'Fiyatlarin rakiplere gore yuksek oldugunu belirtti.'),
        (6, 'Istek',      N'Vadeli odeme suresinin uzatilmasini talep ediyor.'),
        (7, 'Oneri',      N'Raf duzeni icin destek istiyor.')
) AS S (No, TalepTuru, Aciklama) ON S.No = X.Zar % 8
CROSS APPLY
(
    SELECT CASE
               WHEN Z.ZiyaretTarihi >= DATEADD(DAY, -5, @Bugun) THEN 'Acik'
               WHEN X.Zar % 5 = 0 THEN 'Reddedildi'
               WHEN X.Zar % 5 = 1 THEN 'Inceleniyor'
               ELSE 'Cozuldu'
           END AS Durum
) AS D
WHERE X.Zar % 25 = 0;

PRINT N'Musteri talepleri olusturuldu: ' + CAST(@@ROWCOUNT AS NVARCHAR(20));
GO

IF OBJECT_ID(N'tempdb..#Temsilci') IS NOT NULL DROP TABLE #Temsilci;
IF OBJECT_ID(N'tempdb..#StokluUrun') IS NOT NULL DROP TABLE #StokluUrun;
IF OBJECT_ID(N'tempdb..#Gunler') IS NOT NULL DROP TABLE #Gunler;
GO

/* ====================================================================
   Kontrol
==================================================================== */
SELECT N'Kullanicilar' AS Tablo, COUNT(*) AS Kayit FROM dbo.Kullanicilar
UNION ALL SELECT N'SatisTemsilcileri', COUNT(*) FROM dbo.SatisTemsilcileri
UNION ALL SELECT N'Araclar',           COUNT(*) FROM dbo.Araclar
UNION ALL SELECT N'Stoklar',           COUNT(*) FROM dbo.Stoklar
UNION ALL SELECT N'StokHareketleri',   COUNT(*) FROM dbo.StokHareketleri
UNION ALL SELECT N'Rotalar',           COUNT(*) FROM dbo.Rotalar
UNION ALL SELECT N'RotaDuraklari',     COUNT(*) FROM dbo.RotaDuraklari
UNION ALL SELECT N'Ziyaretler',        COUNT(*) FROM dbo.Ziyaretler
UNION ALL SELECT N'Saha siparisleri',  COUNT(*) FROM dbo.Siparisler WHERE SiparisKaynagi = 'Saha'
UNION ALL SELECT N'Tahsilatlar',       COUNT(*) FROM dbo.Tahsilatlar
UNION ALL SELECT N'MusteriTalepleri',  COUNT(*) FROM dbo.MusteriTalepleri;

-- Stok tutarliligi: her depo/arac stogu, hareketlerinin toplamina esit olmali (bos donmeli)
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
GO
