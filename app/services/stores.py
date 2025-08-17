# app/services/stores.py
from __future__ import annotations
from typing import List, Dict, Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.store import Store
from app.models.promotion import Promotion
from app.models.scrape import Scrape


def _map_promotion(p: Promotion) -> Dict[str, Any]:
    return {
        "image": p.image or "",
        "name": p.name or "",
        "description": p.description or "",
        "promotion": p.promotion or "",
        "promo_price": p.promo_price or "",
        "original_price": p.original_price or "",
        "is_prime_only": bool(p.is_prime_only),
    }


def _map_store(s: Store) -> Dict[str, Any]:
    return {
        "name": s.name or "",
        "url": s.url or "",
        "img": s.img or "",
        "fee": s.fee or "",
        "eta": s.eta or "",
        "tag": s.tag or "",
        "provider": s.provider or "",
        "rating": {
            "score": float(s.rating_score) if s.rating_score is not None else -1.0,
            "count": s.rating_count or "0",
        },
        "promotions": [_map_promotion(p) for p in (s.promotions or [])],
    }


def list_stores_for_ui(db: Session) -> List[Dict[str, Any]]:
    rows = (
        db.execute(
            select(Store)
            .options(selectinload(Store.promotions))  # avoid N+1
        )
        .scalars()
        .all()
    )

    data = [_map_store(s) for s in rows]

    # Sort: stores with promotions first, then by name (case-insensitive)
    data.sort(key=lambda x: (0 if x["promotions"] else 1, (x["name"] or "").lower()))
    return data


def get_last_update_iso(db: Session) -> Optional[str]:
    """
    Returns the ISO string of the most recent scrape (prefer finished & successful),
    or None if no scrape row exists.
    """
    # Prefer latest successful with finished_at
    latest_success = (
        db.execute(
            select(Scrape)
            .where(Scrape.success.is_(True))
            .order_by(Scrape.finished_at.desc().nullslast(), Scrape.started_at.desc())
            .limit(1)
        )
        .scalars()
        .first()
    )

    if latest_success:
        dt = latest_success.finished_at or latest_success.started_at
        return dt.isoformat() if dt else None

    # Fallback: any latest by started_at
    latest_any = (
        db.execute(
            select(Scrape).order_by(Scrape.started_at.desc()).limit(1)
        )
        .scalars()
        .first()
    )
    if not latest_any:
        return None

    dt = latest_any.finished_at or latest_any.started_at
    return dt.isoformat() if dt else None
