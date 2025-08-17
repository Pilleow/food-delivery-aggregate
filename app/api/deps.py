from fastapi import Header, HTTPException, Depends
from sqlalchemy.orm import Session
from app.core.config import settings
from app.db.session import get_db

def require_api_key(x_api_key: str = Header(default=None, alias="X-API-Key")):
    if x_api_key != settings.API_KEY:
        raise HTTPException(status_code=401, detail="Invalid or missing API key")

def get_db_dep() -> Session:
    yield from get_db()
