from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.api.deps import get_db_dep
from app.models import Scrape
from app.schemas import ScrapeOut

router = APIRouter(prefix="/scrapes", tags=["scrapes"])

@router.get("", response_model=list[ScrapeOut])
def list_scrapes(db: Session = Depends(get_db_dep)):
    return db.query(Scrape).order_by(Scrape.started_at.desc()).all()
