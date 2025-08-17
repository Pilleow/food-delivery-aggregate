from datetime import datetime, timezone
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import Integer, Boolean, Text
from app.db.base import Base

class Scrape(Base):
    __tablename__ = "scrapes"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    started_at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(tz=timezone.utc))
    finished_at: Mapped[datetime] = mapped_column(nullable=True)
    success: Mapped[bool] = mapped_column(Boolean, default=False)
    inserted_stores: Mapped[int] = mapped_column(Integer, default=0)
    updated_stores: Mapped[int] = mapped_column(Integer, default=0)
    inserted_promotions: Mapped[int] = mapped_column(Integer, default=0)
    skipped_promotions: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str] = mapped_column(Text, nullable=True)
