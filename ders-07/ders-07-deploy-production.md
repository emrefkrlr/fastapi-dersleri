# Ders 7 — Deploy + Production Hazırlığı

> **Seviye:** Orta → İleri | **Süre:** 3-4 saat | **Proje:** Ders 3'teki Not Defteri projesini Render.com'a ücretsiz deploy etme
>
> ⚠️ **Güncellik notu:** Bu dokümandaki tüm servis bilgileri Mayıs 2025 itibarıyla doğrulanmıştır.

---

## Platform Seçimi — Neden Render?

Railway artık gerçek anlamda ücretsiz değil — 30 günlük $5 deneme kredisi bitiyor ve servis duruyor. Render ise kredi kartı gerektirmez, süresi dolmaz.

**Render ücretsiz tier'ın tek dezavantajı:** 15 dakika işlem olmayınca servis uyur, ilk istek 30-60 saniye gecikir. Bunu bu derste UptimeRobot ile çözeceğiz.

---

## Bu Derste Ne Öğreneceksin?

- Local geliştirme ortamı ile production ortamının farkları
- `entrypoint.sh` ile migration + uygulama başlatma
- Production için Dockerfile ve environment değişkenleri
- `.dockerignore` ile gereksiz dosyaların image'a girmesini önleme
- `render.yaml` ile altyapıyı kod olarak tanımlama (Infrastructure as Code)
- Render.com'a adım adım deploy
- UptimeRobot ile uyuma sorununu çözme
- VPS + Nginx + Domain (referans — uygulamasız)

---

## Production ile Local'in Farkları

Local'de çalışırken birçok şeyi dikkate almıyoruz:

```
LOCAL                          PRODUCTION
──────────────────────────────────────────────────────
DEBUG=true                  →  DEBUG=false (ZORUNLU)
SQLite                      →  PostgreSQL (önerilir)
--reload ile uvicorn        →  --reload YOK, workers var
Dockerfile tek katman       →  .dockerignore şart
Gizli keyler .env'de        →  Platform environment variables
create_all ile tablo        →  Alembic migration (Ders 6)
/docs açık                  →  /docs kapalı
```

Bu derste tüm bu farkları ele alacağız.

---

## Proje: Ders 3'ün Not Defteri

Ders 3'teki Not Defteri projesini alıyoruz ve production'a hazır hale getiriyoruz. Eğer o klasörü kaybettiysen aşağıdan yeniden oluşturabilirsin — değişiklikler minimal.

Ders 3'ten **değişmeyecek** dosyalar:
- `app/models.py`
- `app/schemas.py`
- `app/auth.py`
- `app/dependencies.py`
- `templates/`

**Değişecek veya eklenecek** dosyalar:
- `app/database.py` ← PostgreSQL desteği eklenecek
- `app/main.py` ← debug modu, docs kapatma
- `Dockerfile` ← production için optimize
- `docker-compose.yml` ← local development profili
- `entrypoint.sh` ← YENİ
- `.dockerignore` ← YENİ
- `render.yaml` ← YENİ
- `requirements.txt` ← psycopg2 eklenecek
- `.env` ← production değişkenleri

---

## Bağımlılıklar

`requirements.txt`:

```
fastapi[standard]==0.115.12
sqlalchemy==2.0.40
alembic==1.16.1
pydantic-settings==2.9.1
jinja2==3.1.6
PyJWT==2.12.1
pwdlib[argon2]==0.3.0
psycopg2-binary==2.9.10
```

**`psycopg2-binary` neden eklendi?**

SQLite sadece local ve küçük projeler için uygundur. Production'da PostgreSQL kullanmak hem daha güvenli hem daha performanslıdır. Render'ın ücretsiz PostgreSQL servisi var — onu kullanacağız. `psycopg2-binary` FastAPI'nin PostgreSQL ile konuşmasını sağlar.

> **`psycopg2` vs `psycopg2-binary`:** `-binary` versiyonu derlemeye gerek duymaz, kurulumu kolaydır. Production Docker imajlarında her ikisi de çalışır, `-binary` tercih edilir.

