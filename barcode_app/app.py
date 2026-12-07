"""Barcode label generator, printer and simple stock list (Flask + SQLite)."""
import base64
import io
import os
import random
import sqlite3
from datetime import datetime

import barcode
from barcode.writer import ImageWriter
from flask import Flask, g, redirect, render_template, request, send_file, url_for
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

import lists

app = Flask(__name__)

TYPES = {"ean13": "EAN-13", "code128": "Code 128"}
DB_PATH = os.environ.get("BARCODE_DB", os.path.join(os.path.dirname(os.path.abspath(__file__)), "products.db"))

# ---------------------------------------------------------------- database
def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        init_db(g.db)
    return g.db


def init_db(conn):
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company TEXT NOT NULL,
            name TEXT NOT NULL,
            code TEXT NOT NULL UNIQUE,
            kind TEXT NOT NULL,
            price TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(company, name));
        CREATE TABLE IF NOT EXISTS categories (name TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS brands (name TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS subcategories (
            category TEXT NOT NULL, name TEXT NOT NULL, PRIMARY KEY (category, name));
        CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
    """)
    cols = {r[1] for r in conn.execute("PRAGMA table_info(products)")}
    for col, ddl in (("stock", "INTEGER NOT NULL DEFAULT 0"),
                     ("category", "TEXT NOT NULL DEFAULT ''"),
                     ("brand", "TEXT NOT NULL DEFAULT ''"),
                     ("subcategory", "TEXT NOT NULL DEFAULT ''")):
        if col not in cols:  # upgrade databases created by older versions
            conn.execute(f"ALTER TABLE products ADD COLUMN {col} {ddl}")
    version = conn.execute("SELECT value FROM settings WHERE key='lists_version'").fetchone()
    if version is None or int(version[0]) < 2:
        # rename Arabic-only categories / English-only brands from v1 to bilingual names
        for table, column, mapping in (("categories", "category", lists.RENAME_CATEGORIES),
                                       ("brands", "brand", lists.RENAME_BRANDS)):
            for old, new in mapping.items():
                if old != new:
                    conn.execute(f"DELETE FROM {table} WHERE name=?", (old,))
                    conn.execute(f"UPDATE products SET {column}=? WHERE {column}=?", (new, old))
        conn.executemany("INSERT OR IGNORE INTO categories VALUES (?)", [(c,) for c in lists.SEED_CATEGORIES])
        conn.executemany("INSERT OR IGNORE INTO brands VALUES (?)", [(b,) for b in lists.SEED_BRANDS])
        conn.execute("INSERT OR REPLACE INTO settings VALUES ('lists_version', '2')")
        version = ("2",)
    if int(version[0]) < 3:
        conn.executemany("INSERT OR IGNORE INTO subcategories VALUES (?, ?)", lists.SEED_SUBCATEGORIES)
        conn.execute("INSERT OR REPLACE INTO settings VALUES ('lists_version', '3')")
    conn.execute("INSERT OR IGNORE INTO settings VALUES ('width', '50')")
    conn.execute("INSERT OR IGNORE INTO settings VALUES ('height', '30')")
    if not conn.execute("SELECT 1 FROM settings WHERE key='company'").fetchone():
        top = conn.execute("SELECT company FROM products GROUP BY company ORDER BY COUNT(*) DESC LIMIT 1").fetchone()
        conn.execute("INSERT INTO settings VALUES ('company', ?)", (top[0] if top else "",))
    conn.commit()


@app.teardown_appcontext
def close_db(_exc):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def settings():
    return {r["key"]: r["value"] for r in db().execute("SELECT * FROM settings")}


def remember_lists(category, brand, subcategory=""):
    if category:
        db().execute("INSERT OR IGNORE INTO categories VALUES (?)", (category,))
        if subcategory:
            db().execute("INSERT OR IGNORE INTO subcategories VALUES (?, ?)", (category, subcategory))
    if brand:
        db().execute("INSERT OR IGNORE INTO brands VALUES (?)", (brand,))


def subcategory_map(conn):
    out = {}
    for r in conn.execute("SELECT category, name FROM subcategories ORDER BY category, name"):
        out.setdefault(r[0], []).append(r[1])
    return out


# ---------------------------------------------------------------- barcodes
def ean13_check_digit(digits12: str) -> str:
    total = sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(digits12))
    return str((10 - total % 10) % 10)


def generate_ean13(prefix: str = "622") -> str:
    """Random EAN-13. 622 = Egypt GS1 prefix (NOT a registered GS1 number)."""
    body = prefix + "".join(random.choice("0123456789") for _ in range(12 - len(prefix)))
    return body + ean13_check_digit(body)


def unique_code(kind: str) -> str:
    for _ in range(100):
        code = generate_ean13() if kind == "ean13" else str(random.randint(10**9, 10**10 - 1))
        if not db().execute("SELECT 1 FROM products WHERE code=?", (code,)).fetchone():
            return code
    raise RuntimeError("could not generate a unique code")


def barcode_img(code: str, kind: str) -> str:
    """<img> tag with a 300-DPI PNG barcode (scales cleanly when printed)."""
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


def to_int(value, default=0, lo=0, hi=1_000_000):
    try:
        return max(lo, min(hi, int(value)))
    except (TypeError, ValueError):
        return default


# ---------------------------------------------------------------- views
def render(form=None, error=None, product=None, labels=0, edit=None, autoprint=False, message=None,
           paste=""):
    conn = db()
    s = settings()
    ctx = {
        "types": TYPES, "form": form or {}, "error": error, "message": message, "edit": edit, "paste": paste,
        "products": conn.execute("SELECT * FROM products ORDER BY id DESC").fetchall(),
        "categories": [r[0] for r in conn.execute("SELECT name FROM categories ORDER BY name")],
        "brands": [r[0] for r in conn.execute("SELECT name FROM brands ORDER BY name")],
        "subcats": subcategory_map(conn),
        "width": s["width"], "height": s["height"], "company": s.get("company", ""),
        "svg": None, "labels": range(0), "autoprint": autoprint,
    }
    ctx["total_stock"] = sum(p["stock"] for p in ctx["products"])
    if product is not None and labels > 0:
        ctx.update(svg=barcode_img(product["code"], product["kind"]), labels=range(labels), p=product)
    return render_template("index.html", **ctx)


@app.get("/")
def index():
    pid = request.args.get("id")
    if pid:  # reprint an existing product
        row = db().execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
        if row is None:
            return render(error="المنتج مش موجود")
        qty = to_int(request.args.get("qty"), default=1, lo=1, hi=500)
        return render(product=row, labels=qty, autoprint=True)
    return render()


@app.post("/")
def create():
    f = request.form
    company, name = settings().get("company", ""), f.get("product", "").strip()
    category, brand = f.get("category", "").strip(), f.get("brand", "").strip()
    subcategory = f.get("subcategory", "").strip()
    price = f.get("price", "").strip()
    kind = f.get("kind") if f.get("kind") in TYPES else "ean13"
    code = f.get("code", "").strip()
    stock = to_int(f.get("stock"))
    if not company:
        return render(f, error="اكتب اسم الشركة في الإعدادات الأول / Set the company name in settings first")
    if not name:
        return render(f, error="اسم المنتج مطلوب / Product name is required")

    conn = db()
    existing = conn.execute("SELECT id FROM products WHERE lower(name)=lower(?)", (name,)).fetchone()
    if existing:
        return render(f, error=f"المنتج '{name}' متسجل قبل كده. استخدم زرار تعديل أو طباعة من الجدول.")
    if code:
        code, err = validate(code, kind)
        if err:
            return render(f, error=err)
        owner = conn.execute("SELECT name, company FROM products WHERE code=?", (code,)).fetchone()
        if owner:
            return render(f, error=f"الكود {code} مستخدم بالفعل للمنتج: {owner['name']} ({owner['company']})")
    else:
        code = unique_code(kind)

    remember_lists(category, brand, subcategory)
    pid = conn.execute(
        "INSERT INTO products (company, name, code, kind, price, stock, category, subcategory, brand)"
        " VALUES (?,?,?,?,?,?,?,?,?)",
        (company, name, code, kind, price, stock, category, subcategory, brand)).lastrowid
    conn.commit()
    row = conn.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
    # first time: print one label per unit in stock
    msg = f"اتحفظ {name} بالكود {code}، الكمية {stock}."
    if stock == 0:
        msg += " مفيش ملصقات اتطبعت لإن الكمية صفر."
    return render(product=row, labels=min(stock, 500), autoprint=stock > 0, message=msg)


@app.route("/edit/<int:pid>", methods=["GET", "POST"])
def edit(pid):
    conn = db()
    row = conn.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
    if row is None:
        return redirect(url_for("index"))
    if request.method == "GET":
        return render(edit=row)

    f = request.form
    company, name = row["company"], f.get("product", "").strip()
    category, brand = f.get("category", "").strip(), f.get("brand", "").strip()
    subcategory = f.get("subcategory", "").strip()
    if not name:
        return render(edit=row, error="اسم المنتج مطلوب / Product name is required")
    clash = conn.execute("SELECT id FROM products WHERE lower(name)=lower(?) AND id<>?", (name, pid)).fetchone()
    if clash:
        return render(edit=row, error="فيه منتج تاني بنفس الاسم / Another product has this name")
    remember_lists(category, brand, subcategory)
    # code and barcode type are locked after creation: printed labels already carry them
    conn.execute("UPDATE products SET company=?, name=?, category=?, subcategory=?, brand=?, price=?, stock=?"
                 " WHERE id=?", (company, name, category, subcategory, brand, f.get("price", "").strip(),
                                 to_int(f.get("stock")), pid))
    conn.commit()
    return render(message=f"اتعدل {name}.")


@app.post("/stock/<int:pid>")
def adjust_stock(pid):
    delta = to_int(request.form.get("delta"), lo=-1_000_000)
    db().execute("UPDATE products SET stock = MAX(0, stock + ?) WHERE id=?", (delta, pid))
    db().commit()
    return redirect(url_for("index") + "#products")


@app.post("/settings")
def save_settings():
    for key in ("width", "height"):
        db().execute("UPDATE settings SET value=? WHERE key=?",
                     (str(to_int(request.form.get(key), default=50, lo=15, hi=150)), key))
    company = request.form.get("company", "").strip()
    if company:
        db().execute("INSERT OR REPLACE INTO settings VALUES ('company', ?)", (company,))
    db().commit()
    return render(message="اتحفظت الإعدادات / Settings saved")


@app.get("/export.xlsx")
def export_excel():
    wb = Workbook()
    ws = wb.active
    ws.title = "المنتجات"
    ws.sheet_view.rightToLeft = True
    ws.append(["الشركة", "المنتج", "الفئة", "النوع", "البراند", "الكود", "نوع الباركود", "السعر", "الكمية",
               "تاريخ الإضافة"])
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="111111")
    rows = db().execute("SELECT * FROM products ORDER BY category, subcategory, brand, name").fetchall()
    for r in rows:
        price = r["price"]
        try:
            price = float(price) if price else None
        except ValueError:
            pass  # keep text prices such as "150 ج" as they are
        ws.append([r["company"], r["name"], r["category"], r["subcategory"], r["brand"], r["code"],
                   TYPES.get(r["kind"], r["kind"]), price, r["stock"], r["created_at"]])
    for row in ws.iter_rows(min_row=2, min_col=6, max_col=6):
        row[0].number_format = "@"  # codes as text: Excel would show 6221234567890 as 6.22E+12
    ws.append([])
    ws.append(["", "", "", "", "", "", "", "الإجمالي", f"=SUM(I2:I{len(rows) + 1})"])
    ws.cell(ws.max_row, 8).font = Font(bold=True)
    ws.cell(ws.max_row, 9).font = Font(bold=True)
    for i, width in enumerate([18, 32, 18, 16, 16, 18, 12, 10, 10, 20], start=1):
        ws.column_dimensions[get_column_letter(i)].width = width
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:J{len(rows) + 1}"
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return send_file(buf, as_attachment=True,
                     download_name=f"products_{datetime.now():%Y-%m-%d}.xlsx",
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@app.post("/lists/<kind>/add")
def list_add(kind):
    if kind not in ("categories", "brands"):
        return redirect(url_for("index"))
    ar, en = request.form.get("ar", "").strip(), request.form.get("en", "").strip()
    if not ar and not en:
        return render(error="اكتب الاسم بالعربي أو بالإنجليزي / Enter a name")
    name = lists.category_label(ar, en) if kind == "categories" else lists.brand_label(en, ar)
    db().execute(f"INSERT OR IGNORE INTO {kind} VALUES (?)", (name,))
    db().commit()
    return render(message=f"اتضاف / Added: {name}")


# ---------------------------------------------------------------- quick paste
PASTE_FIELDS = ["maker", "product", "price", "category", "subcategory", "brand", "stock"]


def match_name(value, options):
    """Map "Servers" or "سيرفرات" to the stored bilingual name "سيرفرات / Servers"."""
    v = value.strip().lower()
    for opt in options:
        if v == opt.lower() or v in (part.strip().lower() for part in opt.split(" / ")):
            return opt
    return value.strip()


def parse_line(line):
    parts = [x.strip() for x in line.split("|")]
    row = dict(zip(PASTE_FIELDS, parts + [""] * len(PASTE_FIELDS)))
    conn = db()
    row["brand"] = row["brand"] or row["maker"]
    row["company"] = settings().get("company", "")
    row["category"] = match_name(row["category"], [r[0] for r in conn.execute("SELECT name FROM categories")])
    row["brand"] = match_name(row["brand"], [r[0] for r in conn.execute("SELECT name FROM brands")])
    row["subcategory"] = match_name(row["subcategory"], subcategory_map(conn).get(row["category"], []))
    row["stock"] = to_int(row["stock"])
    return row


@app.post("/paste")
def paste():
    lines = [ln for ln in request.form.get("lines", "").splitlines() if ln.strip()]
    if not lines:
        return render(error="الصق سطر الأول / Paste a line first")
    bad = [ln for ln in lines if ln.count("|") < 1]
    if bad:
        return render(error=f"السطر ده مش مفصول بـ | / Not separated by |: {bad[0]}", paste=request.form["lines"])
    if len(lines) == 1:  # fill the form so it can be reviewed, then saved and printed
        return render(form=parse_line(lines[0]),
                      message="اتملت البيانات، راجعها ودوس حفظ وطباعة / Fields filled: review, then Save & Print")

    conn = db()
    added, skipped = 0, []
    for ln in lines:  # bulk: save everything, print later from the table
        row = parse_line(ln)
        if not row["company"] or not row["product"]:
            skipped.append(f"{ln[:40]} (ناقص اسم المنتج أو اسم الشركة في الإعدادات / missing product or company)")
            continue
        if conn.execute("SELECT 1 FROM products WHERE lower(name)=lower(?)", (row["product"],)).fetchone():
            skipped.append(f"{row['product']} (موجود / exists)")
            continue
        remember_lists(row["category"], row["brand"], row["subcategory"])
        conn.execute("INSERT INTO products (company, name, code, kind, price, stock, category, subcategory, brand)"
                     " VALUES (?,?,?,?,?,?,?,?,?)",
                     (row["company"], row["product"], unique_code("ean13"), "ean13", row["price"], row["stock"],
                      row["category"], row["subcategory"], row["brand"]))
        added += 1
    conn.commit()
    msg = f"اتضاف {added} منتج / Added {added} products. اطبع ملصقاتهم من الجدول / Print labels from the table."
    if skipped:
        msg += " اتساب / Skipped: " + "، ".join(skipped)
    return render(message=msg)


@app.post("/lists/subcategories/add")
def subcategory_add():
    category = request.form.get("category", "").strip()
    ar, en = request.form.get("ar", "").strip(), request.form.get("en", "").strip()
    if not category or (not ar and not en):
        return render(error="اختار الفئة واكتب اسم النوع / Pick a category and enter a type")
    name = lists.category_label(ar, en)
    db().execute("INSERT OR IGNORE INTO subcategories VALUES (?, ?)", (category, name))
    db().commit()
    return render(message=f"اتضاف / Added: {category} ← {name}")


@app.post("/lists/subcategories/delete")
def subcategory_delete():
    db().execute("DELETE FROM subcategories WHERE category=? AND name=?",
                  (request.form.get("category", ""), request.form.get("name", "")))
    db().commit()
    return redirect(url_for("index") + "#lists")


@app.post("/lists/<kind>/delete")
def list_delete(kind):
    if kind in ("categories", "brands"):
        # products keep their text; the name only leaves the suggestion list
        db().execute(f"DELETE FROM {kind} WHERE name=?", (request.form.get("name", ""),))
        db().commit()
    return redirect(url_for("index") + "#lists")


@app.post("/delete/<int:pid>")
def delete(pid):
    db().execute("DELETE FROM products WHERE id=?", (pid,))
    db().commit()
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
