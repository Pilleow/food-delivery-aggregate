from datetime import datetime
from typing import Optional
from pydantic import BaseModel, HttpUrl

class ScrapeRequest(BaseModel):
    glovo_url: Optional[HttpUrl] = None
    pyszne_url: Optional[HttpUrl] = None
    headless: bool = True
    wait_seconds: int = 20

class ScrapeResult(BaseModel):
    inserted_stores: int
    updated_stores: int
    inserted_promotions: int
    skipped_promotions: int

class ScrapeOut(BaseModel):
    id: int
    started_at: datetime
    finished_at: Optional[datetime]
    success: bool
    inserted_stores: int
    updated_stores: int
    inserted_promotions: int
    skipped_promotions: int
    error_message: Optional[str] = None
    class Config: from_attributes = True
