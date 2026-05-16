from datetime import datetime
from sqlalchemy import String, DateTime, Integer, ForeignKey, Text, func, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class Kullanici(Base):
    __tablename__ = "kullanicilar"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    kullanici_adi: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)

    # Şifre asla düz metin olarak saklanmaz — hash saklanır
    sifre_hash: Mapped[str] = mapped_column(String(255), nullable=False)

    aktif: Mapped[bool] = mapped_column(Boolean, default=True)
    kayit_zamani: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    # İlişki: Bu kullanıcının notları
    # back_populates: Not modelindeki "sahip" alanıyla eşleşir
    # cascade: Kullanıcı silinince notları da silinsin
    notlar: Mapped[list["Not"]] = relationship(
        "Not", back_populates="sahip", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Kullanici {self.kullanici_adi}>"


class Not(Base):
    __tablename__ = "notlar"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    baslik: Mapped[str] = mapped_column(String(200), nullable=False)
    icerik: Mapped[str] = mapped_column(Text, nullable=False)
    olusturulma_zamani: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    guncelleme_zamani: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    # Yabancı anahtar: hangi kullanıcıya ait
    kullanici_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("kullanicilar.id"), nullable=False
    )

    # İlişki: Bu notun sahibi
    sahip: Mapped["Kullanici"] = relationship("Kullanici", back_populates="notlar")

    def __repr__(self) -> str:
        return f"<Not {self.baslik[:30]}>"