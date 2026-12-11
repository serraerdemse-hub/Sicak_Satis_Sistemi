# Sıcak Satış Sistemi

Bu proje, sıcak satış süreçlerinin yönetilmesi ve takip edilmesi amacıyla kurulmuştur. Projede müşteriler, satış temsilcileri, ürünler, stok bilgileri, siparişler, satış işlemleri, ödeme bilgileri, tahsilatlar, ziyaret kayıtları, satış rotaları ve kullanıcı istek ve ihtiyaçlarına yönelik bilgiler takip edilecektir. Sistem, sıcak satış ekiplerinin saha çalışmalarını daha düzenli, hızlı ve verimli bir şekilde yönetebilmesini sağlamak amacıyla geliştirilecek ve bir uygulama arayüzü üzerinden kullanılabilir hâle getirilecektir.

**Teknolojiler:** Microsoft SQL Server, SQL Server Management Studio (SSMS)

## Proje durumu

- [x] Veritabanı ve ilk tablolar
- [x] Gerçek veri setinin Staging tablolarına aktarılması (BULK INSERT)
- [x] Veri analizi ve temizleme
- [x] Müşteri, ürün, kategori, sipariş, sipariş detayı ve ödeme tabloları (PK, FK, CHECK, UNIQUE)
- [x] Raporlama view'ları ve örnek raporlar
- [ ] Satış temsilcileri, rotalar, ziyaretler, depo/araç stokları, tahsilatlar, müşteri talepleri
- [ ] Stored procedure, trigger ve transaction senaryoları
- [ ] Uygulama arayüzü

## Veri seti

Projede gerçek ticari veriler için **Olist Brazilian E-Commerce Public Dataset** kullanılmaktadır:
<https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce>

- Kaynak: Olist, Kaggle üzerinden. Lisans: [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)
- 2016–2018 dönemine ait yaklaşık 100 bin anonimleştirilmiş sipariş.
- CSV dosyaları bu repoda **bulunmaz**. Kurulum için Kaggle'dan indirilmelidir.

**Veri setinin sınırları:** Olist bir e-ticaret veri setidir. Müşteri, ürün, sipariş ve ödeme bilgileri gerçektir; ancak satış temsilcisi, saha ziyareti, rota ve araç stoku bilgisi içermez. Olist'teki satıcılar (seller) satış temsilcisi olarak kullanılmamaktadır. Sıcak satışa özgü bu modüller ileride açıkça belirtilmiş test verileriyle doldurulacaktır. Ayrıca Olist ürün adı vermez (yalnızca ad uzunluğu) ve müşteri kayıtlarında mahalle bilgisi yoktur.

## Veritabanı yapısı

```mermaid
erDiagram
    Musteriler ||--o{ OlistMusteriKayitlari : "MusteriID"
    Musteriler ||--o{ Siparisler : "MusteriID"
    OlistMusteriKayitlari ||--o{ Siparisler : "OlistMusteriID"
    Siparisler ||--|{ SiparisDetaylari : "SiparisID"
    Siparisler ||--o{ Odemeler : "SiparisID"
    Urunler ||--o{ SiparisDetaylari : "UrunID"
    Kategoriler ||--o{ Urunler : "KategoriID"
```

| Tablo | Açıklama |
|---|---|
| `dbo.Musteriler` | Tekil müşteriler (Olist `customer_unique_id`) |
| `dbo.OlistMusteriKayitlari` | Olist'in sipariş başına verdiği `customer_id` kayıtları ve bağlı oldukları müşteri |
| `dbo.Kategoriler` | Ürün kategorileri (orijinal ad ve İngilizce karşılığı) |
| `dbo.Urunler` | Ürünler ve fiziksel ölçüleri |
| `dbo.Siparisler` | Siparişler, durumları ve tarihleri |
| `dbo.SiparisDetaylari` | Sipariş kalemleri: ürün, fiyat, kargo ücreti |
| `dbo.Odemeler` | Sipariş ödemeleri: tür, taksit, tutar |
| `Staging.*` | CSV dosyalarının ham, değiştirilmemiş kopyaları |
| `dbo.vw_SiparisOzeti`, `dbo.vw_SatisDetay` | Raporlama view'ları |

**İsimlendirme:** Tablo ve sütun adları Türkçedir ancak Türkçe karakter içermez (`Musteriler`). Birincil anahtarlar `TabloAdiID`, kısıtlar `PK_`, `FK_`, `UQ_`, `CK_`, `DF_` ön ekleriyle adlandırılır. Staging tablolarında Olist'in orijinal İngilizce sütun adları korunur.

## Kurulum

1. SQL Server ve SSMS'i kurun.
2. Olist veri setini Kaggle'dan indirip ZIP'i bir klasöre çıkarın (öneri: `C:\OlistVeri\`).
3. `database` klasöründeki dosyaları SSMS'de **sırayla** açıp çalıştırın:

| Sıra | Dosya | Ne yapar? |
|---|---|---|
| 1 | `01_create_database.sql` | `SicakSatisDB` veritabanını oluşturur |
| 2 | `02_create_tables.sql` | Ana tabloları, ilişkileri ve kısıtları oluşturur |
| 3 | `03_create_staging_tables.sql` | Ham veri (Staging) tablolarını oluşturur |
| 4 | `04_update_existing_database.sql` | Eski sürümle kurulmuş veritabanını günceller (yeni kurulumda değişiklik yapmaz) |
| 5 | `05_import_csv_files.sql` | CSV dosyalarını aktarır. **Önce dosyadaki `@Klasor` yolunu kendi klasörünüzle değiştirin.** |
| 6 | `06_data_analysis.sql` | Ham veriyi inceler (yalnızca SELECT) |
| 7 | `07_load_customers.sql` | Müşterileri ana tablolara aktarır |
| 8 | `08_load_products_and_orders.sql` | Kategori, ürün, sipariş, sipariş detayı ve ödemeleri aktarır |
| 9 | `09_create_views.sql` | Raporlama view'larını oluşturur |
| 10 | `10_checks_and_reports.sql` | Veri bütünlüğü kontrolleri ve örnek raporlar |

Tüm dosyalar tekrar çalıştırılabilir: var olan tablolar yeniden oluşturulmaz, aktarılmış kayıtlar ikinci kez eklenmez. Veri aktarımları transaction içinde yapılır; bir hata olursa o adımdaki değişikliklerin hepsi geri alınır.

### Beklenen kayıt sayıları (standart Olist veri seti)

| Tablo | Kayıt |
|---|---|
| Musteriler | 96.096 |
| OlistMusteriKayitlari | 99.441 |
| Kategoriler | 73 |
| Urunler | 32.951 |
| Siparisler | 99.441 |
| SiparisDetaylari | 112.650 |
| Odemeler | 103.886 |

## Klasör yapısı

```
Sicak_Satis_Sistemi/
├── README.md
├── .gitignore
└── database/
    ├── 01_create_database.sql
    ├── ...
    └── 10_checks_and_reports.sql
```
