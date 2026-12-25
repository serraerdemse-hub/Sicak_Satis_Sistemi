# Test Senaryoları

Proje iki seviyede test edilir.

## 1. Veritabanı testleri — `database/15_test_scenarios.sql`

SSMS'te çalıştırılır. Sonuçlar **Messages** sekmesinde her senaryo için `GECTI` veya `KALDI` olarak yazılır. Dosya sonunda veritabanı çalıştırılmadan önceki hâline döner.

| # | Senaryo | Beklenen sonuç | Test edilen özellik |
|---|---|---|---|
| 1 | Araçtaki stoktan 1 fazla ürün satmak | Hata 50001 "Yetersiz stok", sipariş oluşmaz | Trigger + transaction geri alma |
| 2 | Sıfır adetlik satış kalemi | Reddedilir | Tablo tipindeki CHECK kısıtı |
| 3 | Satış tutarından fazla peşin tahsilat | Hata 50015 | Procedure iş kuralı |
| 4 | Başarılı satış | Araç stoğu 2 azalır, ziyaret "SatisYapildi" olur, sipariş tutarı ve peşin tahsilat doğru, kalan tutar borca eklenir | 5 tabloyu birlikte güncelleyen transaction |
| 5 | Aynı ziyarete ikinci satış | Hata 50011 | Procedure iş kuralı |
| 6 | Müşterinin borcundan fazla tahsilat | Hata 50021 | Fonksiyon (`fn_MusteriBakiye`) + procedure |
| 7 | Depodakinden fazla ürünü araca yüklemek | Hata 50001, iki stok hareketinden hiçbiri kaydedilmez | Çok satırlı INSERT'te trigger |
| 8 | Hem depo hem araç belirtilen stok hareketi | Reddedilir | CHECK kısıtı |
| 9 | Tanımsız kullanıcı rolü | Reddedilir | CHECK kısıtı |
| 10 | Doğru ve yanlış şifreyle giriş | Doğru şifre kabul, yanlış ret | Tuzlu SHA2_256 şifre kontrolü |
| 11 | Talep "Çözüldü" yapılınca | `GuncellemeTarihi` ve `CozumTarihi` otomatik dolar | AFTER UPDATE trigger |

Bunlara ek olarak:

- `13_checks_and_reports.sql` içinde veri bütünlüğü kontrolleri bulunur (1.1–1.6). Örneğin stok miktarları hareket toplamına eşit mi, satılan miktar araçtan düşen miktara eşit mi, borcu eksiye düşen müşteri var mı. Bu sorguların hepsinin boş veya 0 dönmesi gerekir.
- `11_load_field_sales_test_data.sql` test verisini üretirken her satışı `sp_SatisYap` ile yapar. Araçta stok bittiği için yapılamayan satışlar geri alınır ve sayısı ekrana yazılır. Bu, yetersiz stok kuralının yüzlerce gerçekçi işlemde çalıştığını gösterir.

## 2. Uygulama testleri — `app/tests/test_uygulama.py`

Veritabanı ve internet gerektirmez: veri katmanı sahte verilerle değiştirilir. Çalıştırmak için:

```
cd app
pip install -r requirements-dev.txt
python -m pytest -q
```

95 test şunları kontrol eder:

- **Giriş ve yetki:** giriş yapmadan sayfalara erişilemez, 5 hatalı denemeden sonra giriş bekletilir, temsilci yönetim panelinin hiçbir adresini açamaz (403), pasif yapılan kullanıcının oturumu kapanır, dış adrese yönlendirme yapılmaz, örnek gizli anahtar kullanılmaz.
- **Kayıt yetkisi:** temsilci, adresteki numarayı değiştirerek başka temsilcinin müşterisini, siparişini veya talebini açamaz; ona tahsilat, talep veya ziyaret kaydedemez.
- **CSRF:** belirteci olmayan form reddedilir.
- **Sayfalar:** temsilci ve yönetim sayfaları hatasız açılır, müşteriler adıyla görünür, kullanıcı kartında araç ve plaka yer alır.
- **Satış formu:** çelişkili ziyaret (ürün girilmiş ama "Kapalı" seçilmiş), geçersiz adet, satışa kapalı veya araçta olmayan ürün ve ikinci kez ziyaret reddedilir; hatada girilenler kaybolmaz.
- **Tutarlar:** `1.234` = 1234, `1.234,50` = 1234,50; `nan`, `inf`, `1e5` ve eksi tutar reddedilir.
- **Yönetim kayıtları:** kullanıcı, araç, müşteri, ürün, şifre ve stok formları.
- **Resimler:** yükleme, resim olmayan dosyanın reddi, internette arama, istek sınırında bekleme, yerel ağ adreslerinin engellenmesi.

## 3. Uygulama ve veritabanı birlikte — `app/tests/test_veritabani.py`

8 test, kayıt yapan işlemleri gerçek SQL Server üzerinde çalıştırır ve sonunda **hepsini geri alır**. Yalnızca istenince çalışır (PowerShell):

```
$env:SICAKSATIS_DB_TESTI = "1"; python -m pytest -q tests/test_veritabani.py
```

Personel ekleme ve araç atama, şifre değiştirme, araç kaydı, araca yükleme ve geri alma, satışın stok ve borca etkisi, talep yanıtı ve satış toplamlarının tutarlılığı denenir.