---

## Dosya Değişiklikleri

### `app/database.py` — PostgreSQL desteği

```python
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "Not Defteri"
    debug: bool = False
    database_url: str = "sqlite:///./notdefteri.db"
    secret_key: str
    access_token_expire_minutes: int = 60

    model_config = {"env_file": ".env", "case_sensitive": False}


settings = Settings()

# PostgreSQL ve SQLite için farklı engine ayarları gerekiyor
def engine_olustur():
    """
    DATABASE_URL'e göre doğru engine ayarlarıyla bağlantı kurar.

    SQLite: check_same_thread=False gerekir (thread kısıtlaması — Ders 1'de anlattık)
    PostgreSQL: Bu ayara gerek yok, zaten thread-safe
    """
    if settings.database_url.startswith("sqlite"):
        return create_engine(
            settings.database_url,
            connect_args={"check_same_thread": False}
        )
    return create_engine(settings.database_url)


engine = engine_olustur()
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

### `app/main.py` — Production ayarları

`main.py`'nin başındaki uygulama tanımını şöyle güncelle:

```python
app = FastAPI(
    title=settings.app_name,
    # Production'da /docs ve /redoc kapalı
    # DEBUG=true iken açık, production'da kapalı
    docs_url="/docs" if settings.debug else None,
    redoc_url=None,
)
```

Ve `create_all` satırını **kaldır** — Alembic migration kullanacağız:

```python
# BU SATIRI SİL:
# Base.metadata.create_all(bind=engine)
```

---

## Yeni Dosyalar

### `entrypoint.sh`

```bash
#!/bin/sh
# set -e: herhangi bir komut hata verirse script durur
set -e

echo "=== Veritabanı migration uygulanıyor ==="
alembic upgrade head

echo "=== Uygulama başlatılıyor ==="
# Production: --reload YOK, birden fazla worker var
# $PORT: Render otomatik olarak bu değişkeni ayarlar
exec uvicorn app.main:app \
    --host 0.0.0.0 \
    --port ${PORT:-8000} \
    --workers 2
```

**`exec` neden var?**

`exec` komutu mevcut shell prosesinin yerini uvicorn'a bırakır. Bu sayede uvicorn PID 1 olur. Docker SIGTERM sinyalini PID 1'e gönderir — `exec` olmadan sinyal shell'de kalır, uvicorn graceful shutdown yapamaz.

**`${PORT:-8000}` ne anlama gelir?**

`$PORT` varsa onu kullan, yoksa `8000` kullan. Render `$PORT` değişkenini otomatik set eder.

### `Dockerfile` — Production optimize

```dockerfile
FROM python:3.12-slim

# Gereksiz .pyc dosyaları oluşturma
ENV PYTHONDONTWRITEBYTECODE=1
# Python output'u buffer'lama — loglar anında görünsün
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# entrypoint.sh çalıştırılabilir yap
RUN chmod +x entrypoint.sh

EXPOSE 8000

CMD ["./entrypoint.sh"]
```

**`PYTHONDONTWRITEBYTECODE` ve `PYTHONUNBUFFERED` neden önemli?**

`PYTHONDONTWRITEBYTECODE=1`: `.pyc` cache dosyaları oluşturulmasın. Container içinde gereksiz dosya kirliliği önlenir.

`PYTHONUNBUFFERED=1`: Python çıktıları buffer'lanmadan anında yazılır. Production'da loglar gecikirse sorun tespiti zorlaşır.

### `.dockerignore`

`.gitignore` gibi çalışır ama Docker image build için. Image'a girmemesi gereken dosyalar:

```
# Ortam değişkenleri — asla image'a girmesin
.env

# Python cache
__pycache__/
*.pyc
*.pyo
.venv/

# Geliştirme veritabanı
*.db
*.sqlite3

# macOS
.DS_Store

# Git
.git/
.gitignore

# Docker'ın kendisi
Dockerfile
docker-compose.yml
.dockerignore

