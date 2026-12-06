"""Barcode label generator & printer (Flask web app)."""
import base64
import io
import os
import random
import sqlite3

import barcode
from barcode.writer import ImageWriter
from flask import Flask, g, redirect, render_template, request, url_for

app = Flask(__name__)

TYPES = {"ean13": "EAN-13", "code128": "Code 128"}
DB_PATH = os.environ.get("BARCODE_DB", os.path.join(os.path.dirname(os.path.abspath(__file__)), "products.db"))


def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("""CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company TEXT NOT NULL,
            name TEXT NOT NULL,
            code TEXT NOT NULL UNIQUE,
            kind TEXT NOT NULL,
            price TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(company, name))""")
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def ean13_check_digit(digits12: str) -> str:
    total = sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(digits12))
    return str((10 - total % 10) % 10)


def generate_ean13(prefix: str = "622") -> str:
    """Random EAN-13. 622 = Egypt GS1 prefix (NOT a registered GS1 number)."""
    body = prefix + "".join(random.choice("0123456789") for _ in range(12 - len(prefix)))
    return body + ean13_check_digit(body)


def make_svg(code: str, kind: str) -> str:
    """Return an <img> tag with a 300-DPI PNG barcode (scales cleanly when printed)."""
    cls = barcode.get_barcode_class(kind)
    data = code[:12] if kind == "ean13" else code  # library appends the EAN check digit
    buf = io.BytesIO()
    cls(data, writer=ImageWriter()).write(buf, options={
        "module_height": 12, "font_size": 8, "text_distance": 3,
        "quiet_zone": 2, "dpi": 300, "write_text": True})
    b64 = base64.b64encode(buf.getvalue()).decode()
    return f'<img class="bc" src="data:image/png;base64,{b64}" alt="{code}">'


def validate(code: str, kind: str):
    if kind == "ean13":
        if not code.isdigit() or len(code) not in (12, 13):
            return None, "EAN-13 لازم يكون 12 أو 13 رقم بس"
        if len(code) == 13 and ean13_check_digit(code[:12]) != code[12]:
            return None, f"رقم التحقق غلط. الصح: {code[:12]}{ean13_check_digit(code[:12])}"
        return code[:12] + ean13_check_digit(code[:12]), None
    if not code or not code.isascii():
        return None, "Code 128 يقبل حروف وأرقام إنجليزي بس"
    return code, None


def unique_code(kind: str) -> str:
    for _ in range(100):
        code = generate_ean13() if kind == "ean13" else str(random.randint(10**9, 10**10 - 1))
        if not db().execute("SELECT 1 FROM products WHERE code=?", (code,)).fetchone():
            return code
    raise RuntimeError("could not generate a unique code")


def render(form, error=None, product=None, qty=1):
    products = db().execute("SELECT * FROM products ORDER BY id DESC").fetchall()
    ctx = {"types": TYPES, "form": form, "error": error, "labels": [], "svg": None,
           "products": products, "q": request.args.get("q", ""),
           "autoprint": request.method == "GET" and "qty" in request.args}
    if product is not None:
        ctx.update(svg=make_svg(product["code"], product["kind"]), labels=range(qty),
                   company=product["company"], product=product["name"], price=product["price"],
                   width=form.get("width", "50"), height=form.get("height", "30"))
    return render_template("index.html", **ctx)


def parse_qty(value) -> int:
    try:
        return max(1, min(500, int(value)))
    except (TypeError, ValueError):
        return 1


@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "GET":
        pid = request.args.get("id")
        if pid:  # reprint an existing product
            row = db().execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
            if row is None:
                return render({}, error="المنتج مش موجود")
            form = {"company": row["company"], "product": row["name"], "code": row["code"],
                    "kind": row["kind"], "price": row["price"]}
            qty = parse_qty(request.args.get("qty"))
            form["qty"] = qty
            return render(form, product=row, qty=qty)
        return render({})

    f = request.form
    company = f.get("company", "").strip()
    name = f.get("product", "").strip()
    price = f.get("price", "").strip()
    kind = f.get("kind", "ean13")
    kind = kind if kind in TYPES else "ean13"
    code = f.get("code", "").strip()
    qty = parse_qty(f.get("qty"))
    if not company or not name:
        return render(f, error="اسم الشركة واسم المنتج مطلوبين")

    conn = db()
    existing = conn.execute("SELECT * FROM products WHERE company=? AND name=?", (company, name)).fetchone()

    if code:
        code, err = validate(code, kind)
        if err:
            return render(f, error=err)
        owner = conn.execute("SELECT * FROM products WHERE code=?", (code,)).fetchone()
        if owner and (existing is None or owner["id"] != existing["id"]):
            return render(f, error=f"الكود {code} مستخدم بالفعل للمنتج: {owner['name']} ({owner['company']})")
    elif existing:
        code, kind = existing["code"], existing["kind"]  # same product -> same code, always
    else:
        code = unique_code(kind)

    if existing:
        conn.execute("UPDATE products SET code=?, kind=?, price=? WHERE id=?", (code, kind, price, existing["id"]))
        pid = existing["id"]
    else:
        pid = conn.execute("INSERT INTO products (company, name, code, kind, price) VALUES (?,?,?,?,?)",
                           (company, name, code, kind, price)).lastrowid
    conn.commit()
    row = conn.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
    form = dict(f)
    form["code"] = row["code"]
    form["kind"] = row["kind"]
    return render(form, product=row, qty=qty)


@app.post("/delete/<int:pid>")
def delete(pid):
    db().execute("DELETE FROM products WHERE id=?", (pid,))
    db().commit()
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
