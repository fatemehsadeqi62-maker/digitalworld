
import os
import sqlite3
import secrets
import uuid
import xml.etree.ElementTree as ET

from pathlib import Path
from functools import wraps
from datetime import datetime

from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash, abort, send_from_directory
)

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

from werkzeug.utils import secure_filename


# =========================
# PATHS
# =========================

BASE = Path(__file__).resolve().parent
INSTANCE = BASE / "instance"
UPLOADS = INSTANCE / "uploads"
RECEIPTS = INSTANCE / "receipts"

INSTANCE.mkdir(parents=True, exist_ok=True)
UPLOADS.mkdir(parents=True, exist_ok=True)
RECEIPTS.mkdir(parents=True, exist_ok=True)


# =========================
# FLASK CONFIG
# =========================

app = Flask(__name__)

app.config["SECRET_KEY"] = os.getenv(
    "SECRET_KEY",
    "change-this-before-deploying"
)

app.config["MAX_CONTENT_LENGTH"] = 6 * 1024 * 1024
app.config["UPLOAD_FOLDER"] = str(UPLOADS)


# =========================
# SEO CONFIG
# =========================

SITE_URL = "https://digitalworld-zgop.onrender.com"

SITEMAP_NAMESPACE = (
    "http://www.sitemaps.org/schemas/sitemap/0.9"
)

ET.register_namespace("", SITEMAP_NAMESPACE)


# =========================
# PLANS
# =========================

PLANS = {
    "simple": {
        "name": "آشغال",
        "price": "۱۰۰ تومان",
        "desc": "صفحه ساده و متنی، بدون طراحی CSS"
    },

    "front": {
        "name": "بدک نیست",
        "price": "۲ میلیون تومان",
        "desc": "طراحی فرانت‌اند با HTML و CSS"
    },

    "pro": {
        "name": "عالی",
        "price": "۱۰ میلیون تومان",
        "desc": "وب‌سایت کامل با فرانت‌اند، بک‌اند، سرور و تنظیمات ENV"
    }
}


ADDONS = {
    "gateway": ("درگاه پرداخت", "۲۰۰ تومان"),
    "slow_domain": ("دامنه کند", "۱۰۰ تومان"),
    "custom_domain": ("دامنه اختصاصی", "۳۰۰ تومان")
}


ALLOWED_IMAGES = {
    "png", "jpg", "jpeg", "webp", "gif"
}

ALLOWED_FILES = ALLOWED_IMAGES | {
    "pdf", "txt", "zip"
}


# =========================
# DATABASE
# =========================

def db():
    con = sqlite3.connect(INSTANCE / "webswap.db")
    con.row_factory = sqlite3.Row
    return con


