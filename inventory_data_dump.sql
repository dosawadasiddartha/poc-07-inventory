-- Inventory data export from inventory.db; users table intentionally excluded.
BEGIN TRANSACTION;
CREATE TABLE suppliers (
	id INTEGER NOT NULL, 
	name VARCHAR(200) NOT NULL, 
	supplier_code VARCHAR(20) NOT NULL, 
	contact_email VARCHAR(200), 
	payment_terms_days INTEGER, 
	lead_time_days INTEGER, 
	is_active BOOLEAN, 
	PRIMARY KEY (id), 
	UNIQUE (supplier_code)
);
INSERT INTO "suppliers" ("id", "name", "supplier_code", "contact_email", "payment_terms_days", "lead_time_days", "is_active") VALUES (1, 'Sunrise Agro Foods Pvt Ltd', 'SUP-001', 'orders@sunriseagro.example.com', 30, 5, 1);
INSERT INTO "suppliers" ("id", "name", "supplier_code", "contact_email", "payment_terms_days", "lead_time_days", "is_active") VALUES (2, 'Sunrise Agro Foods Pvt Ltd', 'SUP-002', 'orders@sunriseagro.example.com', 30, 5, 1);
INSERT INTO "suppliers" ("id", "name", "supplier_code", "contact_email", "payment_terms_days", "lead_time_days", "is_active") VALUES (3, 'Sunrise Agro Foods Pvt Ltd', 'SUP-011', 'orders@sunriseagro.example.com', 30, 5, 1);
INSERT INTO "suppliers" ("id", "name", "supplier_code", "contact_email", "payment_terms_days", "lead_time_days", "is_active") VALUES (4, 'Sunrise Agro Foods Pvt Ltd', 'SUP-123', 'orders@sunriseagro.example.com', 30, 5, 1);
INSERT INTO "suppliers" ("id", "name", "supplier_code", "contact_email", "payment_terms_days", "lead_time_days", "is_active") VALUES (5, 'TechNova Distributors', 'SUP-124', 'sales@technova.example.com', 45, 10, 1);
INSERT INTO "suppliers" ("id", "name", "supplier_code", "contact_email", "payment_terms_days", "lead_time_days", "is_active") VALUES (6, 'TechNova Distributors', 'SUP-456', 'sales@technova.example.com', 45, 10, 1);
INSERT INTO "suppliers" ("id", "name", "supplier_code", "contact_email", "payment_terms_days", "lead_time_days", "is_active") VALUES (7, 'TechNova Distributors', 'SUP-112', 'sales@technova.example.com', 45, 10, 1);
INSERT INTO "suppliers" ("id", "name", "supplier_code", "contact_email", "payment_terms_days", "lead_time_days", "is_active") VALUES (8, 'TechNova Distributors', 'SUP-870', 'sales@technova.example.com', 45, 10, 1);
INSERT INTO "suppliers" ("id", "name", "supplier_code", "contact_email", "payment_terms_days", "lead_time_days", "is_active") VALUES (9, 'HomeEase Supplies', 'SUP-003', 'supply@homeease.example.com', 15, 7, 1);
INSERT INTO "suppliers" ("id", "name", "supplier_code", "contact_email", "payment_terms_days", "lead_time_days", "is_active") VALUES (10, 'Himalaya Wellness Distributors', 'SUP-101', 'sales@himalaya.example.com', 30, 6, 1);
CREATE TABLE products (
	id INTEGER NOT NULL, 
	sku VARCHAR(20) NOT NULL, 
	name VARCHAR(200) NOT NULL, 
	category VARCHAR(13) NOT NULL, 
	unit_price FLOAT NOT NULL, 
	cost_price FLOAT NOT NULL, 
	unit_of_measure VARCHAR(20), 
	reorder_point INTEGER, 
	reorder_quantity INTEGER, 
	supplier_id INTEGER, 
	created_at DATETIME DEFAULT CURRENT_TIMESTAMP, 
	PRIMARY KEY (id), 
	UNIQUE (sku), 
	FOREIGN KEY(supplier_id) REFERENCES suppliers (id)
);
INSERT INTO "products" ("id", "sku", "name", "category", "unit_price", "cost_price", "unit_of_measure", "reorder_point", "reorder_quantity", "supplier_id", "created_at") VALUES (1, 'SKU-GRO-0001', 'Test Product', 'grocery', 100.0, 80.0, 'pieces', 10, 50, NULL, '2026-11-26 15:11:35');
INSERT INTO "products" ("id", "sku", "name", "category", "unit_price", "cost_price", "unit_of_measure", "reorder_point", "reorder_quantity", "supplier_id", "created_at") VALUES (2, 'SKU-GRO-0002', 'Premium Basmati Rice 5kg', 'grocery', 450.0, 320.0, 'kg', 20, 50, 1, '2026-12-03 09:35:56');
INSERT INTO "products" ("id", "sku", "name", "category", "unit_price", "cost_price", "unit_of_measure", "reorder_point", "reorder_quantity", "supplier_id", "created_at") VALUES (3, 'SKU-GRO-0003', 'Premium Basmati Rice 5kg', 'grocery', 450.0, 320.0, 'kg', 20, 50, 1, '2026-12-03 09:35:59');
INSERT INTO "products" ("id", "sku", "name", "category", "unit_price", "cost_price", "unit_of_measure", "reorder_point", "reorder_quantity", "supplier_id", "created_at") VALUES (4, 'SKU-GRO-0004', 'Basmati Rice 5kg', 'grocery', 350.0, 280.0, 'box', 20, 100, 1, '2026-12-03 09:54:48');
INSERT INTO "products" ("id", "sku", "name", "category", "unit_price", "cost_price", "unit_of_measure", "reorder_point", "reorder_quantity", "supplier_id", "created_at") VALUES (5, 'SKU-GRO-0005', 'Basmati Rice 5kg', 'grocery', 350.0, 280.0, 'box', 20, 100, 1, '2026-12-03 09:54:51');
INSERT INTO "products" ("id", "sku", "name", "category", "unit_price", "cost_price", "unit_of_measure", "reorder_point", "reorder_quantity", "supplier_id", "created_at") VALUES (6, 'SKU-GRO-0006', 'Amul Butter 500g', 'grocery', 285.0, 240.0, 'pack', 30, 120, 1, '2026-12-15 17:49:34');
INSERT INTO "products" ("id", "sku", "name", "category", "unit_price", "cost_price", "unit_of_measure", "reorder_point", "reorder_quantity", "supplier_id", "created_at") VALUES (7, 'SKU-GRO-0007', 'Amul Butter 500g', 'grocery', 285.0, 240.0, 'pack', 30, 120, 1, '2026-12-15 17:49:37');
INSERT INTO "products" ("id", "sku", "name", "category", "unit_price", "cost_price", "unit_of_measure", "reorder_point", "reorder_quantity", "supplier_id", "created_at") VALUES (8, 'SKU-ELC-0001', 'Samsung Galaxy M35 5G 128GB', 'electronics', 18999.0, 16800.0, 'piece', 8, 20, 2, '2026-12-15 17:49:58');
INSERT INTO "products" ("id", "sku", "name", "category", "unit_price", "cost_price", "unit_of_measure", "reorder_point", "reorder_quantity", "supplier_id", "created_at") VALUES (9, 'SKU-HHD-0001', 'Prestige Induction Cooktop 1900W', 'household', 3495.0, 2680.0, 'piece', 6, 25, 3, '2026-12-15 17:50:14');
INSERT INTO "products" ("id", "sku", "name", "category", "unit_price", "cost_price", "unit_of_measure", "reorder_point", "reorder_quantity", "supplier_id", "created_at") VALUES (10, 'SKU-HHD-0002', 'Prestige Induction Cooktop 1900W', 'household', 3495.0, 2680.0, 'piece', 6, 25, 3, '2026-12-15 17:50:15');
INSERT INTO "products" ("id", "sku", "name", "category", "unit_price", "cost_price", "unit_of_measure", "reorder_point", "reorder_quantity", "supplier_id", "created_at") VALUES (11, 'SKU-ELC-0002', 'boAt Rockerz 450 Bluetooth Headphones', 'electronics', 1499.0, 1050.0, 'pieces', 15, 60, NULL, '2026-12-15 18:03:52');
CREATE TABLE stock_levels (
	id INTEGER NOT NULL, 
	product_id INTEGER, 
	quantity_on_hand INTEGER, 
	quantity_reserved INTEGER, 
	last_updated DATETIME DEFAULT CURRENT_TIMESTAMP, 
	PRIMARY KEY (id), 
	UNIQUE (product_id), 
	FOREIGN KEY(product_id) REFERENCES products (id)
);
INSERT INTO "stock_levels" ("id", "product_id", "quantity_on_hand", "quantity_reserved", "last_updated") VALUES (1, 1, 110, 0, '2026-12-15 17:51:23');
INSERT INTO "stock_levels" ("id", "product_id", "quantity_on_hand", "quantity_reserved", "last_updated") VALUES (2, 2, 19, 0, '2026-12-16 03:14:31');
INSERT INTO "stock_levels" ("id", "product_id", "quantity_on_hand", "quantity_reserved", "last_updated") VALUES (3, 3, 0, 0, '2026-12-03 09:35:59');
INSERT INTO "stock_levels" ("id", "product_id", "quantity_on_hand", "quantity_reserved", "last_updated") VALUES (4, 4, 0, 0, '2026-12-03 09:54:48');
INSERT INTO "stock_levels" ("id", "product_id", "quantity_on_hand", "quantity_reserved", "last_updated") VALUES (5, 5, 0, 0, '2026-12-03 09:54:51');
INSERT INTO "stock_levels" ("id", "product_id", "quantity_on_hand", "quantity_reserved", "last_updated") VALUES (6, 6, 1, 0, '2026-12-16 03:14:51');
INSERT INTO "stock_levels" ("id", "product_id", "quantity_on_hand", "quantity_reserved", "last_updated") VALUES (7, 7, 0, 0, '2026-12-15 17:49:37');
INSERT INTO "stock_levels" ("id", "product_id", "quantity_on_hand", "quantity_reserved", "last_updated") VALUES (8, 8, 0, 0, '2026-12-15 17:49:58');
INSERT INTO "stock_levels" ("id", "product_id", "quantity_on_hand", "quantity_reserved", "last_updated") VALUES (9, 9, 0, 0, '2026-12-15 17:50:14');
INSERT INTO "stock_levels" ("id", "product_id", "quantity_on_hand", "quantity_reserved", "last_updated") VALUES (10, 10, 0, 0, '2026-12-15 17:50:15');
INSERT INTO "stock_levels" ("id", "product_id", "quantity_on_hand", "quantity_reserved", "last_updated") VALUES (11, 11, 0, 0, '2026-12-15 18:03:52');
CREATE TABLE purchase_orders (
	id INTEGER NOT NULL, 
	po_number VARCHAR(20) NOT NULL, 
	supplier_id INTEGER, 
	status VARCHAR(12), 
	total_amount FLOAT, 
	order_date DATE NOT NULL, 
	expected_delivery DATE, 
	received_date DATE, 
	created_at DATETIME DEFAULT CURRENT_TIMESTAMP, 
	PRIMARY KEY (id), 
	UNIQUE (po_number), 
	FOREIGN KEY(supplier_id) REFERENCES suppliers (id)
);
INSERT INTO "purchase_orders" ("id", "po_number", "supplier_id", "status", "total_amount", "order_date", "expected_delivery", "received_date", "created_at") VALUES (1, 'PO-2026-0001', 1, 'received', 28000.0, '2026-06-18', '2026-06-25', '2026-12-15', '2026-12-03 10:01:03');
CREATE TABLE po_items (
	id INTEGER NOT NULL, 
	po_id INTEGER, 
	product_id INTEGER, 
	quantity_ordered INTEGER NOT NULL, 
	unit_cost FLOAT NOT NULL, 
	quantity_received INTEGER, 
	PRIMARY KEY (id), 
	FOREIGN KEY(po_id) REFERENCES purchase_orders (id), 
	FOREIGN KEY(product_id) REFERENCES products (id)
);
INSERT INTO "po_items" ("id", "po_id", "product_id", "quantity_ordered", "unit_cost", "quantity_received") VALUES (1, 1, 1, 100, 280.0, 100);
CREATE TABLE stock_movements (
	id INTEGER NOT NULL, 
	product_id INTEGER, 
	movement_type VARCHAR(10) NOT NULL, 
	quantity INTEGER NOT NULL, 
	reference_number VARCHAR(50), 
	notes VARCHAR(500), 
	recorded_at DATETIME DEFAULT CURRENT_TIMESTAMP, 
	recorded_by VARCHAR(100), 
	PRIMARY KEY (id), 
	FOREIGN KEY(product_id) REFERENCES products (id)
);
INSERT INTO "stock_movements" ("id", "product_id", "movement_type", "quantity", "reference_number", "notes", "recorded_at", "recorded_by") VALUES (1, 1, 'sale', -1000, 'SALE-001', 'Bulk sale', '2026-12-03 09:57:14', 'system');
INSERT INTO "stock_movements" ("id", "product_id", "movement_type", "quantity", "reference_number", "notes", "recorded_at", "recorded_by") VALUES (2, 1, 'sale', -1000, 'SALE-001', 'Bulk sale', '2026-12-03 09:57:57', 'system');
INSERT INTO "stock_movements" ("id", "product_id", "movement_type", "quantity", "reference_number", "notes", "recorded_at", "recorded_by") VALUES (3, 1, 'receipt', 10, 'adk-agent', NULL, '2026-12-15 14:51:18', 'system');
INSERT INTO "stock_movements" ("id", "product_id", "movement_type", "quantity", "reference_number", "notes", "recorded_at", "recorded_by") VALUES (4, 1, 'receipt', 100, 'PO-2026-0001', 'Received from PO PO-2026-0001', '2026-12-15 17:51:23', 'system');
INSERT INTO "stock_movements" ("id", "product_id", "movement_type", "quantity", "reference_number", "notes", "recorded_at", "recorded_by") VALUES (5, 2, 'receipt', 25, 'adk-agent', NULL, '2026-12-15 18:14:13', 'system');
INSERT INTO "stock_movements" ("id", "product_id", "movement_type", "quantity", "reference_number", "notes", "recorded_at", "recorded_by") VALUES (6, 2, 'adjustment', -6, 'adk-agent', 'Presentation demo: set below reorder point', '2026-12-16 03:14:31', 'system');
INSERT INTO "stock_movements" ("id", "product_id", "movement_type", "quantity", "reference_number", "notes", "recorded_at", "recorded_by") VALUES (7, 6, 'receipt', 1, 'adk-agent', 'Presentation demo: low-stock example', '2026-12-16 03:14:51', 'system');
CREATE TABLE stock_alerts (
	id INTEGER NOT NULL, 
	product_id INTEGER, 
	alert_type VARCHAR(50) NOT NULL, 
	message VARCHAR(500), 
	is_resolved BOOLEAN, 
	triggered_at DATETIME DEFAULT CURRENT_TIMESTAMP, 
	PRIMARY KEY (id), 
	FOREIGN KEY(product_id) REFERENCES products (id)
);
INSERT INTO "stock_alerts" ("id", "product_id", "alert_type", "message", "is_resolved", "triggered_at") VALUES (1, 1, 'out_of_stock', 'SKU SKU-GRO-0001 is OUT OF STOCK.', 1, '2026-12-03 09:57:14');
INSERT INTO "stock_alerts" ("id", "product_id", "alert_type", "message", "is_resolved", "triggered_at") VALUES (2, 1, 'out_of_stock', 'SKU SKU-GRO-0001 is OUT OF STOCK.', 1, '2026-12-03 09:57:57');
INSERT INTO "stock_alerts" ("id", "product_id", "alert_type", "message", "is_resolved", "triggered_at") VALUES (3, 1, 'low_stock', 'SKU SKU-GRO-0001: only 10 units left (reorder point: 10).', 1, '2026-12-15 14:51:18');
INSERT INTO "stock_alerts" ("id", "product_id", "alert_type", "message", "is_resolved", "triggered_at") VALUES (4, 2, 'low_stock', 'SKU SKU-GRO-0002: only 19 units left (reorder point: 20).', 0, '2026-12-16 03:14:31');
INSERT INTO "stock_alerts" ("id", "product_id", "alert_type", "message", "is_resolved", "triggered_at") VALUES (5, 6, 'low_stock', 'SKU SKU-GRO-0006: only 1 units left (reorder point: 30).', 0, '2026-12-16 03:14:51');
COMMIT;
