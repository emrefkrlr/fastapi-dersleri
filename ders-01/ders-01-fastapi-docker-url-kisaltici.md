# Ders 1 — FastAPI + Docker ile URL Kısaltıcı

> **Seviye:** Başlangıç → Orta | **Süre:** 3-5 saat | **Proje:** Çalışan bir URL kısaltma servisi
>
> ⚠️ **Versiyon notu:** Bu dokümandaki tüm versiyon bilgileri Mayıs 2025 itibarıyla PyPI ve resmi GitHub repolarından kontrol edilmiştir.

---

## Bu Derste Ne Öğreneceksin?

- macOS 12 Monterey'de Docker kurulumu (OrbStack bu versiyona kurulmuyor, ne yapacağız?)
- Dockerfile'ı satır satır okuyup anlama
- Docker içinde canlı kod geliştirme (dosya kaydet → otomatik yenile)
- FastAPI'nin Django'dan farkı ve neden daha temiz mimari kuruyor
- Tip güvenliği (type hints) nedir, neden önemli
- Pydantic ile veri doğrulama
- SQLite + SQLAlchemy ile veritabanı bağlantısı
- REST API tasarımı

---

## 1. Ortam Kurulumu

### Senin Durumun: macOS 12 Monterey

OrbStack minimum **macOS 13 (Ventura)** gerektiriyor. Senin sistemin macOS 12 olduğu için OrbStack kurulmaz.

İki seçeneğin var:

**Seçenek A: Docker Desktop (Önerilen)**

macOS 12 Monterey için çalışan son sürüm **Docker Desktop 4.41.2**'dir. Daha yeni sürümler macOS 13+ gerektiriyor.

1. https://docs.docker.com/desktop/release-notes/#4412 adresine git
2. Intel Mac için `.dmg` dosyasını indir
3. Kur ve başlat

**Seçenek B: Colima (Hafif Alternatif)**

Colima, Docker Desktop'tan çok daha az RAM kullanan, terminal tabanlı bir Docker motoru. OrbStack'in yapamadığı şeyi yapıyor: macOS 12 destekliyor.

```bash
# Homebrew kurulu değilse önce onu kur:
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# Colima ve Docker CLI'ı kur
brew install colima docker docker-compose

# Colima'yı başlat (RAM limitini kendin belirle)
colima start --cpu 2 --memory 3
```

> 8GB RAM'in varsa `--memory 3` yeterli. Docker Desktop bunu söylemeden 4GB alır.

**Doğrulama (her iki seçenek için):**

```bash
docker --version
# Docker version 24.x.x veya üzeri çıkmalı

docker run hello-world
# "Hello from Docker!" mesajını görmelisin
```

---

## 2. Güncel Paket Versiyonları

Dersi yazmadan önce tüm paket versiyonlarını PyPI ve GitHub'dan kontrol ettim:

