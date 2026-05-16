# Ders 5 — İleri Python: Async, Type Hints, Clean Code

> **Seviye:** Orta → İleri | **Süre:** 4-6 saat | **Proje:** Şehir adı girerek anlık hava durumu gösteren web uygulaması
>
> ⚠️ **Versiyon notu:** Tüm versiyonlar Mayıs 2025 itibarıyla resmi kaynaklardan kontrol edilmiştir.
>
> | Paket | Versiyon | Kaynak |
> |---|---|---|
> | `fastapi[standard]` | `0.115.12` | [pypi.org/project/fastapi](https://pypi.org/project/fastapi) |
> | `sqlalchemy` | `2.0.40` | [pypi.org/project/SQLAlchemy](https://pypi.org/project/SQLAlchemy) |
> | `pydantic-settings` | `2.9.1` | [pypi.org/project/pydantic-settings](https://pypi.org/project/pydantic-settings) |
> | `jinja2` | `3.1.6` | [pypi.org/project/Jinja2](https://pypi.org/project/Jinja2) |
> | `httpx` | `0.28.1` | [pypi.org/project/httpx](https://pypi.org/project/httpx) |

---

## API Seçimi Hakkında

Bu derste iki harici API kullanıyoruz. İkisi de tamamen ücretsiz, API key gerektirmiyor:

**Open-Meteo** — Hava durumu verisi. Kayıt yok, kredi kartı yok, günde 10.000 isteğe kadar ücretsiz. Açık kaynak, ulusal hava servisleri verisini kullanıyor.

**Nominatim (OpenStreetMap)** — Şehir adından koordinat almak için (geocoding). Tamamen ücretsiz. Dikkat edilmesi gereken tek şey: saniyede 1 istek sınırı ve User-Agent header'ı göndermek zorunlu. Bunu doğrulayabileceğin politika sayfası: `operations.osmfoundation.org/policies/nominatim`

---

## Bu Derste Ne Öğreneceksin?

- `async/await` nedir, neden önemli, ne zaman kullanılır
- `httpx.AsyncClient` ile async HTTP istekleri
- `asyncio.gather` ile paralel istekler (aynı anda birden fazla API çağrısı)
- Type hints ileri kullanım: `TypedDict`, `dataclass`, `Protocol`
- Clean code prensipleri: tek sorumluluk, erken return, magic number yok
- In-memory cache: sık istenen veriyi tekrar tekrar API'dan çekmemek
- Lifespan ile uygulama başlangıç/bitiş yönetimi (eski `startup` event'inin yerini aldı)

---

## Async/Await — Önce Teoriyi Anla

**Senkron kod (klasik Python):**

```python
import time

def hava_getir(sehir):
    time.sleep(2)   # API cevap bekliyor — bu süre boyunca program donuyor
    return {"sehir": sehir, "sicaklik": 20}

# İki şehir için:
istanbul = hava_getir("Istanbul")   # 2 saniye bekle
ankara = hava_getir("Ankara")       # 2 saniye daha bekle
# Toplam: 4 saniye
```

**Asenkron kod:**

```python
import asyncio
import httpx

async def hava_getir(sehir):
    async with httpx.AsyncClient() as client:
        await client.get(...)   # API cevap beklerken → diğer işlere bak
    return {"sehir": sehir, "sicaklik": 20}

# İki şehir için paralel:
istanbul, ankara = await asyncio.gather(
    hava_getir("Istanbul"),
    hava_getir("Ankara"),
)
# Toplam: ~2 saniye (paralel çalıştı)
```

**Özet:** `async/await` I/O beklerken (ağ, disk, veritabanı) CPU'yu boşa çıkarır. Sunucu aynı anda daha fazla isteği karşılayabilir.

**Ne zaman `async`, ne zaman değil?**

```
async kullan:
  ✓ HTTP isteği yapıyorsan (httpx, aiohttp)
  ✓ Veritabanı sorguluyorsan (async ORM — bu derste değil, ileride)
  ✓ Dosya okuyorsan (aiofiles — bu derste değil)

async kullanma:
  ✗ Sadece hesaplama yapıyorsan (CPU-bound işler)
  ✗ Async desteklemeyen bir kütüphane kullanıyorsan
  ✗ Basit script yazıyorsan
```

**FastAPI notu:** FastAPI hem `async def` hem `def` destekler. `def` kullanırsan FastAPI onu thread pool'da çalıştırır. `async def` kullanırsan event loop'ta çalışır. Dış API çağrısı yapıyorsan → `async def`.

---

## Proje Yapısı

```
hava-durumu/
│
├── app/
│   ├── __init__.py
│   ├── main.py           # Route'lar, lifespan
│   ├── database.py       # Ayarlar
│   ├── services/         # Dış API iletişimi — iş mantığı burada
│   │   ├── __init__.py
│   │   ├── geocoding.py  # Şehir adı → koordinat (Nominatim)
│   │   ├── weather.py    # Koordinat → hava durumu (Open-Meteo)
│   │   └── cache.py      # In-memory önbellek
│   └── models.py         # Pydantic veri modelleri (DB değil, API yanıtları)
│
├── templates/
│   ├── base.html
│   ├── index.html        # Arama formu
│   └── hava.html         # Hava durumu sonucu
│
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .env
├── .env.example
└── .gitignore
```

```bash
mkdir hava-durumu
cd hava-durumu
mkdir -p app/services templates
touch app/__init__.py app/main.py app/database.py app/models.py
touch app/services/__init__.py app/services/geocoding.py \
app/services/weather.py app/services/cache.py
touch templates/base.html templates/index.html templates/hava.html
touch Dockerfile docker-compose.yml requirements.txt .env .env.example .gitignore
```

---

## Bağımlılıklar

`requirements.txt`:

```
fastapi[standard]==0.115.12
pydantic-settings==2.9.1
jinja2==3.1.6
httpx==0.28.1
```

SQLAlchemy yok — bu projede veritabanı kullanmıyoruz. Hava durumu verisi anlık, saklamak anlamsız.

---

## Docker Dosyaları

`Dockerfile`:

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
```

`docker-compose.yml`:

```yaml
services:
  api:
    build: .
    container_name: hava-durumu-api
    ports:
      - "8000:8000"
    volumes:
      - .:/app
    env_file:
      - .env
    restart: unless-stopped
```

`.env`:

```
APP_NAME=Hava Durumu
DEBUG=true
CACHE_TTL_SANIYE=600
```

`.env.example`:

```
APP_NAME=Hava Durumu
DEBUG=true
CACHE_TTL_SANIYE=600
```

`.gitignore`:

```
.env
__pycache__/
*.pyc
.venv/
.DS_Store
```

---

## Uygulama Kodu

### `app/database.py` — Ayarlar

```python
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "Hava Durumu"
    debug: bool = False
    cache_ttl_saniye: int = 600   # 10 dakika

    model_config = {"env_file": ".env", "case_sensitive": False}


settings = Settings()
```

---

### `app/models.py` — Veri Modelleri

Bu derste SQLAlchemy modeli yok. Pydantic modellerini API yanıtlarını temsil etmek için kullanıyoruz.

```python
from dataclasses import dataclass
from pydantic import BaseModel


@dataclass
class Koordinat:
    """
    dataclass: Sadece veri tutan, davranışı olmayan sınıflar için idealdir.
    Pydantic'ten farkı: HTTP doğrulama yapmaz, sadece Python içi veri taşır.

    @dataclass ile __init__, __repr__, __eq__ otomatik üretilir.
    """
    enlem: float
    boylam: float
    sehir_adi: str
    ulke: str


class HavaDurumuYanit(BaseModel):
    """
    Pydantic: Dışarıya (template veya API) çıkacak veri için.
    Type hints sayesinde IDE her alanın tipini bilir.
    """
    sehir: str
    ulke: str
    sicaklik: float           # Celsius
    hissedilen: float
    nem: int                  # Yüzde
    ruzgar_hizi: float        # km/h
    durum: str                # "Güneşli", "Bulutlu" vs.
    durum_ikonu: str          # Emoji
    enlem: float
    boylam: float


class GeocodingHata(Exception):
    """Şehir bulunamadığında fırlatılır."""
    pass


class HavaDurumuHata(Exception):
    """API'den hava durumu alınamazsa fırlatılır."""
    pass
```

**`dataclass` vs `BaseModel` — ne zaman hangisi?**

```python
# dataclass: Python içi veri taşıma, doğrulama gerekmiyorsa
@dataclass
class Nokta:
    x: float
    y: float

# Pydantic BaseModel: HTTP'den gelen/giden veri, doğrulama gerekiyorsa
class ApiYanit(BaseModel):
    x: float    # str gelirse float'a çevirir, geçersizse hata verir
    y: float
```

---

### `app/services/cache.py` — In-Memory Önbellek

```python
import time
from typing import Any


class OnBellek:
    """
    Basit zaman tabanlı in-memory cache.

    Neden cache kullanıyoruz?
    - Nominatim: saniyede 1 istek sınırı var
    - Open-Meteo: her istek 2-3 API çağrısı demek
    - "İstanbul hava durumu" 10 dakikada değişmez
    - Aynı şehir tekrar sorgulanınca API'ye gitmeden cevap ver

    Neden dict değil bu sınıf?
    - TTL (yaşam süresi) kontrolü ekledik
    - Süresi dolmuş veriyi otomatik temizliyoruz
    """

    def __init__(self, ttl_saniye: int = 600):
        # key → (deger, kayit_zamani) çifti saklıyoruz
        self._depo: dict[str, tuple[Any, float]] = {}
        self.ttl_saniye = ttl_saniye

    def al(self, anahtar: str) -> Any | None:
        """
        Anahtara karşılık gelen değeri döndürür.
        Süresi dolmuşsa veya yoksa None döner.
        """
        if anahtar not in self._depo:
            return None

        deger, kayit_zamani = self._depo[anahtar]

        # Süresi dolmuş mu?
        if time.monotonic() - kayit_zamani > self.ttl_saniye:
            del self._depo[anahtar]   # Temizle
            return None

        return deger

    def kaydet(self, anahtar: str, deger: Any) -> None:
        """Değeri mevcut zamanla birlikte depolar."""
        self._depo[anahtar] = (deger, time.monotonic())

    def temizle(self) -> None:
        """Süresi dolmuş tüm kayıtları temizler."""
        su_an = time.monotonic()
        silinecekler = [
            k for k, (_, zaman) in self._depo.items()
            if su_an - zaman > self.ttl_saniye
        ]
        for k in silinecekler:
            del self._depo[k]

    def boyut(self) -> int:
        return len(self._depo)
```

**`time.monotonic()` neden `time.time()` değil?**

`time.time()` sistem saatini döndürür — DST (yaz saati) veya NTP düzeltmesi olursa geri gidebilir. `time.monotonic()` her zaman ilerler, süre ölçümü için güvenlidir.

---

### `app/services/geocoding.py` — Şehir → Koordinat

```python
import httpx
from app.models import Koordinat, GeocodingHata


# Nominatim politikası: User-Agent zorunlu
# Kendi uygulama adın ve iletişim bilgin olmalı
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
USER_AGENT = "hava-durumu-uygulamasi/1.0 (egitim-projesi)"


async def sehir_koordinat_al(
    sehir: str,
    http_client: httpx.AsyncClient
) -> Koordinat:
    """
    Şehir adını Open-Meteo için koordinata çevirir.

    Parametreler:
        sehir: Kullanıcının girdiği şehir adı
        http_client: Dışarıdan enjekte edilen AsyncClient
                     (her seferinde yeni client açmak yerine paylaş)

    Neden http_client dışarıdan geliyor?
    Connection pooling: Aynı client birden fazla istek yapabilir.
    Her fonksiyon çağrısında yeni client açmak bağlantıları israf eder.
    """
    params = {
        "q": sehir,
        "format": "json",
        "limit": 1,
        "addressdetails": 1,
    }

    headers = {"User-Agent": USER_AGENT}

    try:
        yanit = await http_client.get(
            NOMINATIM_URL,
            params=params,
            headers=headers,
            timeout=10.0    # 10 saniye bekle, sonra vazgeç
        )
        yanit.raise_for_status()   # 4xx/5xx → exception fırlat
        veri = yanit.json()

    except httpx.TimeoutException:
        raise GeocodingHata(f"'{sehir}' için geocoding zaman aşımına uğradı")
    except httpx.HTTPStatusError as e:
        raise GeocodingHata(f"Geocoding API hatası: {e.response.status_code}")
    except Exception as e:
        raise GeocodingHata(f"Geocoding bağlantı hatası: {str(e)}")

    # Sonuç boşsa şehir bulunamadı
    if not veri:
        raise GeocodingHata(
            f"'{sehir}' bulunamadı. Şehir adını kontrol edin."
        )

    ilk_sonuc = veri[0]
    adres = ilk_sonuc.get("address", {})

    return Koordinat(
        enlem=float(ilk_sonuc["lat"]),
        boylam=float(ilk_sonuc["lon"]),
        sehir_adi=(
            adres.get("city")
            or adres.get("town")
            or adres.get("village")
            or ilk_sonuc.get("display_name", sehir).split(",")[0]
        ),
        ulke=adres.get("country", ""),
    )
```

**`or` zinciri neden `if/elif` değil?**

```python
# Uzun yol:
if adres.get("city"):
    sehir_adi = adres.get("city")
elif adres.get("town"):
    sehir_adi = adres.get("town")
elif adres.get("village"):
    sehir_adi = adres.get("village")
else:
    sehir_adi = sehir

# Kısa yol — aynı anlam:
sehir_adi = adres.get("city") or adres.get("town") or adres.get("village") or sehir
# Python'da falsy değer (None, "", 0) → or ile sonrakine geç
```

---

### `app/services/weather.py` — Koordinat → Hava Durumu

```python
import httpx
from app.models import Koordinat, HavaDurumuYanit, HavaDurumuHata


OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"

# WMO hava kodu → Türkçe açıklama + emoji
# Sihirli sayıları sabit olarak tanımlamak — magic number yok
WMO_KODLARI: dict[int, tuple[str, str]] = {
    0:  ("Açık", "☀️"),
    1:  ("Çoğunlukla Açık", "🌤️"),
    2:  ("Parçalı Bulutlu", "⛅"),
    3:  ("Bulutlu", "☁️"),
    45: ("Sisli", "🌫️"),
    48: ("Kırağılı Sis", "🌫️"),
    51: ("Hafif Çisenti", "🌦️"),
    53: ("Orta Çisenti", "🌦️"),
    55: ("Yoğun Çisenti", "🌧️"),
    61: ("Hafif Yağmur", "🌧️"),
    63: ("Orta Yağmur", "🌧️"),
    65: ("Şiddetli Yağmur", "🌧️"),
    71: ("Hafif Kar", "🌨️"),
    73: ("Orta Kar", "❄️"),
    75: ("Yoğun Kar", "❄️"),
    80: ("Hafif Sağanak", "🌦️"),
    81: ("Orta Sağanak", "🌧️"),
    82: ("Şiddetli Sağanak", "⛈️"),
    95: ("Fırtına", "⛈️"),
    99: ("Dolu ile Fırtına", "⛈️"),
}

VARSAYILAN_DURUM = ("Bilinmiyor", "🌡️")


def wmo_kod_coz(kod: int) -> tuple[str, str]:
    """
    WMO hava kodunu Türkçe açıklama ve emojiye çevirir.
    Bilinmeyen kod gelirse varsayılan döner.
    """
    return WMO_KODLARI.get(kod, VARSAYILAN_DURUM)


async def hava_durumu_al(
    koordinat: Koordinat,
    http_client: httpx.AsyncClient
) -> HavaDurumuYanit:
    """
    Open-Meteo'dan anlık hava durumu çeker.
    """
    params = {
        "latitude": koordinat.enlem,
        "longitude": koordinat.boylam,
        "current": [
            "temperature_2m",
            "apparent_temperature",
            "relative_humidity_2m",
            "wind_speed_10m",
            "weather_code",
        ],
        "wind_speed_unit": "kmh",
        "timezone": "auto",
    }

    try:
        yanit = await http_client.get(
            OPEN_METEO_URL,
            params=params,
            timeout=10.0
        )
        yanit.raise_for_status()
        veri = yanit.json()

    except httpx.TimeoutException:
        raise HavaDurumuHata("Hava durumu servisi zaman aşımına uğradı")
    except httpx.HTTPStatusError as e:
        raise HavaDurumuHata(f"Hava durumu API hatası: {e.response.status_code}")
    except Exception as e:
        raise HavaDurumuHata(f"Hava durumu bağlantı hatası: {str(e)}")

    anlık = veri.get("current", {})
    durum, ikon = wmo_kod_coz(anlık.get("weather_code", -1))

    return HavaDurumuYanit(
        sehir=koordinat.sehir_adi,
        ulke=koordinat.ulke,
        sicaklik=round(anlık.get("temperature_2m", 0), 1),
        hissedilen=round(anlık.get("apparent_temperature", 0), 1),
        nem=anlık.get("relative_humidity_2m", 0),
        ruzgar_hizi=round(anlık.get("wind_speed_10m", 0), 1),
        durum=durum,
        durum_ikonu=ikon,
        enlem=koordinat.enlem,
        boylam=koordinat.boylam,
    )
```

---

### `app/main.py`

```python
from contextlib import asynccontextmanager
import httpx
from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.database import settings
from app.models import GeocodingHata, HavaDurumuHata
from app.services.geocoding import sehir_koordinat_al
from app.services.weather import hava_durumu_al
from app.services.cache import OnBellek


# ─── Lifespan ─────────────────────────────────────────────────────────────────
#
# Eski yöntem (deprecated):
#   @app.on_event("startup") / @app.on_event("shutdown")
#
# Yeni yöntem (FastAPI 0.93+): @asynccontextmanager ile lifespan
#
# Lifespan ne işe yarar?
# Uygulama başlarken yapılması gereken şeyler:
#   - HTTP client oluştur (bağlantı havuzu hazır olsun)
#   - Cache nesnesi oluştur
#   - Veritabanı bağlantısını aç (bu projede yok)
#
# Uygulama kapanırken:
#   - HTTP client'ı kapat (açık bağlantılar düzgünce kapansın)
#   - Kaynakları serbest bırak
#
# yield'den önce = startup, yield'den sonra = shutdown
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Uygulama başlarken bir kez çalışır
    http_client = httpx.AsyncClient()
    onbellek = OnBellek(ttl_saniye=settings.cache_ttl_saniye)

    # app.state: Uygulama boyunca paylaşılan global alan
    app.state.http_client = http_client
    app.state.onbellek = onbellek

    yield   # ← Uygulama burada çalışır

    # Shutdown: Uygulama kapanırken bir kez çalışır
    await http_client.aclose()


app = FastAPI(title=settings.app_name, lifespan=lifespan)
templates = Jinja2Templates(directory="templates")


# ─── Route'lar ────────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def anasayfa(request: Request):
    return templates.TemplateResponse(request=request, name="index.html")


@app.post("/ara", response_class=HTMLResponse)
async def hava_ara(
    request: Request,
    sehir: str = Form(...),
):
    """
    Kullanıcının girdiği şehri al, hava durumunu çek, göster.

    app.state üzerinden paylaşılan nesnelere eriş:
    - http_client: Bağlantı havuzu hazır AsyncClient
    - onbellek: Tekrar sorgularda API'ye gitme
    """
    sehir = sehir.strip()

    if not sehir:
        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context={"hata": "Lütfen bir şehir adı girin."}
        )

    # Cache anahtarı: şehri küçük harfe normalize et
    cache_anahtari = sehir.lower()

    # Cache'de var mı?
    onbellek: OnBellek = request.app.state.onbellek
    cachelenmis = onbellek.al(cache_anahtari)

    if cachelenmis:
        return templates.TemplateResponse(
            request=request,
            name="hava.html",
            context={"hava": cachelenmis, "cache_hit": True}
        )

    # Cache'de yok — API'den çek
    http_client: httpx.AsyncClient = request.app.state.http_client

    try:
        # Önce koordinat al, sonra hava durumu
        # Bu iki işlem sıralı — koordinat olmadan hava durumu alınamaz
        koordinat = await sehir_koordinat_al(sehir, http_client)
        hava = await hava_durumu_al(koordinat, http_client)

    except GeocodingHata as e:
        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context={"hata": str(e)}
        )
    except HavaDurumuHata as e:
        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context={"hata": str(e)}
        )

    # Cache'e kaydet
    onbellek.kaydet(cache_anahtari, hava)

    return templates.TemplateResponse(
        request=request,
        name="hava.html",
        context={"hava": hava, "cache_hit": False}
    )


@app.get("/coklu", response_class=HTMLResponse)
async def coklu_sehir_demo(request: Request):
    """
    asyncio.gather örneği: Birden fazla şehri paralel sorgular.
    Bu endpoint sadece demo amaçlı — async gücünü göstermek için.
    """
    import asyncio

    sehirler = ["Istanbul", "London", "Tokyo", "New York"]
    http_client: httpx.AsyncClient = request.app.state.http_client
    onbellek: OnBellek = request.app.state.onbellek

    async def tek_sehir_al(sehir: str):
        """
        Tek şehir için koordinat + hava durumu çeker.
        Hata olursa None döner — diğer şehirler etkilenmesin.
        """
        cache_anahtari = sehir.lower()
        cachelenmis = onbellek.al(cache_anahtari)
        if cachelenmis:
            return cachelenmis

        try:
            koordinat = await sehir_koordinat_al(sehir, http_client)
            hava = await hava_durumu_al(koordinat, http_client)
            onbellek.kaydet(cache_anahtari, hava)
            return hava
        except Exception:
            return None

    # asyncio.gather: Tüm coroutine'leri aynı anda başlatır
    # return_exceptions=True: Biri hata verse diğerleri devam eder
    sonuclar = await asyncio.gather(
        *[tek_sehir_al(s) for s in sehirler],
        return_exceptions=True
    )

    # None ve exception'ları filtrele
    havalar = [s for s in sonuclar if s and not isinstance(s, Exception)]

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"coklu_havalar": havalar}
    )
```

---

## Template'ler

### `templates/base.html`

```html
<!DOCTYPE html>
<html lang="tr">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{% block title %}Hava Durumu{% endblock %}</title>
    <script src="https://cdn.jsdelivr.net/npm/@tailwindcss/browser@4"></script>
    <script src="https://cdn.jsdelivr.net/npm/htmx.org@2.0.10/dist/htmx.min.js"
            integrity="sha384-H5SrcfygHmAuTDZphMHqBJLc3FhssKjG7w/CeCpFReSfwBWDTKpkzPP8c+cLsK+V"
            crossorigin="anonymous"></script>
</head>
<body class="bg-gradient-to-br from-blue-50 to-sky-100 min-h-screen">
    <nav class="bg-white/80 backdrop-blur border-b border-white/50 px-6 py-4">
        <div class="max-w-2xl mx-auto flex items-center justify-between">
            <a href="/" class="text-lg font-bold text-blue-700">🌤️ Hava Durumu</a>
            <a href="/coklu" class="text-sm text-blue-500 hover:underline">
                Dünya Şehirleri →
            </a>
        </div>
    </nav>
    <main class="max-w-2xl mx-auto px-6 py-10">
        {% block content %}{% endblock %}
    </main>
</body>
</html>
```

---

### `templates/index.html`

```html
{% extends "base.html" %}
{% block title %}Hava Durumu Sorgula{% endblock %}

{% block content %}
<div class="bg-white/90 backdrop-blur rounded-3xl shadow-sm border border-white p-8 mb-6">
    <h1 class="text-3xl font-bold text-gray-800 mb-2">Hava Durumu</h1>
    <p class="text-gray-500 mb-6">Şehir adı girerek anlık hava durumunu öğren.</p>

    <form hx-post="/ara"
          hx-target="#sonuc"
          hx-swap="innerHTML"
          hx-indicator="#yukleniyor"
          class="flex gap-3">
        <input type="text"
               name="sehir"
               placeholder="İstanbul, Ankara, London..."
               required
               class="flex-1 border border-gray-200 rounded-xl px-4 py-3
                      focus:outline-none focus:ring-2 focus:ring-blue-400
                      bg-gray-50 text-gray-700">
        <button type="submit"
                class="bg-blue-600 hover:bg-blue-700 text-white
                       px-6 py-3 rounded-xl font-medium transition-colors cursor-pointer">
            Sorgula
        </button>
    </form>

    <div id="yukleniyor" class="htmx-indicator mt-4 text-blue-400 text-sm text-center">
        ⏳ Hava durumu alınıyor...
    </div>

    {% if hata %}
    <div class="mt-4 bg-red-50 border border-red-200 rounded-xl p-4 text-red-700 text-sm">
        ⚠️ {{ hata }}
    </div>
    {% endif %}
</div>

<div id="sonuc"></div>

{% if coklu_havalar %}
<div class="space-y-3">
    <h2 class="text-lg font-semibold text-gray-700">Dünya Şehirleri</h2>
    {% for hava in coklu_havalar %}
    <div class="bg-white/90 rounded-2xl border border-white shadow-sm p-4
                flex items-center justify-between">
        <div>
            <span class="text-2xl mr-2">{{ hava.durum_ikonu }}</span>
            <span class="font-semibold text-gray-800">{{ hava.sehir }}</span>
            <span class="text-gray-400 text-sm ml-1">{{ hava.ulke }}</span>
        </div>
        <div class="text-right">
            <p class="text-2xl font-bold text-gray-800">{{ hava.sicaklik }}°C</p>
            <p class="text-xs text-gray-400">{{ hava.durum }}</p>
        </div>
    </div>
    {% endfor %}
</div>
{% endif %}

{% endblock %}
```

---

### `templates/hava.html`

```html
{% extends "base.html" %}
{% block title %}{{ hava.sehir }} Hava Durumu{% endblock %}

{% block content %}
<div class="bg-white/90 backdrop-blur rounded-3xl shadow-sm border border-white p-8">

    {% if cache_hit %}
    <div class="text-xs text-blue-400 mb-4">⚡ Önbellekten geldi</div>
    {% endif %}

    <!-- Şehir ve durum -->
    <div class="text-center mb-8">
        <div class="text-7xl mb-3">{{ hava.durum_ikonu }}</div>
        <h1 class="text-3xl font-bold text-gray-800">{{ hava.sehir }}</h1>
        <p class="text-gray-400">{{ hava.ulke }}</p>
        <p class="text-xl text-gray-600 mt-2">{{ hava.durum }}</p>
    </div>

    <!-- Sıcaklık -->
    <div class="text-center mb-8">
        <p class="text-7xl font-thin text-blue-700">{{ hava.sicaklik }}°</p>
        <p class="text-gray-400 mt-1">Hissedilen {{ hava.hissedilen }}°C</p>
    </div>

    <!-- Detaylar -->
    <div class="grid grid-cols-2 gap-4">
        <div class="bg-blue-50 rounded-2xl p-4 text-center">
            <p class="text-3xl font-semibold text-blue-700">%{{ hava.nem }}</p>
            <p class="text-sm text-gray-500 mt-1">Nem</p>
        </div>
        <div class="bg-blue-50 rounded-2xl p-4 text-center">
            <p class="text-3xl font-semibold text-blue-700">{{ hava.ruzgar_hizi }}</p>
            <p class="text-sm text-gray-500 mt-1">Rüzgar (km/h)</p>
        </div>
    </div>

    <!-- Geri dön -->
    <div class="mt-6 text-center">
        <a href="/"
           class="text-blue-500 hover:underline text-sm">
            ← Başka şehir sorgula
        </a>
    </div>
</div>
{% endblock %}
```

---

## Clean Code Prensipleri — Bu Derste Uyguladıklarımız

### 1. Tek Sorumluluk (Single Responsibility)

```python
# ❌ Kötü: Bir fonksiyon her şeyi yapıyor
async def hava_getir_ve_goster(sehir, request):
    # geocoding...
    # API çağrısı...
    # cache kontrolü...
    # template render...
    pass

# ✅ İyi: Her şey kendi yerinde
# geocoding.py   → sadece koordinat
# weather.py     → sadece hava durumu
# cache.py       → sadece önbellekleme
# main.py        → sadece koordinasyon
```

### 2. Magic Number Yok

```python
# ❌ Kötü
if kod == 0:
    return "Açık"
elif kod == 95:
    return "Fırtına"

# ✅ İyi — sabiti adlandır
WMO_KODLARI = {0: ("Açık", "☀️"), 95: ("Fırtına", "⛈️")}
durum, ikon = WMO_KODLARI.get(kod, ("Bilinmiyor", "🌡️"))
```

### 3. Erken Return (Early Return)

```python
# ❌ Kötü — iç içe if'ler
async def hava_ara(sehir):
    if sehir:
        cachelenmis = cache.al(sehir)
        if cachelenmis:
            # uzun kod...
        else:
            # daha uzun kod...

# ✅ İyi — erken return ile düzleştir
async def hava_ara(sehir):
    if not sehir:
        return hata_yaniti("Şehir boş")

    cachelenmis = cache.al(sehir)
    if cachelenmis:
        return cachelenmis

    # Ana iş mantığı iç içe if olmadan düz ilerler
```

### 4. Bağımlılık Enjeksiyonu (http_client dışarıdan geliyor)

```python
# ❌ Kötü — her çağrıda yeni client, bağlantı havuzu yok
async def koordinat_al(sehir):
    async with httpx.AsyncClient() as client:   # Her seferinde aç/kapat
        return await client.get(...)

# ✅ İyi — client dışarıdan geliyor, paylaşılıyor
async def koordinat_al(sehir, http_client: httpx.AsyncClient):
    return await http_client.get(...)           # Hazır bağlantıyı kullan
```

### 5. Özel Exception Sınıfları

```python
# ❌ Kötü — genel Exception yakala
try:
    ...
except Exception as e:
    return f"Hata: {e}"    # Ne hatası? Bilinmiyor.

# ✅ İyi — ne tür hata olduğunu bil
try:
    ...
except GeocodingHata as e:
    return f"Şehir bulunamadı: {e}"
except HavaDurumuHata as e:
    return f"Hava servisi hatası: {e}"
```

---

## Çalıştırma ve Test

```bash
docker compose up --build
```

Test akışı:
1. http://localhost:8000 → "Istanbul" gir
2. Tekrar "Istanbul" gir → "⚡ Önbellekten geldi" göreceksin
3. http://localhost:8000/coklu → 4 şehir paralel sorgulanır

---

## İsteğe Bağlı Geliştirmeler

- [ ] 5 günlük tahmin ekle: Open-Meteo `daily` parametresiyle çalışır
- [ ] Cache istatistiği: Kaç istek cache'den, kaçı API'den?
- [ ] Şehir araması için HTMX live search ekle (yazarken önerir)
- [ ] `asyncio.gather` ile birden fazla şehri karşılaştırma sayfası yap

---

## Özet

Bu derste şunları yaptın:

- `async/await` ve event loop mantığını kavradı
- `httpx.AsyncClient` ile async HTTP istekleri attı
- `asyncio.gather` ile paralel API çağrıları yaptı
- `lifespan` ile uygulama başlangıç/bitiş yönetimi kurdu
- `dataclass` ve `BaseModel` farkını öğrendi
- In-memory cache yazıp entegre etti
- Tek sorumluluk, erken return, magic number gibi clean code prensiplerini uyguladı

---

## Bir Sonraki Ders

**Ders 6: Veritabanı Mimarisi + Alembic Migration**

Bağımsız yeni bir proje: Basit muhasebe defteri. Çok tablolu ilişkiler, foreign key'ler, Alembic ile migration — kod değiştikçe veritabanı şeması nasıl güvenle güncellenir.

---

*`async` öğrenmek zor görünebilir ama fikir basit: "Beklerken boş durma, başka işe bak." Bu fikri kavradığında geri kalan sözdizimi kendiliğinden oturur.*
