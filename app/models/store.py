from typing import List
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import Integer, String, Float
from app.db.base import Base

class Store(Base):
    __tablename__ = "stores"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), default="")
    url: Mapped[str] = mapped_column(String(1024), unique=True, index=True)
    img: Mapped[str] = mapped_column(String(1024), default="")
    fee: Mapped[str] = mapped_column(String(64), default="")
    eta: Mapped[str] = mapped_column(String(64), default="")
    tag: Mapped[str] = mapped_column(String(128), default="")
    provider: Mapped[str] = mapped_column(String(64), default="")
    rating_score: Mapped[float] = mapped_column(Float, default=-1.0)
    rating_count: Mapped[str] = mapped_column(String(32), default="0")
    promotions: Mapped[List["Promotion"]] = relationship(back_populates="store", cascade="all, delete-orphan")
