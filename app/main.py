"""LunchLine: students pre-order lunch at the canteen and collect it at a chosen time.

The service is deliberately small: a menu, placing an order and looking an order up.
Everything environment-specific comes from environment variables (see app/config.py).
"""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

import psycopg
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from psycopg_pool import PoolTimeout

from app import db
from app.config import settings
from app.models import Order, OrderIn

logging.basicConfig(
    level=settings.log_level,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
log = logging.getLogger("lunchline")


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.open_pool()
    try:
        db.ensure_schema()
    except Exception as exc:  # the database may still be starting; /readyz retries
        log.warning("database not ready at startup: %s", exc)
    log.info("started instance=%s version=%s", settings.instance_name, settings.app_version)
    yield
    db.close_pool()


app = FastAPI(title="LunchLine", version=settings.app_version, lifespan=lifespan)


@app.middleware("http")
async def served_by(request: Request, call_next):
    # Lets the failover demo show which backend answered each request.
    response = await call_next(request)
    response.headers["X-Served-By"] = settings.instance_name
    return response


@app.exception_handler(PoolTimeout)
@app.exception_handler(psycopg.OperationalError)
async def database_unavailable(_: Request, exc: Exception):
    # Without this a database outage surfaced as a bare 500 after a 5 s hang.
    # 503 + Retry-After tells clients (and people) it is temporary.
    log.error("database unavailable: %s", exc)
    return JSONResponse(
        status_code=503,
        content={"detail": "orders are temporarily unavailable, please try again in a moment"},
        headers={"Retry-After": "5", "X-Served-By": settings.instance_name},
    )


@app.get("/healthz")
def healthz():
    """Liveness: the process is up and serving HTTP. Does not touch the database."""
    return {"status": "ok", "instance": settings.instance_name, "version": settings.app_version}


@app.get("/readyz")
def readyz():
    """Readiness: only send traffic here if the database answers."""
    try:
        db.ensure_schema()
        db.ping()
    except Exception as exc:
        log.warning("readiness check failed: %s", exc)
        return JSONResponse(status_code=503, content={"status": "unavailable", "instance": settings.instance_name})
    return {"status": "ready", "instance": settings.instance_name}


@app.get("/api/menu")
def menu():
    return {"items": settings.menu_items, "pickup_slots": settings.pickup_slots}


@app.post("/api/orders", status_code=201, response_model=Order)
def place_order(order: OrderIn, response: Response):
    if order.item not in settings.menu_items:
        raise HTTPException(status_code=422, detail=f"'{order.item}' is not on today's menu")
    if order.pickup_slot not in settings.pickup_slots:
        raise HTTPException(status_code=422, detail=f"'{order.pickup_slot}' is not a pickup slot")
    try:
        created = db.insert_order(order, settings.slot_capacity)
    except db.SlotFull:
        detail = f"pickup slot {order.pickup_slot} is full, choose another"
        raise HTTPException(status_code=409, detail=detail) from None
    log.info("order placed id=%s item=%s slot=%s", created.id, created.item, created.pickup_slot)
    response.headers["Location"] = f"/api/orders/{created.id}"
    return created


@app.get("/api/orders/{order_id}", response_model=Order)
def get_order(order_id: int):
    found = db.get_order(order_id)
    if found is None:
        raise HTTPException(status_code=404, detail=f"order {order_id} not found")
    return found


# The order page and live backend view. Mounted last so the API routes above win.
app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True), name="static")
