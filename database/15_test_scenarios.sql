-- Proje: Sicak Satis Sistemi
-- Dosya: 15_test_scenarios.sql
-- Aciklama: Is kurallarinin ve transaction'larin dogru calistigini gosteren
--           test senaryolari. Her senaryo "GECTI" veya "KALDI" yazar.
--           Dosya sonunda veritabani calistirilmadan onceki haliyle ayni kalir:
--           basarili satis senaryosu ROLLBACK ile geri alinir, test icin acilan
--           ziyaret en sonda silinir.
--
-- Onkosul: 11 numarali dosya ile saha test verisi uretilmis olmali.
-- Sonuclari SSMS'te "Messages" sekmesinde okuyun.

USE SicakSatisDB;
GO

SET NOCOUNT ON;
SET XACT_ABORT OFF;   -- senaryolar hatalari kendisi yakalar
GO

DECLARE @Temsilci INT, @Arac INT, @Musteri INT, @Durak INT, @Urun INT, @AracStok INT,
        @Ziyaret INT, @Siparis INT, @Tahsilat INT, @Talep INT, @Kul INT,
        @Once INT, @Sonra INT, @Hata NVARCHAR(4000);
DECLARE @Kalem dbo.SatisKalemiTipi;

-- Test verisi: ilk temsilci, aracindaki stogu en fazla urun ve rotasindaki ilk musteri
SELECT TOP 1 @Temsilci = ST.SatisTemsilciID, @Arac = A.AracID, @Kul = ST.KullaniciID
FROM dbo.SatisTemsilcileri AS ST
JOIN dbo.Araclar AS A ON A.SatisTemsilciID = ST.SatisTemsilciID
ORDER BY ST.SatisTemsilciID;

SELECT TOP 1 @Urun = UrunID, @AracStok = Miktar
FROM dbo.Stoklar WHERE AracID = @Arac AND Miktar > 0
ORDER BY Miktar DESC, UrunID;

SELECT TOP 1 @Musteri = RD.MusteriID, @Durak = RD.RotaDurakID
FROM dbo.RotaDuraklari AS RD
JOIN dbo.Rotalar AS R ON R.RotaID = RD.RotaID
WHERE R.SatisTemsilciID = @Temsilci
ORDER BY R.HaftaninGunu, RD.SiraNo;

IF @Temsilci IS NULL OR @Urun IS NULL OR @Musteri IS NULL
BEGIN
    PRINT N'Test verisi bulunamadi. Once 11_load_field_sales_test_data.sql calistirin.';
    RETURN;
END;

PRINT CONCAT(N'Test temsilcisi: ', @Temsilci, N' | arac: ', @Arac, N' | musteri: ', @Musteri,
             N' | urun: ', @Urun, N' (aracta ', @AracStok, N' adet)');
PRINT N'';

EXEC dbo.sp_ZiyaretKaydet @SatisTemsilciID = @Temsilci, @MusteriID = @Musteri,
     @Sonuc = 'SatisYok', @Notlar = N'TEST ZIYARETI - 15_test_scenarios.sql',
     @RotaDurakID = @Durak, @ZiyaretID = @Ziyaret OUTPUT;

/* ---------- Senaryo 1: aractaki stoktan fazla satis ---------- */
PRINT N'Senaryo 1: Aractaki stoktan fazla urun satilmaya calisiliyor.';
SET @Once = (SELECT COUNT(*) FROM dbo.Siparisler);
DELETE FROM @Kalem;
INSERT INTO @Kalem (UrunID, Miktar) VALUES (@Urun, @AracStok + 1);

BEGIN TRY
    EXEC dbo.sp_SatisYap @ZiyaretID = @Ziyaret, @Kalemler = @Kalem, @SiparisID = @Siparis OUTPUT;
    PRINT N'  KALDI: satis yapildi, hata bekleniyordu.';
END TRY
BEGIN CATCH
    SET @Sonra = (SELECT COUNT(*) FROM dbo.Siparisler);
    IF ERROR_NUMBER() = 50001 AND @Once = @Sonra
        PRINT N'  GECTI: ' + ERROR_MESSAGE() + N' | Siparis olusmadi (transaction geri alindi).';
    ELSE
        PRINT N'  KALDI: ' + ERROR_MESSAGE();
END CATCH;

/* ---------- Senaryo 2: urun miktari sifir ---------- */
PRINT N'Senaryo 2: Sifir adetlik satis kalemi.';
BEGIN TRY
    DELETE FROM @Kalem;
    INSERT INTO @Kalem (UrunID, Miktar) VALUES (@Urun, 0);
    PRINT N'  KALDI: sifir adet kabul edildi.';
END TRY
BEGIN CATCH
    PRINT N'  GECTI: CHECK kisiti reddetti. (' + ERROR_MESSAGE() + N')';
END CATCH;

