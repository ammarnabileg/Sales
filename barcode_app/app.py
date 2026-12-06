"""Barcode label generator & printer (Flask web app)."""
import base64
import io
import random

import barcode
from barcode.writer import ImageWriter
from flask import Flask, render_template, request

app = Flask(__name__)

TYPES = {"ean13": "EAN-13", "code128": "Code 128"}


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
    buf = io.BytesIO()
    cls(code, writer=ImageWriter()).write(buf, options={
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
        return code[:12], None  # library appends check digit
    if not code or not code.isascii():
        return None, "Code 128 يقبل حروف وأرقام إنجليزي بس"
    return code, None


@app.route("/", methods=["GET", "POST"])
def index():
    f = request.form
    ctx = {"types": TYPES, "form": f, "error": None, "labels": [], "svg": None}
    if request.method == "POST":
        kind = f.get("kind", "ean13")
        kind = kind if kind in TYPES else "ean13"
        code = f.get("code", "").strip()
        if not code:
            code = generate_ean13() if kind == "ean13" else str(random.randint(10**9, 10**10 - 1))
        code, err = validate(code, kind)
        if err:
            ctx["error"] = err
        else:
            try:
                qty = max(1, min(500, int(f.get("qty", 1))))
            except ValueError:
                qty = 1
            ctx["svg"] = make_svg(code, kind)
            ctx["labels"] = range(qty)
            ctx["company"] = f.get("company", "").strip()
            ctx["product"] = f.get("product", "").strip()
            ctx["price"] = f.get("price", "").strip()
            ctx["width"] = f.get("width", "50")
            ctx["height"] = f.get("height", "30")
    return render_template("index.html", **ctx)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
