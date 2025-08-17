from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.api.deps import get_db_dep
from app.models import Promotion
from app.schemas import PromotionOut

router = APIRouter(prefix="/promotions", tags=["promotions"])

@router.get("", response_model=list[PromotionOut])
def list_promotions(db: Session = Depends(get_db_dep)):
    return db.query(Promotion).all()
