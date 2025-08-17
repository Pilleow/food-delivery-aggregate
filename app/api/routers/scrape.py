from datetime import datetime, timezone
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.api.deps import get_db_dep, require_api_key
from app.core.config import settings
from app.schemas import ScrapeRequest, ScrapeResult
from app.models import Scrape
from app.services.scraper import scrape_promotions
from app.services.persist import upsert_data

router = APIRouter(prefix="/scrape", tags=["scrape"])

@router.post("", response_model=ScrapeResult, dependencies=[Depends(require_api_key)])
def trigger_scrape(payload: ScrapeRequest, db: Session = Depends(get_db_dep)):
    glovo_url = str(payload.glovo_url) if payload.glovo_url else settings.DEFAULT_GLOVO_URL
    pyszne_url = str(payload.pyszne_url) if payload.pyszne_url else settings.DEFAULT_PYSZNE_URL
    log = Scrape(started_at=datetime.now(tz=timezone.utc))
    db.add(log); db.flush()
    try:
        data = scrape_promotions(
            glovo_url=glovo_url,
            pyszne_url=pyszne_url,
            headless=payload.headless,
            wait_seconds=payload.wait_seconds
        )
        summary = upsert_data(db, data)
        log.finished_at = datetime.now(tz=timezone.utc)
        log.success = True
        log.inserted_stores = summary["inserted_stores"]
        log.updated_stores = summary["updated_stores"]
        log.inserted_promotions = summary["inserted_promotions"]
        log.skipped_promotions = summary["skipped_promotions"]
        db.commit()
        return ScrapeResult(**summary)
    except Exception as e:
        log.finished_at = datetime.now(tz=timezone.utc)
        log.success = False
        log.error_message = str(e)
        db.commit()
        from fastapi import HTTPException
        raise HTTPException(status_code=500, detail=f"Scrape failed: {e}")