/* ---------- Senaryo 3: pesin tahsilat satis tutarindan buyuk ---------- */
PRINT N'Senaryo 3: Pesin tahsilat, satis tutarindan buyuk.';
DELETE FROM @Kalem;
INSERT INTO @Kalem (UrunID, Miktar) VALUES (@Urun, 1);
BEGIN TRY
    EXEC dbo.sp_SatisYap @ZiyaretID = @Ziyaret, @Kalemler = @Kalem,
         @TahsilatTutari = 999999, @TahsilatTuru = 'Nakit', @SiparisID = @Siparis OUTPUT;
    PRINT N'  KALDI: fazla tahsilat kabul edildi.';
END TRY
BEGIN CATCH
    IF ERROR_NUMBER() = 50015 PRINT N'  GECTI: ' + ERROR_MESSAGE();
    ELSE PRINT N'  KALDI: ' + ERROR_MESSAGE();
END CATCH;

/* ---------- Senaryo 4: basarili satis (sonunda geri alinir) ---------- */
PRINT N'Senaryo 4: Basarili satis - stok, siparis, ziyaret ve tahsilat birlikte guncelleniyor.';
DECLARE @StokOnce INT = (SELECT Miktar FROM dbo.Stoklar WHERE AracID = @Arac AND UrunID = @Urun);
DECLARE @Fiyat DECIMAL(10,2) = (SELECT ListeFiyati FROM dbo.Urunler WHERE UrunID = @Urun);
DELETE FROM @Kalem;
INSERT INTO @Kalem (UrunID, Miktar) VALUES (@Urun, 2);

BEGIN TRANSACTION;
BEGIN TRY
    EXEC dbo.sp_SatisYap @ZiyaretID = @Ziyaret, @Kalemler = @Kalem,
         @TahsilatTutari = @Fiyat, @TahsilatTuru = 'Nakit', @KullaniciID = @Kul,
         @SiparisID = @Siparis OUTPUT;

    DECLARE @StokSonra INT = (SELECT Miktar FROM dbo.Stoklar WHERE AracID = @Arac AND UrunID = @Urun);
    DECLARE @ZiyaretSonuc VARCHAR(20) = (SELECT Sonuc FROM dbo.Ziyaretler WHERE ZiyaretID = @Ziyaret);
    DECLARE @SiparisTutar DECIMAL(12,2) = (SELECT UrunToplami FROM dbo.vw_SiparisOzeti WHERE SiparisID = @Siparis);
    DECLARE @PesinTahsilat DECIMAL(12,2) = (SELECT SUM(Tutar) FROM dbo.Tahsilatlar WHERE SiparisID = @Siparis);

    IF @StokSonra = @StokOnce - 2 AND @ZiyaretSonuc = 'SatisYapildi'
       AND @SiparisTutar = 2 * @Fiyat AND @PesinTahsilat = @Fiyat
        PRINT CONCAT(N'  GECTI: stok ', @StokOnce, N' -> ', @StokSonra, N', siparis tutari ', @SiparisTutar,
                     N', pesin ', @PesinTahsilat, N', kalan borca ', @SiparisTutar - @PesinTahsilat, N' eklendi.');
    ELSE
        PRINT N'  KALDI: degerler beklenenle uyusmuyor.';

    /* ---------- Senaryo 5: ayni ziyarete ikinci satis ---------- */
    PRINT N'Senaryo 5: Ayni ziyarete ikinci kez satis.';
    BEGIN TRY
        EXEC dbo.sp_SatisYap @ZiyaretID = @Ziyaret, @Kalemler = @Kalem, @SiparisID = @Siparis OUTPUT;
        PRINT N'  KALDI: ikinci satis kabul edildi.';
    END TRY
    BEGIN CATCH
        IF ERROR_NUMBER() = 50011 PRINT N'  GECTI: ' + ERROR_MESSAGE();
        ELSE PRINT N'  KALDI: ' + ERROR_MESSAGE();
    END CATCH;
END TRY
BEGIN CATCH
    SET @Hata = ERROR_MESSAGE();
    PRINT N'  KALDI: ' + @Hata;
END CATCH;

IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
PRINT N'  (Senaryo 4-5 geri alindi; stok tekrar '
    + CAST((SELECT Miktar FROM dbo.Stoklar WHERE AracID = @Arac AND UrunID = @Urun) AS NVARCHAR(10)) + N')';

/* ---------- Senaryo 6: borctan fazla tahsilat ---------- */
PRINT N'Senaryo 6: Musterinin borcundan fazla tahsilat.';
BEGIN TRY
    DECLARE @Borc DECIMAL(12,2) = dbo.fn_MusteriBakiye(@Musteri);
    DECLARE @FazlaTutar DECIMAL(10,2) = @Borc + 100;
    EXEC dbo.sp_TahsilatYap @MusteriID = @Musteri, @SatisTemsilciID = @Temsilci,
         @Tutar = @FazlaTutar, @TahsilatTuru = 'Nakit', @TahsilatID = @Tahsilat OUTPUT;
    PRINT N'  KALDI: fazla tahsilat kabul edildi.';
END TRY
BEGIN CATCH
    IF ERROR_NUMBER() = 50021 PRINT N'  GECTI: ' + ERROR_MESSAGE();
    ELSE PRINT N'  KALDI: ' + ERROR_MESSAGE();
