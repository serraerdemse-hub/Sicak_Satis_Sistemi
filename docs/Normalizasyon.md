# Normalizasyon

Bu belge tabloların 1NF, 2NF ve 3NF kurallarına nasıl uyduğunu ve bilinçli olarak yapılan istisnaları açıklar.

## Başlangıç noktası: ham veri

Olist CSV dosyaları `Staging` şemasına olduğu gibi aktarılır. Bu tablolar normalize **değildir**, örneğin:

- `olist_customers_dataset` içinde aynı gerçek müşteri (`customer_unique_id`) her siparişi için ayrı bir satırda, şehir ve posta koduyla birlikte tekrar eder.
- `olist_order_items_dataset` içinde aynı üründen 2 adet alındıysa iki ayrı satır bulunur.
- `olist_products_dataset` içinde kategori adı her üründe metin olarak tekrar eder.

Staging tabloları yalnızca ham veriyi korumak içindir. Uygulama bu tabloları kullanmaz.

## 1. Normal Form (1NF)

**Kural:** Her hücrede tek bir değer bulunur, tekrar eden sütun grupları yoktur, her tablonun bir birincil anahtarı vardır.

- Tüm `dbo` tablolarının birincil anahtarı (`PK_...`) vardır.
- Bir siparişin ürünleri `Urun1`, `Urun2` gibi sütunlarda değil, `SiparisDetaylari` tablosunda ayrı satırlarda tutulur.
- Bir siparişin birden fazla ödemesi (örneğin kredi kartı ve kupon) `Odemeler` tablosunda ayrı satırlardır.
- Rota durakları `Rotalar` tablosunda bir liste olarak değil, `RotaDuraklari` tablosunda satır satır tutulur.

## 2. Normal Form (2NF)

**Kural:** 1NF'ye uyar ve anahtar olmayan her sütun birincil anahtarın **tamamına** bağlıdır. Kısmi bağımlılık yoktur.

Bileşik anahtar adayı olan tablolar şunlardır:

| Tablo | Aday anahtar | Kontrol |
|---|---|---|
| `SiparisDetaylari` | (SiparisID, SiparisKalemNo) | `BirimFiyat`, `Miktar`, `UrunID` kalemin kendisine aittir. Ürünün kategorisi veya ağırlığı bu tabloda **tutulmaz**; çünkü bunlar yalnızca `UrunID`'ye bağlıdır (kısmi bağımlılık olurdu). Bunlar `Urunler` tablosundadır. |
| `Odemeler` | (SiparisID, OdemeSiraNo) | `OdemeTuru`, `TaksitSayisi`, `OdemeTutari` ödemenin kendisine aittir. Siparişin tarihi veya müşterisi bu tabloda tutulmaz. |
| `RotaDuraklari` | (RotaID, SiraNo) | `MusteriID` durağa aittir. Rotanın temsilcisi ve günü `Rotalar` tablosundadır. |

Bu tablolarda ayrıca tek sütunlu bir yapay anahtar (`SiparisDetayID` gibi) kullanılır. Doğal anahtar ise `UNIQUE` kısıtıyla korunur.

## 3. Normal Form (3NF)

**Kural:** 2NF'ye uyar ve anahtar olmayan bir sütun başka bir anahtar olmayan sütuna bağlı değildir. Geçişli bağımlılık yoktur.

Yapılan ayrıştırmalar:

