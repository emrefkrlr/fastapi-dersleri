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