# Editör
.vscode/
.idea/

# Test dosyaları
tests/
pytest.ini
```

**Neden bu önemli?**

`.dockerignore` olmadan `COPY . .` komutu `.git` klasörünü, test dosyalarını, local veritabanını image'a kopyalar. Bu hem güvenlik riski hem de gereksiz boyut demektir.

### `docker-compose.yml` — Local development

```yaml
services:
  api:
    build: .
    container_name: not-defteri-api
    ports:
      - "8000:8000"
    volumes:
      - .:/app
    env_file:
      - .env
    # Local'de entrypoint.sh'ı override et:
    # Migration çalıştır, sonra --reload ile başlat
    command: >
      sh -c "alembic upgrade head &&
             uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload"
    restart: unless-stopped
```

### `render.yaml` — Infrastructure as Code

Bu dosya Render'a "bu projeyi nasıl deploy et" talimatını verir. Render bunu otomatik okur.

```yaml
services:
  - type: web
    name: not-defteri
    env: docker              # Dockerfile kullan
    dockerfilePath: ./Dockerfile
    plan: free               # Ücretsiz tier
    healthCheckPath: /health # Render bu endpoint'i kontrol eder
    envVars:
      - key: DEBUG
        value: false
      - key: SECRET_KEY
        generateValue: true  # Render otomatik güvenli bir değer üretir
      - key: ACCESS_TOKEN_EXPIRE_MINUTES
        value: 60
      - key: DATABASE_URL
        fromDatabase:        # Aşağıdaki veritabanından otomatik al
          name: not-defteri-db
          property: connectionString

databases:
  - name: not-defteri-db
    plan: free               # Render ücretsiz PostgreSQL
    databaseName: notdefteri
    user: notdefteri_user
```

**`generateValue: true` neden önemli?**

`SECRET_KEY`'i elle yazmak yerine Render kriptografik olarak güvenli bir değer üretir. Sen görmene bile gerek yok. Güvenli, pratik.

### `.env` — Local development

```
APP_NAME=Not Defteri
DEBUG=true
DATABASE_URL=sqlite:///./notdefteri.db
SECRET_KEY=local-gelistirme-icin-bu-yeterli-production-farkli-olmali
ACCESS_TOKEN_EXPIRE_MINUTES=60
```

### `/health` endpoint'i — `app/main.py`'e ekle

`render.yaml`'da `healthCheckPath: /health` yazdık. Bu endpoint'i oluşturmalıyız. Render bu endpoint'e düzenli istek atarak uygulamanın ayakta olup olmadığını kontrol eder. UptimeRobot da bunu kullanacak.

`app/main.py`'e şunu ekle:

```python
@app.get("/health")
def saglik_kontrol():
    """
    Render ve UptimeRobot bu endpoint'i kontrol eder.
    200 dönerse uygulama ayakta demektir.
    """
    return {"durum": "calisıyor"}
