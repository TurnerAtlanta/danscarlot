#!/usr/bin/env python3
import hashlib
import html
import mimetypes
import os
import re
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qs, quote
from wsgiref.simple_server import make_server

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "database" / "dans_car_lot_manager.db"
SCHEMA_PATH = BASE_DIR / "database" / "schema.sql"
SEED_PATH = BASE_DIR / "database" / "seed.sql"
STATIC_DIR = BASE_DIR / "static"
UPLOAD_DIR = BASE_DIR / "uploads"

SESSION_COOKIE_NAME = "danscarlot_session"
SESSION_TTL_HOURS = 12
MAX_UPLOAD_BYTES = 15 * 1024 * 1024
PASSWORD_ROUNDS = 200_000
ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".webp"}
ALLOWED_DOCUMENT_TYPES = {
    "title",
    "title_application",
    "registration",
    "repair_order",
    "insurance",
    "bill_of_sale",
    "photo",
    "other",
}
ALLOWED_DOC_STATUSES = {
    "uploaded",
    "pending",
    "requested",
    "received",
    "approved",
    "missing",
    "archived",
}

_INITIALIZED = False


class UploadedFile:
    def __init__(self, filename, content_type, data):
        self.filename = filename
        self.content_type = content_type
        self.data = data


class FormData:
    def __init__(self, fields, files):
        self.fields = fields
        self.files = files

    def getvalue(self, key, default=None):
        values = self.fields.get(key)
        if not values:
            return default
        return values[0]

    def __contains__(self, key):
        return key in self.files

    def __getitem__(self, key):
        return self.files[key]


def utc_now():
    return datetime.now(timezone.utc)


def iso_utc(dt):
    return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat()


def to_float(value, default=0.0):
    raw = str(value or "").strip()
    return default if raw == "" else float(raw)


def to_int(value, default=0):
    raw = str(value or "").strip()
    return default if raw == "" else int(raw)


def text_or_none(value):
    raw = str(value or "").strip()
    return raw if raw else None


def currency(value):
    return f"${float(value or 0):,.2f}"


def percentage(numerator, denominator):
    if not denominator:
        return 0.0
    return round((numerator / denominator) * 100, 1)


def sanitize_filename(name):
    sanitized = re.sub(r"[^A-Za-z0-9._-]", "_", name.strip())
    return sanitized or "document"


def hash_password(password, salt_hex):
    blob = bytes.fromhex(salt_hex) + password.encode("utf-8")
    for _ in range(PASSWORD_ROUNDS):
        blob = hashlib.sha256(blob).digest()
    return blob.hex()


