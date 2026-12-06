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

app = Flask(__name__)

TYPES = {"ean13": "EAN-13", "code128": "Code 128"}
DB_PATH = os.environ.get("BARCODE_DB", os.path.join(os.path.dirname(os.path.abspath(__file__)), "products.db"))

SEED_CATEGORIES = [
    "لابتوب", "كمبيوتر مكتبي", "شاشات", "بروسيسور", "كروت شاشة", "مازربورد", "رامات",
    "هارد HDD", "SSD", "باور سبلاي", "كيسات", "تبريد", "كيبورد", "ماوس", "سماعات",
    "ميكروفون", "كاميرا ويب", "طابعات", "أحبار وتونر", "راوتر", "سويتش", "كروت شبكة",
    "كابلات", "فلاشات وميموري كارد", "هارد خارجي", "UPS", "شنط", "اكسسوارات", "سوفتوير",
]
SEED_BRANDS = [
    "Dell", "HP", "Lenovo", "Asus", "Acer", "MSI", "Apple", "Samsung", "Toshiba", "Huawei",
    "Microsoft", "Gigabyte", "ASRock", "Intel", "AMD", "NVIDIA", "Kingston", "Corsair",
    "G.Skill", "Crucial", "Western Digital", "Seagate", "SanDisk", "Transcend", "ADATA",
    "Lexar", "Team Group", "Cooler Master", "Thermaltake", "NZXT", "DeepCool", "be quiet!",
    "Arctic", "Lian Li", "Logitech", "Razer", "HyperX", "SteelSeries", "Redragon", "A4Tech",
    "Genius", "Canon", "Epson", "Brother", "Xerox", "TP-Link", "D-Link", "Cisco", "Ubiquiti",
    "Tenda", "Mercusys", "Netgear", "APC", "LG", "BenQ", "ViewSonic", "AOC", "Philips",
    "Xiaomi", "Anker", "Ugreen", "Zotac", "Palit", "Sapphire", "PowerColor", "EVGA",
]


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
        CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
    """)
    cols = {r[1] for r in conn.execute("PRAGMA table_info(products)")}
    for col, ddl in (("stock", "INTEGER NOT NULL DEFAULT 0"),
                     ("category", "TEXT NOT NULL DEFAULT ''"),
                     ("brand", "TEXT NOT NULL DEFAULT ''")):
        if col not in cols:  # upgrade databases created by older versions
            conn.execute(f"ALTER TABLE products ADD COLUMN {col} {ddl}")
    if not conn.execute("SELECT 1 FROM categories LIMIT 1").fetchone():
        conn.executemany("INSERT OR IGNORE INTO categories VALUES (?)", [(c,) for c in SEED_CATEGORIES])
    if not conn.execute("SELECT 1 FROM brands LIMIT 1").fetchone():
        conn.executemany("INSERT OR IGNORE INTO brands VALUES (?)", [(b,) for b in SEED_BRANDS])
    conn.execute("INSERT OR IGNORE INTO settings VALUES ('width', '50')")
    conn.execute("INSERT OR IGNORE INTO settings VALUES ('height', '30')")
    conn.commit()


@app.teardown_appcontext
def close_db(_exc):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def settings():
    return {r["key"]: r["value"] for r in db().execute("SELECT * FROM settings")}


def remember_lists(category, brand):
    if category:
        db().execute("INSERT OR IGNORE INTO categories VALUES (?)", (category,))
    if brand:
        db().execute("INSERT OR IGNORE INTO brands VALUES (?)", (brand,))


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
def render(form=None, error=None, product=None, labels=0, edit=None, autoprint=False, message=None):
    conn = db()
    s = settings()
    ctx = {
        "types": TYPES, "form": form or {}, "error": error, "message": message, "edit": edit,
        "products": conn.execute("SELECT * FROM products ORDER BY id DESC").fetchall(),
        "categories": [r[0] for r in conn.execute("SELECT name FROM categories ORDER BY name")],
        "brands": [r[0] for r in conn.execute("SELECT name FROM brands ORDER BY name")],
        "width": s["width"], "height": s["height"],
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
    company, name = f.get("company", "").strip(), f.get("product", "").strip()
    category, brand = f.get("category", "").strip(), f.get("brand", "").strip()
    price = f.get("price", "").strip()
    kind = f.get("kind") if f.get("kind") in TYPES else "ean13"
    code = f.get("code", "").strip()
    stock = to_int(f.get("stock"))
    if not company or not name:
        return render(f, error="اسم الشركة واسم المنتج مطلوبين")

    conn = db()
    existing = conn.execute("SELECT id FROM products WHERE company=? AND name=?", (company, name)).fetchone()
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

    remember_lists(category, brand)
    pid = conn.execute(
        "INSERT INTO products (company, name, code, kind, price, stock, category, brand) VALUES (?,?,?,?,?,?,?,?)",
        (company, name, code, kind, price, stock, category, brand)).lastrowid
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
    company, name = f.get("company", "").strip(), f.get("product", "").strip()
    category, brand = f.get("category", "").strip(), f.get("brand", "").strip()
    if not company or not name:
        return render(edit=row, error="اسم الشركة واسم المنتج مطلوبين")
    clash = conn.execute("SELECT id FROM products WHERE company=? AND name=? AND id<>?",
                         (company, name, pid)).fetchone()
    if clash:
        return render(edit=row, error="فيه منتج تاني بنفس الاسم والشركة")
    remember_lists(category, brand)
    # code and barcode type are locked after creation: printed labels already carry them
    conn.execute("UPDATE products SET company=?, name=?, category=?, brand=?, price=?, stock=? WHERE id=?",
                 (company, name, category, brand, f.get("price", "").strip(), to_int(f.get("stock")), pid))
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
    db().commit()
    return render(message="اتحفظ مقاس الملصق.")


@app.get("/export.xlsx")
def export_excel():
    wb = Workbook()
    ws = wb.active
    ws.title = "المنتجات"
    ws.sheet_view.rightToLeft = True
    ws.append(["الشركة", "المنتج", "الفئة", "البراند", "الكود", "نوع الباركود", "السعر", "الكمية", "تاريخ الإضافة"])
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="111111")
    rows = db().execute("SELECT * FROM products ORDER BY category, brand, name").fetchall()
    for r in rows:
        price = r["price"]
        try:
            price = float(price) if price else None
        except ValueError:
            pass  # keep text prices such as "150 ج" as they are
        ws.append([r["company"], r["name"], r["category"], r["brand"], r["code"],
                   TYPES.get(r["kind"], r["kind"]), price, r["stock"], r["created_at"]])
    for row in ws.iter_rows(min_row=2, min_col=5, max_col=5):
        row[0].number_format = "@"  # codes as text: Excel would show 6221234567890 as 6.22E+12
    ws.append([])
    ws.append(["", "", "", "", "", "", "الإجمالي", f"=SUM(H2:H{len(rows) + 1})"])
    ws.cell(ws.max_row, 7).font = Font(bold=True)
    ws.cell(ws.max_row, 8).font = Font(bold=True)
    for i, width in enumerate([18, 32, 16, 16, 18, 12, 10, 10, 20], start=1):
        ws.column_dimensions[get_column_letter(i)].width = width
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:I{len(rows) + 1}"
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return send_file(buf, as_attachment=True,
                     download_name=f"products_{datetime.now():%Y-%m-%d}.xlsx",
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@app.post("/delete/<int:pid>")
def delete(pid):
    db().execute("DELETE FROM products WHERE id=?", (pid,))
    db().commit()
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
