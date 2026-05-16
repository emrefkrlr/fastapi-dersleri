# Ders 6 — Veritabanı Mimarisi + Alembic Migration

> **Seviye:** Orta → İleri | **Süre:** 4-6 saat | **Proje:** Çok tablolu basit muhasebe defteri
>
> ⚠️ **Versiyon notu:** Tüm versiyonlar Mayıs 2025 itibarıyla resmi kaynaklardan kontrol edilmiştir.
>
> | Paket | Versiyon | Kaynak |
> |---|---|---|
> | `fastapi[standard]` | `0.115.12` | [pypi.org/project/fastapi](https://pypi.org/project/fastapi) |
> | `sqlalchemy` | `2.0.40` | [pypi.org/project/SQLAlchemy](https://pypi.org/project/SQLAlchemy) |
> | `alembic` | `1.16.1` | [pypi.org/project/alembic](https://pypi.org/project/alembic) |
> | `pydantic-settings` | `2.9.1` | [pypi.org/project/pydantic-settings](https://pypi.org/project/pydantic-settings) |
> | `jinja2` | `3.1.6` | [pypi.org/project/Jinja2](https://pypi.org/project/Jinja2) |

> ⚠️ **Alembic versiyon uyarısı:** `1.15.0` geri çekildi (`alembic init` hatası nedeniyle). `1.16.1` kullan.

---

## Bu Derste Ne Öğreneceksin?

- `Base.metadata.create_all()` neden production'da yetmez
- Alembic nedir, ne zaman kullanılır
- Migration nedir: "veritabanı şemasının git geçmişi"
- Docker içinde Alembic nasıl çalıştırılır
- Çok tablolu ilişkiler: one-to-many, many-to-many
- Mevcut veritabanına yeni kolon ekleme (migration ile)
- `upgrade` ve `downgrade` — ileri geri gitme

---

## Migration Nedir? Neden Gerekli?

Şimdiye kadar şunu kullandık:

```python
Base.metadata.create_all(bind=engine)
```

Bu kod "tablolar yoksa oluştur" der. Sorun şu: **var olan tablolara dokunmaz.**

```
Uygulama v1: kullanicilar tablosunda (id, isim, email) var
Uygulama v2: email_dogrulandi kolonu eklendi

Base.metadata.create_all() ne yapar?
→ Tablo zaten var, ATLAR. Yeni kolon eklenmez.
```

Production'da veri var, tabloyu silemezsin. Alembic bu sorunu çözer:

```
Migration = "Veritabanını bu halden şu hale getir" talimatı

Örnek migration:
  upgrade():   ALTER TABLE kullanicilar ADD COLUMN email_dogrulandi BOOLEAN
  downgrade(): ALTER TABLE kullanicilar DROP COLUMN email_dogrulandi
```

Her migration bir dosyadır. Git'e commit edilir. Hangi ortamda hangi versiyonda olduğun takip edilir. Tıpkı kod için `git log` gibi, veritabanı için `alembic history`.

---

## Proje: Muhasebe Defteri

Gelir ve gider kayıtları tutan, kategorilere göre filtreleyen, bakiye hesaplayan bir uygulama.

**Tablo yapısı:**

```
Kategori (id, ad, tur)          ← "Market", "Kira", "Maaş"
    │
    └── Islem (id, miktar, aciklama, tarih, kategori_id)
```

Bu "one-to-many" ilişki: Bir kategorinin birçok işlemi olabilir.

---

## Proje Yapısı

```
muhasebe/
│
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── models.py
│   ├── database.py
│   └── schemas.py
│
├── migrations/               ← Alembic bu klasörü yönetir
│   ├── env.py                ← Alembic ayar dosyası (düzenleyeceğiz)
│   ├── script.py.mako        ← Migration şablonu (dokunma)
│   └── versions/             ← Her migration bir dosya burada
│
├── templates/
│   ├── base.html
│   ├── index.html
│   └── partials/
│       └── islem_satiri.html
│
├── Dockerfile
├── docker-compose.yml
├── alembic.ini               ← Alembic ana ayar dosyası
├── requirements.txt
├── .env
├── .env.example
└── .gitignore
```

```bash
mkdir muhasebe
cd muhasebe
mkdir -p app templates/partials
touch app/__init__.py app/main.py app/models.py app/database.py app/schemas.py
touch templates/base.html templates/index.html
touch templates/partials/islem_satiri.html
touch Dockerfile docker-compose.yml requirements.txt .env .env.example .gitignore
# migrations/ klasörünü Alembic otomatik oluşturacak — şimdi oluşturma
```

---

## Bağımlılıklar

`requirements.txt`:

```
fastapi[standard]==0.115.12
sqlalchemy==2.0.40
alembic==1.16.1
pydantic-settings==2.9.1
jinja2==3.1.6
```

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
    container_name: muhasebe-api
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
APP_NAME=Muhasebe Defteri
DEBUG=true
DATABASE_URL=sqlite:///./muhasebe.db
```

`.env.example`:

```
APP_NAME=Muhasebe Defteri
DEBUG=true
DATABASE_URL=sqlite:///./muhasebe.db
```

`.gitignore`:

```
.env
__pycache__/
*.pyc
.venv/
*.db
*.sqlite3
.DS_Store
```

---

## Uygulama Kodu

### `app/database.py`

```python
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "Muhasebe Defteri"
    debug: bool = False
    database_url: str = "sqlite:///./muhasebe.db"

    model_config = {"env_file": ".env", "case_sensitive": False}


settings = Settings()

engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False}
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

---

### `app/models.py`

```python
from datetime import date
from decimal import Decimal
from enum import Enum as PyEnum
from sqlalchemy import String, Date, Numeric, Integer, ForeignKey, Enum, func, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class IslemTuru(PyEnum):
    """
    Python Enum → Veritabanında string olarak saklanır.
    Serbest string yerine enum kullanmak:
    - Geçersiz değerlerin girilmesini engeller
    - IDE otomatik tamamlama sağlar
    - Refactor kolaylaşır
    """
    GELIR = "gelir"
    GIDER = "gider"


class Kategori(Base):
    __tablename__ = "kategoriler"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    ad: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    tur: Mapped[IslemTuru] = mapped_column(
        Enum(IslemTuru), nullable=False
    )

    # One-to-many: Bir kategorinin birçok işlemi var
    # lazy="select": İşlemler sadece istenince yüklenir (varsayılan)
    islemler: Mapped[list["Islem"]] = relationship(
        "Islem",
        back_populates="kategori",
        cascade="all, delete-orphan",
        lazy="select"
    )

    def __repr__(self) -> str:
        return f"<Kategori {self.ad} ({self.tur.value})>"


class Islem(Base):
    __tablename__ = "islemler"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    # Numeric: Para birimi için float değil Decimal kullan
    # float'ın kayan nokta hatası olur: 0.1 + 0.2 = 0.30000000000000004
    # Numeric(10, 2): Toplam 10 hane, 2 ondalık → 99999999.99'a kadar
    miktar: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)

    aciklama: Mapped[str] = mapped_column(String(500), nullable=False)
    tarih: Mapped[date] = mapped_column(Date, nullable=False)

    kategori_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("kategoriler.id"), nullable=False
    )

    # Many-to-one: Birçok işlem bir kategoriye ait
    kategori: Mapped["Kategori"] = relationship(
        "Kategori", back_populates="islemler"
    )

    def __repr__(self) -> str:
        return f"<Islem {self.aciklama[:30]} {self.miktar}>"
```

**Neden `float` değil `Decimal`?**

```python
# float — kayan nokta hatası
fiyat = 0.1 + 0.2
print(fiyat)  # 0.30000000000000004  ← YANLIŞ

# Decimal — kesin hesap
from decimal import Decimal
fiyat = Decimal("0.1") + Decimal("0.2")
print(fiyat)  # 0.3  ← DOĞRU
```

Para hesabı yapıyorsan her zaman `Numeric` (veritabanında) ve `Decimal` (Python'da) kullan.

---

### `app/schemas.py`

```python
from datetime import date
from decimal import Decimal
from pydantic import BaseModel, field_validator
from app.models import IslemTuru


class KategoriOlustur(BaseModel):
    ad: str
    tur: IslemTuru


class KategoriYanit(BaseModel):
    id: int
    ad: str
    tur: IslemTuru

    model_config = {"from_attributes": True}


class IslemOlustur(BaseModel):
    miktar: Decimal
    aciklama: str
    tarih: date
    kategori_id: int

    @field_validator("miktar")
    @classmethod
    def miktar_pozitif_olmali(cls, v: Decimal) -> Decimal:
        if v <= 0:
            raise ValueError("Miktar sıfırdan büyük olmalı")
        return v


class IslemYanit(BaseModel):
    id: int
    miktar: Decimal
    aciklama: str
    tarih: date
    kategori: KategoriYanit

    model_config = {"from_attributes": True}


class Bakiye(BaseModel):
    toplam_gelir: Decimal
    toplam_gider: Decimal
    net_bakiye: Decimal
```

---

### `app/main.py`

```python
from datetime import date
from decimal import Decimal
from fastapi import FastAPI, Depends, Request, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db, settings
from app.models import Kategori, Islem, IslemTuru
from app.schemas import Bakiye

# Dikkat: Ders 1'den farklı olarak artık create_all KULLANMIYORUZ.
# Alembic tabloları yönetiyor — iki sistem çakışmasın.
# create_all → kaldırıldı

app = FastAPI(title=settings.app_name)
templates = Jinja2Templates(directory="templates")


# ─── Yardımcı fonksiyon ───────────────────────────────────────────────────────

def bakiye_hesapla(db: Session) -> Bakiye:
    """SQLAlchemy aggregate fonksiyonlarıyla bakiye hesapla."""
    gelir = db.query(
        func.sum(Islem.miktar)
    ).join(Kategori).filter(
        Kategori.tur == IslemTuru.GELIR
    ).scalar() or Decimal("0")

    gider = db.query(
        func.sum(Islem.miktar)
    ).join(Kategori).filter(
        Kategori.tur == IslemTuru.GIDER
    ).scalar() or Decimal("0")

    return Bakiye(
        toplam_gelir=gelir,
        toplam_gider=gider,
        net_bakiye=gelir - gider
    )


# ─── Sayfalar ─────────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
def anasayfa(request: Request, db: Session = Depends(get_db)):
    islemler = (
        db.query(Islem)
        .order_by(Islem.tarih.desc())
        .limit(20)
        .all()
    )
    kategoriler = db.query(Kategori).order_by(Kategori.ad).all()
    bakiye = bakiye_hesapla(db)

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "islemler": islemler,
            "kategoriler": kategoriler,
            "bakiye": bakiye,
        }
    )


# ─── Kategori işlemleri ───────────────────────────────────────────────────────

@app.post("/kategori/ekle")
def kategori_ekle(
    ad: str = Form(...),
    tur: str = Form(...),
    db: Session = Depends(get_db)
):
    yeni = Kategori(ad=ad.strip(), tur=IslemTuru(tur))
    db.add(yeni)
    db.commit()
    return RedirectResponse(url="/", status_code=303)


# ─── İşlem işlemleri ──────────────────────────────────────────────────────────

@app.post("/islem/ekle", response_class=HTMLResponse)
def islem_ekle(
    request: Request,
    miktar: str = Form(...),
    aciklama: str = Form(...),
    tarih: str = Form(...),
    kategori_id: int = Form(...),
    db: Session = Depends(get_db)
):
    """
    HTMX ile gönderilir — yeni işlem satırını HTML olarak döndürür.
    """
    try:
        miktar_decimal = Decimal(miktar)
        if miktar_decimal <= 0:
            raise ValueError("Sıfırdan büyük olmalı")
    except Exception:
        return HTMLResponse(
            '<p class="text-red-500 text-sm">Geçersiz miktar.</p>',
            status_code=400
        )

    yeni = Islem(
        miktar=miktar_decimal,
        aciklama=aciklama.strip(),
        tarih=date.fromisoformat(tarih),
        kategori_id=kategori_id,
    )
    db.add(yeni)
    db.commit()
    db.refresh(yeni)

    return templates.TemplateResponse(
        request=request,
        name="partials/islem_satiri.html",
        context={"islem": yeni}
    )


@app.delete("/islem/{islem_id}", response_class=HTMLResponse)
def islem_sil(
    islem_id: int,
    db: Session = Depends(get_db)
):
    kayit = db.query(Islem).filter(Islem.id == islem_id).first()
    if not kayit:
        raise HTTPException(status_code=404, detail="İşlem bulunamadı")
    db.delete(kayit)
    db.commit()
    return HTMLResponse("")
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
    <title>{% block title %}Muhasebe{% endblock %}</title>
    <script src="https://cdn.jsdelivr.net/npm/@tailwindcss/browser@4"></script>
    <script src="https://cdn.jsdelivr.net/npm/htmx.org@2.0.10/dist/htmx.min.js"
            integrity="sha384-H5SrcfygHmAuTDZphMHqBJLc3FhssKjG7w/CeCpFReSfwBWDTKpkzPP8c+cLsK+V"
            crossorigin="anonymous"></script>
</head>
<body class="bg-gray-50 min-h-screen">
    <nav class="bg-white border-b border-gray-200 px-6 py-4">
        <div class="max-w-4xl mx-auto">
            <a href="/" class="text-lg font-bold text-green-700">💰 Muhasebe Defteri</a>
        </div>
    </nav>
    <main class="max-w-4xl mx-auto px-6 py-8">
        {% block content %}{% endblock %}
    </main>
</body>
</html>
```

### `templates/index.html`

```html
{% extends "base.html" %}
{% block title %}Muhasebe Defteri{% endblock %}

{% block content %}

<!-- Bakiye kartları -->
<div class="grid grid-cols-3 gap-4 mb-8">
    <div class="bg-green-50 border border-green-200 rounded-2xl p-5 text-center">
        <p class="text-sm text-green-600 mb-1">Toplam Gelir</p>
        <p class="text-2xl font-bold text-green-700">{{ "%.2f"|format(bakiye.toplam_gelir) }} ₺</p>
    </div>
    <div class="bg-red-50 border border-red-200 rounded-2xl p-5 text-center">
        <p class="text-sm text-red-600 mb-1">Toplam Gider</p>
        <p class="text-2xl font-bold text-red-700">{{ "%.2f"|format(bakiye.toplam_gider) }} ₺</p>
    </div>
    <div class="bg-blue-50 border border-blue-200 rounded-2xl p-5 text-center">
        <p class="text-sm text-blue-600 mb-1">Net Bakiye</p>
        <p class="text-2xl font-bold {% if bakiye.net_bakiye >= 0 %}text-blue-700{% else %}text-red-700{% endif %}">
            {{ "%.2f"|format(bakiye.net_bakiye) }} ₺
        </p>
    </div>
</div>

<div class="grid grid-cols-3 gap-6">

    <!-- Sol: İşlem formu ve işlemler listesi -->
    <div class="col-span-2">
        <!-- İşlem ekleme formu -->
        <div class="bg-white rounded-2xl border border-gray-100 p-5 mb-5">
            <h2 class="font-semibold text-gray-700 mb-4">Yeni İşlem</h2>
            <form hx-post="/islem/ekle"
                  hx-target="#islem-listesi"
                  hx-swap="afterbegin"
                  hx-on::after-request="this.reset()"
                  class="space-y-3">

                <div class="grid grid-cols-2 gap-3">
                    <input type="number" name="miktar" placeholder="Miktar (₺)"
                           step="0.01" min="0.01" required
                           class="border border-gray-300 rounded-lg px-3 py-2 text-sm
                                  focus:outline-none focus:ring-2 focus:ring-green-400">
                    <input type="date" name="tarih" required
                           class="border border-gray-300 rounded-lg px-3 py-2 text-sm
                                  focus:outline-none focus:ring-2 focus:ring-green-400">
                </div>

                <input type="text" name="aciklama" placeholder="Açıklama" required
                       class="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm
                              focus:outline-none focus:ring-2 focus:ring-green-400">

                <div class="flex gap-3">
                    <select name="kategori_id" required
                            class="flex-1 border border-gray-300 rounded-lg px-3 py-2 text-sm
                                   focus:outline-none focus:ring-2 focus:ring-green-400">
                        <option value="">Kategori seç</option>
                        {% for k in kategoriler %}
                        <option value="{{ k.id }}">
                            {{ k.ad }} ({{ "Gelir" if k.tur.value == "gelir" else "Gider" }})
                        </option>
                        {% endfor %}
                    </select>
                    <button type="submit"
                            class="bg-green-600 hover:bg-green-700 text-white
                                   px-5 py-2 rounded-lg text-sm font-medium
                                   transition-colors cursor-pointer">
                        Ekle
                    </button>
                </div>
            </form>
        </div>

        <!-- İşlemler listesi -->
        <div id="islem-listesi" class="space-y-2">
            {% for islem in islemler %}
                {% include "partials/islem_satiri.html" %}
            {% else %}
                <p class="text-gray-400 text-sm text-center py-6">
                    Henüz işlem yok.
                </p>
            {% endfor %}
        </div>
    </div>

    <!-- Sağ: Kategori yönetimi -->
    <div>
        <div class="bg-white rounded-2xl border border-gray-100 p-5">
            <h2 class="font-semibold text-gray-700 mb-4">Kategoriler</h2>

            <form action="/kategori/ekle" method="post" class="space-y-2 mb-4">
                <input type="text" name="ad" placeholder="Kategori adı" required
                       class="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm
                              focus:outline-none focus:ring-2 focus:ring-green-400">
                <select name="tur" required
                        class="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm">
                    <option value="gelir">Gelir</option>
                    <option value="gider">Gider</option>
                </select>
                <button type="submit"
                        class="w-full bg-gray-800 hover:bg-gray-900 text-white
                               py-2 rounded-lg text-sm font-medium transition-colors cursor-pointer">
                    Ekle
                </button>
            </form>

            <div class="space-y-1">
                {% for k in kategoriler %}
                <div class="flex items-center justify-between text-sm py-1">
                    <span class="text-gray-700">{{ k.ad }}</span>
                    <span class="text-xs px-2 py-0.5 rounded-full
                        {% if k.tur.value == 'gelir' %}bg-green-100 text-green-700
                        {% else %}bg-red-100 text-red-700{% endif %}">
                        {{ "Gelir" if k.tur.value == "gelir" else "Gider" }}
                    </span>
                </div>
                {% endfor %}
            </div>
        </div>
    </div>

</div>
{% endblock %}
```

### `templates/partials/islem_satiri.html`

```html
<div id="islem-{{ islem.id }}"
     class="bg-white rounded-xl border border-gray-100 px-4 py-3
            flex items-center justify-between">
    <div class="flex items-center gap-3">
        <span class="text-xs px-2 py-0.5 rounded-full
            {% if islem.kategori.tur.value == 'gelir' %}bg-green-100 text-green-700
            {% else %}bg-red-100 text-red-700{% endif %}">
            {{ islem.kategori.ad }}
        </span>
        <span class="text-sm text-gray-700">{{ islem.aciklama }}</span>
        <span class="text-xs text-gray-400">{{ islem.tarih.strftime('%d.%m.%Y') }}</span>
    </div>
    <div class="flex items-center gap-3">
        <span class="font-semibold
            {% if islem.kategori.tur.value == 'gelir' %}text-green-700
            {% else %}text-red-700{% endif %}">
            {% if islem.kategori.tur.value == 'gelir' %}+{% else %}-{% endif %}
            {{ "%.2f"|format(islem.miktar) }} ₺
        </span>
        <button hx-delete="/islem/{{ islem.id }}"
                hx-target="#islem-{{ islem.id }}"
                hx-swap="outerHTML"
                hx-confirm="Bu işlemi silmek istediğinden emin misin?"
                class="text-gray-300 hover:text-red-400 transition-colors cursor-pointer">
            ✕
        </button>
    </div>
</div>
```

---

## Alembic Kurulumu — Adım Adım

Bu kısım dikkatli takip edilmeli. Sırasıyla yapılacak.

### Adım 1: Container başlat

```bash
docker compose up --build -d
```

### Adım 2: Container içinde Alembic'i başlat

```bash
docker compose exec api alembic init migrations
```

Bu komut şunları oluşturur:

```
alembic.ini          ← Ana ayar dosyası
migrations/
    env.py           ← Alembic ortam konfigürasyonu
    script.py.mako   ← Migration dosyası şablonu
    versions/        ← Migration dosyaları buraya gelecek
```

### Adım 3: `alembic.ini` düzenleme

Dosyayı aç, şu satırı bul ve değiştir:

```ini
# Eski — sabit URL:
sqlalchemy.url = driver://user:pass@localhost/dbname

# Yeni — .env'den okusun (boş bırak, env.py'de ayarlayacağız):
sqlalchemy.url =
```

Ayrıca migration dosyalarının tarihe göre sıralanması için şu satırı bul ve yorum işaretini kaldır:

```ini
# Eski:
# file_template = %%(year)d_%%(month).2d_%%(day).2d_%%(hour).2d%%(minute).2d-%%(rev)s_%%(slug)s

# Yeni (yorum kaldırıldı):
file_template = %%(year)d_%%(month).2d_%%(day).2d_%%(hour).2d%%(minute).2d-%%(rev)s_%%(slug)s
```

### Adım 4: `migrations/env.py` düzenleme

Alembic'in `.env` dosyasından DATABASE_URL'i okuması ve modellerimizi tanıması için `env.py`'yi şöyle düzenle:

```python
from logging.config import fileConfig
from sqlalchemy import engine_from_config, pool
from alembic import context

# ── Ekle: Uygulama modellerini ve ayarlarını içe aktar ──
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import Base, settings
from app.models import Kategori, Islem   # Tüm modelleri import et — autogenerate için şart

# ── Alembic config nesnesi ──
config = context.config

# ── Logging ayarı ──
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# ── Autogenerate için model metadata'sı ──
target_metadata = Base.metadata

# ── DATABASE_URL'i .env'den oku ──
config.set_main_option("sqlalchemy.url", settings.database_url)


def run_migrations_offline() -> None:
    """SQL dosyasına yaz (veritabanına bağlanmadan)."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Doğrudan veritabanına uygula."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
```

**Neden tüm modelleri import etmek zorundayız?**

`alembic revision --autogenerate` komutu SQLAlchemy'nin `Base.metadata`'sına bakarak "hangi tablolar var?" diye sorar. Eğer bir model import edilmemişse, Alembic o tabloyu görmez ve migration'a eklemez. Bu yaygın bir hatadır — ileride yeni model ekleyince bunu unutma.

### Adım 5: İlk migration'ı oluştur

```bash
docker compose exec api alembic revision --autogenerate -m "ilk_tablolar"
```

`migrations/versions/` altında yeni bir dosya oluştu. İçine bak:

```python
def upgrade() -> None:
    op.create_table('kategoriler',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('ad', sa.String(length=100), nullable=False),
        sa.Column('tur', sa.Enum('GELIR', 'GIDER', name='islemturu'), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    # ... islemler tablosu ...

def downgrade() -> None:
    op.drop_table('islemler')
    op.drop_table('kategoriler')
```

Alembic modellerimize bakarak bu kodu otomatik yazdı. Kontrol et, mantıklı görünüyorsa bir sonraki adıma geç.

### Adım 6: Migration'ı uygula

```bash
docker compose exec api alembic upgrade head
```

`head` = en son migration'a kadar ilerle.

**Durum kontrol:**

```bash
# Hangi migration uygulandı?
docker compose exec api alembic current

# Tüm migration geçmişi:
docker compose exec api alembic history
```

### Adım 7: Uygulamayı başlat

```bash
docker compose restart api
```

http://localhost:8000 → Uygulama çalışıyor, tablolar Alembic tarafından oluşturuldu.

---

## Yeni Kolon Ekleme Simülasyonu

Ders boyunca en önemli senaryo: **Var olan veritabanına yeni alan eklemek.**

Diyelim ki `Islem` tablosuna `notlar` kolonu eklemek istiyoruz.

**Adım 1: Modeli güncelle** (`app/models.py`):

```python
class Islem(Base):
    __tablename__ = "islemler"
    # ... mevcut kolonlar ...

    # YENİ — nullable=True: Var olan kayıtlar için değer olmayacak, hata vermesin
    notlar: Mapped[str | None] = mapped_column(String(1000), nullable=True)
```

**Adım 2: Migration oluştur:**

```bash
docker compose exec api alembic revision --autogenerate -m "islem_notlar_kolonu"
```

Alembic farkı görür ve şunu üretir:

```python
def upgrade() -> None:
    op.add_column('islemler',
        sa.Column('notlar', sa.String(length=1000), nullable=True)
    )

def downgrade() -> None:
    op.drop_column('islemler', 'notlar')
```

**Adım 3: Uygula:**

```bash
docker compose exec api alembic upgrade head
```

Var olan veriler bozulmadı. Yeni kolon eklendi.

---

## Migration Geri Alma

Bir migration'ı geri almak istersen:

```bash
# Bir adım geri git:
docker compose exec api alembic downgrade -1

# Belirli bir revision'a git:
docker compose exec api alembic downgrade abc123ef

# Sıfıra dön (tüm tabloları sil):
docker compose exec api alembic downgrade base
```

---

## `Base.metadata.create_all` vs Alembic — Özet

| | `create_all` | Alembic |
|---|---|---|
| Tablo yoksa oluşturur | ✅ | ✅ |
| Var olan tabloya kolon ekler | ❌ | ✅ |
| Değişiklik geçmişi | ❌ | ✅ |
| Geri alma (downgrade) | ❌ | ✅ |
| Team çalışması | ❌ | ✅ |
| Production'da güvenli | ❌ | ✅ |

Kural şu: `create_all` sadece hızlı prototip ve test içindir. Production'a giden her projede Alembic kullan.

---

## Neyi İyi Yaptık, Neyi Neden?

1. **Para için `Numeric` + `Decimal` kullandık.** `float` para hesabında hata verir. Küçük ama kritik fark.

2. **`IslemTuru` için `Enum` kullandık.** Serbest string yerine sabit değerler. Geçersiz veri giremez.

3. **Yeni kolon `nullable=True` açıldı.** Var olan kayıtlar için değer olmayacak. `nullable=False` açsaydık migration başarısız olurdu.

4. **`create_all`'ı `main.py`'den kaldırdık.** İki sistem çakışmasın. Alembic tek yetkili.

5. **Migration mesajları anlamlı yazıldı.** `"ilk_tablolar"`, `"islem_notlar_kolonu"` — `git log` gibi okunabilir bir geçmiş.

---

## İsteğe Bağlı Geliştirmeler

- [ ] `Islem` tablosuna `notlar` kolonunu gerçekten ekle (yukarıdaki adımları uygula)
- [ ] Kategoriye göre filtrele: `GET /?kategori_id=2`
- [ ] Aylık özet: Ocak'ta ne kadar harcadım?
- [ ] `alembic downgrade -1` yaptıktan sonra `upgrade head` ile geri dön — veri kayboldu mu?

---

## Özet

Bu derste şunları yaptın:

- `create_all` ile Alembic farkını kavradı
- Alembic'i Docker içinde kurdu ve yapılandırdı
- İlk migration'ı `--autogenerate` ile oluşturdu
- Var olan veritabanına yeni kolon ekledi
- `upgrade` / `downgrade` ile migration geçmişini yönetti
- Para için `Numeric`/`Decimal` kullandı
- `Enum` ile tip güvenli kolon tanımladı

---

## Bir Sonraki Ders

**Ders 7: Deploy + Production Hazırlığı**

Ders 3'teki not defteri projesini VPS'e alacağız. Gerçek domain, SSL sertifikası, Nginx, production ortam değişkenleri, Docker Compose production profili.

---

*Migration çalışmadan önce her zaman `alembic history` ve `alembic current` ile durumu kontrol et. "Veritabanı hangi versiyonda?" sorusunu cevaplamak, production sorunlarının yarısını önler.*
