from datetime import datetime
from sqlalchemy import String, DateTime, Integer, Text, func, Boolean
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base


class Mesaj(Base):
    __tablename__ = "mesajlar"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    isim: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    konu: Mapped[str] = mapped_column(String(200), nullable=False)
    icerik: Mapped[str] = mapped_column(Text, nullable=False)

    # Gönderenin IP adresi — rate limiting loglaması için
    ip_adresi: Mapped[str] = mapped_column(String(45), nullable=True)

    # Admin mesajı okuyup okumadı
    okundu: Mapped[bool] = mapped_column(Boolean, default=False)

    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )

    def __repr__(self) -> str:
        return f"<Mesaj {self.isim}: {self.konu[:30]}>"