def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def ensure_runtime_schema(conn):
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS staff_users (
            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            password_salt TEXT NOT NULL,
            display_name TEXT,
            role TEXT NOT NULL DEFAULT 'staff' CHECK (role IN ('staff', 'admin')),
            active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS user_sessions (
            session_id TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES staff_users(user_id) ON DELETE CASCADE,
            expires_at TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_user_sessions_user_id ON user_sessions(user_id);
        CREATE INDEX IF NOT EXISTS idx_user_sessions_expires_at ON user_sessions(expires_at);
        """
    )
    existing_columns = {
        row["name"] for row in conn.execute("PRAGMA table_info(vehicle_documents)").fetchall()
    }
    if "mime_type" not in existing_columns:
        conn.execute("ALTER TABLE vehicle_documents ADD COLUMN mime_type TEXT")
    if "file_size_bytes" not in existing_columns:
        conn.execute("ALTER TABLE vehicle_documents ADD COLUMN file_size_bytes INTEGER")


def ensure_admin_user(conn):
    user_count = conn.execute("SELECT COUNT(*) AS total FROM staff_users").fetchone()["total"]
    if user_count:
        return
    username = os.environ.get("DANSCARLOT_ADMIN_USER", "admin").strip() or "admin"
    password = os.environ.get("DANSCARLOT_ADMIN_PASSWORD", "ChangeMeNow!123")
    salt_hex = secrets.token_hex(16)
    password_hash = hash_password(password, salt_hex)
    conn.execute(
        """
        INSERT INTO staff_users (username, password_hash, password_salt, display_name, role, active)
        VALUES (?, ?, ?, ?, 'admin', 1)
        """,
        (username, password_hash, salt_hex, "Default Admin"),
    )


def init_db():
    global _INITIALIZED
    if _INITIALIZED:
        return
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    conn = get_db_connection()
    has_tables = conn.execute(
        "SELECT COUNT(*) AS total FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
    ).fetchone()["total"]
    if not has_tables:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        if SEED_PATH.exists():
            conn.executescript(SEED_PATH.read_text(encoding="utf-8"))
    ensure_runtime_schema(conn)
    ensure_admin_user(conn)
    conn.commit()
    conn.close()
    _INITIALIZED = True


def parse_cookie(cookie_header):
    cookies = {}
    for part in (cookie_header or "").split(";"):
        token = part.strip()
        if not token or "=" not in token:
            continue
        key, value = token.split("=", 1)
        cookies[key.strip()] = value.strip()
    return cookies


def parse_post_form(environ):
    content_type = environ.get("CONTENT_TYPE", "")
    content_length = to_int(environ.get("CONTENT_LENGTH"), 0)
    raw = environ["wsgi.input"].read(content_length) if content_length > 0 else b""

    fields = {}
    files = {}

    if content_type.startswith("application/x-www-form-urlencoded"):
        parsed = parse_qs(raw.decode("utf-8", errors="replace"), keep_blank_values=True)
        for key, values in parsed.items():
            fields[key] = values
        return FormData(fields, files)

    if content_type.startswith("multipart/form-data"):
        boundary_match = re.search(r"boundary=([^;]+)", content_type)
        if not boundary_match:
            raise ValueError("Missing multipart boundary.")
        boundary = boundary_match.group(1).strip().strip('"').encode("utf-8")
        delimiter = b"--" + boundary
        for part in raw.split(delimiter):
            chunk = part.strip()
            if not chunk or chunk == b"--":
                continue
            if b"\r\n\r\n" not in chunk:
                continue
            header_blob, payload = chunk.split(b"\r\n\r\n", 1)
            payload = payload.rstrip(b"\r\n")
            header_lines = header_blob.decode("utf-8", errors="replace").split("\r\n")
            header_map = {}
            for line in header_lines:
                if ":" in line:
                    key, value = line.split(":", 1)
                    header_map[key.lower().strip()] = value.strip()
            disposition = header_map.get("content-disposition", "")
            name_match = re.search(r'name="([^"]+)"', disposition)
            if not name_match:
                continue
            field_name = name_match.group(1)
            file_match = re.search(r'filename="([^"]*)"', disposition)
            if file_match and file_match.group(1):
                filename = file_match.group(1)
                content_part_type = header_map.get("content-type", "application/octet-stream")
                files[field_name] = UploadedFile(filename, content_part_type, payload)
            else:
                fields.setdefault(field_name, []).append(payload.decode("utf-8", errors="replace"))
        return FormData(fields, files)

    return FormData(fields, files)


def create_session(conn, user_id):
    session_id = secrets.token_urlsafe(36)
    expires_at = utc_now() + timedelta(hours=SESSION_TTL_HOURS)
    conn.execute(
        "INSERT INTO user_sessions (session_id, user_id, expires_at) VALUES (?, ?, ?)",
        (session_id, user_id, iso_utc(expires_at)),
    )
    return session_id


def current_user(conn, environ):
    cookies = parse_cookie(environ.get("HTTP_COOKIE", ""))
    session_id = cookies.get(SESSION_COOKIE_NAME)
    if not session_id:
        return None
    session = conn.execute(
        """
        SELECT us.session_id, us.expires_at, su.user_id, su.username, su.display_name, su.role, su.active
        FROM user_sessions us
        JOIN staff_users su ON su.user_id = us.user_id
        WHERE us.session_id = ?
        """,
        (session_id,),
    ).fetchone()
    if not session:
        return None
    expires_at = datetime.fromisoformat(session["expires_at"])
    if expires_at <= utc_now():
        conn.execute("DELETE FROM user_sessions WHERE session_id = ?", (session_id,))
        conn.commit()
        return None
    if not session["active"]:
        return None
    return session


def set_session_cookie(headers, session_id):
    headers.append(
        (
            "Set-Cookie",
            f"{SESSION_COOKIE_NAME}={session_id}; Path=/; HttpOnly; SameSite=Lax; Max-Age={SESSION_TTL_HOURS * 3600}",
        )
    )


def clear_session_cookie(headers):
    headers.append(
        ("Set-Cookie", f"{SESSION_COOKIE_NAME}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0")
    )


def html_response(body, status="200 OK", headers=None):
    out_headers = [("Content-Type", "text/html; charset=utf-8")]
    if headers:
        out_headers.extend(headers)
    return status, out_headers, body.encode("utf-8")


def redirect(location, headers=None):
    out_headers = [("Location", location)]
    if headers:
        out_headers.extend(headers)
    return "302 Found", out_headers, b""


def read_query(environ):
    return parse_qs(environ.get("QUERY_STRING", ""), keep_blank_values=True)


def render_layout(title, content_html, user=None):
    user_html = (
        f"<div class='user-chip'>Signed in: {html.escape(user['display_name'] or user['username'])} ({user['role']}) "
        f"<a href='/logout'>Logout</a></div>"
        if user
        else ""
    )
    return f"""<!doctype html>
<html lang='en'>
<head>
  <meta charset='utf-8'>
  <meta name='viewport' content='width=device-width, initial-scale=1'>
  <title>{html.escape(title)}</title>
  <link rel='stylesheet' href='/static/style.css'>
</head>
<body>
  <header class='topbar'>
    <div class='brand'>Dan's Car Lot Manager</div>
    <nav class='nav'>
      <a href='/'>Dashboard</a>
      <a href='/cars'>Inventory</a>
      <a href='/cars/new'>Add Car</a>
    </nav>
    {user_html}
  </header>
  <main class='container'>{content_html}</main>
</body>
</html>"""


def render_login_page(message=""):
    notice = f"<p class='notice'>{html.escape(message)}</p>" if message else ""
    body = f"""
    <section class='auth-wrap'>
      <div class='panel auth-card'>
        <h1>Staff Login</h1>
        <p>Use your staff/admin account to access vehicle records and sales workflows.</p>
        {notice}
        <form method='post' action='/login'>
          <label>Username<input type='text' name='username' required></label>
          <label>Password<input type='password' name='password' required></label>
          <div class='button-row'>
            <button class='button primary' type='submit'>Sign in</button>
          </div>
        </form>
      </div>
    </section>
    """
    return render_layout("Login", body)


def render_dashboard(conn, user):
    inventory = conn.execute(
        "SELECT COUNT(*) AS total, COALESCE(SUM(price), 0) AS value FROM vehicles"
    ).fetchone()
    sold = conn.execute(
        "SELECT COUNT(*) AS total, COALESCE(SUM(sale_price), 0) AS revenue FROM sales"
    ).fetchone()
    marketing = conn.execute(
        "SELECT COALESCE(SUM(ad_cost), 0) AS ad_spend, COALESCE(SUM(leads), 0) AS ad_leads FROM vehicle_marketing"
    ).fetchone()
    lead_stats = conn.execute(
        """
        SELECT
            COUNT(*) AS total_leads,
            SUM(CASE WHEN lead_status = 'sold' THEN 1 ELSE 0 END) AS sold_lead_count
        FROM vehicle_interest
        """
    ).fetchone()
    title_progress = conn.execute(
        """
        SELECT title_status, COUNT(*) AS total
        FROM title_records
        GROUP BY title_status
        ORDER BY total DESC, title_status
        """
    ).fetchall()
    channel_performance = conn.execute(
        """
        SELECT
            vm.channel,
            COUNT(*) AS campaigns,
            COALESCE(SUM(vm.ad_cost), 0) AS spend,
            COALESCE(SUM(vm.leads), 0) AS leads,
            SUM(
                CASE
                    WHEN EXISTS (SELECT 1 FROM sales s WHERE s.vehicle_id = vm.vehicle_id) THEN 1
                    ELSE 0
                END
            ) AS sold_units
        FROM vehicle_marketing vm
        GROUP BY vm.channel
        ORDER BY spend DESC, leads DESC
        """
    ).fetchall()
    recent_sales = conn.execute(
        """
        SELECT s.sale_date, s.sale_price, v.stock_number, v.make, v.model,
               c.first_name || ' ' || c.last_name AS customer_name
        FROM sales s
        JOIN vehicles v ON v.vehicle_id = s.vehicle_id
        JOIN customers c ON c.customer_id = s.customer_id
        ORDER BY s.sale_date DESC, s.sale_id DESC
        LIMIT 10
        """
    ).fetchall()

    ad_spend = float(marketing["ad_spend"] or 0)
    revenue = float(sold["revenue"] or 0)
    total_leads = int(lead_stats["total_leads"] or 0)
    sold_units = int(sold["total"] or 0)
    conversion_pct = percentage(sold_units, total_leads)
    ad_roi_pct = round(((revenue - ad_spend) / ad_spend) * 100, 1) if ad_spend > 0 else 0.0

    title_rows = "".join(
        f"<tr><td>{html.escape(row['title_status'])}</td><td>{row['total']}</td></tr>"
        for row in title_progress
    ) or "<tr><td colspan='2'>No title records available.</td></tr>"
    channel_rows = "".join(
        "<tr>"
        f"<td>{html.escape(row['channel'])}</td>"
        f"<td>{row['campaigns']}</td>"
        f"<td>{currency(row['spend'])}</td>"
        f"<td>{row['leads']}</td>"
        f"<td>{row['sold_units']}</td>"
        f"<td>{percentage(row['sold_units'], row['leads'])}%</td>"
        "</tr>"
        for row in channel_performance
    ) or "<tr><td colspan='6'>No channel data yet.</td></tr>"
    sales_rows = "".join(
        "<tr>"
        f"<td>{row['sale_date']}</td>"
        f"<td>{html.escape(row['stock_number'])}</td>"
        f"<td>{html.escape(row['make'])} {html.escape(row['model'])}</td>"
        f"<td>{html.escape(row['customer_name'])}</td>"
        f"<td>{currency(row['sale_price'])}</td>"
        "</tr>"
        for row in recent_sales
    ) or "<tr><td colspan='5'>No sales yet.</td></tr>"

    content = f"""
    <section class='page-header'>
      <div>
        <h1>Operations Dashboard</h1>
        <p>Sold vehicles, advertising ROI, lead conversion, and title progress.</p>
      </div>
    </section>
    <section class='stats-grid'>
      <div class='stat-card'><span class='label'>Inventory units</span><strong>{inventory['total']}</strong><small>{currency(inventory['value'])} list value</small></div>
      <div class='stat-card'><span class='label'>Sold units</span><strong>{sold_units}</strong><small>{currency(revenue)} gross sales</small></div>
      <div class='stat-card'><span class='label'>Ad spend</span><strong>{currency(ad_spend)}</strong><small>{ad_roi_pct}% ROI</small></div>
      <div class='stat-card'><span class='label'>Lead conversion</span><strong>{conversion_pct}%</strong><small>{sold_units} sold from {total_leads} leads</small></div>
    </section>
    <section class='panel-grid'>
      <div class='panel'>
        <h2>Recent sales</h2>
        <table><thead><tr><th>Date</th><th>Stock</th><th>Vehicle</th><th>Customer</th><th>Price</th></tr></thead><tbody>{sales_rows}</tbody></table>
      </div>
      <div class='panel'>
        <h2>Title progress</h2>
        <table><thead><tr><th>Status</th><th>Count</th></tr></thead><tbody>{title_rows}</tbody></table>
      </div>
      <div class='panel wide'>
        <h2>Advertising by channel</h2>
        <table><thead><tr><th>Channel</th><th>Campaigns</th><th>Spend</th><th>Leads</th><th>Sold</th><th>Conv %</th></tr></thead><tbody>{channel_rows}</tbody></table>
      </div>
    </section>
    """
    return render_layout("Dashboard", content, user=user)


def render_inventory(conn, user):
    rows = conn.execute(
        """
        SELECT v.vehicle_id, v.stock_number, v.year, v.make, v.model, v.status, v.price,
               COALESCE((SELECT COUNT(*) FROM vehicle_interest li WHERE li.vehicle_id = v.vehicle_id), 0) AS lead_count,
               COALESCE((SELECT COUNT(*) FROM vehicle_documents d WHERE d.vehicle_id = v.vehicle_id), 0) AS doc_count
        FROM vehicles v
        ORDER BY v.vehicle_id DESC
        """
    ).fetchall()
    table_rows = "".join(
        "<tr>"
        f"<td><a href='/cars/{row['vehicle_id']}'>{html.escape(row['stock_number'])}</a></td>"
        f"<td>{row['year']} {html.escape(row['make'])} {html.escape(row['model'])}</td>"
        f"<td>{html.escape(row['status'])}</td>"
        f"<td>{currency(row['price'])}</td>"
        f"<td>{row['lead_count']}</td>"
        f"<td>{row['doc_count']}</td>"
        "</tr>"
        for row in rows
    ) or "<tr><td colspan='6'>No vehicles found.</td></tr>"
    content = f"""
    <section class='page-header'>
      <div><h1>Vehicle Inventory</h1><p>Click a stock number to manage sales, uploads, and forms.</p></div>
      <a class='button primary' href='/cars/new'>Add vehicle</a>
    </section>
    <div class='panel'>
      <table><thead><tr><th>Stock</th><th>Vehicle</th><th>Status</th><th>Price</th><th>Leads</th><th>Documents</th></tr></thead><tbody>{table_rows}</tbody></table>
    </div>
    """
    return render_layout("Inventory", content, user=user)


def render_add_vehicle(conn, user):
    lot_rows = conn.execute("SELECT lot_id, lot_name FROM lots ORDER BY lot_name").fetchall()
    lot_options = "".join(
        f"<option value='{row['lot_id']}'>{html.escape(row['lot_name'])}</option>" for row in lot_rows
    )
    content = f"""
    <section class='page-header'><div><h1>Add Vehicle</h1><p>Create a new inventory record.</p></div></section>
    <div class='panel'>
      <form method='post' action='/cars/new'>
        <div class='form-grid'>
          <label>Stock number<input name='stock_number' required></label>
          <label>VIN<input name='vin' required></label>
          <label>Year<input name='year' type='number' min='1900' max='2100' required></label>
          <label>Make<input name='make' required></label>
          <label>Model<input name='model' required></label>
          <label>Trim<input name='trim'></label>
          <label>Body style<input name='body_style'></label>
          <label>Color<input name='color'></label>
          <label>Mileage<input name='mileage' type='number' min='0' value='0'></label>
          <label>Price<input name='price' type='number' step='0.01' min='0' required></label>
          <label>Dealer cost<input name='dealer_cost' type='number' step='0.01' min='0'></label>
          <label>Lot<select name='lot_id'>{lot_options}</select></label>
          <label>Status<select name='status'><option>available</option><option>reserved</option><option>hold</option><option>pending_title</option><option>in_transit</option></select></label>
          <label class='full-width'>Condition notes<textarea name='condition_notes' rows='3'></textarea></label>
        </div>
        <div class='button-row'><button class='button primary' type='submit'>Save vehicle</button></div>
      </form>
    </div>
    """
    return render_layout("Add Vehicle", content, user=user)


def render_vehicle_detail(conn, user, vehicle_id):
    vehicle = conn.execute(
        "SELECT v.*, l.lot_name FROM vehicles v LEFT JOIN lots l ON l.lot_id = v.lot_id WHERE v.vehicle_id = ?",
        (vehicle_id,),
    ).fetchone()
    if not vehicle:
        return html_response(render_layout("Not found", "<h1>Vehicle not found</h1>", user=user), "404 Not Found")

    customers = conn.execute(
        "SELECT customer_id, first_name || ' ' || last_name AS name FROM customers ORDER BY last_name, first_name"
    ).fetchall()
    customer_options = "".join(
        f"<option value='{row['customer_id']}'>{row['customer_id']} - {html.escape(row['name'])}</option>"
        for row in customers
    )
    sale = conn.execute(
        """
        SELECT s.*, c.first_name || ' ' || c.last_name AS customer_name
        FROM sales s JOIN customers c ON c.customer_id = s.customer_id
        WHERE s.vehicle_id = ?
        """,
        (vehicle_id,),
    ).fetchone()
    docs = conn.execute(
        """
        SELECT document_id, document_type, document_name, status, file_size_bytes, created_at
        FROM vehicle_documents
        WHERE vehicle_id = ?
        ORDER BY created_at DESC
        """,
        (vehicle_id,),
    ).fetchall()

    document_rows = "".join(
        "<tr>"
        f"<td>{html.escape(row['document_type'])}</td>"
        f"<td><a href='/documents/{row['document_id']}/download'>{html.escape(row['document_name'])}</a></td>"
        f"<td>{html.escape(row['status'])}</td>"
        f"<td>{row['file_size_bytes'] or 0}</td>"
        "</tr>"
        for row in docs
    ) or "<tr><td colspan='4'>No documents uploaded.</td></tr>"

    sale_section = (
        "<div class='subcard'>"
        "<h3>Sale record</h3>"
        f"<p><strong>Date:</strong> {sale['sale_date']}</p>"
        f"<p><strong>Customer:</strong> {html.escape(sale['customer_name'])}</p>"
        f"<p><strong>Price:</strong> {currency(sale['sale_price'])}</p>"
        "</div>"
        if sale
        else "<div class='subcard'><h3>Sale record</h3><p>No sale recorded.</p></div>"
    )

    content = f"""
    <section class='page-header'>
      <div><h1>{vehicle['year']} {html.escape(vehicle['make'])} {html.escape(vehicle['model'])}</h1><p>Stock {html.escape(vehicle['stock_number'])} · {html.escape(vehicle['status'])}</p></div>
      <a class='button secondary' href='/cars'>Back</a>
    </section>
    <section class='panel-grid'>
      <div class='panel'>
        <h2>Vehicle Summary</h2>
        <p><strong>VIN:</strong> {html.escape(vehicle['vin'])}</p>
        <p><strong>Lot:</strong> {html.escape(vehicle['lot_name'] or 'Unassigned')}</p>
        <p><strong>Price:</strong> {currency(vehicle['price'])}</p>
        <p><strong>Mileage:</strong> {vehicle['mileage']}</p>
        {sale_section}
        <a class='button primary' href='/cars/{vehicle_id}/forms/title-registration.pdf'>Generate Title/Registration PDF</a>
      </div>
      <div class='panel'>
        <h2>Record Sale</h2>
        <form method='post' action='/cars/{vehicle_id}/sale'>
          <div class='form-grid compact'>
            <label>Customer<select name='customer_id' required>{customer_options}</select></label>
            <label>Salesperson<input name='salesperson_name'></label>
            <label>Sale date<input type='date' name='sale_date' required></label>
            <label>Sale price<input type='number' name='sale_price' step='0.01' min='0' required></label>
            <label>Down payment<input type='number' name='down_payment' step='0.01' min='0' value='0'></label>
            <label>Finance amount<input type='number' name='finance_amount' step='0.01' min='0' value='0'></label>
            <label>Trade-in value<input type='number' name='trade_in_value' step='0.01' min='0' value='0'></label>
            <label>Taxes<input type='number' name='taxes' step='0.01' min='0' value='0'></label>
            <label>Fees<input type='number' name='fees' step='0.01' min='0' value='0'></label>
            <label>Payment method<input name='payment_method'></label>
          </div>
          <div class='button-row'><button class='button primary' type='submit'>Save sale</button></div>
        </form>
      </div>
      <div class='panel'>
        <h2>Add Marketing Entry</h2>
        <form method='post' action='/cars/{vehicle_id}/marketing'>
          <div class='form-grid compact'>
            <label>Campaign<input name='campaign_name'></label>
            <label>Channel<select name='channel'><option>Facebook</option><option>Instagram</option><option>Craigslist</option><option>AutoTrader</option><option>Cars.com</option><option>Marketplace</option><option>Website</option><option>Walk-in</option><option>Call</option><option>Other</option></select></label>
            <label>Listing URL<input name='listing_url' type='url'></label>
            <label>Ad cost<input name='ad_cost' type='number' step='0.01' min='0'></label>
            <label>Start date<input name='start_date' type='date'></label>
            <label>End date<input name='end_date' type='date'></label>
            <label>Leads<input name='leads' type='number' min='0' value='0'></label>
            <label>Impressions<input name='impressions' type='number' min='0' value='0'></label>
          </div>
          <div class='button-row'><button class='button primary' type='submit'>Save marketing</button></div>
        </form>
      </div>
      <div class='panel'>
        <h2>Upload PDF/Image</h2>
        <form method='post' action='/cars/{vehicle_id}/document' enctype='multipart/form-data'>
          <div class='form-grid compact'>
            <label>Document type<select name='document_type'><option>title</option><option>title_application</option><option>registration</option><option>repair_order</option><option>insurance</option><option>bill_of_sale</option><option>photo</option><option>other</option></select></label>
            <label>Status<select name='status'><option>uploaded</option><option>pending</option><option>requested</option><option>received</option><option>approved</option><option>missing</option></select></label>
            <label class='full-width'>File<input type='file' name='file' accept='.pdf,image/*' required></label>
            <label>Due date<input type='date' name='due_date'></label>
            <label>Received date<input type='date' name='received_date'></label>
            <label class='full-width'>Notes<textarea name='notes' rows='3'></textarea></label>
          </div>
          <div class='button-row'><button class='button primary' type='submit'>Upload document</button></div>
        </form>
      </div>
      <div class='panel wide'>
        <h2>Documents</h2>
        <table><thead><tr><th>Type</th><th>Name</th><th>Status</th><th>Size (bytes)</th></tr></thead><tbody>{document_rows}</tbody></table>
      </div>
    </section>
    """
    return html_response(render_layout("Vehicle Detail", content, user=user))


def generate_simple_pdf(lines):
    def escape_pdf_text(text):
        return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    text_cmds = ["BT", "/F1 11 Tf", "50 780 Td", "14 TL"]
    for line in lines:
        text_cmds.append(f"({escape_pdf_text(line)}) Tj")
        text_cmds.append("T*")
    text_cmds.append("ET")
    stream = "\n".join(text_cmds).encode("latin-1", errors="replace")
    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Count 1 /Kids [3 0 R] >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >> endobj\n",
        b"4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
        b"5 0 obj << /Length " + str(len(stream)).encode("ascii") + b" >> stream\n" + stream + b"\nendstream endobj\n",
    ]
    pdf = b"%PDF-1.4\n"
    offsets = [0]
    for obj in objects:
        offsets.append(len(pdf))
        pdf += obj
    xref_start = len(pdf)
    pdf += f"xref\n0 {len(offsets)}\n".encode("ascii")
    pdf += b"0000000000 65535 f \n"
    for offset in offsets[1:]:
        pdf += f"{offset:010d} 00000 n \n".encode("ascii")
    pdf += (
        f"trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_start}\n%%EOF\n".encode(
            "ascii"
        )
    )
    return pdf


def build_title_registration_pdf(conn, vehicle_id):
    row = conn.execute(
        """
        SELECT v.stock_number, v.vin, v.year, v.make, v.model, v.color, v.status,
               s.sale_date, s.sale_price, s.payment_method,
               c.first_name || ' ' || c.last_name AS customer_name,
               c.street_address, c.city, c.state, c.zip_code,
               tr.title_status, tr.title_state, tr.title_number, tr.application_date,
               rr.registration_status, rr.plate_number, rr.registration_state, rr.application_date AS registration_application_date
        FROM vehicles v
        LEFT JOIN sales s ON s.vehicle_id = v.vehicle_id
        LEFT JOIN customers c ON c.customer_id = s.customer_id
        LEFT JOIN title_records tr ON tr.vehicle_id = v.vehicle_id
        LEFT JOIN registration_records rr ON rr.vehicle_id = v.vehicle_id
        WHERE v.vehicle_id = ?
        """,
        (vehicle_id,),
    ).fetchone()
    if not row:
        return None
    today = datetime.now().strftime("%Y-%m-%d")
    lines = [
        "Dan's Car Lot Manager - Title & Registration Summary",
        f"Generated: {today}",
        "",
        f"Stock #: {row['stock_number'] or ''}",
        f"VIN: {row['vin'] or ''}",
        f"Vehicle: {row['year'] or ''} {row['make'] or ''} {row['model'] or ''} ({row['color'] or ''})",
        f"Vehicle status: {row['status'] or ''}",
        "",
        f"Buyer: {row['customer_name'] or 'N/A'}",
        f"Address: {row['street_address'] or ''} {row['city'] or ''} {row['state'] or ''} {row['zip_code'] or ''}",
        f"Sale date: {row['sale_date'] or 'N/A'}",
        f"Sale price: {currency(row['sale_price']) if row['sale_price'] is not None else 'N/A'}",
        f"Payment method: {row['payment_method'] or 'N/A'}",
        "",
        f"Title status: {row['title_status'] or 'N/A'}",
        f"Title state/number: {(row['title_state'] or '')} {(row['title_number'] or '')}",
        f"Title application date: {row['application_date'] or 'N/A'}",
        "",
        f"Registration status: {row['registration_status'] or 'N/A'}",
        f"Registration state/plate: {(row['registration_state'] or '')} {(row['plate_number'] or '')}",
        f"Registration application date: {row['registration_application_date'] or 'N/A'}",
        "",
        "Checklist:",
        " - Verify title application submitted",
        " - Verify registration paperwork submitted",
        " - Attach supporting documents in vehicle file",
    ]
    return generate_simple_pdf(lines)


def process_login(conn, form):
    username = str(form.getvalue("username", "")).strip()
    password = str(form.getvalue("password", ""))
    user = conn.execute(
        "SELECT user_id, username, password_hash, password_salt, role, active FROM staff_users WHERE username = ?",
        (username,),
    ).fetchone()
    if not user or not user["active"]:
        return None
    if hash_password(password, user["password_salt"]) != user["password_hash"]:
        return None
    return user


def add_vehicle(conn, form):
    conn.execute(
        """
        INSERT INTO vehicles (
            stock_number, vin, year, make, model, trim, body_style, color,
            mileage, price, dealer_cost, status, lot_id, condition_notes
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            str(form.getvalue("stock_number", "")).strip(),
            str(form.getvalue("vin", "")).strip(),
            to_int(form.getvalue("year")),
            str(form.getvalue("make", "")).strip(),
            str(form.getvalue("model", "")).strip(),
            text_or_none(form.getvalue("trim")),
            text_or_none(form.getvalue("body_style")),
            text_or_none(form.getvalue("color")),
            to_int(form.getvalue("mileage"), 0),
            to_float(form.getvalue("price")),
            to_float(form.getvalue("dealer_cost"), 0),
            str(form.getvalue("status", "available")).strip(),
            to_int(form.getvalue("lot_id"), 1),
            text_or_none(form.getvalue("condition_notes")),
        ),
    )
    return conn.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]


