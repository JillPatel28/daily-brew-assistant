# generate_data.py: create reproducible synthetic orders.csv (~1,000 rows) and tickets.csv (~60 rows).
import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

SEED = 42
BASE_DIR = Path(__file__).resolve().parent

SAMPLE_ORDERS = [
    ["DB10231", "9876500011", "Asha R", "2026-11-20T10:12:00", "shipped", "Delhivery", "DL883201", "560034", "Cold Brew 6-pack x1", 540],
    ["DB10232", "9876500022", "Rohit K", "2026-11-21T14:40:00", "delivered", "BlueDart", "BD772110", "400050", "Beans 250g x2", 798],
    ["DB10233", "9876500011", "Asha R", "2026-11-25T09:05:00", "packed", "", "", "560034", "Instant Coffee x3", 747],
    ["DB10234", "9876500033", "Meera S", "2026-11-18T18:22:00", "returned", "Delhivery", "DL883355", "110017", "Cold Brew 6-pack x1", 540],
]

SAMPLE_TICKETS = [
    ["T501", "9876500011", "2026-11-26T11:00:00", "whatsapp", "where is my order??", "open"],
    ["T502", "9876500033", "2026-11-26T12:30:00", "email", "I never got my coffee, refund please", "open"],
]

FIRST_NAMES = [
    "Aarav", "Ananya", "Aditya", "Bhavna", "Chirag", "Deepika", "Dev", "Diya",
    "Gaurav", "Ishita", "Kabir", "Kavya", "Karan", "Megha", "Nikhil", "Nisha",
    "Pooja", "Pranav", "Priya", "Rahul", "Rhea", "Rohan", "Sanya", "Siddharth",
    "Sneha", "Tanvi", "Varun", "Vidya", "Vikram", "Zoya",
]
LAST_INITIALS = list("ABCDEFGHIJKLMNPRSTUV")
PINCODES = [
    "560034", "560001", "400050", "400001", "110017", "110001", "600001",
    "500032", "411001", "700001", "380015", "302001", "122002", "201301",
]
COURIERS = [("Delhivery", "DL"), ("BlueDart", "BD"), ("Ecom Express", "EX")]
CATALOG = [
    ("Cold Brew 6-pack", 540),
    ("Hazelnut Cold Brew 6-pack", 540),
    ("Beans 250g", 399),
    ("Dark Roast Beans 250g", 399),
    ("Instant Coffee", 249),
]
STATUS_WEIGHTS = ["delivered"] * 55 + ["shipped"] * 25 + ["packed"] * 12 + ["returned"] * 8

TICKET_MESSAGES = [
    "Where is my order? It has not moved since days.",
    "Tracking link shows no update, please check!",
    "Need delivery update before weekend.",
    "Bottle arrived leaking, can you replace it?",
    "Order still packed, when will it ship?",
    "Delivery boy did not call and marked returned.",
    "Please share AWB number for my order.",
    "Want to cancel or check status of my coffee pack.",
]
CHANNELS = ["whatsapp", "email", "instagram", "web"]


def build_customers(rng: random.Random, count: int = 620) -> list[tuple[str, str, str]]:
    """Create a pool of recurring customers so many share multiple orders."""
    customers: list[tuple[str, str, str]] = []
    for idx in range(count):
        phone = f"98765{10000 + idx:05d}"
        name = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_INITIALS)}"
        pincode = rng.choice(PINCODES)
        customers.append((phone, name, pincode))
    return customers


def generate_orders(rng: random.Random, customers: list[tuple[str, str, str]], total_rows: int = 1000) -> list[list]:
    """Generate ~1,000 orders starting with the 4 sample rows, up to 2026-12-10."""
    rows: list[list] = [list(r) for r in SAMPLE_ORDERS]
    end_dt = datetime(2026, 12, 10, 20, 0, 0)
    start_dt = datetime(2026, 10, 15, 8, 0, 0)
    span_seconds = int((end_dt - start_dt).total_seconds())

    for idx in range(len(rows), total_rows):
        order_id = f"DB{10231 + idx}"
        phone, name, pincode = rng.choice(customers)
        created_at = (start_dt + timedelta(seconds=rng.randint(0, span_seconds))).strftime("%Y-%m-%dT%H:%M:%S")
        status = rng.choice(STATUS_WEIGHTS)

        if status == "packed":
            # Packed orders have not been handed to a courier yet.
            courier, awb = "", ""
        else:
            courier, prefix = rng.choice(COURIERS)
            awb = f"{prefix}{880000 + idx}"

        item_name, unit_price = rng.choice(CATALOG)
        qty = rng.choice([1, 1, 1, 2, 3])
        rows.append([order_id, phone, name, created_at, status, courier, awb, pincode, f"{item_name} x{qty}", unit_price * qty])
    return rows


def generate_tickets(rng: random.Random, order_rows: list[list], total_rows: int = 60) -> list[list]:
    """Generate ~60 support tickets, ensuring several customers have 2+ open tickets."""
    rows: list[list] = [list(r) for r in SAMPLE_TICKETS]
    # Include Asha R (9876500011) and 6 other repeat customers so multi-ticket flags appear in the UI.
    repeat_phones = ["9876500011"] + [r[1] for r in order_rows[10:16]]
    end_dt = datetime(2026, 12, 10, 21, 0, 0)
    start_dt = datetime(2026, 11, 18, 9, 0, 0)
    span_seconds = int((end_dt - start_dt).total_seconds())

    # Guarantee a second open ticket for Asha R and repeat customers first.
    for phone in repeat_phones:
        if len(rows) >= total_rows:
            break
        tid = f"T{501 + len(rows)}"
        created_at = (start_dt + timedelta(seconds=rng.randint(0, span_seconds))).strftime("%Y-%m-%dT%H:%M:%S")
        rows.append([tid, phone, created_at, rng.choice(CHANNELS), rng.choice(TICKET_MESSAGES), "open"])

    while len(rows) < total_rows:
        tid = f"T{501 + len(rows)}"
        order = rng.choice(order_rows[4:])
        created_at = (start_dt + timedelta(seconds=rng.randint(0, span_seconds))).strftime("%Y-%m-%dT%H:%M:%S")
        status = "open" if rng.random() < 0.72 else "closed"
        rows.append([tid, order[1], created_at, rng.choice(CHANNELS), rng.choice(TICKET_MESSAGES), status])
    return rows


def write_csv(path: Path, header: list[str], rows: list[list]) -> None:
    """Write rows to a UTF-8 CSV file."""
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)


def main() -> None:
    rng = random.Random(SEED)
    customers = build_customers(rng)
    order_rows = generate_orders(rng, customers, total_rows=1000)
    ticket_rows = generate_tickets(rng, order_rows, total_rows=60)

    write_csv(
        BASE_DIR / "orders.csv",
        ["order_id", "customer_phone", "customer_name", "created_at", "status", "courier", "awb", "pincode", "items", "total"],
        order_rows,
    )
    write_csv(
        BASE_DIR / "tickets.csv",
        ["ticket_id", "customer_phone", "created_at", "channel", "message", "status"],
        ticket_rows,
    )
    print(f"Generated {len(order_rows)} orders and {len(ticket_rows)} tickets.")


if __name__ == "__main__":
    main()
