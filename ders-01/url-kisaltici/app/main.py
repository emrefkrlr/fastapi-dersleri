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