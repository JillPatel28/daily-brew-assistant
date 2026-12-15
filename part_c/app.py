# app.py: single-page Flask internal support tool for Daily Brew ("Where is my order?").
from pathlib import Path
import sys

from flask import Flask, render_template, request

# Allow running directly as `python part_c/app.py` or imported as `part_c.app`.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import db  # noqa: E402

app = Flask(__name__, template_folder="templates")


@app.route("/", methods=["GET"])
def index():
    db.ensure_db()
    query = request.args.get("q")
    with db.get_connection() as conn:
        search_result = db.search_customer_orders(conn, query) if query is not None else None
        tickets = db.get_open_tickets_with_context(conn)
    return render_template(
        "index.html",
        query=query or "",
        search_result=search_result,
        tickets=tickets,
        today=db.TODAY.isoformat(),
    )


if __name__ == "__main__":
    db.ensure_db()
    app.run(debug=True, port=5000)
