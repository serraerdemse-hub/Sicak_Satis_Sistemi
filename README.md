# Sıcak Satış Sistemi

Bu proje, sıcak satış süreçlerinin yönetilmesi ve takip edilmesi amacıyla kurulmuştur. Sıcak satışta satış temsilcisi, kendisine atanan rotadaki müşterileri araçla ziyaret eder; ürünü aracından o anda satar, teslim eder ve ödemeyi aynı ziyarette tahsil eder.

Sistemde müşteriler, satış temsilcileri, ürünler, depo ve araç stokları, siparişler, ödemeler, tahsilatlar, ziyaret kayıtları, satış rotaları ve müşteri talepleri takip edilir. Saha ekibi ve yönetici bu işlemleri bir web arayüzü üzerinden yapar.

**Teknolojiler:** Microsoft SQL Server, T-SQL, Python (Flask, pyodbc), HTML/CSS

## Özellikler

**Veritabanı**
- 18 ilişkisel tablo: birincil ve yabancı anahtarlar, CHECK, UNIQUE ve filtreli UNIQUE kısıtlar
- 6 Staging tablosu ve gerçek Olist verisinin temizlenerek aktarılması (BULK INSERT, TRY_CONVERT)
- 12 stored procedure. Ana işlem `sp_SatisYap`: siparişi oluşturur, araç stoğunu düşer, ziyareti günceller ve tahsilatı kaydeder. Hepsi tek transaction içinde yapılır.
- 2 trigger: stok hareketlerini anlık stoğa yansıtma (stok eksiye düşerse işlemi geri alır) ve talep tarihlerini otomatik doldurma
- 2 fonksiyon (`fn_MusteriBakiye`, `fn_HaftaGunu`), 1 tablo tipi (`SatisKalemiTipi`)
- 6 view ve rapor sorguları: temsilci performansı, müşteri borçları, araç ve depo stokları
- Tuzlu SHA2_256 ile şifre saklama
- 11 test senaryosu ve indeks performans testi

**Web uygulaması**
- Rol tabanlı giriş: satış temsilcisi ve yönetici
- Günlük rota: duraklar, ziyaret durumu, müşteri borcu
- Ziyaret ve satış ekranı: araçtaki ürünlerden sepet oluşturma, peşin veya kısmi tahsilat
- Müşteri kartı: siparişler, ziyaretler, tahsilatlar, talepler; borç tahsili ve talep kaydı
- Stok: temsilci kendi aracını görür; yönetici depoya giriş ve araca yükleme yapar
- Gün sonu raporu ve temsilci performans tablosu
- Talep takibi; yönetici talep durumunu günceller

## Veri seti

Gerçek ticari veri için **Olist Brazilian E-Commerce Public Dataset** kullanılmaktadır:
<https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce>

- Kaynak: Olist, Kaggle üzerinden. Lisans: [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)
- 2016–2018 dönemine ait yaklaşık 100 bin anonimleştirilmiş sipariş
- CSV dosyaları bu repoda **bulunmaz**. Kurulum için Kaggle'dan indirilmelidir.

**Gerçek ve simüle veri ayrımı.** Olist bir e-ticaret veri setidir. Müşteriler, ürünler, kategoriler, siparişler, ödemeler ve ürün fiyatları gerçektir. Satış temsilcisi, araç, depo, rota, ziyaret, saha satışı, tahsilat ve talep bilgisi ise Olist'te yoktur. Bu modüller `11_load_field_sales_test_data.sql` ile **simüle edilmiş test verisiyle** doldurulur:

- Kişi adları, telefonlar ve plakalar (`SIM-001` gibi) hayalidir.
- Rotalar gerçek São Paulo müşterilerinden, posta koduna göre sıralanarak oluşturulur.
- Saha satışları tabloya doğrudan yazılmaz. Her biri gerçek bir temsilci gibi `sp_SatisYap` ile yapılır.
- Olist ürün adı vermez. Ürün adı kategoriden türetilir (`bed bath table #4244A3` gibi). Liste fiyatı, ürünün Olist'teki gerçek satış fiyatlarının ortalamasıdır.
- Olist'teki satıcılar (seller) satış temsilcisi olarak kullanılmamıştır.
- Fiyatlar Olist'teki para birimiyle, yani Brezilya reali (R$) olarak gösterilir.

