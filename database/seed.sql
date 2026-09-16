INSERT INTO lots (lot_name, location, manager_name)
VALUES
    ('Main Lot', '123 Main St, Greenville', 'Dan Smith'),
    ('South Yard', '456 Oak Ave, Greenville', 'Rosa Kim');

INSERT INTO customers (first_name, last_name, phone, email, street_address, city, state, zip_code, preferred_contact, notes)
VALUES
    ('Michael', 'Brown', '555-101-1234', 'michael.brown@email.com', '25 Lakeview Dr', 'Greenville', 'SC', '29607', 'Phone', 'Interested in SUVs and first-time buyer.'),
    ('Alicia', 'Patel', '555-222-5678', 'alicia.patel@email.com', '55 Ridge Rd', 'Greenville', 'SC', '29601', 'Email', 'Looking for a compact sedan under $20k.'),
    ('Robert', 'Woods', '555-333-7788', 'robert.woods@email.com', '10 Cedar Blvd', 'Spartanburg', 'SC', '29301', 'Text', 'Trades a truck and wants a reliable daily driver.');

INSERT INTO vehicles (
    stock_number, vin, year, make, model, trim, body_style, color, mileage, price, dealer_cost, status, acquisition_date, lot_id, condition_notes
)
VALUES
    ('CL-101', '1HGBH41JXMN109186', 2021, 'Toyota', 'Camry', 'LE', 'Sedan', 'Silver', 24580, 22995.00, 19850.00, 'available', '2026-08-15', 1, 'Clean interior, one owner, no accidents.'),
    ('CL-205', '2T2BK1BA8KC123456', 2020, 'Ford', 'Escape', 'SE', 'SUV', 'Blue', 31850, 24900.00, 21100.00, 'available', '2026-08-20', 1, 'Fresh tires and full service history.'),
    ('CL-330', '3VWCL7AJ9NM987654', 2019, 'Honda', 'Civic', 'Sport', 'Sedan', 'Black', 41210, 18999.00, 16400.00, 'available', '2026-08-10', 2, 'Needs minor cosmetic touch-up but runs great.');

INSERT INTO vehicle_marketing (vehicle_id, campaign_name, channel, listing_url, ad_cost, start_date, end_date, impressions, leads, notes, active)
VALUES
    (1, 'September showroom push', 'AutoTrader', 'https://example.com/vehicle/CL-101', 125.00, '2026-09-01', '2026-09-15', 1820, 8, 'High engagement with local buyers.', 1),
    (2, 'Facebook local conquest', 'Facebook', 'https://example.com/vehicle/CL-205', 90.00, '2026-09-03', '2026-09-20', 1375, 5, 'Strong interest from commuters.', 1),
    (3, 'Weekend bargain ad', 'Craigslist', 'https://example.com/vehicle/CL-330', 35.00, '2026-09-05', '2026-09-12', 640, 3, 'Lower cost ad with steady calls.', 1);

INSERT INTO vehicle_interest (vehicle_id, customer_id, lead_source, lead_status, inquiry_date, test_drive_date, offer_amount, notes)
VALUES
    (1, 1, 'AutoTrader', 'working', '2026-09-04', '2026-09-07', 21000.00, 'Customer wants financing and wants a clean trade-in value.'),
    (2, 2, 'Website', 'test_drive', '2026-09-06', '2026-09-08', 23000.00, 'Interested in seeing the vehicle after work.'),
    (3, 3, 'Walk-in', 'offer_made', '2026-09-09', NULL, 17000.00, 'Customer asked for a quick sale and may trade in a truck.');

INSERT INTO sales (vehicle_id, customer_id, salesperson_name, sale_date, sale_price, down_payment, finance_amount, trade_in_value, taxes, fees, payment_method, notes)
VALUES
    (3, 3, 'Dan Smith', '2026-09-11', 18999.00, 5000.00, 12000.00, 2500.00, 1115.00, 425.00, 'Finance', 'Sold after price adjustment and trade-in accepted.');

INSERT INTO vehicle_documents (vehicle_id, customer_id, document_type, document_name, storage_path, status, requested_date, received_date, due_date, expiration_date, notes)
VALUES
    (3, 3, 'title_application', 'title_application_CL-330.pdf', '/docs/titles/CL-330_title_application.pdf', 'pending', '2026-09-11', NULL, '2026-09-18', NULL, 'Title paperwork pending from lender.'),
    (3, 3, 'registration', 'registration_CL-330.pdf', '/docs/registration/CL-330_reg.pdf', 'requested', '2026-09-11', NULL, '2026-09-20', '2027-09-20', 'State tags to be processed after title release.'),
    (3, 3, 'bill_of_sale', 'bill_of_sale_CL-330.pdf', '/docs/sales/CL-330_bill_of_sale.pdf', 'received', '2026-09-11', '2026-09-11', NULL, NULL, 'Signed at delivery.');

INSERT INTO title_records (vehicle_id, title_state, title_number, title_status, application_date, received_date, mailed_date, delivered_date, payoff_amount, notes)
VALUES
    (3, 'SC', 'SC-7341209', 'application_pending', '2026-09-11', NULL, NULL, NULL, 0.00, 'Waiting for title paperwork to be filed and reviewed.');

INSERT INTO registration_records (vehicle_id, plate_number, registration_state, registration_status, application_date, issued_date, expires_on, fees, notes)
VALUES
    (3, 'CLT-4198', 'SC', 'pending', '2026-09-11', NULL, '2027-09-20', 95.00, 'Registration processing will begin once title is cleared.');

INSERT INTO staff_users (username, password_hash, password_salt, display_name, role, active)
VALUES
    ('admin', '149c91bc02f9d7ad9e6c286009cf4d4ed5f03f21f40934beb4f6e7a0f278e04a', 'c419c09bf24e4a5c5065ca9fccc952ef', 'Default Admin', 'admin', 1);
