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