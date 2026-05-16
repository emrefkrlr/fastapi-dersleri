from datetime import date
from decimal import Decimal
from enum import Enum as PyEnum
from sqlalchemy import String, Date, Numeric, Integer, ForeignKey, Enum, func, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class IslemTuru(PyEnum):
    """
    Python Enum → Veritabanında string olarak saklanır.
    Serbest string yerine enum kullanmak:
    - Geçersiz değerlerin girilmesini engeller
    - IDE otomatik tamamlama sağlar
    - Refactor kolaylaşır
    """
    GELIR = "gelir"
    GIDER = "gider"


class Kategori(Base):
    __tablename__ = "kategoriler"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    ad: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    tur: Mapped[IslemTuru] = mapped_column(
        Enum(IslemTuru), nullable=False
    )

    # One-to-many: Bir kategorinin birçok işlemi var
    # lazy="select": İşlemler sadece istenince yüklenir (varsayılan)
    islemler: Mapped[list["Islem"]] = relationship(
        "Islem",
        back_populates="kategori",
        cascade="all, delete-orphan",
        lazy="select"
    )

    def __repr__(self) -> str:
        return f"<Kategori {self.ad} ({self.tur.value})>"


class Islem(Base):
    __tablename__ = "islemler"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    # Numeric: Para birimi için float değil Decimal kullan
    # float'ın kayan nokta hatası olur: 0.1 + 0.2 = 0.30000000000000004
    # Numeric(10, 2): Toplam 10 hane, 2 ondalık → 99999999.99'a kadar
    miktar: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)

    aciklama: Mapped[str] = mapped_column(String(500), nullable=False)
    tarih: Mapped[date] = mapped_column(Date, nullable=False)

    kategori_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("kategoriler.id"), nullable=False
    )

    # Many-to-one: Birçok işlem bir kategoriye ait
    kategori: Mapped["Kategori"] = relationship(
        "Kategori", back_populates="islemler"
    )
    
    notlar: Mapped[str | None] = mapped_column(String(1000), nullable=True)

    def __repr__(self) -> str:
        return f"<Islem {self.aciklama[:30]} {self.miktar}>"