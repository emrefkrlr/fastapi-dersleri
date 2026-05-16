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