def init_db():

    with db() as con:

        con.executescript("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            plan TEXT NOT NULL,
            customer TEXT NOT NULL,
            contact TEXT NOT NULL,
            addons TEXT,
            details TEXT,
            receipt TEXT,
            status TEXT NOT NULL DEFAULT 'در انتظار بررسی',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS tutorials (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            body TEXT NOT NULL,
            file TEXT,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS portfolio (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            plan TEXT NOT NULL,
            title TEXT NOT NULL,
            description TEXT,
            link TEXT,
            image TEXT,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS announcements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            body TEXT NOT NULL,
            image TEXT,
            created_at TEXT NOT NULL
        );
        """)

        # سازگاری با دیتابیس قدیمی
        cols = {
            r["name"]
            for r in con.execute("PRAGMA table_info(orders)")
        }

        if "receipt" not in cols:
            con.execute(
                "ALTER TABLE orders ADD COLUMN receipt TEXT"
            )


# =========================
# ADMIN AUTH
# =========================

def admin_required(fn):

    @wraps(fn)
    def wrapped(*args, **kwargs):

        if not session.get("admin"):
            return redirect(url_for("admin_login"))

        return fn(*args, **kwargs)

    return wrapped


def safe_compare(first, second):
    """
    مقایسه امن رشته‌های فارسی و انگلیسی
    """

    first = str(first or "").encode("utf-8")
    second = str(second or "").encode("utf-8")

    return secrets.compare_digest(first, second)


# =========================
# FILE UPLOAD
# =========================

def save_upload(file, allowed):

    if not file or not file.filename:
        return None

    original = secure_filename(file.filename)

    if not original or "." not in original:
        raise ValueError("نام فایل معتبر نیست.")

    ext = original.rsplit(".", 1)[-1].lower()

    if ext not in allowed:
        raise ValueError("نوع فایل مجاز نیست.")

    name = f"{uuid.uuid4().hex}.{ext}"

    file.save(UPLOADS / name)

    return name


# =========================
# GLOBAL VARIABLES
# =========================

@app.context_processor
def inject_globals():

    return {
        "plans": PLANS,
        "addons": ADDONS
    }


# =========================
# SEO: ROBOTS.TXT
# =========================

@app.route("/robots.txt")
def robots_txt():

    content = f"""User-agent: *
Allow: /

Disallow: /admin
Disallow: /admin/

Sitemap: {SITE_URL}/sitemap.xml
"""

    return content, 200, {
        "Content-Type": "text/plain; charset=utf-8"
    }


# =========================
# SEO: SITEMAP.XML
# =========================

@app.route("/sitemap.xml")
def sitemap_xml():

    urls = [
        f"{SITE_URL}/",
        f"{SITE_URL}/portfolio",
        f"{SITE_URL}/announcements",
        f"{SITE_URL}/learn",
    ]

    # صفحات خدمات
    for slug in PLANS:
        urls.append(
            f"{SITE_URL}/plan/{slug}"
        )

    # صفحات جزئیات اطلاعیه‌ها
    try:

        with db() as con:

            announcements = con.execute(
                "SELECT id FROM announcements ORDER BY id DESC"
            ).fetchall()

        for item in announcements:

            urls.append(
                f"{SITE_URL}/announcements/{item['id']}"
            )

    except sqlite3.Error:
        pass

    # ساخت XML استاندارد
    root = ET.Element(
        f"{{{SITEMAP_NAMESPACE}}}urlset"
    )

    for address in urls:

        url_element = ET.SubElement(
            root,
            f"{{{SITEMAP_NAMESPACE}}}url"
        )

        loc = ET.SubElement(
            url_element,
            f"{{{SITEMAP_NAMESPACE}}}loc"
        )

        loc.text = address

    xml_content = ET.tostring(
        root,
        encoding="utf-8",
        xml_declaration=True
    )

    return app.response_class(
        xml_content,
        status=200,
        mimetype="application/xml"
    )


# =========================
# HOME
# =========================

@app.route("/")
def home():

    with db() as con:

        works = con.execute(
            "SELECT * FROM portfolio ORDER BY id DESC LIMIT 6"
        ).fetchall()

        tutorials = con.execute(
            "SELECT * FROM tutorials ORDER BY id DESC LIMIT 4"
        ).fetchall()

        announcements = con.execute(
            "SELECT * FROM announcements ORDER BY id DESC LIMIT 4"
        ).fetchall()

    return render_template(
        "index.html",
        works=works,
        tutorials=tutorials,
        announcements=announcements
    )


# =========================
# ANNOUNCEMENTS
# =========================

@app.route("/announcements")
def announcements_page():

    with db() as con:

        items = con.execute(
            "SELECT * FROM announcements ORDER BY id DESC"
        ).fetchall()

    return render_template(
        "announcements.html",
        items=items
    )


@app.route("/announcements/<int:item_id>")
def announcement_detail(item_id):

    with db() as con:

        item = con.execute(
            "SELECT * FROM announcements WHERE id=?",
            (item_id,)
        ).fetchone()

    if not item:
        abort(404)

    return render_template(
        "announcement_detail.html",
        item=item
    )


# =========================
# PLAN DETAIL
# =========================

@app.route("/plan/<slug>")
def plan_detail(slug):

    plan = PLANS.get(slug)

    if not plan:
        abort(404)

    with db() as con:

        works = con.execute(
            "SELECT * FROM portfolio WHERE plan=? ORDER BY id DESC",
            (slug,)
        ).fetchall()

    return render_template(
        "plan.html",
        slug=slug,
        plan=plan,
        works=works
    )


# =========================
# ORDER
# =========================

@app.route("/order/<slug>", methods=["GET", "POST"])
def order(slug):

    plan = PLANS.get(slug)

    if not plan:
        abort(404)

    if request.method == "POST":

        customer = request.form.get(
            "customer", ""
        ).strip()

        contact = request.form.get(
            "contact", ""
        ).strip()

        details = request.form.get(
            "details", ""
        ).strip()

        chosen = [
            k for k in ADDONS
            if request.form.get(k)
        ]

        receipt = request.files.get("receipt")

        if not customer or not contact:

            flash(
                "نام و راه ارتباطی را کامل وارد کن.",
                "error"
            )

            return redirect(request.url)

        if not receipt or not receipt.filename:

            flash(
                "بارگذاری تصویر رسید پرداخت الزامی است.",
                "error"
            )

            return redirect(request.url)

        try:

            receipt_name = save_upload(
                receipt,
                ALLOWED_IMAGES
            )

        except ValueError as e:

            flash(str(e), "error")
            return redirect(request.url)

        with db() as con:

            con.execute("""
                INSERT INTO orders(
                    plan,
                    customer,
                    contact,
                    addons,
                    details,
                    receipt,
                    status,
                    created_at
                )
                VALUES(?,?,?,?,?,?,?,?)
            """, (
                slug,
                customer,
                contact,
                ", ".join(
                    ADDONS[k][0] for k in chosen
                ),
                details,
                receipt_name,
                "در انتظار بررسی",
                datetime.now().strftime("%Y-%m-%d %H:%M")
            ))

        return render_template("success.html")

    return render_template(
        "order.html",
        slug=slug,
        plan=plan,
        card_number=os.getenv(
            "PAYMENT_CARD_NUMBER",
            "شماره کارت در تنظیمات سایت وارد نشده"
        ),
        card_holder=os.getenv(
            "PAYMENT_CARD_HOLDER",
            ""
        )
    )


# =========================
# PUBLIC UPLOADS
# =========================

@app.route("/uploads/<name>")
def public_upload(name):

    return send_from_directory(
        UPLOADS,
        name
    )


# =========================
# LEARN
# =========================

@app.route("/learn")
def learn():

    with db() as con:

        items = con.execute(
            "SELECT * FROM tutorials ORDER BY id DESC"
        ).fetchall()

    return render_template(
        "learn.html",
        items=items
    )


# =========================
# PORTFOLIO
# =========================

@app.route("/portfolio")
def portfolio():

    with db() as con:

        items = con.execute(
            "SELECT * FROM portfolio ORDER BY id DESC"
        ).fetchall()

    return render_template(
        "portfolio.html",
        items=items
    )


# =========================
# ADMIN LOGIN
# =========================

@app.route("/admin", methods=["GET", "POST"])
def admin_login():

    if session.get("admin"):
        return redirect(url_for("admin_dashboard"))

    if request.method == "POST":

        username = os.getenv(
            "ADMIN_USERNAME",
            "admin"
        )

        password_hash = os.getenv(
            "ADMIN_PASSWORD_HASH"
        )

        password = os.getenv(
            "ADMIN_PASSWORD",
            ""
        )

        submitted_user = request.form.get(
            "username",
            ""
        )

        submitted_pass = request.form.get(
            "password",
            ""
        )

        if password_hash:

            try:

                valid_pass = check_password_hash(
                    password_hash,
                    submitted_pass
                )

            except (ValueError, TypeError):

                valid_pass = False

        else:

            valid_pass = safe_compare(
                submitted_pass,
                password or "change-me-now"
            )

        valid_user = safe_compare(
            submitted_user,
            username
        )

        if valid_user and valid_pass:

            session.clear()
            session["admin"] = True

            return redirect(
                url_for("admin_dashboard")
            )

        flash(
            "نام کاربری یا رمز عبور اشتباه است.",
            "error"
        )

    return render_template("admin_login.html")


# =========================
# ADMIN DASHBOARD
# =========================

@app.route("/admin/dashboard")
@admin_required
def admin_dashboard():

    with db() as con:

        orders = con.execute(
            "SELECT * FROM orders ORDER BY id DESC"
        ).fetchall()

        tutorials = con.execute(
            "SELECT * FROM tutorials ORDER BY id DESC"
        ).fetchall()

        works = con.execute(
            "SELECT * FROM portfolio ORDER BY id DESC"
        ).fetchall()

        announcements = con.execute(
            "SELECT * FROM announcements ORDER BY id DESC"
        ).fetchall()

    return render_template(
        "admin.html",
        orders=orders,
        tutorials=tutorials,
        works=works,
        announcements=announcements
    )


# =========================
# ADMIN RECEIPT
# =========================

@app.route("/admin/receipt/<name>")
@admin_required
def admin_receipt(name):

    return send_from_directory(
        UPLOADS,
        name
    )


# =========================
# UPDATE ORDER STATUS
# =========================

@app.route(
    "/admin/order/<int:order_id>/status",
    methods=["POST"]
)
@admin_required
def update_order(order_id):

    status = request.form.get(
        "status",
        "در انتظار بررسی"
    )

    if status not in {
        "در انتظار بررسی",
        "تأیید شد",
        "نیازمند اصلاح"
    }:

        abort(400)

    with db() as con:

        con.execute(
            "UPDATE orders SET status=? WHERE id=?",
            (status, order_id)
        )

    flash(
        "وضعیت سفارش به‌روزرسانی شد.",
        "success"
    )

    return redirect(
        url_for("admin_dashboard")
    )


# =========================
# DELETE ORDER
# =========================

@app.route(
    "/admin/order/<int:order_id>/delete",
    methods=["POST"]
)
@admin_required
def delete_order(order_id):

    with db() as con:

        row = con.execute(
            "SELECT receipt FROM orders WHERE id=?",
            (order_id,)
        ).fetchone()

        con.execute(
            "DELETE FROM orders WHERE id=?",
            (order_id,)
        )

    if row and row["receipt"]:

        (UPLOADS / row["receipt"]).unlink(
            missing_ok=True
        )

        (RECEIPTS / row["receipt"]).unlink(
            missing_ok=True
        )

    flash(
        "سفارش حذف شد.",
        "success"
    )

    return redirect(
        url_for("admin_dashboard")
    )


# =========================
# ADD TUTORIAL
# =========================

@app.route(
    "/admin/tutorial/add",
    methods=["POST"]
)
@admin_required
def add_tutorial():

    title = request.form.get(
        "title", ""
    ).strip()

    body = request.form.get(
        "body", ""
    ).strip()

    if not title or not body:

        flash(
            "عنوان و توضیحات آموزش الزامی است.",
            "error"
        )

        return redirect(
            url_for("admin_dashboard")
        )

    try:

        file_name = save_upload(
            request.files.get("file"),
            ALLOWED_FILES
        )

    except ValueError as e:

        flash(str(e), "error")

        return redirect(
            url_for("admin_dashboard")
        )

    with db() as con:

        con.execute("""
            INSERT INTO tutorials(
                title, body, file, created_at
            )
            VALUES(?,?,?,?)
        """, (
            title,
            body,
            file_name,
            datetime.now().strftime("%Y-%m-%d %H:%M")
        ))

    flash(
        "آموزش اضافه شد.",
        "success"
    )

    return redirect(
        url_for("admin_dashboard")
    )


# =========================
# EDIT TUTORIAL
# =========================

@app.route(
    "/admin/tutorial/<int:item_id>/edit",
    methods=["POST"]
)
@admin_required
def edit_tutorial(item_id):

    title = request.form.get(
        "title", ""
    ).strip()

    body = request.form.get(
        "body", ""
    ).strip()

    if not title or not body:

        flash(
            "عنوان و توضیحات واژه‌نامه الزامی است.",
            "error"
        )

        return redirect(
            url_for("admin_dashboard")
        )

    with db() as con:

        row = con.execute(
            "SELECT file FROM tutorials WHERE id=?",
            (item_id,)
        ).fetchone()

        if not row:
            abort(404)

        new_file = None

        try:

            new_file = save_upload(
                request.files.get("file"),
                ALLOWED_FILES
            )

        except ValueError as e:

            flash(str(e), "error")

            return redirect(
                url_for("admin_dashboard")
            )

        con.execute(
            """
            UPDATE tutorials
            SET title=?, body=?, file=COALESCE(?, file)
            WHERE id=?
            """,
            (title, body, new_file, item_id)
        )

    flash(
        "مدخل واژه‌نامه ویرایش شد.",
        "success"
    )

    return redirect(
        url_for("admin_dashboard")
    )


# =========================
# DELETE TUTORIAL
# =========================

@app.route(
    "/admin/tutorial/<int:item_id>/delete",
    methods=["POST"]
)
@admin_required
def delete_tutorial(item_id):

    with db() as con:

        row = con.execute(
            "SELECT file FROM tutorials WHERE id=?",
            (item_id,)
        ).fetchone()

        con.execute(
            "DELETE FROM tutorials WHERE id=?",
            (item_id,)
        )

    if row and row["file"]:

        (UPLOADS / row["file"]).unlink(
            missing_ok=True
        )

    flash(
        "آموزش حذف شد.",
        "success"
    )

    return redirect(
        url_for("admin_dashboard")
    )


# =========================
# ANNOUNCEMENT MANAGEMENT
# =========================

@app.route(
    "/admin/announcement/add",
    methods=["POST"]
)
@admin_required
def add_announcement():

    title = request.form.get(
        "title", ""
    ).strip()

    body = request.form.get(
        "body", ""
    ).strip()

    if not title or not body:

        flash(
            "عنوان و متن اطلاعیه الزامی است.",
            "error"
        )

        return redirect(
            url_for("admin_dashboard")
        )

    try:

        image = save_upload(
            request.files.get("image"),
            ALLOWED_IMAGES
        )

    except ValueError as e:

        flash(str(e), "error")

        return redirect(
            url_for("admin_dashboard")
        )

    with db() as con:

        con.execute(
            """
            INSERT INTO announcements(
                title, body, image, created_at
            )
            VALUES(?,?,?,?)
            """,
            (
                title,
                body,
                image,
                datetime.now().strftime("%Y-%m-%d %H:%M")
            )
        )

    flash(
        "اطلاعیه منتشر شد و در صفحه اصلی نمایش داده می‌شود.",
        "success"
    )

    return redirect(
        url_for("admin_dashboard")
    )


@app.route(
    "/admin/announcement/<int:item_id>/edit",
    methods=["POST"]
)
@admin_required
def edit_announcement(item_id):

    title = request.form.get(
        "title", ""
    ).strip()

    body = request.form.get(
        "body", ""
    ).strip()

    if not title or not body:

        flash(
            "عنوان و متن اطلاعیه الزامی است.",
            "error"
        )

        return redirect(
            url_for("admin_dashboard")
        )

    with db() as con:

        row = con.execute(
            "SELECT image FROM announcements WHERE id=?",
            (item_id,)
        ).fetchone()

        if not row:
            abort(404)

        try:

            new_image = save_upload(
                request.files.get("image"),
                ALLOWED_IMAGES
            )

        except ValueError as e:

            flash(str(e), "error")

            return redirect(
                url_for("admin_dashboard")
            )

        con.execute(
            """
            UPDATE announcements
            SET title=?, body=?, image=COALESCE(?, image)
            WHERE id=?
            """,
            (title, body, new_image, item_id)
        )

    if new_image and row["image"]:

        (UPLOADS / row["image"]).unlink(
            missing_ok=True
        )

    flash(
        "اطلاعیه ویرایش شد.",
        "success"
    )

    return redirect(
        url_for("admin_dashboard")
    )


@app.route(
    "/admin/announcement/<int:item_id>/delete",
    methods=["POST"]
)
@admin_required
def delete_announcement(item_id):

    with db() as con:

        row = con.execute(
            "SELECT image FROM announcements WHERE id=?",
            (item_id,)
        ).fetchone()

        con.execute(
            "DELETE FROM announcements WHERE id=?",
            (item_id,)
        )

    if row and row["image"]:

        (UPLOADS / row["image"]).unlink(
            missing_ok=True
        )

    flash(
        "اطلاعیه حذف شد.",
        "success"
    )

    return redirect(
        url_for("admin_dashboard")
    )


# =========================
# ADD PORTFOLIO WORK
# =========================

@app.route(
    "/admin/work/add",
    methods=["POST"]
)
@admin_required
def add_work():

    plan = request.form.get(
        "plan", ""
    )

    title = request.form.get(
        "title", ""
    ).strip()

    desc = request.form.get(
        "description", ""
    ).strip()

    link = request.form.get(
        "link", ""
    ).strip()

    if plan not in PLANS or not title:

        flash(
            "مدل سایت و عنوان نمونه‌کار را وارد کن.",
            "error"
        )

        return redirect(
            url_for("admin_dashboard")
        )

    try:

        image = save_upload(
            request.files.get("image"),
            ALLOWED_IMAGES
        )

    except ValueError as e:

        flash(str(e), "error")

        return redirect(
            url_for("admin_dashboard")
        )

    with db() as con:

        con.execute("""
            INSERT INTO portfolio(
                plan,
                title,
                description,
                link,
                image,
                created_at
            )
            VALUES(?,?,?,?,?,?)
        """, (
            plan,
            title,
            desc,
            link,
            image,
            datetime.now().strftime("%Y-%m-%d %H:%M")
        ))

    flash(
        "نمونه‌کار اضافه شد.",
        "success"
    )

    return redirect(
        url_for("admin_dashboard")
    )


# =========================
# DELETE PORTFOLIO WORK
# =========================

@app.route(
    "/admin/work/<int:item_id>/delete",
    methods=["POST"]
)
@admin_required
def delete_work(item_id):

    with db() as con:

        row = con.execute(
            "SELECT image FROM portfolio WHERE id=?",
            (item_id,)
        ).fetchone()

        con.execute(
            "DELETE FROM portfolio WHERE id=?",
            (item_id,)
        )

    if row and row["image"]:

        (UPLOADS / row["image"]).unlink(
            missing_ok=True
        )

    flash(
        "نمونه‌کار حذف شد.",
        "success"
    )

    return redirect(
        url_for("admin_dashboard")
    )


# =========================
# ADMIN LOGOUT
# =========================

@app.route(
    "/admin/logout",
    methods=["POST"]
)
@admin_required
def admin_logout():

    session.clear()

    return redirect(
        url_for("home")
    )


# =========================
# ERROR HANDLERS
# =========================

@app.errorhandler(413)
def too_large(_):

    return (
        "حجم فایل بیش از حد مجاز است. حداکثر حجم ۶ مگابایت است.",
        413
    )


@app.errorhandler(404)
def not_found(_):

    return render_template(
        "404.html"
    ), 404


# =========================
# START DATABASE
# =========================

init_db()


# =========================
# RUN SERVER
# =========================

if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", 5000)),
        debug=False
    )

