# db.py: SQLite loader, indexes, search queries, delay/multi-ticket flags, and suggested replies.
import csv
import sqlite3
from datetime import date, datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = BASE_DIR / "daily_brew.db"
DEFAULT_ORDERS_CSV = BASE_DIR / "orders.csv"
DEFAULT_TICKETS_CSV = BASE_DIR / "tickets.csv"

# Fixed reference date so the 7-day shipment delay flag is reproducible in demos and tests.
TODAY = date(2026, 12, 10)


def get_connection(db_path: Path | str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    """Open a SQLite connection with dictionary-style row access."""
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def init_db(
    db_path: Path | str = DEFAULT_DB_PATH,
    orders_csv: Path | str = DEFAULT_ORDERS_CSV,
    tickets_csv: Path | str = DEFAULT_TICKETS_CSV,
) -> None:
    """Rebuild SQLite tables from CSVs and create B-tree indexes for fast lookups."""
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            DROP TABLE IF EXISTS orders;
            DROP TABLE IF EXISTS tickets;

            CREATE TABLE orders (
                order_id TEXT PRIMARY KEY COLLATE NOCASE,
                customer_phone TEXT NOT NULL,
                customer_name TEXT NOT NULL,
                created_at TEXT NOT NULL,
                status TEXT NOT NULL,
                courier TEXT NOT NULL,
                awb TEXT NOT NULL COLLATE NOCASE,
                pincode TEXT NOT NULL,
                items TEXT NOT NULL,
                total INTEGER NOT NULL
            );

            CREATE TABLE tickets (
                ticket_id TEXT PRIMARY KEY COLLATE NOCASE,
                customer_phone TEXT NOT NULL,
                created_at TEXT NOT NULL,
                channel TEXT NOT NULL,
                message TEXT NOT NULL,
                status TEXT NOT NULL
            );

            CREATE INDEX idx_orders_phone ON orders(customer_phone);
            CREATE INDEX idx_orders_awb ON orders(awb);
            CREATE INDEX idx_orders_created_at ON orders(created_at DESC);
            CREATE INDEX idx_tickets_phone ON tickets(customer_phone);
            CREATE INDEX idx_tickets_status ON tickets(status);
            """
        )

        with open(orders_csv, encoding="utf-8") as f:
            orders = [
                (
                    r["order_id"], r["customer_phone"], r["customer_name"],
                    r["created_at"], r["status"], r["courier"], r["awb"],
                    r["pincode"], r["items"], int(r["total"]),
                )
                for r in csv.DictReader(f)
            ]
        conn.executemany(
            "INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", orders
        )

        with open(tickets_csv, encoding="utf-8") as f:
            tickets = [
                (
                    r["ticket_id"], r["customer_phone"], r["created_at"],
                    r["channel"], r["message"], r["status"],
                )
                for r in csv.DictReader(f)
            ]
        conn.executemany(
            "INSERT INTO tickets VALUES (?, ?, ?, ?, ?, ?)", tickets
        )


def ensure_db(db_path: Path | str = DEFAULT_DB_PATH) -> None:
    """Create the SQLite database on first run if it does not exist yet."""
    if not Path(db_path).exists():
        init_db(db_path=db_path)


def is_delayed_shipped(order: dict, today: date = TODAY) -> bool:
    """Flag orders that are still 'shipped' more than 7 days after creation."""
    if order["status"] != "shipped":
        return False
    order_date = datetime.fromisoformat(order["created_at"]).date()
    return (today - order_date).days > 7


def _annotate_order(row: sqlite3.Row, today: date = TODAY) -> dict:
    order = dict(row)
    order["delayed_flag"] = is_delayed_shipped(order, today=today)
    return order


def get_open_ticket_count(conn: sqlite3.Connection, phone: str) -> int:
    """Return number of open tickets for a given customer phone."""
    row = conn.execute(
        "SELECT COUNT(*) AS cnt FROM tickets WHERE customer_phone = ? AND status = 'open'",
        (phone,),
    ).fetchone()
    return int(row["cnt"]) if row else 0


def search_customer_orders(
    conn: sqlite3.Connection, raw_query: str, today: date = TODAY
) -> dict:
    """Search by phone, order ID, or AWB and return all orders for that customer, newest first."""
    query = raw_query.strip()
    if not query:
        return {
            "query": "",
            "found": False,
            "error": "Enter a phone number, order ID, or AWB to search.",
            "customer_name": None,
            "customer_phone": None,
            "orders": [],
            "open_ticket_count": 0,
            "multi_ticket_flag": False,
        }

    match = conn.execute(
        """
        SELECT customer_phone, customer_name
        FROM orders
        WHERE customer_phone = ? OR order_id = ? OR (awb != '' AND awb = ?)
        LIMIT 1
        """,
        (query, query, query),
    ).fetchone()

    if not match:
        return {
            "query": query,
            "found": False,
            "error": f"No orders found matching '{query}'.",
            "customer_name": None,
            "customer_phone": None,
            "orders": [],
            "open_ticket_count": 0,
            "multi_ticket_flag": False,
        }

    phone = match["customer_phone"]
    rows = conn.execute(
        "SELECT * FROM orders WHERE customer_phone = ? ORDER BY created_at DESC",
        (phone,),
    ).fetchall()
    orders = [_annotate_order(r, today=today) for r in rows]
    open_tickets = get_open_ticket_count(conn, phone)

    return {
        "query": query,
        "found": True,
        "error": None,
        "customer_name": match["customer_name"],
        "customer_phone": phone,
        "orders": orders,
        "open_ticket_count": open_tickets,
        "multi_ticket_flag": open_tickets > 1,
    }


def suggested_reply(order: dict | None, customer_name: str = "there") -> str:
    """Draft an editable support reply based on the customer's latest order status."""
    if not order:
        return (
            f"Hi {customer_name}, thanks for reaching out to Daily Brew! "
            "Could you please share your order ID or registered phone number so we can look this up?"
        )

    oid = order["order_id"]
    items = order["items"]
    status = order["status"]
    courier = order["courier"] or "our courier partner"
    awb = order["awb"] or "pending"

    if status == "packed":
        return (
            f"Hi {customer_name}, your order {oid} ({items}) is packed and ready for pickup. "
            "Orders ship within 1-2 business days, and we'll share tracking details as soon as it dispatches."
        )
    if status == "shipped":
        if order.get("delayed_flag"):
            return (
                f"Hi {customer_name}, we're really sorry for the delay on order {oid} ({items}). "
                f"It shipped via {courier} (AWB: {awb}) and has taken longer than 7 days. "
                "We are escalating this with the courier today and will update you shortly."
            )
        return (
            f"Hi {customer_name}, your order {oid} ({items}) has shipped via {courier} "
            f"(AWB: {awb}). Delivery typically takes 3-7 business days depending on your pin code."
        )
    if status == "delivered":
        return (
            f"Hi {customer_name}, order {oid} ({items}) shows as delivered via {courier} "
            f"(AWB: {awb}). If you haven't received it, please check with security/family and reply here so we can investigate immediately."
        )
    if status == "returned":
        return (
            f"Hi {customer_name}, we see that order {oid} ({items}, AWB: {awb}) was returned to us by {courier}. "
            "Would you like us to reship it right away or process a full refund?"
        )
    return f"Hi {customer_name}, we are checking on your order {oid} and will get back to you shortly."


def get_open_tickets_with_context(
    conn: sqlite3.Connection, today: date = TODAY
) -> list[dict]:
    """Fetch all open tickets joined with the customer's latest order, flags, and suggested reply."""
    ticket_rows = conn.execute(
        "SELECT * FROM tickets WHERE status = 'open' ORDER BY created_at DESC"
    ).fetchall()

    # Pre-compute open ticket counts per phone in one query instead of N+1 queries.
    counts = {
        r["customer_phone"]: int(r["cnt"])
        for r in conn.execute(
            "SELECT customer_phone, COUNT(*) AS cnt FROM tickets WHERE status = 'open' GROUP BY customer_phone"
        ).fetchall()
    }

    enriched: list[dict] = []
    for t_row in ticket_rows:
        ticket = dict(t_row)
        phone = ticket["customer_phone"]
        latest_row = conn.execute(
            "SELECT * FROM orders WHERE customer_phone = ? ORDER BY created_at DESC LIMIT 1",
            (phone,),
        ).fetchone()
        latest_order = _annotate_order(latest_row, today=today) if latest_row else None
        customer_name = latest_order["customer_name"] if latest_order else "there"
        open_count = counts.get(phone, 0)

        ticket["customer_name"] = customer_name
        ticket["latest_order"] = latest_order
        ticket["open_ticket_count"] = open_count
        ticket["multi_ticket_flag"] = open_count > 1
        ticket["suggested_reply"] = suggested_reply(latest_order, customer_name=customer_name)
        enriched.append(ticket)

    return enriched


if __name__ == "__main__":
    init_db()
    print(f"Loaded SQLite DB at {DEFAULT_DB_PATH}")
