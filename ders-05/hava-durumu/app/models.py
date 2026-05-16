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