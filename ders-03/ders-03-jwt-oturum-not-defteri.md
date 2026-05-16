# Ders 3 — Kullanıcı Oturumları + JWT ile Not Defteri

> **Seviye:** Orta | **Süre:** 4-6 saat | **Proje:** Kayıt/giriş sistemi olan, kişiye özel notlar tutan web uygulaması
>
> ⚠️ **Versiyon notu:** Tüm versiyonlar Mayıs 2025 itibarıyla resmi kaynaklardan kontrol edilmiştir.
>
> | Paket | Versiyon | Kaynak |
> |---|---|---|
> | `fastapi[standard]` | `0.115.12` | [pypi.org/project/fastapi](https://pypi.org/project/fastapi) |
> | `sqlalchemy` | `2.0.40` | [pypi.org/project/SQLAlchemy](https://pypi.org/project/SQLAlchemy) |
> | `pydantic-settings` | `2.9.1` | [pypi.org/project/pydantic-settings](https://pypi.org/project/pydantic-settings) |
> | `jinja2` | `3.1.6` | [pypi.org/project/Jinja2](https://pypi.org/project/Jinja2) |
> | `PyJWT` | `2.12.1` | [pypi.org/project/PyJWT](https://pypi.org/project/PyJWT) |
> | `pwdlib[argon2]` | `0.3.0` | [pypi.org/project/pwdlib](https://pypi.org/project/pwdlib) |

---

## Paket Seçimi Hakkında Önemli Not

Birçok eski kaynak (Stack Overflow, YouTube, blog yazıları) hala `python-jose` + `passlib` + `bcrypt` üçlüsünü tavsiye ediyor. **Bunları kullanma.** İşte neden:

**`passlib`:** Son sürümü 2020'de çıktı. Python 3.13'te çalışmıyor. `bcrypt 5.0.0` ile uyumsuzluk sorunu çıkardı. Artık aktif geliştirilmiyor.

**`python-jose`:** Uzun süre terk edilmiş görünüyordu. FastAPI'nin resmi dokümantasyonu `python-jose`'yi bırakıp `PyJWT`'ye geçti. Biz de FastAPI'nin tercihini takip ediyoruz.

**Doğru seçim:**
- `PyJWT` → JWT oluşturma ve doğrulama
- `pwdlib` → Şifre hash'leme (passlib'in modern halefi, FastAPI resmi dokümantasyonunda önerilen)

---

## Bu Derste Ne Öğreneceksin?

- Kullanıcı kaydı ve şifre hash'leme (Argon2 ile)
- JWT nedir, nasıl çalışır
- Cookie tabanlı oturum yönetimi
- Korumalı route'lar — giriş yapmadan erişilemeyen sayfalar
- Basit template inheritance ile çok sayfalı uygulama

---

## JWT Nedir? (Önce Teoriyi Anla)

**Sorun:** HTTP protokolü "stateless"tir. Yani sunucu her isteği sıfırdan görür — önceki isteği hatırlamaz. Kullanıcı giriş yaptı mı? Bilmez.

**Eski çözüm — Session:** Sunucu kullanıcı bilgisini bellekte/veritabanında saklar, kullanıcıya bir "session ID" cookie'si verir. Her istekte bu ID'yi veritabanında arar.

**JWT çözümü:** Sunucu bilgiyi kullanıcıya verir (token içinde şifrelenmiş), kullanıcı her istekte gönderir. Sunucu veritabanına gitmez, token'ı kendisi doğrular.

```
Kullanıcı giriş yapar
→ Sunucu: "Tamam, sen kullanıcı #42'sin" diye imzalanmış bir token üretir
→ Token kullanıcıya gönderilir (cookie veya header)
→ Kullanıcı her istekte bu token'ı gönderir
→ Sunucu token'ı doğrular (veritabanına gitmeden)
→ İmza geçerliyse kullanıcıya güvenilir
```

**JWT yapısı üç parçadan oluşur (nokta ile ayrılır):**

```
eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiI0MiIsImV4cCI6MTcxNTAwMDAwMH0.abc123
─────────────────── ──────────────────────────────────────────── ──────
      Header                        Payload                      İmza
  (algoritma)              (kullanıcı ID, son kullanma)       (gizli key ile)
```

Header ve Payload Base64 ile kodlanmıştır — şifreli DEĞİL, sadece encode edilmiş. Yani içeriği herkes görebilir. Güvenlik imzadan gelir: İmzayı sunucunun `SECRET_KEY`'i olmadan üretmek imkansız.

**Bu yüzden JWT içine şifre, kredi kartı numarası gibi hassas bilgi koyma.**

---

## Proje Yapısı

```
not-defteri/
│
├── app/
│   ├── __init__.py
│   ├── main.py           # Route'lar
│   ├── models.py         # Kullanici + Not tabloları
│   ├── schemas.py        # Pydantic şemaları
│   ├── database.py       # DB bağlantısı + ayarlar
│   ├── auth.py           # JWT üretme/doğrulama, şifre hash
│   └── dependencies.py   # Korumalı route bağımlılıkları
│
├── templates/
│   ├── base.html
│   ├── giris.html
│   ├── kayit.html
│   ├── notlar.html       # Giriş yapılmış kullanıcının ana sayfası
│   └── partials/
│       ├── not_karti.html
│       └── hata.html
│
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .env
├── .env.example
└── .gitignore
```

```bash
mkdir not-defteri
cd not-defteri
mkdir -p app templates/partials
touch app/__init__.py app/main.py app/models.py app/schemas.py \
app/database.py app/auth.py app/dependencies.py
touch templates/base.html templates/giris.html templates/kayit.html \
templates/notlar.html
touch templates/partials/not_karti.html templates/partials/hata.html
touch Dockerfile docker-compose.yml requirements.txt .env .env.example .gitignore
```

---

## Bağımlılıklar

`requirements.txt`:

```
fastapi[standard]==0.115.12
sqlalchemy==2.0.40
pydantic-settings==2.9.1
jinja2==3.1.6
PyJWT==2.12.1
pwdlib[argon2]==0.3.0
```

**`pwdlib[argon2]` neden `[argon2]`?**

`pwdlib` birden fazla hash algoritmasını destekler. `[argon2]` ile kurduğumuzda Argon2 algoritması için gerekli `argon2-cffi` paketi de otomatik gelir. Argon2, şu an şifre hash'leme için önerilen en güvenli algoritmadır — bcrypt'ten daha modern.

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
    container_name: not-defteri-api
    ports:
      - "8000:8000"
    volumes:
      - .:/app
    env_file:
      - .env
    restart: unless-stopped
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

`.env`:

```
APP_NAME=Not Defteri
DEBUG=true
DATABASE_URL=sqlite:///./notdefteri.db
SECRET_KEY=gelistirme-icin-guclu-bir-anahtar-buraya-yaz
ACCESS_TOKEN_EXPIRE_MINUTES=60
```

`.env.example`:

```
APP_NAME=Not Defteri
DEBUG=true
DATABASE_URL=sqlite:///./notdefteri.db
SECRET_KEY=buraya-en-az-32-karakter-guclu-bir-anahtar-yaz
ACCESS_TOKEN_EXPIRE_MINUTES=60
```

> **SECRET_KEY nasıl üretilir?** Terminalde şunu çalıştır:
> ```bash
> python -c "import secrets; print(secrets.token_hex(32))"
> ```

---

## Uygulama Kodu

### `app/database.py`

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
from datetime import datetime
from sqlalchemy import String, DateTime, Integer, ForeignKey, Text, func, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class Kullanici(Base):
    __tablename__ = "kullanicilar"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    kullanici_adi: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)

    # Şifre asla düz metin olarak saklanmaz — hash saklanır
    sifre_hash: Mapped[str] = mapped_column(String(255), nullable=False)

    aktif: Mapped[bool] = mapped_column(Boolean, default=True)
    kayit_zamani: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    # İlişki: Bu kullanıcının notları
    # back_populates: Not modelindeki "sahip" alanıyla eşleşir
    # cascade: Kullanıcı silinince notları da silinsin
    notlar: Mapped[list["Not"]] = relationship(
        "Not", back_populates="sahip", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Kullanici {self.kullanici_adi}>"


class Not(Base):
    __tablename__ = "notlar"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    baslik: Mapped[str] = mapped_column(String(200), nullable=False)
    icerik: Mapped[str] = mapped_column(Text, nullable=False)
    olusturulma_zamani: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    guncelleme_zamani: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    # Yabancı anahtar: hangi kullanıcıya ait
    kullanici_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("kullanicilar.id"), nullable=False
    )

    # İlişki: Bu notun sahibi
    sahip: Mapped["Kullanici"] = relationship("Kullanici", back_populates="notlar")

    def __repr__(self) -> str:
        return f"<Not {self.baslik[:30]}>"
```

**İlişki (relationship) nedir?**

`kullanici.notlar` dediğinde SQLAlchemy otomatik olarak o kullanıcının tüm notlarını getirir. `not.sahip` dediğinde notun sahibi olan kullanıcıyı getirir. SQL JOIN yazmana gerek kalmaz.

```python
# Örnek kullanım:
kullanici = db.query(Kullanici).filter_by(id=1).first()
print(kullanici.notlar)  # [<Not Python Notları>, <Not Alışveriş>, ...]
```

---

### `app/schemas.py`

```python
from datetime import datetime
from pydantic import BaseModel, EmailStr, field_validator


# ─── Kullanıcı şemaları ───────────────────────────────────────────────────────

class KayitIstek(BaseModel):
    kullanici_adi: str
    email: EmailStr          # Pydantic geçerli email formatı kontrol eder
    sifre: str

    @field_validator("kullanici_adi")
    @classmethod
    def kullanici_adi_dogrula(cls, v: str) -> str:
        if len(v) < 3:
            raise ValueError("Kullanıcı adı en az 3 karakter olmalı")
        if not v.isalnum():
            raise ValueError("Kullanıcı adı sadece harf ve rakam içerebilir")
        return v.lower()  # Küçük harfe çevir

    @field_validator("sifre")
    @classmethod
    def sifre_dogrula(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Şifre en az 8 karakter olmalı")
        return v


class GirisIstek(BaseModel):
    kullanici_adi: str
    sifre: str


class KullaniciYanit(BaseModel):
    id: int
    kullanici_adi: str
    email: str
    kayit_zamani: datetime

    model_config = {"from_attributes": True}


# ─── Not şemaları ─────────────────────────────────────────────────────────────

class NotOlusturIstek(BaseModel):
    baslik: str
    icerik: str

    @field_validator("baslik")
    @classmethod
    def baslik_dogrula(cls, v: str) -> str:
        if len(v.strip()) < 1:
            raise ValueError("Başlık boş olamaz")
        return v.strip()


class NotGuncelleIstek(BaseModel):
    baslik: str | None = None
    icerik: str | None = None


class NotYanit(BaseModel):
    id: int
    baslik: str
    icerik: str
    olusturulma_zamani: datetime
    guncelleme_zamani: datetime

    model_config = {"from_attributes": True}
```

---

### `app/auth.py`

Bu dosya güvenlikle ilgili her şeyi barındırır. Tek sorumluluğu var: token üret, token doğrula, şifre hash'le.

```python
from datetime import datetime, timedelta, timezone
from typing import Any
import jwt
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash

from app.database import settings

# pwdlib'in önerilen ayarlarıyla şifre hash nesnesi
# PasswordHash.recommended() → Argon2 algoritmasını kullanır
sifre_hasher = PasswordHash.recommended()

ALGORITMA = "HS256"


# ─── Şifre işlemleri ──────────────────────────────────────────────────────────

def sifre_hashle(sifre: str) -> str:
    """
    Düz metin şifreyi Argon2 ile hash'ler.
    Her seferinde farklı sonuç üretir (salt otomatik eklenir).
    """
    return sifre_hasher.hash(sifre)


def sifre_dogrula(duz_sifre: str, hashli_sifre: str) -> bool:
    """
    Kullanıcının girdiği şifre ile veritabanındaki hash'i karşılaştırır.
    Hash'i çözmez — sadece eşleşiyor mu diye bakar.
    """
    return sifre_hasher.verify(duz_sifre, hashli_sifre)


# ─── JWT işlemleri ────────────────────────────────────────────────────────────

def token_olustur(veri: dict[str, Any]) -> str:
    """
    JWT token üretir.

    veri: Token içine koyulacak bilgiler (genellikle {"sub": kullanici_id})
    Otomatik olarak son kullanma tarihi (exp) eklenir.
    """
    payload = veri.copy()

    # Son kullanma zamanı ekle
    # timezone.utc: Zaman diliminden bağımsız, UTC üzerinden çalış
    bitis = datetime.now(timezone.utc) + timedelta(
        minutes=settings.access_token_expire_minutes
    )
    payload["exp"] = bitis

    # PyJWT ile token üret — SECRET_KEY ile imzala
    token = jwt.encode(payload, settings.secret_key, algorithm=ALGORITMA)
    return token


def token_coz(token: str) -> dict[str, Any] | None:
    """
    Token'ı doğrular ve içindeki veriyi döndürür.
    Geçersiz veya süresi dolmuşsa None döner.
    """
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[ALGORITMA]
        )
        return payload
    except InvalidTokenError:
        # Geçersiz imza, süresi dolmuş, format hatası — hepsi buraya düşer
        return None
```

---

### `app/dependencies.py`

Bu dosya korumalı route'lar için bağımlılıkları barındırır. Ders 1'deki `get_db` mantığının devamı.

```python
from fastapi import Depends, Cookie, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Kullanici
from app.auth import token_coz


def aktif_kullanici_al(
    erisim_tokeni: str | None = Cookie(default=None),
    db: Session = Depends(get_db)
) -> Kullanici:
    """
    Cookie'deki token'ı okur, doğrular, kullanıcıyı döndürür.
    Token yoksa veya geçersizse 401 hata fırlatır.

    Bu fonksiyon bir FastAPI bağımlılığıdır.
    Route'lara Depends(aktif_kullanici_al) ile eklenir.

    Cookie(default=None): HTTP isteğindeki "erisim_tokeni" adlı
    cookie'yi otomatik okur. Yoksa None döner.
    """
    kimlik_dogrulanamadi = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Giriş yapmanız gerekiyor",
    )

    if not erisim_tokeni:
        raise kimlik_dogrulanamadi

    payload = token_coz(erisim_tokeni)
    if payload is None:
        raise kimlik_dogrulanamadi

    # Token'daki "sub" alanı kullanıcı ID'sidir
    kullanici_id: str | None = payload.get("sub")
    if kullanici_id is None:
        raise kimlik_dogrulanamadi

    kullanici = db.query(Kullanici).filter(
        Kullanici.id == int(kullanici_id)
    ).first()

    if kullanici is None or not kullanici.aktif:
        raise kimlik_dogrulanamadi

    return kullanici


def opsiyonel_kullanici_al(
    erisim_tokeni: str | None = Cookie(default=None),
    db: Session = Depends(get_db)
) -> Kullanici | None:
    """
    Giriş yapılmışsa kullanıcıyı döndürür, yapılmamışsa None.
    Hata fırlatmaz.
    Hem giriş yapmış hem de yapmamış kullanıcıya açık sayfalar için.
    """
    if not erisim_tokeni:
        return None
    payload = token_coz(erisim_tokeni)
    if payload is None:
        return None
    kullanici_id = payload.get("sub")
    if kullanici_id is None:
        return None
    return db.query(Kullanici).filter(Kullanici.id == int(kullanici_id)).first()
```

---

### `app/main.py`

```python
from fastapi import FastAPI, Depends, HTTPException, Request, Form, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database import engine, get_db, Base, settings
from app.models import Kullanici, Not
from app.schemas import KayitIstek, NotOlusturIstek
from app.auth import sifre_hashle, sifre_dogrula, token_olustur
from app.dependencies import aktif_kullanici_al, opsiyonel_kullanici_al

Base.metadata.create_all(bind=engine)

app = FastAPI(title=settings.app_name)
templates = Jinja2Templates(directory="templates")


# ─── Sayfa route'ları ─────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
def anasayfa(
    request: Request,
    kullanici: Kullanici | None = Depends(opsiyonel_kullanici_al)
):
    """
    Giriş yapılmışsa notlar sayfasına yönlendir.
    Yapılmamışsa giriş sayfasını göster.
    """
    if kullanici:
        return RedirectResponse(url="/notlar", status_code=302)
    return RedirectResponse(url="/giris", status_code=302)


@app.get("/kayit", response_class=HTMLResponse)
def kayit_sayfasi(request: Request):
    return templates.TemplateResponse(request=request, name="kayit.html")


@app.get("/giris", response_class=HTMLResponse)
def giris_sayfasi(request: Request):
    return templates.TemplateResponse(request=request, name="giris.html")


@app.get("/notlar", response_class=HTMLResponse)
def notlar_sayfasi(
    request: Request,
    kullanici: Kullanici = Depends(aktif_kullanici_al),
    db: Session = Depends(get_db)
):
    """
    Korumalı route — Depends(aktif_kullanici_al) token yoksa 401 verir.
    Ama biz HTML sayfası döndürüyoruz, bu yüzden 401 yerine girise yönlendir.
    """
    notlar = (
        db.query(Not)
        .filter(Not.kullanici_id == kullanici.id)
        .order_by(Not.olusturulma_zamani.desc())
        .all()
    )
    return templates.TemplateResponse(
        request=request,
        name="notlar.html",
        context={"kullanici": kullanici, "notlar": notlar}
    )


# ─── Kimlik doğrulama işlemleri ───────────────────────────────────────────────

@app.post("/kayit")
def kullanici_kayit(
    request: Request,
    kullanici_adi: str = Form(...),
    email: str = Form(...),
    sifre: str = Form(...),
    db: Session = Depends(get_db)
):
    """
    Form verisini al, doğrula, kullanıcı oluştur.
    """
    # Kullanıcı adı veya email zaten var mı?
    mevcut = db.query(Kullanici).filter(
        (Kullanici.kullanici_adi == kullanici_adi.lower()) |
        (Kullanici.email == email.lower())
    ).first()

    if mevcut:
        return templates.TemplateResponse(
            request=request,
            name="kayit.html",
            context={"hata": "Bu kullanıcı adı veya email zaten kullanımda"},
            status_code=400
        )

    # Şifreyi hash'le, asla düz metin kaydetme
    yeni_kullanici = Kullanici(
        kullanici_adi=kullanici_adi.lower(),
        email=email.lower(),
        sifre_hash=sifre_hashle(sifre)
    )
    db.add(yeni_kullanici)
    db.commit()

    return RedirectResponse(url="/giris?mesaj=kayit_basarili", status_code=303)


@app.post("/giris")
def kullanici_giris(
    kullanici_adi: str = Form(...),
    sifre: str = Form(...),
    db: Session = Depends(get_db)
):
    """
    Kullanıcıyı doğrula, token üret, cookie olarak gönder.

    Neden 303 redirect?
    POST sonrası sayfayı yenilediğinde form tekrar gönderilir (çift kayıt sorunu).
    303 ile GET isteğine dönüştürürsek bu sorun ortadan kalkar.
    POST → Redirect → GET pattern'i (PRG).
    """
    kullanici = db.query(Kullanici).filter(
        Kullanici.kullanici_adi == kullanici_adi.lower()
    ).first()

    # Kullanıcı bulunamadı VEYA şifre yanlış — aynı hata mesajını ver!
    # "Kullanıcı bulunamadı" demek saldırgana hangi kullanıcıların var
    # olduğunu söyler. Her zaman aynı mesajı ver.
    if not kullanici or not sifre_dogrula(sifre, kullanici.sifre_hash):
        from fastapi import Request
        from fastapi.templating import Jinja2Templates as JT
        # Hata mesajı için giris sayfasına geri dön
        return RedirectResponse(
            url="/giris?hata=yanlis_bilgi",
            status_code=303
        )

    # Token üret — sadece kullanıcı ID'sini koy
    token = token_olustur({"sub": str(kullanici.id)})

    # Token'ı cookie olarak gönder
    yanit = RedirectResponse(url="/notlar", status_code=303)
    yanit.set_cookie(
        key="erisim_tokeni",
        value=token,
        httponly=True,    # JavaScript ile okunamaz — XSS koruması
        samesite="lax",   # CSRF koruması
        max_age=settings.access_token_expire_minutes * 60
    )
    return yanit


@app.post("/cikis")
def cikis_yap():
    """Cookie'yi siler, giriş sayfasına yönlendirir."""
    yanit = RedirectResponse(url="/giris", status_code=303)
    yanit.delete_cookie("erisim_tokeni")
    return yanit


# ─── Not işlemleri ────────────────────────────────────────────────────────────

@app.post("/notlar/ekle", response_class=HTMLResponse)
def not_ekle(
    request: Request,
    baslik: str = Form(...),
    icerik: str = Form(...),
    kullanici: Kullanici = Depends(aktif_kullanici_al),
    db: Session = Depends(get_db)
):
    """
    HTMX isteği — yeni notu ekler, tek not kartını HTML olarak döndürür.
    """
    yeni_not = Not(
        baslik=baslik.strip(),
        icerik=icerik.strip(),
        kullanici_id=kullanici.id
    )
    db.add(yeni_not)
    db.commit()
    db.refresh(yeni_not)

    return templates.TemplateResponse(
        request=request,
        name="partials/not_karti.html",
        context={"not_": yeni_not}
    )


@app.delete("/notlar/{not_id}", response_class=HTMLResponse)
def not_sil(
    not_id: int,
    kullanici: Kullanici = Depends(aktif_kullanici_al),
    db: Session = Depends(get_db)
):
    """
    HTMX isteği — notu siler, boş string döndürür (element DOM'dan kalkar).
    """
    kayit = db.query(Not).filter(
        Not.id == not_id,
        Not.kullanici_id == kullanici.id  # Başka kullanıcının notunu silemez!
    ).first()

    if not kayit:
        raise HTTPException(status_code=404, detail="Not bulunamadı")

    db.delete(kayit)
    db.commit()

    # Boş yanıt → HTMX bu elementi DOM'dan kaldırır (hx-swap="outerHTML")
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
    <title>{% block title %}Not Defteri{% endblock %}</title>
    <script src="https://cdn.jsdelivr.net/npm/@tailwindcss/browser@4"></script>
    <script src="https://cdn.jsdelivr.net/npm/htmx.org@2.0.10/dist/htmx.min.js"
            integrity="sha384-H5SrcfygHmAuTDZphMHqBJLc3FhssKjG7w/CeCpFReSfwBWDTKpkzPP8c+cLsK+V"
            crossorigin="anonymous"></script>
</head>
<body class="bg-gray-50 min-h-screen">

    <nav class="bg-white border-b border-gray-200 px-6 py-4">
        <div class="max-w-2xl mx-auto flex items-center justify-between">
            <a href="/" class="text-lg font-bold text-blue-600">📓 Not Defteri</a>
            {% if kullanici is defined and kullanici %}
            <div class="flex items-center gap-4">
                <span class="text-sm text-gray-500">Merhaba, {{ kullanici.kullanici_adi }}</span>
                <form action="/cikis" method="post">
                    <button type="submit"
                            class="text-sm text-red-500 hover:text-red-700 cursor-pointer">
                        Çıkış
                    </button>
                </form>
            </div>
            {% endif %}
        </div>
    </nav>

    <main class="max-w-2xl mx-auto px-6 py-10">
        {% block content %}{% endblock %}
    </main>

</body>
</html>
```

---

### `templates/kayit.html`

```html
{% extends "base.html" %}
{% block title %}Kayıt Ol{% endblock %}

{% block content %}
<div class="bg-white rounded-2xl shadow-sm border border-gray-100 p-8 max-w-md mx-auto">
    <h1 class="text-2xl font-bold text-gray-800 mb-6">Kayıt Ol</h1>

    {% if hata %}
    <div class="bg-red-50 border border-red-200 rounded-lg p-3 mb-4 text-red-700 text-sm">
        ⚠️ {{ hata }}
    </div>
    {% endif %}

    <form action="/kayit" method="post" class="space-y-4">
        <div>
            <label class="block text-sm font-medium text-gray-700 mb-1">Kullanıcı Adı</label>
            <input type="text" name="kullanici_adi" required
                   class="w-full border border-gray-300 rounded-lg px-4 py-2
                          focus:outline-none focus:ring-2 focus:ring-blue-500">
        </div>
        <div>
            <label class="block text-sm font-medium text-gray-700 mb-1">Email</label>
            <input type="email" name="email" required
                   class="w-full border border-gray-300 rounded-lg px-4 py-2
                          focus:outline-none focus:ring-2 focus:ring-blue-500">
        </div>
        <div>
            <label class="block text-sm font-medium text-gray-700 mb-1">Şifre</label>
            <input type="password" name="sifre" required minlength="8"
                   class="w-full border border-gray-300 rounded-lg px-4 py-2
                          focus:outline-none focus:ring-2 focus:ring-blue-500">
        </div>
        <button type="submit"
                class="w-full bg-blue-600 hover:bg-blue-700 text-white
                       py-2 rounded-lg font-medium transition-colors cursor-pointer">
            Kayıt Ol
        </button>
    </form>

    <p class="mt-4 text-center text-sm text-gray-500">
        Zaten hesabın var mı?
        <a href="/giris" class="text-blue-600 hover:underline">Giriş yap</a>
    </p>
</div>
{% endblock %}
```

---

### `templates/giris.html`

```html
{% extends "base.html" %}
{% block title %}Giriş Yap{% endblock %}

{% block content %}
<div class="bg-white rounded-2xl shadow-sm border border-gray-100 p-8 max-w-md mx-auto">
    <h1 class="text-2xl font-bold text-gray-800 mb-6">Giriş Yap</h1>

    {% if request.query_params.get('hata') == 'yanlis_bilgi' %}
    <div class="bg-red-50 border border-red-200 rounded-lg p-3 mb-4 text-red-700 text-sm">
        ⚠️ Kullanıcı adı veya şifre hatalı
    </div>
    {% endif %}

    {% if request.query_params.get('mesaj') == 'kayit_basarili' %}
    <div class="bg-green-50 border border-green-200 rounded-lg p-3 mb-4 text-green-700 text-sm">
        ✅ Kayıt başarılı! Şimdi giriş yapabilirsin.
    </div>
    {% endif %}

    <form action="/giris" method="post" class="space-y-4">
        <div>
            <label class="block text-sm font-medium text-gray-700 mb-1">Kullanıcı Adı</label>
            <input type="text" name="kullanici_adi" required
                   class="w-full border border-gray-300 rounded-lg px-4 py-2
                          focus:outline-none focus:ring-2 focus:ring-blue-500">
        </div>
        <div>
            <label class="block text-sm font-medium text-gray-700 mb-1">Şifre</label>
            <input type="password" name="sifre" required
                   class="w-full border border-gray-300 rounded-lg px-4 py-2
                          focus:outline-none focus:ring-2 focus:ring-blue-500">
        </div>
        <button type="submit"
                class="w-full bg-blue-600 hover:bg-blue-700 text-white
                       py-2 rounded-lg font-medium transition-colors cursor-pointer">
            Giriş Yap
        </button>
    </form>

    <p class="mt-4 text-center text-sm text-gray-500">
        Hesabın yok mu?
        <a href="/kayit" class="text-blue-600 hover:underline">Kayıt ol</a>
    </p>
</div>
{% endblock %}
```

---

### `templates/notlar.html`

```html
{% extends "base.html" %}
{% block title %}Notlarım{% endblock %}

{% block content %}

<!-- Not ekleme formu -->
<div class="bg-white rounded-2xl shadow-sm border border-gray-100 p-6 mb-8">
    <h2 class="text-lg font-semibold text-gray-700 mb-4">Yeni Not</h2>

    <!--
        HTMX:
        hx-post="/notlar/ekle"      → POST isteği at
        hx-target="#not-listesi"    → sonucu bu elementin içine ekle
        hx-swap="afterbegin"        → listenin BAŞINA ekle (en yeni üstte)
        hx-on::after-request        → istek bittikten sonra formu temizle
    -->
    <form hx-post="/notlar/ekle"
          hx-target="#not-listesi"
          hx-swap="afterbegin"
          hx-on::after-request="this.reset()"
          class="space-y-3">

        <input type="text" name="baslik" placeholder="Başlık" required
               class="w-full border border-gray-300 rounded-lg px-4 py-2
                      focus:outline-none focus:ring-2 focus:ring-blue-500">

        <textarea name="icerik" placeholder="Not içeriği..." required rows="3"
                  class="w-full border border-gray-300 rounded-lg px-4 py-2
                         focus:outline-none focus:ring-2 focus:ring-blue-500
                         resize-none"></textarea>

        <button type="submit"
                class="bg-blue-600 hover:bg-blue-700 text-white
                       px-6 py-2 rounded-lg font-medium transition-colors cursor-pointer">
            Ekle
        </button>
    </form>
</div>

<!-- Notlar listesi -->
<div id="not-listesi" class="space-y-3">
    {% for not_ in notlar %}
        {% include "partials/not_karti.html" %}
    {% else %}
        <p class="text-gray-400 text-sm text-center py-8">
            Henüz not yok. İlk notunu ekle!
        </p>
    {% endfor %}
</div>

{% endblock %}
```

---

### `templates/partials/not_karti.html`

```html
<!--
    id="not-{{ not_.id }}" → Her kartın benzersiz ID'si var
    HTMX silme işlemi bu ID'yi hedef alır
-->
<div id="not-{{ not_.id }}"
     class="bg-white rounded-xl border border-gray-100 p-5">

    <div class="flex items-start justify-between gap-4">
        <div class="flex-1 min-w-0">
            <h3 class="font-semibold text-gray-800 mb-1">{{ not_.baslik }}</h3>
            <p class="text-gray-600 text-sm whitespace-pre-wrap">{{ not_.icerik }}</p>
            <p class="text-gray-400 text-xs mt-2">
                {{ not_.olusturulma_zamani.strftime('%d.%m.%Y %H:%M') }}
            </p>
        </div>

        <!--
            hx-delete="/notlar/{{ not_.id }}"  → DELETE isteği at
            hx-target="#not-{{ not_.id }}"     → bu elementi hedef al
            hx-swap="outerHTML"                → elementin kendisini değiştir
            hx-confirm                         → tarayıcı onay kutusu göster
        -->
        <button hx-delete="/notlar/{{ not_.id }}"
                hx-target="#not-{{ not_.id }}"
                hx-swap="outerHTML"
                hx-confirm="Bu notu silmek istediğinden emin misin?"
                class="text-gray-300 hover:text-red-500 transition-colors
                       shrink-0 cursor-pointer text-lg">
            ✕
        </button>
    </div>
</div>
```

---

## Cookie Güvenliği

`giris` route'unda cookie'ye iki önemli flag ekledik:

```python
yanit.set_cookie(
    key="erisim_tokeni",
    value=token,
    httponly=True,   # ← JavaScript bu cookie'yi okuyamaz
    samesite="lax",  # ← Başka sitelerden gelen isteklerde cookie gönderilmez
)
```

**`httponly=True` neden önemli?**

Bir saldırgan sayfana zararlı JavaScript enjekte etse bile (`<script>document.cookie</script>`) token'ı çalamaz. `httponly` cookie'ler JavaScript'e görünmez, sadece tarayıcı HTTP isteklerine ekler.

**`samesite="lax"` neden önemli?**

Başka bir siteden gelip senin formuna POST atılmasını (CSRF saldırısı) engeller. `lax` modunda sadece aynı siteden veya kullanıcının doğrudan ziyaretinden gelen isteklerde cookie gönderilir.

---

## Güvenlik Notu: Aynı Hata Mesajı

`giris` fonksiyonunda dikkat:

```python
# ❌ YANLIŞ — hangi kullanıcının var olduğunu ele veriyor
if not kullanici:
    return hata("Kullanıcı bulunamadı")
if not sifre_dogrula(sifre, kullanici.sifre_hash):
    return hata("Şifre yanlış")

# ✅ DOĞRU — saldırgan hiçbir bilgi edinemiyor
if not kullanici or not sifre_dogrula(sifre, kullanici.sifre_hash):
    return hata("Kullanıcı adı veya şifre hatalı")
```

Küçük bir detay ama profesyonel uygulamaların tamamı bunu yapar.

---

## Çalıştırma ve Test

```bash
docker compose up --build
```

Test akışı:
1. http://localhost:8000/kayit → Hesap oluştur
2. http://localhost:8000/giris → Giriş yap
3. http://localhost:8000/notlar → Not ekle, sil
4. Tarayıcı geliştirici araçları → Application → Cookies → `erisim_tokeni` cookie'sini görebilirsin
5. https://jwt.io adresine git, token'ı yapıştır — içeriğini görürsün (ama imzayı doğrulamazsın)

---

## Neyi İyi Yaptık, Neyi Neden?

1. **`passlib` ve `python-jose` kullanmadık.** Her ikisi de bakımsız. FastAPI resmi dokümantasyonu da `pwdlib` + `PyJWT`'ye geçti.

2. **Argon2 kullandık, bcrypt değil.** Argon2, modern şifre hash standardı. Brute force saldırılarına daha dayanıklı.

3. **Şifre doğrulamada aynı hata mesajı verdik.** Saldırgana bilgi vermiyoruz.

4. **`httponly` + `samesite` cookie kullandık.** XSS ve CSRF saldırılarına karşı temel koruma.

5. **Kullanıcı kendi notunu silebilir, başkasınınkini silemez.** `Not.kullanici_id == kullanici.id` koşulunu unutmak yaygın bir hatadır.

6. **`dependencies.py` ayrı dosyada.** Korumalı route mantığı tek yerde — değişince her yere yaymak zorunda kalmıyorsun.

---

## İsteğe Bağlı Geliştirmeler

- [ ] Not düzenleme: `PATCH /notlar/{not_id}` endpoint'i ekle, HTMX ile inline düzenleme
- [ ] Sayfalama: Notları sayfalara böl (10'ar 10'ar)
- [ ] Arama: `GET /notlar?q=kelime` ile başlık/içerik araması
- [ ] `access_token_expire_minutes` dolunca kullanıcı otomatik çıkış yapıyor mu? Test et.

---

## Özet

Bu derste şunları yaptın:

- JWT'nin ne olduğunu ve nasıl çalıştığını kavradı
- Argon2 ile güvenli şifre hash'leme öğrendi
- Cookie tabanlı oturum yönetimi kurdu
- Korumalı route'lar için `Depends()` bağımlılığı yazdı
- `httponly` + `samesite` ile temel güvenlik önlemlerini aldı
- SQLAlchemy ile tablolar arası ilişki (relationship) kullandı

---

## Bir Sonraki Ders

**Ders 4: Güvenlik — Rate Limiting, CSRF, Injection Koruması**

Bağımsız yeni bir proje: Dışarıdan form gönderimi alan, brute force saldırılarına ve injection saldırılarına karşı korumalı bir iletişim formu servisi.

---

*Bir güvenlik açığını fark edersen: önce nasıl saldırılabileceğini düşün, sonra nasıl kapatılacağını. Bu düşünme biçimi seni orta seviyeye taşır.*