- **Kategori adı → Kategoriler:** Ürün tablosunda kategori adı tutulsaydı `UrunID → KategoriAdi → KategoriAdiIngilizce` geçişli bağımlılığı oluşurdu. Bu yüzden `Kategoriler` ayrı bir tablodur.
- **Tekil müşteri → Musteriler, kaynak kayıt → OlistMusteriKayitlari:** Olist'in `customer_id` alanı siparişe özgüdür. Tekil müşteri bilgisi `Musteriler` tablosunda bir kez tutulur.
- **Temsilcinin adı → Kullanicilar:** `SatisTemsilcileri` tablosunda ad soyad tekrar edilmez. `KullaniciID` üzerinden `Kullanicilar` tablosundan alınır.
- **Aracın deposu → Araclar:** Araca yükleme yapılan depo, stok hareketinde değil, `Araclar.BagliDepoID` alanında tutulur.
- **Sipariş tutarı tutulmaz:** Sipariş toplamı `SiparisDetaylari` satırlarından hesaplanabildiği için `Siparisler` tablosunda ayrı bir sütun olarak saklanmaz. `vw_SiparisOzeti` view'ı bunu hesaplar.
- **Müşteri borcu tutulmaz:** Borç, satışlar ile tahsilatlar arasındaki farktır. Tabloya yazılmaz; `fn_MusteriBakiye` ve `vw_MusteriBakiye` ile hesaplanır. Böylece borç ile satışların tutarsız hâle gelme ihtimali yoktur.

## Bilinçli istisnalar (kontrollü denormalizasyon)

| Yer | Neden | Tutarlılık nasıl korunuyor |
|---|---|---|
| `Stoklar.Miktar` | Teorik olarak `StokHareketleri` toplamından hesaplanabilir. Her satışta binlerce hareketi toplamak yerine anlık stok ayrıca tutulur. | Stoklar'a doğrudan yazılmaz. Tek değiştirme yolu `trg_StokHareketleri_StokGuncelle` trigger'ıdır. `13_checks_and_reports.sql` 1.4 numaralı kontrolü iki değerin eşit olduğunu doğrular. |
| `Siparisler.OlistMusteriID` ile `Siparisler.MusteriID` | Olist siparişlerinde `MusteriID`, `OlistMusteriID` üzerinden de bulunabilir (geçişli bağımlılık). Ancak saha siparişlerinde Olist kimliği yoktur; `MusteriID` tüm siparişler için ortak bağlantıdır. `OlistMusteriID` ise kaynak verinin izini korumak için tutulur. | Her iki alan da yabancı anahtardır. Değerler yalnızca `08_load_products_and_orders.sql` aktarımında aynı kaynaktan yazılır. |
| `OlistMusteriKayitlari.Sehir / Eyalet / PostaKodu` | Aynı müşterinin farklı siparişlerinde farklı adresi olabilir. Bu alanlar o siparişteki adres bilgisini (tarihsel kayıt) saklar. `Musteriler` tablosundaki adres ise müşterinin seçilmiş tek adresidir. | Kaynak kayıtlar değiştirilmez, yalnızca okunur. |
| `SiparisDetaylari.BirimFiyat` | Ürünün `ListeFiyati` alanından alınabilir gibi görünür. Ancak fiyat zamanla değişir; satış anındaki fiyat saklanmalıdır. | Bu bir bağımlılık değildir: kalemin fiyatı satış anına aittir. |

## Kısıtlarla korunan iş kuralları

| Kural | Kısıt |
|---|---|
| Stok eksiye düşemez | `CK_Stoklar_Miktar` ve trigger içindeki kontrol |
| Stok satırı ya depoya ya araca aittir | `CK_Stoklar_Konum`, `CK_StokHareketleri_Konum` |
| Bir temsilcinin en fazla bir aracı olur | `UX_Araclar_SatisTemsilciID` (filtreli UNIQUE) |
| Temsilcinin günde bir rotası olur | `UQ_Rotalar_Temsilci_Gun` |
| Olist siparişinde Olist kimliği, saha siparişinde temsilci zorunludur | `CK_Siparisler_KaynakAlanlari` |
| Tahsilat sıfırdan büyük olmalı | `CK_Tahsilatlar_Tutar` |
| Tanımlı değerler dışında rol, durum veya tür girilemez | `CK_Kullanicilar_Rol`, `CK_Ziyaretler_Sonuc`, `CK_MusteriTalepleri_Durum` vb. |
| Tahsilat müşterinin borcunu aşamaz | `sp_TahsilatYap` içinde kontrol (birden fazla tabloya bakan kural, CHECK ile yazılamaz) |
