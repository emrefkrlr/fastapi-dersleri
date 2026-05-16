from fastapi import Depends, Cookie, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Kullanici
from app.auth import token_coz


def aktif_kullanici_al(
    erisim_tokeni: str | None = Cookie(default=None),
    db: Session = Depends(get_db)
) -> Kullanici:
    """
    Cookie'deki token'ı okur, doğrular, kullanıcıyı döndürür.
    Token yoksa veya geçersizse 401 hata fırlatır.

    Bu fonksiyon bir FastAPI bağımlılığıdır.
    Route'lara Depends(aktif_kullanici_al) ile eklenir.

    Cookie(default=None): HTTP isteğindeki "erisim_tokeni" adlı
    cookie'yi otomatik okur. Yoksa None döner.
    """
    kimlik_dogrulanamadi = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Giriş yapmanız gerekiyor",
    )

    if not erisim_tokeni:
        raise kimlik_dogrulanamadi

    payload = token_coz(erisim_tokeni)
    if payload is None:
        raise kimlik_dogrulanamadi

    # Token'daki "sub" alanı kullanıcı ID'sidir
    kullanici_id: str | None = payload.get("sub")
    if kullanici_id is None:
        raise kimlik_dogrulanamadi

    kullanici = db.query(Kullanici).filter(
        Kullanici.id == int(kullanici_id)
    ).first()

    if kullanici is None or not kullanici.aktif:
        raise kimlik_dogrulanamadi

    return kullanici


def opsiyonel_kullanici_al(
    erisim_tokeni: str | None = Cookie(default=None),
    db: Session = Depends(get_db)
) -> Kullanici | None:
    """
    Giriş yapılmışsa kullanıcıyı döndürür, yapılmamışsa None.
    Hata fırlatmaz.
    Hem giriş yapmış hem de yapmamış kullanıcıya açık sayfalar için.
    """
    if not erisim_tokeni:
        return None
    payload = token_coz(erisim_tokeni)
    if payload is None:
        return None
    kullanici_id = payload.get("sub")
    if kullanici_id is None:
        return None
    return db.query(Kullanici).filter(Kullanici.id == int(kullanici_id)).first()