END CATCH;

/* ---------- Senaryo 7: depoda olmayan miktari araca yukleme ---------- */
PRINT N'Senaryo 7: Depodaki stoktan fazlasini araca yukleme.';
SET @Once = (SELECT COUNT(*) FROM dbo.StokHareketleri);
BEGIN TRY
    EXEC dbo.sp_AracaStokYukle @AracID = @Arac, @UrunID = @Urun, @Miktar = 1000000;
    PRINT N'  KALDI: yukleme yapildi.';
END TRY
BEGIN CATCH
    SET @Sonra = (SELECT COUNT(*) FROM dbo.StokHareketleri);
    IF ERROR_NUMBER() = 50001 AND @Once = @Sonra
        PRINT N'  GECTI: ' + ERROR_MESSAGE() + N' | Iki hareketin ikisi de kaydedilmedi.';
    ELSE PRINT N'  KALDI: ' + ERROR_MESSAGE();
END CATCH;

/* ---------- Senaryo 8: stok hem depoya hem araca ait olamaz ---------- */
PRINT N'Senaryo 8: Hem depo hem arac belirtilen stok hareketi.';
BEGIN TRY
    INSERT INTO dbo.StokHareketleri (UrunID, DepoID, AracID, Miktar, HareketTuru)
    VALUES (@Urun, (SELECT BagliDepoID FROM dbo.Araclar WHERE AracID = @Arac), @Arac, 5, 'SayimDuzeltme');
    PRINT N'  KALDI: kayit eklendi.';
END TRY
BEGIN CATCH
    PRINT N'  GECTI: CHECK kisiti reddetti.';
END CATCH;

/* ---------- Senaryo 9: gecersiz rol ---------- */
PRINT N'Senaryo 9: Tanimsiz kullanici rolu.';
BEGIN TRY
    DECLARE @YeniKul INT;
    EXEC dbo.sp_KullaniciEkle @KullaniciAdi = 'test_kullanici', @Sifre = N'Test12345',
         @AdSoyad = N'Test', @Rol = 'Patron', @KullaniciID = @YeniKul OUTPUT;
    PRINT N'  KALDI: kullanici eklendi.';
    DELETE FROM dbo.Kullanicilar WHERE KullaniciID = @YeniKul;
END TRY
BEGIN CATCH
    PRINT N'  GECTI: CHECK kisiti reddetti.';
END CATCH;

/* ---------- Senaryo 10: giris kontrolu ---------- */
PRINT N'Senaryo 10: Dogru ve yanlis sifreyle giris.';
DECLARE @Giris TABLE (KullaniciID INT, KullaniciAdi VARCHAR(50), AdSoyad NVARCHAR(100),
                      Rol VARCHAR(20), SatisTemsilciID INT);
INSERT INTO @Giris EXEC dbo.sp_KullaniciGiris @KullaniciAdi = 'temsilci1', @Sifre = N'Demo123!';
SET @Once = (SELECT COUNT(*) FROM @Giris);
DELETE FROM @Giris;
INSERT INTO @Giris EXEC dbo.sp_KullaniciGiris @KullaniciAdi = 'temsilci1', @Sifre = N'yanlis';
SET @Sonra = (SELECT COUNT(*) FROM @Giris);
IF @Once = 1 AND @Sonra = 0
    PRINT N'  GECTI: dogru sifre kabul edildi, yanlis sifre reddedildi.';
ELSE
    PRINT N'  KALDI: dogru sifre sonucu ' + CAST(@Once AS NVARCHAR(5)) + N', yanlis sifre sonucu ' + CAST(@Sonra AS NVARCHAR(5));

/* ---------- Senaryo 11: talep trigger'i ---------- */
PRINT N'Senaryo 11: Talep cozulunce cozum tarihi trigger ile yaziliyor.';
BEGIN TRANSACTION;
    EXEC dbo.sp_TalepOlustur @MusteriID = @Musteri, @TalepTuru = 'Istek',
         @Aciklama = N'TEST TALEBI', @SatisTemsilciID = @Temsilci, @TalepID = @Talep OUTPUT;
    EXEC dbo.sp_TalepDurumGuncelle @TalepID = @Talep, @Durum = 'Cozuldu';
    IF EXISTS (SELECT 1 FROM dbo.MusteriTalepleri
               WHERE TalepID = @Talep AND CozumTarihi IS NOT NULL AND GuncellemeTarihi IS NOT NULL)
        PRINT N'  GECTI: GuncellemeTarihi ve CozumTarihi otomatik dolduruldu.';
    ELSE
        PRINT N'  KALDI: tarihler doldurulmadi.';
ROLLBACK TRANSACTION;

/* ---------- Temizlik ---------- */
DELETE FROM dbo.Ziyaretler WHERE ZiyaretID = @Ziyaret;
PRINT N'';
PRINT N'Test ziyareti silindi. Veritabani testten onceki haline dondu.';
GO