```

---

## Alembic Kurulumu (Ders 6'dan Hatırlatma)

Ders 6'da anlattığımız gibi, `alembic init` **bir kez** çalıştırılır ve sonuç repoya commit edilir.

```bash
# Eğer migrations/ klasörü yoksa:
docker compose exec api alembic init migrations
```

Sonra `migrations/env.py`'yi Ders 6'daki gibi düzenle.

İlk migration:

```bash
docker compose exec api alembic revision --autogenerate -m "ilk_tablolar"
docker compose exec api alembic upgrade head
```

`migrations/` klasörü ve `alembic.ini` dosyasını **git'e commit et**. Render deploy ettiğinde `entrypoint.sh` içindeki `alembic upgrade head` bu migration'ları otomatik uygulayacak.

---

## Render'a Deploy — Adım Adım

### Adım 1: GitHub'a yükle

```bash
cd not-defteri
git init
git add .
git commit -m "ilk commit - production hazır"
```

GitHub'da yeni bir repo oluştur (github.com → New repository), sonra:

```bash
git remote add origin https://github.com/KULLANICI_ADIN/not-defteri.git
git push -u origin main
```

### Adım 2: Render hesabı

1. https://render.com adresine git
2. "Get Started for Free" → GitHub ile kayıt ol
3. Kredi kartı sormaz

### Adım 3: Blueprint ile deploy (render.yaml)

1. Dashboard'da **"New"** → **"Blueprint"** seç
2. GitHub reposunu bağla → `not-defteri` reposunu seç
3. Render `render.yaml` dosyasını otomatik okur
4. Servisleri ve veritabanını göreceksin — **"Apply"** tıkla
5. Deploy başlar (ilk seferinde 3-5 dakika sürer)

### Adım 4: Deploy loglarını takip et

Dashboard → servis adına tıkla → **"Logs"** sekmesi

Şunları görmelisin:

```
=== Veritabanı migration uygulanıyor ===
INFO  [alembic.runtime.migration] Running upgrade -> abc123, ilk_tablolar
=== Uygulama başlatılıyor ===
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:10000
```

### Adım 5: URL'i al

Deploy bittikten sonra sol üstte `not-defteri.onrender.com` gibi bir URL göreceksin. Tıkla — uygulama canlı!

---

## UptimeRobot ile Uyuma Sorununu Çözme

Render ücretsiz tier'da servis 15 dakika işlem olmayınca uyur. İlk istek 30-60 saniye gecikir. UptimeRobot her 5 dakikada `/health` endpoint'ine ping atarak servisi uyanık tutar.

UptimeRobot'un ücretsiz tier'ı kalıcıdır, deneme süresi yoktur. 50 monitör ve 5 dakikalık kontrol aralığı ücretsiz gelir.

### Kurulum:

1. https://uptimerobot.com → "Register for FREE"
2. Email ile kayıt (kredi kartı yok)
3. Dashboard → **"Add New Monitor"**
4. Ayarlar:
   ```
   Monitor Type: HTTP(s)
   Friendly Name: Not Defteri
   URL: https://not-defteri.onrender.com/health
   Monitoring Interval: Every 5 minutes
   ```
5. **"Create Monitor"** tıkla

Artık UptimeRobot her 5 dakikada bir `/health`'e istek atar. Servis hiç uyumaz.

---

## Yeni Kod Deploy Etme

Sonraki derslerde veya projelerinde kodu güncelleyince:

```bash
git add .
git commit -m "yeni özellik: ..."
git push
```

Render GitHub'ı izler — push gelince otomatik yeniden deploy eder. `entrypoint.sh` çalışır, migration varsa uygular, uygulama başlar.

---

## Referans: VPS + Nginx + Domain (Uygulamasız)

Para harcamak istemediğin için bu kısmı uygulamayacaksın. Ama ileride gerçek bir müşteri projesi için VPS alırsan adımlar şöyle:

### VPS Seçimi

Başlangıç için **Hetzner CX22** (Almanya/Finlandiya) önerilir:
- 2 vCPU, 4GB RAM, 40GB disk
- Aylık ~4€ (en ucuz kaliteli VPS)
- Ubuntu 24.04 LTS

### Sunucu Kurulumu

```bash
# Sunucuya bağlan
ssh root@SUNUCU_IP

# Sistem güncelle
apt update && apt upgrade -y

# Docker kur
curl -fsSL https://get.docker.com | sh

# Nginx kur (reverse proxy için)
apt install nginx -y

