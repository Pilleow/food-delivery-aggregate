from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import Integer, String, Text, ForeignKey, UniqueConstraint, Boolean
from app.db.base import Base

class Promotion(Base):
    __tablename__ = "promotions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id"), index=True)

    name: Mapped[str] = mapped_column(String(255), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    promotion: Mapped[str] = mapped_column(String(255), default="")
    promo_price: Mapped[str] = mapped_column(String(64), default="")
    original_price: Mapped[str] = mapped_column(String(64), default="")
    image: Mapped[str] = mapped_column(String(1024), default="")
    is_prime_only: Mapped[bool] = mapped_column(Boolean, default=False)

    store: Mapped["Store"] = relationship(back_populates="promotions")

    __table_args__ = (
        UniqueConstraint("store_id", "name", "promo_price", "original_price", name="uq_promo_item"),
    )
