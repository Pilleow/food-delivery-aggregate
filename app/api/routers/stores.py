import re

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, selectinload
from app.api.deps import get_db_dep
from app.models import Store
from app.schemas import StoreOut
from math import inf

router = APIRouter(prefix="/stores", tags=["stores"])

_price_re = re.compile(r'\d+(?:[\.,]\d+)?')

def parse_price(s: str | None) -> float:
    if not s:
        return inf
    # wyciągnij pierwszą liczbę i zamień przecinek na kropkę (np. "12,99 zł")
    m = _price_re.search(s)
    return float(m.group(0).replace(',', '.')) if m else inf

@router.get("", response_model=list[StoreOut])
def list_stores(db: Session = Depends(get_db_dep)):
    stores = (
        db.query(Store)
        .options(selectinload(Store.promotions))  # unikamy N+1
        .all()
    )
    # sortuj promocje w każdym sklepie po cenie promocyjnej
    for s in stores:
        s.promotions.sort(key=lambda p: parse_price(p.promo_price))
    # sortuj sklepy po najtańszej promocji (jeśli brak promocji → na koniec)
    stores.sort(key=lambda s: parse_price(s.promotions[0].promo_price) if s.promotions else inf)
    return stores

@router.get("/{store_id}", response_model=StoreOut)
def get_store(store_id: int, db: Session = Depends(get_db_dep)):
    store = db.get(Store, store_id)
    if not store:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Store not found")
    _ = store.promotions
    return store