# Certbot kur (SSL için)
apt install certbot python3-certbot-nginx -y
```

### Nginx Konfigürasyonu

```nginx
# /etc/nginx/sites-available/not-defteri
server {
    server_name siteadi.com www.siteadi.com;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

### SSL Sertifikası (Let's Encrypt — Ücretsiz)

```bash
certbot --nginx -d siteadi.com -d www.siteadi.com
# Email gir, şartları kabul et
# Certbot nginx config'i otomatik günceller
# 90 günde bir otomatik yeniler
```

### Uygulama Deploy

```bash
# Projeyi sunucuya al
git clone https://github.com/KULLANICI/not-defteri.git
cd not-defteri

# .env oluştur (production değerleri)
nano .env

# Başlat
docker compose up -d
```

### Güncelleme Akışı

```bash
git pull
docker compose up --build -d
```

---

## Production Checklist

Deploy etmeden önce bu listeyi kontrol et:

- [ ] `DEBUG=false` ayarlandı
- [ ] `SECRET_KEY` güçlü ve benzersiz
- [ ] `/docs` endpoint'i kapalı (`docs_url=None`)
- [ ] `.env` dosyası `.gitignore`'da
- [ ] `migrations/` klasörü repoda var
- [ ] `entrypoint.sh`'da `alembic upgrade head` var
- [ ] `.dockerignore` dosyası var
- [ ] `/health` endpoint'i çalışıyor
- [ ] UptimeRobot monitor kuruldu

---

## Neyi İyi Yaptık, Neyi Neden?

1. **`entrypoint.sh` ile migration otomatik.** Deploy ettikten sonra elle migration çalıştırmak zorunda değilsin. Yeni geliştirici `git clone` → `docker compose up` → hazır.

2. **`render.yaml` ile altyapıyı kodladık.** Dashboard'da elle tıklamak yerine YAML dosyası. Bir başkası projeyi fork'layıp aynı şekilde deploy edebilir. "Infrastructure as Code" prensibi.

3. **`SECRET_KEY` için `generateValue: true`.** Güvenli değer üretimini platforma bıraktık — insan hatası yok.

4. **`.dockerignore` ekledik.** `.git`, `.env`, test dosyaları image'a girmiyor. Hem küçük image hem güvenlik.

5. **`PYTHONUNBUFFERED=1` ekledik.** Loglar anında görünüyor — production'da sorun tespiti kolaylaşıyor.

6. **`exec uvicorn` kullandık.** Graceful shutdown çalışıyor — deploy sırasında aktif istekler kesilmiyor.

---

## İsteğe Bağlı Geliştirmeler

- [ ] Render dashboard'dan `DATABASE_URL`'i al, yerel DBeaver veya TablePlus ile bağlan
- [ ] Render → "Environment" sekmesinden environment variable'ları güncelle, otomatik redeploy izle
- [ ] `alembic downgrade -1` → `alembic upgrade head` döngüsünü production'da dene (dikkatli!)
- [ ] UptimeRobot'ta email bildirimi ayarla — servis düşünce mail gelsin

---

## Özet

Bu derste şunları yaptın:

- Local ve production ortam farkını kavradı
- `entrypoint.sh` ile migration + başlatma akışı kurdu
- `.dockerignore` ile image temizliği sağladı
- `render.yaml` ile altyapıyı kodladı (Infrastructure as Code)
- Render'a ücretsiz, kredi kartısız deploy etti
- UptimeRobot ile uyuma sorununu çözdü
- VPS + Nginx + SSL akışını referans olarak öğrendi

---

## Müfredat Tamamlandı 🎉

7 ders boyunca şunları öğrendin:

| Ders | Konu |
|---|---|
| 1 | FastAPI + Docker temelleri |
| 2 | Tailwind + HTMX + Jinja2 |
| 3 | JWT + Kullanıcı oturumları |
| 4 | Güvenlik: Rate limiting, CSRF, XSS |
| 5 | Async, type hints, clean code |
| 6 | Veritabanı mimarisi + Alembic |
| 7 | Deploy + Production |

**Bundan sonra ne yapmalısın?**

Şimdi elinde gerçek, production'a çıkmış bir proje var. Buradan sonraki adım: **Kendi problemini bul, sıfırdan bir proje yap.** Bu müfredatta öğrendiklerini birleştirip, kimsenin elinden tutmadığı bir proje yapmak — seni gerçek anlamda ileri seviyeye taşır.

---

*"Deploy etmek korkulacak bir şey değil, alışkanlık meselesi. Her projeyi deploy et — portföy de oluşturmuş olursun."*
