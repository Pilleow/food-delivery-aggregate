# app/ui.py
from fastapi import APIRouter, Request, Depends
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.stores import list_stores_for_ui

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")

@router.get("/", response_class=HTMLResponse)
def home(request: Request, db: Session = Depends(get_db)):
    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "stores": list_stores_for_ui(db),     # list[dict] in your shape
            "last_update": None # get_last_update_iso(db)  # or None
        },
    )

@router.get("/ui/stores", response_class=HTMLResponse)
def stores_partial(request: Request, db: Session = Depends(get_db)):
    return templates.TemplateResponse(
        "_stores.html",
        {"request": request, "stores": list_stores_for_ui(db)},
    )