| Paket | Kullanacağımız Versiyon | Güncel Versiyon (Mayıs 2025) | Kaynak |
|---|---|---|---|
| `fastapi[standard]` | `0.115.12` | `0.136.1` | [pypi.org/project/fastapi](https://pypi.org/project/fastapi/) |
| `sqlalchemy` | `2.0.40` | `2.0.49` | [pypi.org/project/SQLAlchemy](https://pypi.org/project/SQLAlchemy/) |
| `pydantic-settings` | `2.9.1` | `2.14.0` | [pypi.org/project/pydantic-settings](https://pypi.org/project/pydantic-settings/) |

> **Neden en son değil de biraz geride?** Yeni çıkan bir versiyon bazen beklenmedik hatalar getirir. Birkaç hafta beklemek, topluluğun hataları bulup raporlamasını sağlar. Küçük projeler için en son versiyonu kullanmak da sorun değil, ama alışkanlık olarak biraz geride kalmak iyidir.

> **Neden requirements'ta `uvicorn` yok?** `fastapi[standard]` kurduğunda uvicorn otomatik geliyor. Ayrıca yazmana gerek yok.

---

## 3. Proje Yapısı

İyi bir Python projesi, dosyaların ne işe yaradığının adından belli olduğu yapıdadır.

```
url-kisaltici/
│
├── app/                        # Tüm uygulama kodu burada
│   ├── __init__.py             # Bu klasörü Python paketi yapar
│   ├── main.py                 # FastAPI uygulaması, route'lar
│   ├── models.py               # Veritabanı tabloları (SQLAlchemy)
│   ├── schemas.py              # Veri doğrulama (Pydantic)
│   ├── database.py             # Veritabanı bağlantısı
│   └── utils.py                # Yardımcı fonksiyonlar (kısa kod üretimi)
│
├── Dockerfile                  # Container nasıl oluşturulur
├── docker-compose.yml          # Servisler ve ayarlar
├── requirements.txt            # Python bağımlılıkları
├── .env                        # Ortam değişkenleri (git'e ekleme!)
├── .gitignore                  # Git'in görmezden geleceği dosyalar
└── .env.example                # .env şablonu (git'e ekle)
```

**Şimdi bu klasörü oluştur:**

```bash
mkdir url-kisaltici
cd url-kisaltici
mkdir app
touch app/__init__.py app/main.py app/models.py app/schemas.py app/database.py app/utils.py
touch Dockerfile docker-compose.yml requirements.txt .env .env.example .gitignore
```

---

## 4. Bağımlılıklar

`requirements.txt` dosyasını aç ve şunu yaz:

```
fastapi[standard]==0.115.12
sqlalchemy==2.0.40
pydantic-settings==2.9.1
```

**Neden `fastapi[standard]`?**

`fastapi[standard]` kurduğunda şunlar otomatik gelir: uvicorn, python-multipart (form işleme), email-validator, httpx. Bunları tek tek yazmak zorunda kalmıyorsun.

---

## 5. Docker Dosyaları

### 5.1 Dockerfile

Bu dosya "bu container nasıl oluşturulur" talimatlarıdır. Her satırı açıklıyorum:

```dockerfile
# Python 3.12'nin slim versiyonunu base image olarak kullan.
# "slim" = gereksiz sistem araçları olmayan, küçük imaj (~150MB).
# Alpine kullanma — binary uyumsuzluk sorunları çıkarır.
FROM python:3.12-slim

# Container içinde çalışma dizinini ayarla.
# Bundan sonraki tüm komutlar bu klasörde çalışır.
WORKDIR /app

# ÖNCE sadece requirements.txt kopyala.
# Neden? Docker her satırı cache'ler. Kod değişince
# requirements değişmediği sürece pip install tekrar çalışmaz.
# Bu build süresini çok kısaltır.
COPY requirements.txt .

# Bağımlılıkları yükle.
# --no-cache-dir = gereksiz cache dosyaları oluşturma, imaj küçük kalsın
RUN pip install --no-cache-dir -r requirements.txt

# Şimdi uygulama kodunu kopyala.
# Bu katman en sık değişir, bu yüzden en sona bıraktık.
COPY . .

# Container dışarıya 8000 portunu açar.
# Bu bilgilendirme amaçlı — asıl port açma docker-compose'da olur.
EXPOSE 8000

# Container başladığında çalışacak komut.
# --host 0.0.0.0 = container dışından erişime izin ver
# --reload = kod değişince otomatik yeniden başla (geliştirme için)
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
```

### 5.2 docker-compose.yml

> **Önemli not:** Eski kaynaklarda `version: "3.9"` gibi satırlar görürsün. Bu artık **obsolete** (geçersiz/eski). Docker Compose v2.25+ bu satırı görünce uyarı veriyor. Hiç yazma.

```yaml
services:
  api:
    build: .
    container_name: url-kisaltici-api

    # sol:sağ — sol = senin makinende, sağ = container içinde
    ports:
      - "8000:8000"

    # Volume: senin klasörünü container içine "monte" eder.
    # Dosya kaydettiğinde container içinde anında görünür.
    # Bu sayede --reload çalışır, container yeniden build etmek gerekmez.
    volumes:
      - .:/app

    env_file:
      - .env

    # Container çöküp düşerse otomatik yeniden başlat
    restart: unless-stopped
```

### 5.3 .gitignore

```
# Ortam değişkenleri — asla git'e gönderme
.env

# Python
__pycache__/
*.pyc
*.pyo
.venv/

# Veritabanı
*.db
*.sqlite3

# macOS
.DS_Store

# IDE
.vscode/
.idea/
```

### 5.4 .env ve .env.example

`.env` dosyası (git'e gönderilmez):

```
APP_NAME=URL Kısaltıcı
DEBUG=true
DATABASE_URL=sqlite:///./kisaltici.db
BASE_URL=http://localhost:8000
SECRET_KEY=gelistirme-icin-rastgele-bir-anahtar-buraya
```

`.env.example` dosyası (git'e gönderilir, değerler olmadan):

```
APP_NAME=URL Kısaltıcı
DEBUG=true
DATABASE_URL=sqlite:///./kisaltici.db
BASE_URL=http://localhost:8000
SECRET_KEY=buraya-guclu-bir-anahtar-yaz
```

---

## 6. Uygulama Kodu

### 6.1 Ayarlar ve Veritabanı Bağlantısı — `app/database.py`

```python
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """
    Pydantic Settings, .env dosyasını otomatik okur.
    Her değişken tip kontrollüdür — yanlış tip gelirse hata verir.
    """
    app_name: str = "URL Kısaltıcı"
    debug: bool = False
    database_url: str = "sqlite:///./kisaltici.db"
    base_url: str = "http://localhost:8000"
    secret_key: str

    # Pydantic v2 stili — eski "class Config:" artık deprecated
    model_config = {"env_file": ".env", "case_sensitive": False}


# Uygulama genelinde tek bir settings nesnesi
settings = Settings()

# check_same_thread=False: SQLite'ın thread kısıtlamasını kaldırır
engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False}
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Tüm modeller bu sınıftan türeyecek."""
    pass


def get_db():
    """
    FastAPI bağımlılık enjeksiyonu için veritabanı oturumu sağlar.
    yield: istek bitince veritabanını otomatik kapatır.
    try/finally: hata olsa bile bağlantı kapatılır.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

**Burada öğrenilecek kavramlar:**

- **`BaseSettings`**: Ortam değişkenlerini Python sınıflarına bağlar. `.env` dosyası değişse de kod değişmez.
- **`model_config`**: Pydantic v2 stili. Eski kaynaklarda gördüğün `class Config:` artık deprecated.
- **`yield` ile dependency**: `get_db` bir jeneratördür. `yield`'den önce veritabanı açılır, sonra kapatılır. FastAPI bunu otomatik yönetir.

---

### 6.2 Veritabanı Modeli — `app/models.py`

```python
from datetime import datetime
from sqlalchemy import String, DateTime, Integer, func
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base


class KisaURL(Base):
    """
    SQLAlchemy 2.0 stili: Mapped[] ile tip güvenli kolonlar.
    Eskiden: Column(String) — yeni stil: Mapped[str]
    Fark: IDE sana ne döneceğini bilir, hata yakalamak kolaylaşır.
    """
    __tablename__ = "kisa_urllar"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    orijinal_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    kod: Mapped[str] = mapped_column(String(10), unique=True, index=True, nullable=False)
    tiklama_sayisi: Mapped[int] = mapped_column(Integer, default=0)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now()
    )

    def __repr__(self) -> str:
        return f"<KisaURL kod={self.kod} url={self.orijinal_url[:30]}...>"
```

**Neden `Mapped[]` kullanıyoruz?**

```python
# ESKİ STIL (SQLAlchemy 1.x — hala çalışır ama IDE körleşir)
class Eski(Base):
    id = Column(Integer, primary_key=True)
    url = Column(String)  # IDE: url ne tipte? Bilmiyorum.

# YENİ STIL (SQLAlchemy 2.0 — tip güvenli)
class Yeni(Base):
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    url: Mapped[str] = mapped_column(String)  # IDE: url str. Otomatik tamamlama çalışır.
```

---

### 6.3 Şemalar — `app/schemas.py`

```python
from datetime import datetime
from pydantic import BaseModel, HttpUrl, field_validator


class URLOlusturIstek(BaseModel):
    """
    Kullanıcı bize URL gönderirken bu format beklenir.
    Pydantic otomatik doğrular — geçersiz URL gelirse 422 döner.
    """
    url: HttpUrl


class URLYanit(BaseModel):
    orijinal_url: str
    kisa_url: str
    kod: str
    tiklama_sayisi: int
    olusturulma_zamani: datetime

    # Pydantic v2 stili — eski "class Config: orm_mode = True" artık yok
    model_config = {"from_attributes": True}
```

**Şema vs Model farkı:**

- **Model** (`models.py`): Veritabanı tablosudur. Disk üzerinde yaşar.
- **Şema** (`schemas.py`): API'nin konuştuğu dildir. HTTP isteği/yanıtıdır.

Bunları ayırmak başlangıçta gereksiz gibi görünür. Ama projen büyüyünce hayat kurtarır — veritabanında tuttuğun her şeyi dışarıya açmak zorunda değilsin.

---

### 6.4 Yardımcı Fonksiyonlar — `app/utils.py`

```python
import secrets
import string
from sqlalchemy.orm import Session
from app.models import KisaURL


KARAKTERLER = string.ascii_letters + string.digits  # a-z, A-Z, 0-9


def kisa_kod_uret(uzunluk: int = 6) -> str:
    """
    Kriptografik olarak güvenli rastgele kod üretir.

    secrets.choice neden random.choice değil?
    - random modülü tahmin edilebilir (seed'e dayalı)
    - secrets modülü işletim sisteminin güvenli rastgele sayı üreticisini kullanır
    """
    return "".join(secrets.choice(KARAKTERLER) for _ in range(uzunluk))


def benzersiz_kod_uret(db: Session, uzunluk: int = 6) -> str:
    """
    Veritabanında olmayan benzersiz bir kod üretene kadar dener.
    62^6 = 56 milyar olası kombinasyon — çakışma neredeyse imkansız,
    ama yine de kontrol ediyoruz.
    """
    while True:
        kod = kisa_kod_uret(uzunluk)
        mevcut = db.query(KisaURL).filter(KisaURL.kod == kod).first()
        if not mevcut:
            return kod
```

---

### 6.5 Ana Uygulama — `app/main.py`

```python
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.database import engine, get_db, Base, settings
from app.models import KisaURL
from app.schemas import URLOlusturIstek, URLYanit
from app.utils import benzersiz_kod_uret

# Veritabanı tablolarını oluştur (yoksa)
# Gerçek projede Alembic migration kullanırsın — Ders 7'de göreceğiz
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title=settings.app_name,
    description="URL kısaltma servisi",
    version="1.0.0",
)


@app.get("/")
def anasayfa():
    return {
        "servis": settings.app_name,
        "durum": "çalışıyor",
        "dokumantasyon": "/docs",
    }


@app.post("/kisalt", response_model=URLYanit, status_code=status.HTTP_201_CREATED)
def url_kisalt(istek: URLOlusturIstek, db: Session = Depends(get_db)):
    """
    - istek: Pydantic otomatik doğrular, geçersizse 422 döner
    - db: FastAPI get_db'yi çağırır, bize Session verir, bitince kapatır
    - Depends() = bağımlılık enjeksiyonu
    """
    orijinal_url = str(istek.url)

    # Aynı URL daha önce kısaltıldı mı?
    mevcut = db.query(KisaURL).filter(KisaURL.orijinal_url == orijinal_url).first()
    if mevcut:
        return URLYanit(
            orijinal_url=mevcut.orijinal_url,
            kisa_url=f"{settings.base_url}/{mevcut.kod}",
            kod=mevcut.kod,
            tiklama_sayisi=mevcut.tiklama_sayisi,
            olusturulma_zamani=mevcut.olusturulma_zamani,
        )

    kod = benzersiz_kod_uret(db)
    yeni_kayit = KisaURL(orijinal_url=orijinal_url, kod=kod)
    db.add(yeni_kayit)
    db.commit()
    db.refresh(yeni_kayit)  # Veritabanının doldurduğu alanları (id, zaman) al

    return URLYanit(
        orijinal_url=yeni_kayit.orijinal_url,
        kisa_url=f"{settings.base_url}/{yeni_kayit.kod}",
        kod=yeni_kayit.kod,
        tiklama_sayisi=yeni_kayit.tiklama_sayisi,
        olusturulma_zamani=yeni_kayit.olusturulma_zamani,
    )


@app.get("/istatistik/{kod}", response_model=URLYanit)
def url_istatistik(kod: str, db: Session = Depends(get_db)):
    kayit = db.query(KisaURL).filter(KisaURL.kod == kod).first()
    if not kayit:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"'{kod}' koduna ait kayıt bulunamadı"
        )
    return URLYanit(
        orijinal_url=kayit.orijinal_url,
        kisa_url=f"{settings.base_url}/{kayit.kod}",
        kod=kayit.kod,
        tiklama_sayisi=kayit.tiklama_sayisi,
        olusturulma_zamani=kayit.olusturulma_zamani,
    )


@app.get("/{kod}")
def url_yonlendir(kod: str, db: Session = Depends(get_db)):
    kayit = db.query(KisaURL).filter(KisaURL.kod == kod).first()
    if not kayit:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"'{kod}' koduna ait URL bulunamadı"
        )
    kayit.tiklama_sayisi += 1
    db.commit()
    return RedirectResponse(url=kayit.orijinal_url, status_code=307)
```

> **Dikkat:** `/istatistik/{kod}` route'u `/kisalt` route'undan **önce** tanımlandı. FastAPI route'ları yukarıdan aşağıya eşleştirir. `/{kod}` en alta yazılmazsa "istatistik" kelimesi bir kısa kod olarak algılanır.

---

## 7. Çalıştırma

### İlk build:

```bash
docker compose up --build
```

### Günlük kullanım:

```bash
docker compose up -d        # arka planda başlat
docker compose logs -f      # logları takip et
docker compose down         # durdur
```

### Kod değiştirince:

Volume mount sayesinde dosyayı kaydetmen yeterli — container yeniden build etmene gerek yok.

Requirements.txt değiştirirsen yeniden build etmen gerekir:

```bash
docker compose up --build
```

---

## 8. Test Etme

```
http://localhost:8000/docs   ← Swagger arayüzü, buradan test edebilirsin
```

### curl ile:

```bash
# URL kısalt
curl -X POST http://localhost:8000/kisalt \
  -H "Content-Type: application/json" \
  -d '{"url": "https://www.google.com/search?q=fastapi+turkce+kaynak"}'

# İstatistik
curl http://localhost:8000/istatistik/aB3xK9

# Yönlendirme
curl -L http://localhost:8000/aB3xK9
```

---

## 9. Django ile Karşılaştırma

| Django | FastAPI | Açıklama |
|---|---|---|
| `urls.py` + `views.py` | Decorator + fonksiyon | Daha az dosya atlama |
| `forms.py` | Pydantic şemaları | Çok daha güçlü tip sistemi |
| `request.POST['alan']` | Fonksiyon parametresi | FastAPI otomatik parse eder |
| `Model.objects.filter()` | `db.query(Model).filter()` | Benzer ama farklı sözdizimi |
| `JsonResponse({})` | `return {}` | FastAPI dict'i otomatik JSON yapar |
| Middleware | `Depends()` | Test edilmesi çok daha kolay |

---

## 10. Neyi İyi Yaptık, Neyi Neden?

1. **`secrets.choice` kullandık** — `random` tahmin edilebilir, güvenlik açığıdır.
2. **`database.py`'yi ayırdık** — test yazarken mock database kolay kullanılır.
3. **Şema/model ayrımı yaptık** — veritabanındaki her şeyi dışarıya açmak zorunda değilsin.
4. **Aynı URL'yi tekrar kaydetmedik** — veritabanı kirlenmez.
5. **`db.refresh()` kullandık** — `commit()` sonrası nesne bayatlar, `refresh()` güncel hali getirir.
6. **`model_config` kullandık** — Pydantic v2'nin güncel stili, eski `class Config:` deprecated.

---

## 11. İsteğe Bağlı Geliştirmeler

- [ ] Kullanıcı özel kod belirleyebilsin: `ozel_kod: Optional[str] = None` ekle
- [ ] URL'nin son kullanma tarihi olsun
- [ ] Tüm kısa URL'leri listeleyen `GET /liste` endpoint'i ekle
- [ ] Route sırası neden önemli? `/istatistik/{kod}` ile `/{kod}`'u yer değiştir, ne olduğunu gözlemle

---

## Özet

Bu derste şunları yaptın:

- macOS 12 için doğru Docker kurulumunu seçti
- `version` alanı olmayan güncel docker-compose yazdı
- Volume mount ile container içinde canlı geliştirme kurdu
- FastAPI + SQLAlchemy 2.0 + Pydantic v2 stiliyle tip güvenli bir API yazdı
- Bağımlılık enjeksiyonu (`Depends`) mantığını öğrendi

---

## Bir Sonraki Ders

**Ders 2: Tailwind CSS + HTMX — JavaScript Yazmadan Modern Arayüz**

Bu URL kısaltıcıya web arayüzü ekleyeceğiz. Tailwind ile modern görünümlü, HTMX ile sayfa yenilemeden çalışan bir frontend — tek satır JavaScript yazmadan.

---

*Takıldığın yer olursa: hata mesajını stack trace ile birlikte kopyalayıp yapay zekaya yapıştır. Stack trace olmadan sormak, belirtisiz hastayı tanılamak gibidir.*
