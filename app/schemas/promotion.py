from pydantic import BaseModel

class PromotionOut(BaseModel):
    id: int
    name: str
    description: str
    promotion: str
    promo_price: str
    original_price: str
    image: str
    is_prime_only: bool = False
    class Config: from_attributes = True
