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