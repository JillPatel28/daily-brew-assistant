# test_part_c.py: pytest suite for Part C search, ordering, 7-day delay flag, and multi-ticket flag.
from datetime import date
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import db  # noqa: E402
import generate_data  # noqa: E402


@pytest.fixture()
def conn(tmp_path: Path):
    """Build an isolated SQLite DB from freshly generated CSVs in a temp directory."""
    orders_csv = tmp_path / "orders.csv"
    tickets_csv = tmp_path / "tickets.csv"
    db_path = tmp_path / "test.db"

    import random

    rng = random.Random(generate_data.SEED)
    customers = generate_data.build_customers(rng)
    order_rows = generate_data.generate_orders(rng, customers, total_rows=100)
    ticket_rows = generate_data.generate_tickets(rng, order_rows, total_rows=25)

    generate_data.write_csv(
        orders_csv,
        ["order_id", "customer_phone", "customer_name", "created_at", "status", "courier", "awb", "pincode", "items", "total"],
        order_rows,
    )
    generate_data.write_csv(
        tickets_csv,
        ["ticket_id", "customer_phone", "created_at", "channel", "message", "status"],
        ticket_rows,
    )
    db.init_db(db_path=db_path, orders_csv=orders_csv, tickets_csv=tickets_csv)
    connection = db.get_connection(db_path)
    yield connection
    connection.close()


def test_search_by_phone_order_id_and_awb(conn):
    """Phone, order ID, and AWB should all resolve to Asha R and return her orders."""
    by_phone = db.search_customer_orders(conn, "9876500011")
    by_order = db.search_customer_orders(conn, "db10231")
    by_awb = db.search_customer_orders(conn, "DL883201")

    assert by_phone["found"] is True
    assert by_phone["customer_name"] == "Asha R"
    assert [o["order_id"] for o in by_phone["orders"]] == [o["order_id"] for o in by_order["orders"]]
    assert [o["order_id"] for o in by_phone["orders"]] == [o["order_id"] for o in by_awb["orders"]]


def test_newest_first_ordering_and_graceful_empty_or_missing(conn):
    """Customer orders must be sorted newest first; empty and missing queries must not crash."""
    res = db.search_customer_orders(conn, "9876500011")
    timestamps = [o["created_at"] for o in res["orders"]]
    assert timestamps == sorted(timestamps, reverse=True)
    assert res["orders"][0]["order_id"] == "DB10233"

    empty_res = db.search_customer_orders(conn, "   ")
    assert empty_res["found"] is False
    assert empty_res["error"]

    missing_res = db.search_customer_orders(conn, "DOES_NOT_EXIST")
    assert missing_res["found"] is False
    assert missing_res["orders"] == []


def test_seven_day_shipped_delay_flag():
    """Only 'shipped' orders older than 7 days from TODAY (2026-12-10) should be flagged."""
    today = date(2026, 12, 10)
    assert db.is_delayed_shipped({"status": "shipped", "created_at": "2026-12-02T10:00:00"}, today) is True   # 8 days
    assert db.is_delayed_shipped({"status": "shipped", "created_at": "2026-12-03T10:00:00"}, today) is False  # 7 days
    assert db.is_delayed_shipped({"status": "delivered", "created_at": "2026-11-20T10:00:00"}, today) is False
    assert db.is_delayed_shipped({"status": "packed", "created_at": "2026-11-20T10:00:00"}, today) is False


def test_multi_ticket_flag(conn):
    """Customers with more than 1 open ticket are flagged; closed tickets do not count."""
    # Asha R (9876500011) gets T501 + a second open ticket in generate_tickets.
    asha = db.search_customer_orders(conn, "9876500011")
    assert asha["open_ticket_count"] >= 2
    assert asha["multi_ticket_flag"] is True

    # Meera S (9876500033) has only T502 open; add a closed ticket to verify closed ones don't trigger flag.
    conn.execute(
        "INSERT INTO tickets VALUES ('T999', '9876500033', '2026-12-01T10:00:00', 'email', 'resolved issue', 'closed')"
    )
    conn.commit()
    meera = db.search_customer_orders(conn, "9876500033")
    assert meera["open_ticket_count"] == 1
    assert meera["multi_ticket_flag"] is False
