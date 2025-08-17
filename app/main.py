# app/main.py (your current file)
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from app.core.config import settings
from app.db.session import engine
from sqlalchemy import text
from app.db.base import Base

from app.api.routers import health, stores, promotions, scrapes, sse_scrape
from app.ui import router as ui_router

app = FastAPI(title="Glovo Promotions API (MVC)", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
def on_startup():
    Base.metadata.create_all(bind=engine)
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))

# JSON APIs (unchanged)
app.include_router(health.router, prefix="/api")
app.include_router(stores.router, prefix="/api")
app.include_router(promotions.router, prefix="/api")
app.include_router(scrapes.router, prefix="/api")
app.include_router(sse_scrape.router, prefix="/api")

# UI routes (Jinja)
app.include_router(ui_router)

# Static files (move from "/" to "/static")
app.mount("/static", StaticFiles(directory="frontend", html=False), name="static")