def add_sale(conn, vehicle_id, form):
    conn.execute(
        """
        INSERT INTO sales (
            vehicle_id, customer_id, salesperson_name, sale_date, sale_price, down_payment,
            finance_amount, trade_in_value, taxes, fees, payment_method, notes
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            vehicle_id,
            to_int(form.getvalue("customer_id")),
            text_or_none(form.getvalue("salesperson_name")),
            str(form.getvalue("sale_date", "")).strip(),
            to_float(form.getvalue("sale_price")),
            to_float(form.getvalue("down_payment"), 0),
            to_float(form.getvalue("finance_amount"), 0),
            to_float(form.getvalue("trade_in_value"), 0),
            to_float(form.getvalue("taxes"), 0),
            to_float(form.getvalue("fees"), 0),
            text_or_none(form.getvalue("payment_method")),
            text_or_none(form.getvalue("notes")),
        ),
    )


def add_marketing(conn, vehicle_id, form):
    conn.execute(
        """
        INSERT INTO vehicle_marketing (
            vehicle_id, campaign_name, channel, listing_url, ad_cost, start_date, end_date, impressions, leads, notes
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            vehicle_id,
            text_or_none(form.getvalue("campaign_name")),
            str(form.getvalue("channel", "Other")).strip(),
            text_or_none(form.getvalue("listing_url")),
            to_float(form.getvalue("ad_cost"), 0),
            text_or_none(form.getvalue("start_date")),
            text_or_none(form.getvalue("end_date")),
            to_int(form.getvalue("impressions"), 0),
            to_int(form.getvalue("leads"), 0),
            text_or_none(form.getvalue("notes")),
        ),
    )


