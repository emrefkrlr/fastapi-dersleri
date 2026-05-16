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