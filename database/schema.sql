PRAGMA foreign_keys = ON;

CREATE TABLE lots (
    lot_id INTEGER PRIMARY KEY AUTOINCREMENT,
    lot_name TEXT NOT NULL,
    location TEXT,
    manager_name TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY AUTOINCREMENT,
    first_name TEXT,
    last_name TEXT NOT NULL,
    phone TEXT,
    email TEXT,
    street_address TEXT,
    city TEXT,
    state TEXT,
    zip_code TEXT,
    preferred_contact TEXT,
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE vehicles (
    vehicle_id INTEGER PRIMARY KEY AUTOINCREMENT,
    stock_number TEXT UNIQUE,
    vin TEXT UNIQUE,
    year INTEGER NOT NULL,
    make TEXT NOT NULL,
    model TEXT NOT NULL,
    trim TEXT,
    body_style TEXT,
    color TEXT,
    mileage INTEGER NOT NULL DEFAULT 0,
    price NUMERIC(10,2) NOT NULL,
    dealer_cost NUMERIC(10,2),
    status TEXT NOT NULL DEFAULT 'available' CHECK (
        status IN ('available', 'reserved', 'sold', 'in_transit', 'pending_title', 'hold', 'archive')
    ),
    acquisition_date TEXT,
    sold_date TEXT,
    lot_id INTEGER REFERENCES lots(lot_id),
    condition_notes TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE vehicle_marketing (
    marketing_id INTEGER PRIMARY KEY AUTOINCREMENT,
    vehicle_id INTEGER NOT NULL REFERENCES vehicles(vehicle_id) ON DELETE CASCADE,
    campaign_name TEXT,
    channel TEXT NOT NULL CHECK (
        channel IN ('Facebook', 'Instagram', 'Craigslist', 'AutoTrader', 'Cars.com', 'Marketplace', 'Website', 'Walk-in', 'Call', 'Other')
    ),
    listing_url TEXT,
    ad_cost NUMERIC(10,2),
    start_date TEXT,
    end_date TEXT,
    impressions INTEGER,
    leads INTEGER NOT NULL DEFAULT 0,
    notes TEXT,
    active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE vehicle_interest (
    lead_id INTEGER PRIMARY KEY AUTOINCREMENT,
    vehicle_id INTEGER NOT NULL REFERENCES vehicles(vehicle_id) ON DELETE CASCADE,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id) ON DELETE CASCADE,
    lead_source TEXT,
    lead_status TEXT NOT NULL DEFAULT 'new' CHECK (
        lead_status IN ('new', 'contacted', 'working', 'test_drive', 'offer_made', 'sold', 'lost', 'no_response')
    ),
    inquiry_date TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    test_drive_date TEXT,
    offer_amount NUMERIC(10,2),
    notes TEXT
);

CREATE TABLE sales (
    sale_id INTEGER PRIMARY KEY AUTOINCREMENT,
    vehicle_id INTEGER NOT NULL UNIQUE REFERENCES vehicles(vehicle_id) ON DELETE RESTRICT,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id) ON DELETE RESTRICT,
    salesperson_name TEXT,
    sale_date TEXT NOT NULL,
    sale_price NUMERIC(10,2) NOT NULL CHECK (sale_price >= 0),
    down_payment NUMERIC(10,2) NOT NULL DEFAULT 0 CHECK (down_payment >= 0),
    finance_amount NUMERIC(10,2) DEFAULT 0 CHECK (finance_amount >= 0),
    trade_in_value NUMERIC(10,2) DEFAULT 0 CHECK (trade_in_value >= 0),
    taxes NUMERIC(10,2) DEFAULT 0 CHECK (taxes >= 0),
    fees NUMERIC(10,2) DEFAULT 0 CHECK (fees >= 0),
    payment_method TEXT,
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE vehicle_documents (
    document_id INTEGER PRIMARY KEY AUTOINCREMENT,
    vehicle_id INTEGER NOT NULL REFERENCES vehicles(vehicle_id) ON DELETE CASCADE,
    customer_id INTEGER REFERENCES customers(customer_id) ON DELETE SET NULL,
    document_type TEXT NOT NULL CHECK (
        document_type IN ('title', 'title_application', 'registration', 'repair_order', 'insurance', 'bill_of_sale', 'photo', 'other')
    ),
    document_name TEXT NOT NULL,
    storage_path TEXT,
    mime_type TEXT,
    file_size_bytes INTEGER,
    file_hash TEXT,
    status TEXT NOT NULL DEFAULT 'uploaded' CHECK (
        status IN ('uploaded', 'pending', 'requested', 'received', 'approved', 'missing', 'archived')
    ),
    requested_date TEXT,
    received_date TEXT,
    due_date TEXT,
    expiration_date TEXT,
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE staff_users (
    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    password_salt TEXT NOT NULL,
    display_name TEXT,
    role TEXT NOT NULL DEFAULT 'staff' CHECK (role IN ('staff', 'admin')),
    active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE user_sessions (
    session_id TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES staff_users(user_id) ON DELETE CASCADE,
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE title_records (
    title_record_id INTEGER PRIMARY KEY AUTOINCREMENT,
    vehicle_id INTEGER NOT NULL UNIQUE REFERENCES vehicles(vehicle_id) ON DELETE CASCADE,
    title_state TEXT,
    title_number TEXT,
    title_status TEXT NOT NULL DEFAULT 'not_started' CHECK (
        title_status IN ('not_started', 'application_pending', 'received', 'mailed', 'delivered', 'lost', 'other')
    ),
    application_date TEXT,
    received_date TEXT,
    mailed_date TEXT,
    delivered_date TEXT,
    payoff_amount NUMERIC(10,2),
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE registration_records (
    registration_record_id INTEGER PRIMARY KEY AUTOINCREMENT,
    vehicle_id INTEGER NOT NULL UNIQUE REFERENCES vehicles(vehicle_id) ON DELETE CASCADE,
    plate_number TEXT,
    registration_state TEXT,
    registration_status TEXT NOT NULL DEFAULT 'not_started' CHECK (
        registration_status IN ('not_started', 'pending', 'issued', 'expired', 'void', 'other')
    ),
    application_date TEXT,
    issued_date TEXT,
    expires_on TEXT,
    fees NUMERIC(10,2),
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_vehicles_lot_id ON vehicles(lot_id);
CREATE INDEX idx_vehicles_status ON vehicles(status);
CREATE INDEX idx_vehicle_marketing_vehicle_id ON vehicle_marketing(vehicle_id);
CREATE INDEX idx_vehicle_interest_vehicle_id ON vehicle_interest(vehicle_id);
CREATE INDEX idx_vehicle_interest_customer_id ON vehicle_interest(customer_id);
CREATE INDEX idx_sales_customer_id ON sales(customer_id);
CREATE INDEX idx_vehicle_documents_vehicle_id ON vehicle_documents(vehicle_id);
CREATE INDEX idx_title_records_vehicle_id ON title_records(vehicle_id);
CREATE INDEX idx_registration_records_vehicle_id ON registration_records(vehicle_id);
CREATE INDEX idx_user_sessions_user_id ON user_sessions(user_id);
CREATE INDEX idx_user_sessions_expires_at ON user_sessions(expires_at);

CREATE TRIGGER vehicle_sold_trigger
AFTER INSERT ON sales
BEGIN
    UPDATE vehicles
    SET status = 'sold', sold_date = NEW.sale_date
    WHERE vehicle_id = NEW.vehicle_id;
END;
