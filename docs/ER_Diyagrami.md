# ER Diyagramı

Veritabanı `SicakSatisDB` iki şemadan oluşur:

- **`dbo`**: uygulamanın kullandığı 18 ilişkisel tablo
- **`Staging`**: Olist CSV dosyalarının ham kopyaları (6 tablo, ilişki yok)

Diyagramlar GitHub'da otomatik olarak çizilir (Mermaid).

## 1. Genel görünüm

```mermaid
erDiagram
    Kullanicilar ||--o| SatisTemsilcileri : "KullaniciID"
    SatisTemsilcileri ||--o| Araclar : "SatisTemsilciID"
    Depolar ||--o{ Araclar : "BagliDepoID"
    SatisTemsilcileri ||--o{ Rotalar : "SatisTemsilciID"
    Rotalar ||--|{ RotaDuraklari : "RotaID"
    Musteriler ||--o{ RotaDuraklari : "MusteriID"
    SatisTemsilcileri ||--o{ Ziyaretler : "SatisTemsilciID"
    Musteriler ||--o{ Ziyaretler : "MusteriID"
    RotaDuraklari ||--o{ Ziyaretler : "RotaDurakID"

    Musteriler ||--o{ OlistMusteriKayitlari : "MusteriID"
    Musteriler ||--o{ Siparisler : "MusteriID"
    OlistMusteriKayitlari ||--o{ Siparisler : "OlistMusteriID"
    SatisTemsilcileri ||--o{ Siparisler : "SatisTemsilciID"
    Ziyaretler ||--o| Siparisler : "ZiyaretID"
    Siparisler ||--|{ SiparisDetaylari : "SiparisID"
    Urunler ||--o{ SiparisDetaylari : "UrunID"
    Kategoriler ||--o{ Urunler : "KategoriID"
    Siparisler ||--o{ Odemeler : "SiparisID"

    Urunler ||--o{ Stoklar : "UrunID"
    Depolar ||--o{ Stoklar : "DepoID"
    Araclar ||--o{ Stoklar : "AracID"
    Urunler ||--o{ StokHareketleri : "UrunID"
    Depolar ||--o{ StokHareketleri : "DepoID"
    Araclar ||--o{ StokHareketleri : "AracID"
    Siparisler ||--o{ StokHareketleri : "SiparisID"
    Kullanicilar ||--o{ StokHareketleri : "KullaniciID"

    Musteriler ||--o{ Tahsilatlar : "MusteriID"
    SatisTemsilcileri ||--o{ Tahsilatlar : "SatisTemsilciID"
    Siparisler ||--o{ Tahsilatlar : "SiparisID"
    Ziyaretler ||--o{ Tahsilatlar : "ZiyaretID"

    Musteriler ||--o{ MusteriTalepleri : "MusteriID"
    SatisTemsilcileri ||--o{ MusteriTalepleri : "SatisTemsilciID"
    Ziyaretler ||--o{ MusteriTalepleri : "ZiyaretID"
```

## 2. Satış ve ürün tabloları

```mermaid
erDiagram
    Musteriler {
        int MusteriID PK
        varchar OlistMusteriUniqueID UK "filtreli UNIQUE"
        nvarchar AdSoyad "simule"
        varchar Telefon "simule"
        nvarchar Sehir
        nvarchar Mahalle
        nvarchar Eyalet
        varchar PostaKodu
        bit AktifMi
    }
    OlistMusteriKayitlari {
        varchar OlistMusteriID PK
        int MusteriID FK
        nvarchar Sehir
        nvarchar Eyalet
        varchar PostaKodu
    }
    Siparisler {
        int SiparisID PK
        varchar OlistSiparisID UK "Saha siparisinde bos"
        int MusteriID FK
        varchar OlistMusteriID FK
        varchar SiparisKaynagi "Olist veya Saha"
        int SatisTemsilciID FK
        int ZiyaretID FK
        varchar SiparisDurumu
        datetime2 SiparisTarihi
        datetime2 TeslimTarihi
    }
    SiparisDetaylari {
        int SiparisDetayID PK
        int SiparisID FK
        int SiparisKalemNo
        int UrunID FK
        int Miktar
        decimal BirimFiyat
        decimal KargoUcreti
    }
    Urunler {
        int UrunID PK
        varchar OlistUrunID UK
        int KategoriID FK
        nvarchar UrunAdi
        decimal ListeFiyati
        varchar ResimDosyasi
        nvarchar ResimKaynagi "sahibi ve lisansi"
        int AgirlikGram
    }
    Kategoriler {
        int KategoriID PK
        nvarchar KategoriAdi UK
        nvarchar KategoriAdiIngilizce
    }
    Odemeler {
        int OdemeID PK
        int SiparisID FK
        int OdemeSiraNo
        varchar OdemeTuru
        int TaksitSayisi
        decimal OdemeTutari
    }

    Musteriler ||--o{ OlistMusteriKayitlari : ""
    Musteriler ||--o{ Siparisler : ""
    Siparisler ||--|{ SiparisDetaylari : ""
    Urunler ||--o{ SiparisDetaylari : ""
    Kategoriler ||--o{ Urunler : ""
    Siparisler ||--o{ Odemeler : ""
```