## Veritabanı yapısı

Tüm tabloların diyagramı: [docs/ER_Diyagrami.md](docs/ER_Diyagrami.md) · Normalizasyon: [docs/Normalizasyon.md](docs/Normalizasyon.md) · Testler: [docs/Test_Senaryolari.md](docs/Test_Senaryolari.md)

```mermaid
erDiagram
    Kullanicilar ||--o| SatisTemsilcileri : ""
    SatisTemsilcileri ||--o| Araclar : ""
    SatisTemsilcileri ||--o{ Rotalar : ""
    Rotalar ||--|{ RotaDuraklari : ""
    Musteriler ||--o{ RotaDuraklari : ""
    RotaDuraklari ||--o{ Ziyaretler : ""
    Ziyaretler ||--o| Siparisler : ""
    Musteriler ||--o{ Siparisler : ""
    Musteriler ||--o{ OlistMusteriKayitlari : ""
    Siparisler ||--|{ SiparisDetaylari : ""
    Urunler ||--o{ SiparisDetaylari : ""
    Kategoriler ||--o{ Urunler : ""
    Siparisler ||--o{ Odemeler : ""
    Siparisler ||--o{ Tahsilatlar : ""
    Musteriler ||--o{ Tahsilatlar : ""
    Musteriler ||--o{ MusteriTalepleri : ""
    Depolar ||--o{ Stoklar : ""
    Araclar ||--o{ Stoklar : ""
    Urunler ||--o{ Stoklar : ""
    Urunler ||--o{ StokHareketleri : ""
```

| Tablo | Açıklama |
|---|---|
| `Musteriler` | Tekil müşteriler (Olist `customer_unique_id`) |
| `OlistMusteriKayitlari` | Olist'in sipariş başına verdiği `customer_id` kayıtları |
| `Kategoriler`, `Urunler` | Ürün kategorileri; ürünler, ölçüleri, adı ve liste fiyatı |
| `Siparisler` | Olist siparişleri ve saha satışları (`SiparisKaynagi`: `Olist` / `Saha`) |
| `SiparisDetaylari` | Sipariş kalemleri: ürün, adet, fiyat |
| `Odemeler` | Olist e-ticaret ödemeleri |
| `Kullanicilar`, `SatisTemsilcileri` | Sisteme giriş yapanlar ve saha personeli |
| `Depolar`, `Araclar` | Ana depo ve temsilci araçları |
| `Stoklar`, `StokHareketleri` | Anlık stok ve her giriş/çıkışın kaydı |
| `Rotalar`, `RotaDuraklari` | Temsilcinin haftalık ziyaret planı |
| `Ziyaretler` | Gerçekleşen müşteri ziyaretleri ve sonuçları |
| `Tahsilatlar` | Sahada müşteriden alınan ödemeler |
| `MusteriTalepleri` | İstek, şikâyet ve öneriler |
| `Staging.*` | CSV dosyalarının ham kopyaları |

**İsimlendirme:** Tablo ve sütun adları Türkçedir ancak Türkçe karakter içermez (`Musteriler`). Birincil anahtarlar `TabloAdiID`, kısıtlar `PK_`, `FK_`, `UQ_`, `UX_`, `CK_`, `DF_` ön ekleriyle adlandırılır.

## Kurulum

### 1. Veritabanı

1. SQL Server ve SSMS'i kurun.
2. Olist veri setini Kaggle'dan indirip bir klasöre çıkarın (öneri: `C:\OlistVeri\`).
3. `database` klasöründeki dosyaları SSMS'te **sırayla** açıp çalıştırın:

