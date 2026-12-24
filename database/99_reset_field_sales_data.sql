-- Proje: Sicak Satis Sistemi
-- Dosya: 99_reset_field_sales_data.sql
-- Aciklama: 11 numarali dosyanin urettigi SIMULE saha verisini siler.
--           Olist'ten gelen gercek veriye (musteriler, urunler, Olist siparisleri,
--           odemeler) DOKUNMAZ. Ardindan 11 numarali dosya tekrar calistirilabilir.
--           Tum silme islemi tek transaction'dir.
--
-- DIKKAT: Uygulamadan girilen saha satislari, tahsilatlar ve talepler de silinir.

USE SicakSatisDB;
GO

SET XACT_ABORT ON;
GO

BEGIN TRY
    BEGIN TRANSACTION;

    -- Silme sirasi yabanci anahtarlara gore: once bagimli tablolar
    DELETE FROM dbo.MusteriTalepleri;
    DELETE FROM dbo.Tahsilatlar;
    DELETE FROM dbo.StokHareketleri;
    DELETE FROM dbo.Stoklar;

    DELETE SD
    FROM dbo.SiparisDetaylari AS SD
    JOIN dbo.Siparisler AS S ON S.SiparisID = SD.SiparisID
    WHERE S.SiparisKaynagi = 'Saha';

    DELETE FROM dbo.Siparisler WHERE SiparisKaynagi = 'Saha';

    DELETE FROM dbo.Ziyaretler;
    DELETE FROM dbo.RotaDuraklari;
    DELETE FROM dbo.Rotalar;
    DELETE FROM dbo.Araclar;
    DELETE FROM dbo.SatisTemsilcileri;
    DELETE FROM dbo.Kullanicilar;
    DELETE FROM dbo.Depolar;

    COMMIT TRANSACTION;
    PRINT N'Simule saha verisi silindi.';
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    PRINT N'HATA: ' + ERROR_MESSAGE() + N' Hicbir sey silinmedi.';
    THROW;
END CATCH;
GO

-- Kimlik (IDENTITY) sayaclarini sifirla: yeni kayitlar yine 1'den baslasin.
-- Yalnizca daha once kullanilmis sayaclar sifirlanir (hic kayit gormemis tabloda
-- RESEED 0, ilk kaydin 0 numarasini almasina yol acardi).
DECLARE @Sql NVARCHAR(MAX) = N'';

SELECT @Sql += N'DBCC CHECKIDENT (''dbo.' + OBJECT_NAME(ic.object_id)
             + N''', RESEED, 0) WITH NO_INFOMSGS;'
FROM sys.identity_columns AS ic
WHERE ic.object_id IN
(
    OBJECT_ID(N'dbo.MusteriTalepleri'), OBJECT_ID(N'dbo.Tahsilatlar'),
    OBJECT_ID(N'dbo.StokHareketleri'),  OBJECT_ID(N'dbo.Stoklar'),
    OBJECT_ID(N'dbo.Ziyaretler'),       OBJECT_ID(N'dbo.RotaDuraklari'),
    OBJECT_ID(N'dbo.Rotalar'),          OBJECT_ID(N'dbo.Araclar'),
    OBJECT_ID(N'dbo.SatisTemsilcileri'), OBJECT_ID(N'dbo.Kullanicilar'),
    OBJECT_ID(N'dbo.Depolar')
)
  AND ic.last_value IS NOT NULL;

EXEC sys.sp_executesql @Sql;
GO
