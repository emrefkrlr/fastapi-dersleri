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