from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """
    Pydantic Settings, .env dosyasını otomatik okur.
    Her değişken tip kontrollüdür — yanlış tip gelirse hata verir.
    """
    app_name: str = "URL Kısaltıcı"
    debug: bool = False
    database_url: str = "sqlite:///./kisaltici.db"
    base_url: str = "http://localhost:8000"
    secret_key: str

    # Pydantic v2 stili — eski "class Config:" artık deprecated
    model_config = {"env_file": ".env", "case_sensitive": False}


# Uygulama genelinde tek bir settings nesnesi
settings = Settings()

# check_same_thread=False: SQLite'ın thread kısıtlamasını kaldırır
engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False}
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Tüm modeller bu sınıftan türeyecek."""
    pass


def get_db():
    """
    FastAPI bağımlılık enjeksiyonu için veritabanı oturumu sağlar.
    yield: istek bitince veritabanını otomatik kapatır.
    try/finally: hata olsa bile bağlantı kapatılır.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()