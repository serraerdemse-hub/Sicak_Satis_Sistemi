"""Urun resimleri: bilgisayardan yukleme, adresten indirme ve internette arama.

Internette arama icin Wikimedia Commons kullanilir (https://commons.wikimedia.org): serbest
lisansli gorseller, anahtar gerekmez. Resmin sahibi ve lisansi urunle birlikte saklanir.
"""

import html
import http.client
import ipaddress
import json
import os
import re
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request

KLASOR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "urun_resimleri")
AZAMI_BOYUT = 5 * 1024 * 1024
COMMONS = "https://commons.wikimedia.org/w/api.php"
SONUC_SAYISI = 20

# Kategori adi tek basina iyi sonuc vermediginde kullanilan arama metinleri
ARAMA_METINLERI = {
    "bed_bath_table": "towels", "computers_accessories": "computer mouse",
    "consoles_games": "gamepad", "cool_stuff": "gift box", "fashion_bags_accessories": "handbag",
    "food": "food jar", "furniture_decor": "table lamp", "garden_tools": "watering can",
    "health_beauty": "lipstick", "home_confort": "cushion", "housewares": "saucepan",
    "perfumery": "perfume bottle", "watches_gifts": "smartwatch", "electronics": "headphones",
    "art": "paint brushes", "toys": "wooden toy", None: "cardboard box",
}


class ResimHatasi(Exception):
    """Kullaniciya gosterilebilecek resim hatasi."""


class SinirHatasi(ResimHatasi):
    """Resim servisi "cok fazla istek" dedi; bekle: tekrar denemeden once gecmesi gereken saniye."""

    def __init__(self, bekle):
        super().__init__("Resim servisi istek sınırına ulaştı. Biraz bekleyip tekrar deneyin.")
        self.bekle = bekle


def arama_metni(kategori):
    return ARAMA_METINLERI.get(kategori) or (kategori or "").replace("_", " ")


