from typing import List
from pydantic import BaseModel
from app.schemas.promotion import PromotionOut

class StoreOut(BaseModel):
    id: int
    name: str
    url: str
    img: str
    fee: str
    eta: str
    tag: str
    provider: str
    rating_score: float
    rating_count: str
    promotions: List[PromotionOut] = []
    class Config: from_attributes = True
