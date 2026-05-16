import secrets
import hmac
from datetime import datetime, timedelta, timezone
from fastapi import Cookie, HTTPException, Request, status
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.database import settings


# ─── Rate Limiter ─────────────────────────────────────────────────────────────

# get_remote_address: İstemcinin IP adresini döndürür
# Bu IP bazlı rate limiting yapar — aynı IP çok fazla istek atarsa bloklanır
limiter = Limiter(key_func=get_remote_address)


# ─── CSRF Token ───────────────────────────────────────────────────────────────

def csrf_token_olustur() -> str:
    """
    Kriptografik olarak güvenli, tahmin edilemez bir CSRF token üretir.
    32 byte = 64 karakter hex string.
    """
    return secrets.token_hex(32)


def csrf_token_dogrula(
    form_token: str | None,
    cookie_token: str | None
) -> bool:
    """
    Form'dan gelen token ile cookie'deki token'ı karşılaştırır.

    hmac.compare_digest neden == kullanmıyoruz?
    Normal string karşılaştırması (==) timing saldırısına açıktır:
    İlk karakterde farklılık bulursa anında döner, son karakterde bulursa
    geç döner. Saldırgan bu süre farkından token'ı tahmin edebilir.
    hmac.compare_digest her zaman aynı sürede karşılaştırır.
    """
    if not form_token or not cookie_token:
        return False
    return hmac.compare_digest(form_token, cookie_token)


def csrf_dogrulama_yap(
    csrf_token: str | None = Cookie(default=None),
    form_csrf_token: str | None = None
) -> None:
    """
    FastAPI bağımlılığı olarak kullanılacak CSRF doğrulayıcı.
    Token geçersizse 403 fırlatır.
    """
    if not csrf_token_dogrula(form_csrf_token, csrf_token):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Geçersiz veya eksik CSRF token. Lütfen sayfayı yenileyin."
        )


# ─── Güvenlik Başlıkları Middleware ───────────────────────────────────────────

async def guvenlik_basliklari_ekle(request: Request, call_next):
    """
    Her HTTP yanıtına güvenlik başlıkları ekleyen middleware.

    Middleware = Her isteği ve yanıtı kesen ara katman.
    call_next(request) = bir sonraki aşamayı (route fonksiyonu) çalıştır.
    """
    yanit = await call_next(request)

    # Tarayıcı bu siteyi iframe içine alamaz — clickjacking koruması
    yanit.headers["X-Frame-Options"] = "DENY"

    # Tarayıcı Content-Type'ı tahmin etmeye çalışmasın — MIME sniffing koruması
    yanit.headers["X-Content-Type-Options"] = "nosniff"

    # Sadece HTTPS üzerinden erişilsin (production'da aktif et)
    # yanit.headers["Strict-Transport-Security"] = "max-age=31536000"

    # Hangi kaynaklardan içerik yüklenebileceğini kısıtla
    # 'self' = sadece aynı domain, cdn.jsdelivr.net = Tailwind ve HTMX için
    yanit.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' cdn.jsdelivr.net; "
        "style-src 'self' 'unsafe-inline' cdn.jsdelivr.net; "
    )

    return yanit


# ─── Admin Kimlik Doğrulama ───────────────────────────────────────────────────

def admin_dogrula(
    admin_oturumu: str | None = Cookie(default=None)
) -> bool:
    """
    Admin oturum cookie'sini doğrular.
    Geçersizse 401 fırlatır.
    """
    if not admin_oturumu or admin_oturumu != "admin_giris_yapti":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Admin girişi gerekli"
        )
    return True