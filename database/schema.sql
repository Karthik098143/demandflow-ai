-- DemandFlow AI & DemandFlow Copilot - MySQL 8.0+ / MariaDB Schema
-- Safe to run on an empty database (CREATE TABLE IF NOT EXISTS)

CREATE DATABASE IF NOT EXISTS demandflow_ai CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE demandflow_ai;

CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(64) NOT NULL UNIQUE,
    email VARCHAR(160) NOT NULL UNIQUE,
    full_name VARCHAR(120) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(32) NOT NULL DEFAULT 'analyst',
    workspace_id INT NOT NULL DEFAULT 1,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_users_role (role),
    INDEX idx_users_workspace (workspace_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS suppliers (
    id INT AUTO_INCREMENT PRIMARY KEY,
    workspace_id INT NOT NULL DEFAULT 1,
    name VARCHAR(150) NOT NULL,
    contact_name VARCHAR(120) NOT NULL,
    email VARCHAR(160) NOT NULL,
    phone VARCHAR(40) NOT NULL,
    lead_time_days INT NOT NULL DEFAULT 5,
    reliability_score DECIMAL(4,2) NOT NULL DEFAULT 95.00,
    location VARCHAR(150) NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_suppliers_workspace (workspace_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS products (
    id INT AUTO_INCREMENT PRIMARY KEY,
    workspace_id INT NOT NULL DEFAULT 1,
    sku VARCHAR(50) NOT NULL,
    name VARCHAR(160) NOT NULL,
    category VARCHAR(80) NOT NULL,
    unit VARCHAR(40) NOT NULL DEFAULT 'bag',
    unit_cost DECIMAL(12,2) NOT NULL,
    selling_price DECIMAL(12,2) NOT NULL,
    supplier_id INT NOT NULL,
    image_url LONGTEXT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_products_workspace (workspace_id),
    INDEX idx_products_category (category),
    INDEX idx_products_name (name),
    UNIQUE KEY uq_products_ws_sku (workspace_id, sku),
    CONSTRAINT fk_products_supplier FOREIGN KEY (supplier_id) REFERENCES suppliers(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS inventory (
    id INT AUTO_INCREMENT PRIMARY KEY,
    product_id INT NOT NULL UNIQUE,
    current_stock INT NOT NULL DEFAULT 0,
    reorder_threshold INT NOT NULL DEFAULT 50,
    max_stock INT NOT NULL DEFAULT 500,
    warehouse_location VARCHAR(80) NOT NULL DEFAULT 'Main Warehouse',
    last_restocked_at DATETIME NULL,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_inventory_stock (current_stock),
    CONSTRAINT fk_inventory_product FOREIGN KEY (product_id) REFERENCES products(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS sales (
    id INT AUTO_INCREMENT PRIMARY KEY,
    workspace_id INT NOT NULL DEFAULT 1,
    invoice_number VARCHAR(64) NOT NULL UNIQUE,
    customer_name VARCHAR(150) NOT NULL,
    customer_segment VARCHAR(60) NOT NULL DEFAULT 'Wholesale Retailer',
    sale_date DATE NOT NULL,
    total_amount DECIMAL(14,2) NOT NULL,
    total_cost DECIMAL(14,2) NOT NULL,
    payment_status VARCHAR(32) NOT NULL DEFAULT 'paid',
    created_by INT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_sales_workspace (workspace_id),
    INDEX idx_sales_date (sale_date),
    INDEX idx_sales_customer (customer_name),
    CONSTRAINT fk_sales_user FOREIGN KEY (created_by) REFERENCES users(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS sale_items (
    id INT AUTO_INCREMENT PRIMARY KEY,
    sale_id INT NOT NULL,
    product_id INT NOT NULL,
    quantity INT NOT NULL,
    unit_price DECIMAL(12,2) NOT NULL,
    unit_cost DECIMAL(12,2) NOT NULL,
    line_total DECIMAL(14,2) NOT NULL,
    INDEX idx_sale_items_sale (sale_id),
    INDEX idx_sale_items_product (product_id),
    CONSTRAINT fk_sale_items_sale FOREIGN KEY (sale_id) REFERENCES sales(id) ON DELETE CASCADE,
    CONSTRAINT fk_sale_items_product FOREIGN KEY (product_id) REFERENCES products(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS demand_forecasts (
    id INT AUTO_INCREMENT PRIMARY KEY,
    product_id INT NOT NULL,
    forecast_date DATE NOT NULL,
    horizon_days INT NOT NULL,
    predicted_quantity DECIMAL(12,2) NOT NULL,
    confidence_lower DECIMAL(12,2) NOT NULL,
    confidence_upper DECIMAL(12,2) NOT NULL,
    model_name VARCHAR(80) NOT NULL,
    trend_direction VARCHAR(32) NOT NULL DEFAULT 'stable',
    generated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_forecasts_product_date (product_id, forecast_date),
    CONSTRAINT fk_forecasts_product FOREIGN KEY (product_id) REFERENCES products(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS restock_recommendations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    product_id INT NOT NULL,
    current_stock INT NOT NULL,
    predicted_demand_30d DECIMAL(12,2) NOT NULL,
    recommended_qty INT NOT NULL,
    estimated_cost DECIMAL(14,2) NOT NULL,
    priority VARCHAR(24) NOT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'pending',
    reason VARCHAR(500) NOT NULL,
    generated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_restock_priority (priority),
    CONSTRAINT fk_restock_product FOREIGN KEY (product_id) REFERENCES products(id)
) ENGINE=InnoDB;

-- DemandFlow Copilot Tables
CREATE TABLE IF NOT EXISTS chatbot_conversations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    title VARCHAR(200) NOT NULL DEFAULT 'New Chat',
    last_interaction_id VARCHAR(180) NULL,
    context_summary TEXT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_chatbot_conv_user_updated (user_id, updated_at),
    CONSTRAINT fk_chatbot_conv_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS chatbot_messages (
    id INT AUTO_INCREMENT PRIMARY KEY,
    conversation_id INT NOT NULL,
    role VARCHAR(24) NOT NULL,
    message TEXT NOT NULL,
    structured_data_json LONGTEXT NULL,
    intent VARCHAR(80) NULL,
    tokens_used INT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_chatbot_msg_conv_created (conversation_id, created_at),
    CONSTRAINT fk_chatbot_msg_conv FOREIGN KEY (conversation_id) REFERENCES chatbot_conversations(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS saved_products (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    conversation_id INT NULL,
    name VARCHAR(200) NOT NULL,
    category VARCHAR(120) NOT NULL,
    opportunity_score DECIMAL(5,2) NOT NULL DEFAULT 0.00,
    confidence VARCHAR(24) NOT NULL DEFAULT 'Medium',
    wholesale_price_range VARCHAR(120) NULL,
    selling_price_range VARCHAR(120) NULL,
    margin_potential VARCHAR(120) NULL,
    investment_required VARCHAR(120) NULL,
    estimated_demand VARCHAR(300) NULL,
    risk_level VARCHAR(300) NULL,
    notes TEXT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_saved_products_user (user_id, created_at),
    CONSTRAINT fk_saved_products_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_saved_products_conv FOREIGN KEY (conversation_id) REFERENCES chatbot_conversations(id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS research_reports (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    conversation_id INT NULL,
    title VARCHAR(220) NOT NULL,
    summary TEXT NOT NULL,
    report_markdown LONGTEXT NOT NULL,
    structured_data_json LONGTEXT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_research_reports_user (user_id, created_at),
    CONSTRAINT fk_research_reports_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_research_reports_conv FOREIGN KEY (conversation_id) REFERENCES chatbot_conversations(id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS research_sources (
    id INT AUTO_INCREMENT PRIMARY KEY,
    report_id INT NOT NULL,
    title VARCHAR(300) NOT NULL,
    source_name VARCHAR(120) NOT NULL,
    url VARCHAR(500) NOT NULL,
    findings TEXT NULL,
    published_at VARCHAR(80) NULL,
    retrieved_at VARCHAR(80) NOT NULL,
    INDEX idx_research_sources_report (report_id),
    CONSTRAINT fk_research_sources_report FOREIGN KEY (report_id) REFERENCES research_reports(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS saved_suppliers (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    conversation_id INT NULL,
    supplier_name VARCHAR(200) NOT NULL,
    product VARCHAR(220) NOT NULL,
    location VARCHAR(180) NULL,
    listed_price VARCHAR(120) NULL,
    moq VARCHAR(120) NULL,
    website VARCHAR(300) NULL,
    contact_info VARCHAR(220) NULL,
    source_url VARCHAR(500) NULL,
    source_name VARCHAR(120) NOT NULL DEFAULT 'ExportersIndia',
    verification_status VARCHAR(160) NULL,
    notes TEXT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_saved_suppliers_user (user_id, created_at),
    CONSTRAINT fk_saved_suppliers_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_saved_suppliers_conv FOREIGN KEY (conversation_id) REFERENCES chatbot_conversations(id) ON DELETE SET NULL
) ENGINE=InnoDB;
