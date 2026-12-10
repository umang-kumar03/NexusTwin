-- NexusTwin reference schema (PostgreSQL/SQLite compatible subset).
-- Olist tables are created by the loader (pandas.to_sql) from the validated frames; this DDL documents them
-- and is used to initialise PostgreSQL in docker-compose. Governance tables are created by GovernanceStore.
CREATE TABLE IF NOT EXISTS customers (customer_id TEXT PRIMARY KEY, customer_unique_id TEXT, customer_zip_code_prefix INTEGER, customer_city TEXT, customer_state TEXT);
CREATE TABLE IF NOT EXISTS sellers (seller_id TEXT PRIMARY KEY, seller_zip_code_prefix INTEGER, seller_city TEXT, seller_state TEXT);
CREATE TABLE IF NOT EXISTS products (product_id TEXT PRIMARY KEY, product_category_name TEXT, product_name_lenght INTEGER, product_description_lenght INTEGER, product_photos_qty INTEGER, product_weight_g REAL, product_length_cm REAL, product_height_cm REAL, product_width_cm REAL);
CREATE TABLE IF NOT EXISTS category_translation (product_category_name TEXT PRIMARY KEY, product_category_name_english TEXT);
CREATE TABLE IF NOT EXISTS orders (order_id TEXT PRIMARY KEY, customer_id TEXT REFERENCES customers(customer_id), order_status TEXT, order_purchase_timestamp TIMESTAMP, order_approved_at TIMESTAMP, order_delivered_carrier_date TIMESTAMP, order_delivered_customer_date TIMESTAMP, order_estimated_delivery_date TIMESTAMP);
CREATE TABLE IF NOT EXISTS order_items (order_id TEXT REFERENCES orders(order_id), order_item_id INTEGER, product_id TEXT REFERENCES products(product_id), seller_id TEXT REFERENCES sellers(seller_id), shipping_limit_date TIMESTAMP, price REAL, freight_value REAL, PRIMARY KEY (order_id, order_item_id));
CREATE TABLE IF NOT EXISTS payments (order_id TEXT REFERENCES orders(order_id), payment_sequential INTEGER, payment_type TEXT, payment_installments INTEGER, payment_value REAL, PRIMARY KEY (order_id, payment_sequential));
CREATE TABLE IF NOT EXISTS reviews (review_id TEXT, order_id TEXT REFERENCES orders(order_id), review_score INTEGER CHECK (review_score BETWEEN 1 AND 5), review_comment_title TEXT, review_comment_message TEXT, review_creation_date TIMESTAMP, review_answer_timestamp TIMESTAMP);
CREATE TABLE IF NOT EXISTS geolocation (geolocation_zip_code_prefix INTEGER, geolocation_lat REAL, geolocation_lng REAL, geolocation_city TEXT, geolocation_state TEXT);
-- governance
CREATE TABLE IF NOT EXISTS audit_log (id INTEGER PRIMARY KEY, ts TEXT, actor TEXT, role TEXT, action TEXT, target TEXT, details TEXT, prev_hash TEXT, hash TEXT);
CREATE TABLE IF NOT EXISTS decisions (id TEXT PRIMARY KEY, created TEXT, updated TEXT, title TEXT, proposed_by TEXT, levers TEXT, evidence TEXT, expected TEXT, status TEXT, approver TEXT, outcome TEXT, notes TEXT);
CREATE TABLE IF NOT EXISTS scenarios (id TEXT PRIMARY KEY, created TEXT, name TEXT, config TEXT, summary TEXT, actor TEXT);