| Sıra | Dosya | Ne yapar? |
|---|---|---|
| 1 | `01_create_database.sql` | `SicakSatisDB` veritabanını oluşturur |
| 2 | `02_create_tables.sql` | Müşteri, ürün ve sipariş tablolarını oluşturur |
| 3 | `03_create_staging_tables.sql` | Ham veri (Staging) tablolarını oluşturur |
| 4 | `04_update_existing_database.sql` | Eski sürümle kurulmuş veritabanını günceller (yeni kurulumda değişiklik yapmaz) |
| 5 | `05_import_csv_files.sql` | CSV dosyalarını aktarır. **Önce dosyadaki `@Klasor` yolunu kendi klasörünüzle değiştirin.** |
| 6 | `06_data_analysis.sql` | Ham veriyi inceler (yalnızca SELECT) |
| 7 | `07_load_customers.sql` | Müşterileri ana tablolara aktarır |
| 8 | `08_load_products_and_orders.sql` | Kategori, ürün, sipariş, sipariş detayı ve ödemeleri aktarır |
| 9 | `09_create_field_sales_tables.sql` | Sıcak satış tablolarını oluşturur |
| 10 | `10_create_procedures_and_triggers.sql` | Fonksiyon, trigger ve stored procedure'leri oluşturur |
| 11 | `11_load_field_sales_test_data.sql` | Saha modüllerini simüle test verisiyle doldurur |
| 12 | `12_create_views.sql` | View'ları oluşturur |
| 13 | `13_checks_and_reports.sql` | Veri bütünlüğü kontrolleri ve raporlar |
| 14 | `14_index_performance_test.sql` | İndeksli ve indekssiz sorgu karşılaştırması |
| 15 | `15_test_scenarios.sql` | İş kuralı ve transaction testleri |
| — | `99_reset_field_sales_data.sql` | Simüle saha verisini siler (11'i yeniden çalıştırmak için) |

Tüm dosyalar tekrar çalıştırılabilir: var olan tablolar yeniden oluşturulmaz, aktarılmış kayıtlar ikinci kez eklenmez. Veri aktarımları transaction içinde yapılır.

### 2. Web uygulaması

1. Python 3.10 veya üstünü ve [ODBC Driver 18 for SQL Server](https://learn.microsoft.com/sql/connect/odbc/download-odbc-driver-for-sql-server) sürücüsünü kurun.
2. Komut satırında:

```
cd app
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

3. `.env` dosyasındaki `SERVER=` değerini SSMS'te bağlandığınız sunucu adıyla değiştirin.
4. `python app.py` ile başlatıp tarayıcıda <http://127.0.0.1:5000> adresini açın.

**Demo kullanıcılar** (şifre hepsi için `Demo123!`):

| Kullanıcı | Rol | Ne görür |
|---|---|---|
| `yonetici` | Yönetici | Tüm temsilcilerin rotaları, günlük özet, stok yönetimi, performans raporu, talep yönetimi |
| `temsilci1` … `temsilci6` | Satış temsilcisi | Kendi rotası, ziyaret ve satış, kendi aracının stoğu, gün sonu raporu |

Uygulama testleri veritabanı gerektirmez: `cd app` ve ardından `python -m pytest -q`.

### Beklenen kayıt sayıları

| Tablo | Kayıt | Kaynak |
|---|---|---|
| Musteriler | 96.096 | Olist |
| OlistMusteriKayitlari | 99.441 | Olist |
| Kategoriler | 73 | Olist |
| Urunler | 32.951 | Olist |
| Siparisler (Olist) | 99.441 | Olist |
| SiparisDetaylari (Olist) | 112.650 | Olist |
| Odemeler | 103.886 | Olist |
| Kullanicilar / SatisTemsilcileri / Araclar | 7 / 6 / 6 | Simüle |
| Rotalar / RotaDuraklari | 30 / 360 | Simüle (gerçek müşteriler) |
| Ziyaretler, saha satışları, tahsilatlar | Çalıştırma tarihine göre değişir (son 4 haftanın iş günleri) | Simüle |

## Klasör yapısı

```
Sicak_Satis_Sistemi/
├── README.md
├── database/            SQL dosyaları (01–15, 99)
├── docs/                ER diyagramı, normalizasyon, test senaryoları
└── app/                 Flask web uygulaması
    ├── app.py           sayfalar ve formlar
    ├── veri.py          veritabanı erişimi (stored procedure çağrıları)
    ├── templates/       HTML şablonları
    ├── static/          CSS
    └── tests/           uygulama testleri
```
