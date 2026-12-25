-- MySQL 8.0 schema for Local Product Finder (InnoDB)

CREATE DATABASE IF NOT EXISTS product_finder_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE product_finder_db;

CREATE TABLE IF NOT EXISTS shops (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    category VARCHAR(60) NOT NULL,
    address VARCHAR(200) NOT NULL,
    phone VARCHAR(40) NOT NULL DEFAULT '',
    latitude DOUBLE NOT NULL,
    longitude DOUBLE NOT NULL,
    api_key_hash VARCHAR(255) NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ck_shop_lat CHECK (latitude >= -90 AND latitude <= 90),
    CONSTRAINT ck_shop_lng CHECK (longitude >= -180 AND longitude <= 180)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS product_requests (
    id INT AUTO_INCREMENT PRIMARY KEY,
    product_name VARCHAR(120) NOT NULL,
    normalized_name VARCHAR(120) NOT NULL,
    category VARCHAR(60) NOT NULL,
    brand VARCHAR(60) NOT NULL DEFAULT '',
    notes TEXT NOT NULL,
    photo_filename VARCHAR(120) NULL,
    shopper_name VARCHAR(80) NOT NULL,
    area_name VARCHAR(100) NOT NULL DEFAULT 'Central Area',
    latitude DOUBLE NOT NULL,
    longitude DOUBLE NOT NULL,
    radius_km DOUBLE NOT NULL DEFAULT 5.0,
    status VARCHAR(20) NOT NULL DEFAULT 'OPEN',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ck_req_status CHECK (status IN ('OPEN', 'ANSWERED', 'FULFILLED', 'CLOSED')),
    CONSTRAINT ck_req_radius CHECK (radius_km > 0 AND radius_km <= 50),
    INDEX ix_requests_status_category (status, category),
    INDEX ix_requests_normalized (normalized_name)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS shop_offers (
    id INT AUTO_INCREMENT PRIMARY KEY,
    request_id INT NOT NULL,
    shop_id INT NOT NULL,
    price DECIMAL(10, 2) NOT NULL,
    in_stock BOOLEAN NOT NULL DEFAULT TRUE,
    stock_quantity INT NOT NULL DEFAULT 1,
    note VARCHAR(255) NOT NULL DEFAULT '',
    response_minutes DOUBLE NOT NULL DEFAULT 0.0,
    last_confirmed_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_offer_request FOREIGN KEY (request_id) REFERENCES product_requests (id) ON DELETE CASCADE,
    CONSTRAINT fk_offer_shop FOREIGN KEY (shop_id) REFERENCES shops (id) ON DELETE CASCADE,
    CONSTRAINT uq_offer_request_shop UNIQUE (request_id, shop_id),
    CONSTRAINT ck_offer_price_non_neg CHECK (price >= 0),
    CONSTRAINT ck_offer_stock_non_neg CHECK (stock_quantity >= 0),
    INDEX ix_offers_confirmed (last_confirmed_at)
) ENGINE=InnoDB;
