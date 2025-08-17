# app/api/routers/sse_scrape.py
from __future__ import annotations

import asyncio
import json
import threading
import uuid
from typing import AsyncGenerator, List, Dict, Any, Optional

from fastapi import APIRouter, Request, HTTPException, Query, Header
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import SessionLocal
from app.services.persist import upsert_data
from app.services.scraper import (
    scrape_glovo_promotions,
    scrape_pyszne_promotions,
)

router = APIRouter()
_active_tokens: set[str] = set()

GLOVO_WEIGHT = 50
PYSZNE_WEIGHT = 50


def _event(data: dict) -> bytes:
    return f"data: {json.dumps(data, ensure_ascii=False)}\n\n".encode("utf-8")


def _count_cards(cards: List[Dict[str, Any]]) -> tuple[int, int]:
    """Zlicz sklepy i promocje w strukturze, którą zwraca scraper."""
    stores = len(cards or [])
    promos = sum(len(c.get("promotions") or []) for c in cards or [])
    return stores, promos


def _run_worker(loop, queue, cancel_evt,
                glovo_url, pyszne_url, headless, wait_seconds, limit_stores,
                cancel_cb=None):
    def push(msg: dict):
        loop.call_soon_threadsafe(queue.put_nowait, msg)

    def progress_cb(phase: str, pct: int, note: str | None = None):
        if pct < 0: pct = 0
        if pct > 100: pct = 100
        push({"phase": phase, "progress": pct,
              "message": note or f"Pobieranie {phase}... {pct}%"})

    all_cards = []

    # ---- Glovo: 0..50 ----
    progress_cb("Glovo", 0)
    try:
        print("Start Glovo")
        glovo_cards = scrape_glovo_promotions(
            url=glovo_url or getattr(settings, "DEFAULT_GLOVO_URL", ""),
            headless=headless,
            wait_seconds=wait_seconds,
            cancel_cb=cancel_cb,
            progress_cb=lambda done, total: progress_cb(
                "Glovo",
                int(GLOVO_WEIGHT * (done / max(total, 1)))
            ),
        )
        print(f"Loaded {len(glovo_cards)} from Glovo")
    except Exception as e:
        push({"phase": "error", "progress": 0, "message": f"Glovo: {e}"})
        return
    all_cards.extend(glovo_cards or [])
    progress_cb("Glovo", GLOVO_WEIGHT)

    if cancel_evt.is_set():
        return

    # ---- Pyszne: 50..100 ----
    try:
        print("Start Pyszne")
        pyszne_cards = scrape_pyszne_promotions(
            url=pyszne_url or getattr(settings, "DEFAULT_PYSZNE_URL", ""),
            headless=headless,
            wait_seconds=wait_seconds,
            cancel_cb=cancel_cb,
            progress_cb=lambda done, total: progress_cb(
                "Pyszne",
                GLOVO_WEIGHT + int((100 - GLOVO_WEIGHT) * (done / max(total, 1)))
            ),
        )
        print(f"Loaded {len(pyszne_cards)} from Pyszne")
    except Exception as e:
        push({"phase": "error", "progress": GLOVO_WEIGHT, "message": f"Pyszne: {e}"})
        print(f"Wystąpił błąd: {e}")
        return
    all_cards.extend(pyszne_cards or [])

    print(f"Zebrano łącznie {len(all_cards)} wpisów.")

    # === ZAPIS DO BAZY ===
    db: Session = SessionLocal()
    try:
        print("Rozpoczęcie wpisania")
        summary = upsert_data(db, all_cards)
        print("Wpisano dane")
    finally:
        db.close()
    push({
        "phase": "done",
        "progress": 100,
        "message": "Zakończono",
        **summary,
    })


@router.post("/scrape/start")
async def scrape_start(x_api_key: str | None = Header(default=None)):
    # Wstaw tu swoje sprawdzenie klucza (przykładowo):
    required = getattr(settings, "API_KEY", None)
    if required and x_api_key != required:
        raise HTTPException(status_code=401, detail="Brak lub zły API key")

    job_id = uuid.uuid4().hex
    token = uuid.uuid4().hex
    _active_tokens.add(f"{job_id}:{token}")
    return {"job_id": job_id, "token": token}


@router.get("/scrape/stream")
async def scrape_stream(
        request: Request,
        job_id: str = Query(...),
        token: str = Query(...),
        glovo_url: Optional[str] = Query(None),
        pyszne_url: Optional[str] = Query(None),
        headless: bool = Query(True),
        wait_seconds: int = Query(25),
        limit_stores: int = Query(100),
):
    key = f"{job_id}:{token}"
    if key not in _active_tokens:
        raise HTTPException(status_code=403, detail="Invalid or expired token")

    async def sse_gen() -> AsyncGenerator[bytes, None]:
        # >>> MISSING PIECES: kolejka, event anulowania, event-loop <<<
        queue: "asyncio.Queue[dict]" = asyncio.Queue()
        loop = asyncio.get_running_loop()
        cancel_evt = threading.Event()

        # >>> URUCHOM WORKERA W WĄTKU <<<
        thr = threading.Thread(
            target=_run_worker,
            args=(loop, queue, cancel_evt, glovo_url, pyszne_url, headless, wait_seconds, limit_stores),
            kwargs={"cancel_cb": lambda: cancel_evt.is_set()},
            daemon=True,
        )
        thr.start()

        try:
            # pierwszy event
            yield _event({"phase": "start", "progress": 0, "message": "Start"})

            while True:
                # (opcjonalnie) szybkie sprawdzenie rozłączenia
                if await request.is_disconnected():
                    cancel_evt.set()
                    break

                # pobierz komunikat od workera albo wyślij keep-alive
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=0.5)
                except asyncio.TimeoutError:
                    try:
                        yield b": keep-alive\n\n"
                        continue
                    except asyncio.CancelledError:
                        cancel_evt.set()
                        break
                    except Exception as e:
                        cancel_evt.set()
                        break

                # wyślij event z kolejki
                try:
                    yield _event(msg)
                except asyncio.CancelledError:
                    cancel_evt.set()
                    break
                except Exception as e:
                    cancel_evt.set()
                    break

                if msg.get("phase") in {"done", "error"}:
                    break
        finally:
            cancel_evt.set()
            _active_tokens.discard(key)
            # nie blokujemy join(); Selenium domknie się w tle

    return StreamingResponse(
        sse_gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )
