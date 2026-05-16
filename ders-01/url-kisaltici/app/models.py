from datetime import datetime
from sqlalchemy import String, DateTime, Integer, func
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base


class KisaURL(Base):
    """
    SQLAlchemy 2.0 stili: Mapped[] ile tip güvenli kolonlar.
    Eskiden: Column(String) — yeni stil: Mapped[str]
    Fark: IDE sana ne döneceğini bilir, hata yakalamak kolaylaşır.
    """
    __tablename__ = "kisa_urllar"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    orijinal_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    kod: Mapped[str] = mapped_column(String(10), unique=True, index=True, nullable=False)
    tiklama_sayisi: Mapped[int] = mapped_column(Integer, default=0)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now()
    )

    def __repr__(self) -> str:
        return f"<KisaURL kod={self.kod} url={self.orijinal_url[:30]}...>"