def add_document(conn, vehicle_id, form):
    upload = form["file"] if "file" in form else None
    if not upload or not getattr(upload, "filename", ""):
        raise ValueError("File is required.")
    original_name = sanitize_filename(os.path.basename(upload.filename))
    extension = Path(original_name).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError("Only PDF and image files are allowed.")
    raw = upload.data
    if len(raw) > MAX_UPLOAD_BYTES:
        raise ValueError("File is too large. Maximum size is 15 MB.")
    doc_type = str(form.getvalue("document_type", "other")).strip()
    status = str(form.getvalue("status", "uploaded")).strip()
    if doc_type not in ALLOWED_DOCUMENT_TYPES:
        raise ValueError("Invalid document type.")
    if status not in ALLOWED_DOC_STATUSES:
        raise ValueError("Invalid document status.")

    subdir = UPLOAD_DIR / f"vehicle_{vehicle_id}"
    subdir.mkdir(parents=True, exist_ok=True)
    filename = f"{int(datetime.now().timestamp())}_{original_name}"
    full_path = subdir / filename
    with full_path.open("wb") as fp:
        fp.write(raw)
    rel_path = str(full_path.relative_to(UPLOAD_DIR))
    mime_type = upload.content_type or mimetypes.guess_type(original_name)[0] or "application/octet-stream"
    file_hash = hashlib.sha256(raw).hexdigest()

    conn.execute(
        """
        INSERT INTO vehicle_documents (
            vehicle_id, document_type, document_name, storage_path, mime_type,
            file_size_bytes, file_hash, status, due_date, received_date, notes
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            vehicle_id,
            doc_type,
            original_name,
            rel_path,
            mime_type,
            len(raw),
            file_hash,
            status,
            text_or_none(form.getvalue("due_date")),
            text_or_none(form.getvalue("received_date")),
            text_or_none(form.getvalue("notes")),
        ),
    )


def dispatch(environ):
    init_db()
    conn = get_db_connection()
    method = environ.get("REQUEST_METHOD", "GET").upper()
    path = environ.get("PATH_INFO", "/")

    if path == "/static/style.css":
        css = (STATIC_DIR / "style.css").read_bytes()
        conn.close()
        return "200 OK", [("Content-Type", "text/css; charset=utf-8")], css

    if path == "/login" and method == "GET":
        msg = read_query(environ).get("msg", [""])[0]
        conn.close()
        return html_response(render_login_page(msg))

    if path == "/login" and method == "POST":
        form = parse_post_form(environ)
        user = process_login(conn, form)
        if not user:
            conn.close()
            return html_response(render_login_page("Invalid username or password."), "401 Unauthorized")
        session_id = create_session(conn, user["user_id"])
        conn.commit()
        headers = []
        set_session_cookie(headers, session_id)
        conn.close()
        return redirect("/", headers=headers)

    if path == "/logout":
        cookies = parse_cookie(environ.get("HTTP_COOKIE", ""))
        session_id = cookies.get(SESSION_COOKIE_NAME)
        if session_id:
            conn.execute("DELETE FROM user_sessions WHERE session_id = ?", (session_id,))
            conn.commit()
        headers = []
        clear_session_cookie(headers)
        conn.close()
        return redirect("/login", headers=headers)

    user = current_user(conn, environ)
    if not user:
        conn.close()
        return redirect("/login")

    if path == "/" and method == "GET":
        html_page = render_dashboard(conn, user)
        conn.close()
        return html_response(html_page)

    if path == "/cars" and method == "GET":
        html_page = render_inventory(conn, user)
        conn.close()
        return html_response(html_page)

    if path == "/cars/new" and method == "GET":
        html_page = render_add_vehicle(conn, user)
        conn.close()
        return html_response(html_page)

    if path == "/cars/new" and method == "POST":
        form = parse_post_form(environ)
        try:
            vehicle_id = add_vehicle(conn, form)
            conn.commit()
        except (ValueError, sqlite3.IntegrityError) as exc:
            conn.close()
            return html_response(render_layout("Error", f"<h1>Error</h1><p>{html.escape(str(exc))}</p>", user=user), "400 Bad Request")
        conn.close()
        return redirect(f"/cars/{vehicle_id}")

    if path.startswith("/cars/") and path.endswith("/sale") and method == "POST":
        vehicle_id = to_int(path.split("/")[2], 0)
        form = parse_post_form(environ)
        try:
            add_sale(conn, vehicle_id, form)
            conn.commit()
        except (ValueError, sqlite3.IntegrityError) as exc:
            conn.close()
            return html_response(render_layout("Error", f"<h1>Error</h1><p>{html.escape(str(exc))}</p>", user=user), "400 Bad Request")
        conn.close()
        return redirect(f"/cars/{vehicle_id}")

    if path.startswith("/cars/") and path.endswith("/marketing") and method == "POST":
        vehicle_id = to_int(path.split("/")[2], 0)
        form = parse_post_form(environ)
        try:
            add_marketing(conn, vehicle_id, form)
            conn.commit()
        except (ValueError, sqlite3.IntegrityError) as exc:
            conn.close()
            return html_response(render_layout("Error", f"<h1>Error</h1><p>{html.escape(str(exc))}</p>", user=user), "400 Bad Request")
        conn.close()
        return redirect(f"/cars/{vehicle_id}")

    if path.startswith("/cars/") and path.endswith("/document") and method == "POST":
        vehicle_id = to_int(path.split("/")[2], 0)
        form = parse_post_form(environ)
        try:
            add_document(conn, vehicle_id, form)
            conn.commit()
        except (ValueError, sqlite3.IntegrityError) as exc:
            conn.close()
            return html_response(render_layout("Upload Error", f"<h1>Upload Error</h1><p>{html.escape(str(exc))}</p>", user=user), "400 Bad Request")
        conn.close()
        return redirect(f"/cars/{vehicle_id}")

    if path.startswith("/documents/") and path.endswith("/download") and method == "GET":
        doc_id = to_int(path.split("/")[2], 0)
        document = conn.execute(
            "SELECT document_name, storage_path, mime_type FROM vehicle_documents WHERE document_id = ?",
            (doc_id,),
        ).fetchone()
        if not document:
            conn.close()
            return html_response(render_layout("Not found", "<h1>Document not found</h1>", user=user), "404 Not Found")
        full_path = UPLOAD_DIR / document["storage_path"]
        if not full_path.exists():
            conn.close()
            return html_response(render_layout("Not found", "<h1>Stored file missing</h1>", user=user), "404 Not Found")
        binary = full_path.read_bytes()
        mime_type = document["mime_type"] or "application/octet-stream"
        filename = quote(document["document_name"])
        conn.close()
        return (
            "200 OK",
            [
                ("Content-Type", mime_type),
                ("Content-Disposition", f"inline; filename*=UTF-8''{filename}"),
            ],
            binary,
        )

    if path.startswith("/cars/") and path.endswith("/forms/title-registration.pdf") and method == "GET":
        vehicle_id = to_int(path.split("/")[2], 0)
        pdf_blob = build_title_registration_pdf(conn, vehicle_id)
        if not pdf_blob:
            conn.close()
            return html_response(render_layout("Not found", "<h1>Vehicle not found</h1>", user=user), "404 Not Found")
        conn.close()
        return (
            "200 OK",
            [
                ("Content-Type", "application/pdf"),
                ("Content-Disposition", f"attachment; filename=title-registration-{vehicle_id}.pdf"),
            ],
            pdf_blob,
        )

    if path.startswith("/cars/") and method == "GET":
        vehicle_id = to_int(path.split("/")[2], 0)
        response = render_vehicle_detail(conn, user, vehicle_id)
        conn.close()
        return response

    conn.close()
    return html_response(render_layout("Not found", "<h1>Not Found</h1>", user=user), "404 Not Found")


def app(environ, start_response):
    status, headers, body = dispatch(environ)
    start_response(status, headers)
    return [body]


if __name__ == "__main__":
    init_db()
    port = int(os.environ.get("PORT", "8000"))
    with make_server("127.0.0.1", port, app) as server:
        print(f"Serving Dan's Car Lot Manager on http://127.0.0.1:{port}")
        server.serve_forever()
