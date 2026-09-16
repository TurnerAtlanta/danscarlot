# Dan's Car Lot Manager Database

This project provides:

- a relational database for inventory, marketing, customers, sales, title, and registration tracking
- a lightweight admin UI (Python WSGI, standard library only)
- staff/admin authentication
- per-vehicle PDF/image uploads
- dashboard reporting for sold vehicles, ad ROI, and lead conversion
- automated title/registration PDF generation per vehicle

## Included database files

- `database/schema.sql` – creates the full schema
- `database/seed.sql` – inserts sample data for testing and demos
- `database/dans_car_lot_manager.db` – SQLite database generated from the schema
- `app.py` – admin web app (login, inventory, uploads, sales, reporting, PDF output)
- `static/style.css` – UI styles

## Core tables

- `lots` – physical lot locations and managers
- `vehicles` – single source of truth for every vehicle in inventory
- `vehicle_marketing` – marketing campaigns, ad spend, lead counts, listing URLs, etc.
- `customers` – customer profiles, contact info, and notes
- `vehicle_interest` – customer interest and lead tracking per car
- `sales` – sale details and financing/trade-in information
- `vehicle_documents` – title, registration, bill-of-sale, photos, and misc. file tracking
- `title_records` – title paperwork application and delivery tracking
- `registration_records` – tags and DMV/registration status tracking
- `staff_users` – staff/admin login accounts
- `user_sessions` – authenticated web sessions

## Typical workflow

1. Login with a staff/admin account.
2. Add a vehicle to `vehicles` with VIN, stock number, price, condition notes, and lot assignment.
3. Add marketing records in `vehicle_marketing` for each listing platform/ad campaign.
4. Track customer leads in `vehicle_interest` as they contact the lot.
5. Record sales in `sales` as each car is sold (vehicle status auto-updates to `sold`).
6. Upload and track PDFs/images in `vehicle_documents`.
7. Generate title/registration summary PDF from each vehicle detail page.

## SQLite setup

From the project root, initialize the database:

```bash
sqlite3 database/dans_car_lot_manager.db < database/schema.sql
sqlite3 database/dans_car_lot_manager.db < database/seed.sql
```

Run the admin UI:

```bash
python3 app.py
```

Open `http://127.0.0.1:8000` in your browser.

Default login (seeded):

- username: `admin`
- password: `ChangeMeNow!123`

Change credentials by setting environment variables before first run:

```bash
export DANSCARLOT_ADMIN_USER='your_admin_user'
export DANSCARLOT_ADMIN_PASSWORD='your_strong_password'
```

You can query the database directly with:

```bash
sqlite3 database/dans_car_lot_manager.db
```

Example:

```sql
SELECT v.stock_number, v.make, v.model, v.status,
       m.channel, m.campaign_name,
       s.sale_price, s.sale_date
FROM vehicles v
LEFT JOIN vehicle_marketing m ON v.vehicle_id = m.vehicle_id
LEFT JOIN sales s ON v.vehicle_id = s.vehicle_id;
```

## Why this structure works

- The `vehicles` table is the main record for inventory.
- Related tables are kept normalized so each car can have multiple marketing records, multiple customer leads, and multiple documents.
- Sales are captured in a single transaction record and automatically update the vehicle status to `sold`.
- Title and DMV work remain accessible and traceable without losing the original vehicle record.

## Reporting included in dashboard

- sold vehicle count and gross revenue
- total ad spend and ROI percentage
- lead conversion (sold units divided by total leads)
- title-status progress table
- per-channel ad performance (campaign count, spend, leads, sold units, conversion)
