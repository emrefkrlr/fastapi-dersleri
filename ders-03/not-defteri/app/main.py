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