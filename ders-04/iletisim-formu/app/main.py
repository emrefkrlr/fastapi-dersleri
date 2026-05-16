from fastapi import FastAPI, Depends, Request, Form, status, Cookie
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from sqlalchemy.orm import Session

from app.database import engine, get_db, Base, settings
from app.models import Mesaj
from app.security import (
    limiter,
    csrf_token_olustur,
    csrf_token_dogrula,
    guvenlik_basliklari_ekle,
    admin_dogrula,
)
from app.sanitizer import metin_temizle

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title=settings.app_name,
    # Production'da /docs ve /redoc'u kapat
    docs_url="/docs" if settings.debug else None,
    redoc_url=None,
)

# Rate limiter'ı uygulamaya bağla
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

# Güvenlik başlıkları middleware — her yanıta otomatik eklenir
app.middleware("http")(guvenlik_basliklari_ekle)

templates = Jinja2Templates(directory="templates")


# ─── Kamuya Açık Form ─────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
@limiter.limit("30/minute")        # Sayfayı dakikada 30'dan fazla yükleme
async def form_sayfasi(request: Request):
    """
    İletişim formunu gösterir.
    Her gösterimde yeni bir CSRF token üretilir ve cookie'ye yazılır.
    """
    csrf_token = csrf_token_olustur()

    yanit = templates.TemplateResponse(
        request=request,
        name="form.html",
        context={"csrf_token": csrf_token}
    )

    # CSRF token'ı cookie'ye yaz
    yanit.set_cookie(
        key="csrf_token",
        value=csrf_token,
        httponly=True,      # JavaScript okuyamasın
        samesite="strict",  # Sadece aynı siteden gelen isteklerde gönderilsin
        max_age=settings.csrf_token_expire_minutes * 60,
    )
    return yanit


@app.post("/gonder", response_class=HTMLResponse)
@limiter.limit("5/minute")        # Forma dakikada en fazla 5 gönderim
async def form_gonder(
    request: Request,
    isim: str = Form(...),
    email: str = Form(...),
    konu: str = Form(...),
    icerik: str = Form(...),
    csrf_token_form: str = Form(...),       # Formdan gelen token
    csrf_token: str | None = Cookie(default=None),   # Cookie'deki token
    db: Session = Depends(get_db),
):
    """
    Form gönderimini işler.
    1. CSRF token doğrula
    2. Girdileri temizle (XSS)
    3. Veritabanına kaydet (SQLAlchemy = SQL injection yok)
    4. Teşekkür sayfasına yönlendir
    """
    # CSRF kontrolü
    if not csrf_token_dogrula(csrf_token_form, csrf_token):
        return templates.TemplateResponse(
            request=request,
            name="form.html",
            context={
                "hata": "Güvenlik doğrulaması başarısız. Sayfayı yenileyip tekrar deneyin.",
                "csrf_token": csrf_token_olustur()
            },
            status_code=403
        )

    # Tüm girdileri temizle — HTML etiketlerini sil
    # Bu SQL injection'a karşı da ek bir katman oluşturur
    temiz_isim = metin_temizle(isim)[:100]       # Model max uzunluğuna kısıt
    temiz_email = metin_temizle(email)[:255]
    temiz_konu = metin_temizle(konu)[:200]
    temiz_icerik = metin_temizle(icerik)

    # Boş alan kontrolü (temizledikten sonra)
    if not all([temiz_isim, temiz_email, temiz_konu, temiz_icerik]):
        return templates.TemplateResponse(
            request=request,
            name="form.html",
            context={
                "hata": "Tüm alanlar doldurulmalıdır.",
                "csrf_token": csrf_token_olustur()
            },
            status_code=400
        )

    # IP adresini al — loglama için
    ip = request.client.host if request.client else "bilinmiyor"

    # SQLAlchemy ORM ile kaydet — asla ham SQL string birleştirme yapma
    # ORM parametreleri otomatik escape eder → SQL injection imkansız
    yeni_mesaj = Mesaj(
        isim=temiz_isim,
        email=temiz_email,
        konu=temiz_konu,
        icerik=temiz_icerik,
        ip_adresi=ip,
    )
    db.add(yeni_mesaj)
    db.commit()

    # PRG (Post-Redirect-Get) pattern — sayfayı yenileyince tekrar gönderilmesin
    return RedirectResponse(url="/tesekkur", status_code=303)


@app.get("/tesekkur", response_class=HTMLResponse)
async def tesekkur_sayfasi(request: Request):
    return templates.TemplateResponse(request=request, name="tesekkur.html")


# ─── Admin Paneli ─────────────────────────────────────────────────────────────

@app.get("/admin/giris", response_class=HTMLResponse)
@limiter.limit("10/minute")       # Brute force koruması
async def admin_giris_sayfasi(request: Request):
    return templates.TemplateResponse(request=request, name="admin_giris.html")


@app.post("/admin/giris")
@limiter.limit("5/minute")        # Giriş denemesine çok daha sert limit
async def admin_giris(
    request: Request,
    sifre: str = Form(...)
):
    """
    Admin şifresini doğrular.
    
    Dikkat: Gerçek projede buraya da CSRF token eklenmelidir.
    Bu derste admin girişi basit tutuldu, odak form güvenliğinde.
    """
    # secrets.compare_digest: timing saldırısına karşı güvenli karşılaştırma
    import secrets
    if not secrets.compare_digest(sifre, settings.admin_sifre):
        return templates.TemplateResponse(
            request=request,
            name="admin_giris.html",
            context={"hata": "Yanlış şifre"},
            status_code=401
        )

    yanit = RedirectResponse(url="/admin/panel", status_code=303)
    yanit.set_cookie(
        key="admin_oturumu",
        value="admin_giris_yapti",
        httponly=True,
        samesite="strict",
        max_age=3600   # 1 saat
    )
    return yanit


@app.get("/admin/panel", response_class=HTMLResponse)
@limiter.limit("60/minute")
async def admin_panel(
    request: Request,
    yetkili: bool = Depends(admin_dogrula),
    db: Session = Depends(get_db)
):
    mesajlar = (
        db.query(Mesaj)
        .order_by(Mesaj.olusturulma_zamani.desc())
        .all()
    )
    return templates.TemplateResponse(
        request=request,
        name="admin_panel.html",
        context={"mesajlar": mesajlar}
    )


@app.post("/admin/mesaj/{mesaj_id}/okundu")
@limiter.limit("60/minute")
async def mesaj_okundu_isaretle(
    request: Request,
    mesaj_id: int,
    yetkili: bool = Depends(admin_dogrula),
    db: Session = Depends(get_db)
):
    mesaj = db.query(Mesaj).filter(Mesaj.id == mesaj_id).first()
    if mesaj:
        mesaj.okundu = True
        db.commit()
    return RedirectResponse(url="/admin/panel", status_code=303)


@app.post("/admin/cikis")
async def admin_cikis():
    yanit = RedirectResponse(url="/admin/giris", status_code=303)
    yanit.delete_cookie("admin_oturumu")
    return yanit