def _uzanti(icerik):
    """Dosya turunu adindan degil iceriginden anlar. SVG bilerek yok (icine script konabilir)."""
    if icerik.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if icerik.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if icerik[:4] == b"RIFF" and icerik[8:12] == b"WEBP":
        return "webp"
    if icerik[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    return None


def kaydet(urun_id, icerik):
    """Resmi klasore yazar, dosya adini dondurur."""
    if not icerik:
        raise ResimHatasi("Resim dosyası boş.")
    if len(icerik) > AZAMI_BOYUT:
        raise ResimHatasi("Resim en fazla 5 MB olabilir.")
    uzanti = _uzanti(icerik)
    if not uzanti:
        raise ResimHatasi("Yalnızca JPG, PNG, WEBP veya GIF resimleri kullanılabilir.")
    os.makedirs(KLASOR, exist_ok=True)
    ad = f"urun_{int(urun_id)}_{secrets.token_hex(4)}.{uzanti}"
    with open(os.path.join(KLASOR, ad), "wb") as dosya:
        dosya.write(icerik)
    return ad


def sil(ad):
    if ad and re.fullmatch(r"urun_\d+_[0-9a-f]{8}\.(jpg|png|webp|gif)", ad):
        try:
            os.remove(os.path.join(KLASOR, ad))
        except FileNotFoundError:
            pass


# ---------------------------------------------------------------- guvenli indirme
# Panelden girilen adres sunucu tarafindan acilir. Yerel ag adreslerine (127.0.0.1,
# 192.168.x.x ...) istek atilmasini onlemek icin baglanilan IP, istek gonderilmeden
# once kontrol edilir. Yonlendirmeler de ayni kontrolden gecer.

def _genel_adres_mi(soket):
    if not ipaddress.ip_address(soket.getpeername()[0].split("%")[0]).is_global:
        soket.close()
        raise ResimHatasi("Bu adresten resim indirilemez.")


class _HTTP(http.client.HTTPConnection):
    def connect(self):
        super().connect()
        _genel_adres_mi(self.sock)


class _HTTPS(http.client.HTTPSConnection):
    def connect(self):
        super().connect()
        _genel_adres_mi(self.sock)


class _HTTPYonetici(urllib.request.HTTPHandler):
    def http_open(self, istek):
        return self.do_open(_HTTP, istek)


class _HTTPSYonetici(urllib.request.HTTPSHandler):
    def https_open(self, istek):
        return self.do_open(_HTTPS, istek)


def _indir(adres, azami=AZAMI_BOYUT):
    if urllib.parse.urlsplit(adres).scheme not in ("http", "https"):
        raise ResimHatasi("Adres http:// veya https:// ile başlamalı.")
    acici = urllib.request.OpenerDirector()
    for yonetici in (_HTTPYonetici(), _HTTPSYonetici(), urllib.request.UnknownHandler(),
                     urllib.request.HTTPDefaultErrorHandler(), urllib.request.HTTPRedirectHandler(),
                     urllib.request.HTTPErrorProcessor()):
        acici.add_handler(yonetici)
    try:
        istek = urllib.request.Request(adres, headers={"User-Agent": "urun-katalogu/1.0 (urun resmi arama)"})
        with acici.open(istek, timeout=20) as yanit:
            icerik = yanit.read(azami + 1)
    except ResimHatasi:
        raise
    except urllib.error.HTTPError as hata:
        if hata.code == 429:
            sure = hata.headers.get("Retry-After", "")
            raise SinirHatasi(int(sure) if sure.isdigit() else 60) from hata
        raise ResimHatasi(f"Resim indirilemedi (sunucu yanıtı: {hata.code}).") from hata
    except (OSError, ValueError, http.client.HTTPException) as hata:
        raise ResimHatasi("Adrese ulaşılamadı. İnternet bağlantısını ve adresi kontrol edin.") from hata
    if len(icerik) > azami:
        raise ResimHatasi("Resim en fazla 5 MB olabilir.")
    return icerik


def adresten_indir(adres):
    return _indir(adres.strip())


# ---------------------------------------------------------------- Wikimedia Commons

_aramalar = {}   # (metin, sayfa) -> (zaman, sonuclar)


def _sabirla(islem, adres):
    """Servis kisa bir sure beklememizi isterse bekleyip yeniden dener; uzunsa hatayi iletir."""
    for deneme in range(4):
        try:
            return islem(adres)
        except SinirHatasi as hata:
            if deneme == 3 or hata.bekle > 10:
                raise
            time.sleep(hata.bekle + 1)


def _json(adres):
    try:
        yanit = json.loads(_indir(adres))
    except ValueError as hata:
        raise ResimHatasi("Resim servisinden beklenmeyen yanıt geldi.") from hata
    kod = yanit.get("error", {}).get("code")
    if kod in ("cirrussearch-too-busy-error", "ratelimited", "maxlag"):   # gecici yogunluk
        raise SinirHatasi(4)
    if kod:
        raise ResimHatasi(f"Resim servisi hata verdi: {kod}")
    return yanit


def _duz_metin(html_metni):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", html_metni or ""))).strip()


def _sorgula(**parametreler):
    sorgu = urllib.parse.urlencode({
        "action": "query", "format": "json", "formatversion": 2, "prop": "imageinfo",
        "iiprop": "url|extmetadata", "iiextmetadatafilter": "Artist|LicenseShortName", "iiurlwidth": 500,
        **parametreler})
    sayfalar = _sabirla(_json, f"{COMMONS}?{sorgu}").get("query", {}).get("pages", [])
    sonuclar = []
    for s in sorted(sayfalar, key=lambda s: s.get("index", 0)):
        bilgi = (s.get("imageinfo") or [{}])[0]
        if not bilgi.get("thumburl"):
            continue
        ek = bilgi.get("extmetadata") or {}
        baslik = re.sub(r"^File:|\.\w+$", "", s["title"]).replace("_", " ")[:100]
        sahibi = _duz_metin(ek.get("Artist", {}).get("value"))[:80] or "bilinmiyor"
        lisans = ek.get("LicenseShortName", {}).get("value") or "lisans için sayfaya bakın"
        sonuclar.append({"id": str(s["pageid"]), "baslik": baslik, "kucuk": bilgi["thumburl"],
                         "kaynak": f"{baslik} — {sahibi} ({lisans}) https://commons.wikimedia.org/?curid={s['pageid']}"})
    return sonuclar


def internette_ara(metin, sayfa=1):
    """Serbest lisansli resimler. Ayni arama bir saat boyunca servise tekrar sorulmaz."""
    anahtar = (metin.strip().lower()[:100], sayfa)
    zaman, sonuclar = _aramalar.get(anahtar, (None, None))
    if zaman is not None and time.monotonic() - zaman < 3600:
        return sonuclar
    sonuclar = _sorgula(generator="search", gsrnamespace=6, gsrsearch=f"{anahtar[0]} filetype:bitmap",
                        gsrlimit=SONUC_SAYISI, gsroffset=(sayfa - 1) * SONUC_SAYISI)
    if len(_aramalar) > 200:
        _aramalar.clear()
    _aramalar[anahtar] = (time.monotonic(), sonuclar)
    return sonuclar


def internetten_indir(resim_id):
    """Arama sonucundan secilen resmi indirir. Donus: (icerik, kaynak bilgisi)"""
    if not re.fullmatch(r"\d{1,12}", resim_id or ""):
        raise ResimHatasi("Geçersiz resim seçimi.")
    secilen = next((s for _, liste in _aramalar.values() for s in liste if s["id"] == resim_id), None)
    if not secilen:
        bulunan = _sorgula(pageids=resim_id)
        if not bulunan:
            raise ResimHatasi("Resim bulunamadı.")
        secilen = bulunan[0]
    return _sabirla(_indir, secilen["kucuk"]), secilen["kaynak"]
