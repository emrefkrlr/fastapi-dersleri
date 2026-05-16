from datetime import datetime, timedelta, timezone
from typing import Any
import jwt
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash

from app.database import settings

# pwdlib'in önerilen ayarlarıyla şifre hash nesnesi
# PasswordHash.recommended() → Argon2 algoritmasını kullanır
sifre_hasher = PasswordHash.recommended()

ALGORITMA = "HS256"


# ─── Şifre işlemleri ──────────────────────────────────────────────────────────

def sifre_hashle(sifre: str) -> str:
    """
    Düz metin şifreyi Argon2 ile hash'ler.
    Her seferinde farklı sonuç üretir (salt otomatik eklenir).
    """
    return sifre_hasher.hash(sifre)


def sifre_dogrula(duz_sifre: str, hashli_sifre: str) -> bool:
    """
    Kullanıcının girdiği şifre ile veritabanındaki hash'i karşılaştırır.
    Hash'i çözmez — sadece eşleşiyor mu diye bakar.
    """
    return sifre_hasher.verify(duz_sifre, hashli_sifre)


# ─── JWT işlemleri ────────────────────────────────────────────────────────────

def token_olustur(veri: dict[str, Any]) -> str:
    """
    JWT token üretir.

    veri: Token içine koyulacak bilgiler (genellikle {"sub": kullanici_id})
    Otomatik olarak son kullanma tarihi (exp) eklenir.
    """
    payload = veri.copy()

    # Son kullanma zamanı ekle
    # timezone.utc: Zaman diliminden bağımsız, UTC üzerinden çalış
    bitis = datetime.now(timezone.utc) + timedelta(
        minutes=settings.access_token_expire_minutes
    )
    payload["exp"] = bitis

    # PyJWT ile token üret — SECRET_KEY ile imzala
    token = jwt.encode(payload, settings.secret_key, algorithm=ALGORITMA)
    return token


def token_coz(token: str) -> dict[str, Any] | None:
    """
    Token'ı doğrular ve içindeki veriyi döndürür.
    Geçersiz veya süresi dolmuşsa None döner.
    """
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[ALGORITMA]
        )
        return payload
    except InvalidTokenError:
        # Geçersiz imza, süresi dolmuş, format hatası — hepsi buraya düşer
        return None