## 3. Saha satışı tabloları

```mermaid
erDiagram
    Kullanicilar {
        int KullaniciID PK
        varchar KullaniciAdi UK
        varbinary SifreHash "SHA2_256"
        varbinary SifreTuzu
        nvarchar AdSoyad
        varchar Rol "Yonetici / SatisTemsilcisi"
        nvarchar Eposta
        datetime2 SonGirisTarihi
    }
    SatisTemsilcileri {
        int SatisTemsilciID PK
        int KullaniciID FK, UK
        varchar Telefon
        nvarchar Bolge
        decimal AylikHedef
    }
    Araclar {
        int AracID PK
        varchar Plaka UK
        int SatisTemsilciID FK "filtreli UNIQUE"
        int BagliDepoID FK
        nvarchar Marka
        nvarchar Model
        smallint ModelYili
    }
    Depolar {
        int DepoID PK
        nvarchar DepoAdi UK
    }
    Stoklar {
        int StokID PK
        int UrunID FK
        int DepoID FK "ya depo"
        int AracID FK "ya arac"
        int Miktar "CHECK >= 0"
    }
    StokHareketleri {
        int StokHareketID PK
        int UrunID FK
        int DepoID FK
        int AracID FK
        int Miktar "+ giris / - cikis"
        varchar HareketTuru
        int SiparisID FK
    }
    Rotalar {
        int RotaID PK
        int SatisTemsilciID FK
        tinyint HaftaninGunu "1 = Pazartesi"
    }
    RotaDuraklari {
        int RotaDurakID PK
        int RotaID FK
        int MusteriID FK
        int SiraNo
    }
    Ziyaretler {
        int ZiyaretID PK
        int SatisTemsilciID FK
        int MusteriID FK
        int RotaDurakID FK
        datetime2 ZiyaretTarihi
        varchar Sonuc
    }
    Tahsilatlar {
        int TahsilatID PK
        int MusteriID FK
        int SatisTemsilciID FK
        int SiparisID FK
        decimal Tutar
        varchar TahsilatTuru
    }
    MusteriTalepleri {
        int TalepID PK
        int MusteriID FK
        varchar TalepTuru
        varchar Durum
        datetime2 CozumTarihi "trigger doldurur"
        nvarchar YoneticiNotu
    }

    Kullanicilar ||--o| SatisTemsilcileri : ""
    SatisTemsilcileri ||--o| Araclar : ""
    Depolar ||--o{ Araclar : ""
    Depolar ||--o{ Stoklar : ""
    Araclar ||--o{ Stoklar : ""
    StokHareketleri }o--|| Stoklar : "trigger ile yansitilir"
    SatisTemsilcileri ||--o{ Rotalar : ""
    Rotalar ||--|{ RotaDuraklari : ""
    RotaDuraklari ||--o{ Ziyaretler : ""
    Ziyaretler ||--o{ Tahsilatlar : ""
    Ziyaretler ||--o{ MusteriTalepleri : ""
```

> `StokHareketleri` ile `Stoklar` arasında yabancı anahtar yoktur. Bağlantı `trg_StokHareketleri_StokGuncelle` trigger'ı ile kurulur. Diyagramda bu ilişki açıklama amacıyla gösterilmiştir.

## 4. İlişkilerin açıklaması

| İlişki | Tür | Açıklama |
|---|---|---|
| Musteriler – OlistMusteriKayitlari | 1:N | Olist her siparişe ayrı `customer_id` verir; aynı gerçek müşterinin birden fazla kaydı olabilir. |
| Musteriler – Siparisler | 1:N | Bir müşteri birçok sipariş verir. |
| Siparisler – SiparisDetaylari | 1:N | Bir siparişte birçok ürün kalemi bulunur. |
| Urunler – SiparisDetaylari | 1:N | Bir ürün birçok siparişte yer alır. Siparisler–Urunler arasındaki N:M ilişkiyi bu ara tablo çözer. |
| Kategoriler – Urunler | 1:N | Kategorisi bilinmeyen ürünlerde `KategoriID` boş olabilir. |
| Kullanicilar – SatisTemsilcileri | 1:0..1 | Her temsilci bir kullanıcıdır; yöneticinin temsilci kaydı yoktur. |
| SatisTemsilcileri – Araclar | 1:0..1 | Bir temsilciye en fazla bir araç atanır (filtreli UNIQUE indeks). |
| SatisTemsilcileri – Rotalar | 1:N | Temsilci başına haftanın her günü için en fazla bir rota (UNIQUE). |
| Rotalar – RotaDuraklari – Musteriler | N:M | Bir rotada birçok müşteri, bir müşteri birçok rotada olabilir. |
| Ziyaretler – Siparisler | 1:0..1 | Satışlı ziyarette tam bir sipariş oluşur (`sp_SatisYap` kontrol eder). |
| Depolar / Araclar – Stoklar | 1:N | Her stok satırı ya bir depoya ya bir araca aittir (CHECK). |
