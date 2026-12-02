"""The one table, `orders`, and the queries the API needs."""

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.config import settings
from app.models import Order, OrderIn

SCHEMA = """
CREATE TABLE IF NOT EXISTS orders (
    id          SERIAL PRIMARY KEY,
    student_id  TEXT        NOT NULL,
    item        TEXT        NOT NULL,
    pickup_slot TEXT        NOT NULL,
    status      TEXT        NOT NULL DEFAULT 'placed',
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
)
"""

_pool: ConnectionPool | None = None
_schema_ready = False


def open_pool() -> None:
    global _pool
    # wait=False: start serving /healthz even while the database is still down.
    _pool = ConnectionPool(settings.conninfo, min_size=1, max_size=5, timeout=5, open=False)
    _pool.open(wait=False)


def close_pool() -> None:
    if _pool is not None:
        _pool.close()


def ensure_schema() -> None:
    global _schema_ready
    if _schema_ready:
        return
    with _pool.connection() as conn:
        conn.execute(SCHEMA)
    _schema_ready = True


def ping() -> None:
    with _pool.connection() as conn:
        conn.execute("SELECT 1")


def insert_order(order: OrderIn) -> Order:
    ensure_schema()
    with _pool.connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            "INSERT INTO orders (student_id, item, pickup_slot) VALUES (%s, %s, %s) RETURNING *",
            (order.student_id, order.item, order.pickup_slot),
        )
        return Order(**cur.fetchone())


def get_order(order_id: int) -> Order | None:
    ensure_schema()
    with _pool.connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SELECT * FROM orders WHERE id = %s", (order_id,))
        row = cur.fetchone()
        return Order(**row) if row else None
