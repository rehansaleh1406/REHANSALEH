-- =============================================================================
-- Kasir Sederhana - Skrip Instalasi & Data Awal Database MySQL / MariaDB
-- Kompatibel dengan XAMPP MariaDB / MySQL 5.7+ / 8.0+
-- =============================================================================

CREATE DATABASE IF NOT EXISTS `kasir_sederhana`
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE `kasir_sederhana`;

-- -----------------------------------------------------------------------------
-- Tabel: products
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `products` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `product_code` VARCHAR(50) NOT NULL,
  `name` VARCHAR(150) NOT NULL,
  `category` VARCHAR(100) NOT NULL DEFAULT 'Umum',
  `price` DECIMAL(15, 2) NOT NULL,
  `stock` INT NOT NULL DEFAULT 0,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_products_code` (`product_code`),
  KEY `idx_products_name` (`name`),
  KEY `idx_products_category` (`category`),
  KEY `idx_products_stock` (`stock`),
  CONSTRAINT `chk_products_price` CHECK (`price` >= 0),
  CONSTRAINT `chk_products_stock` CHECK (`stock` >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- Tabel: transactions
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `transactions` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `invoice_number` VARCHAR(50) NOT NULL,
  `total` DECIMAL(15, 2) NOT NULL,
  `cash_received` DECIMAL(15, 2) NOT NULL,
  `change_amount` DECIMAL(15, 2) NOT NULL,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_transactions_invoice` (`invoice_number`),
  KEY `idx_transactions_created_at` (`created_at`),
  CONSTRAINT `chk_transactions_total` CHECK (`total` >= 0),
  CONSTRAINT `chk_transactions_cash` CHECK (`cash_received` >= `total`),
  CONSTRAINT `chk_transactions_change` CHECK (`change_amount` >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- Tabel: transaction_details
-- Menyimpan snapshot product_name dan price agar riwayat transaksi tetap akurat
-- meskipun data produk diedit atau dihapus di kemudian hari.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `transaction_details` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `transaction_id` INT NOT NULL,
  `product_id` INT NULL,
  `product_name` VARCHAR(150) NOT NULL,
  `price` DECIMAL(15, 2) NOT NULL,
  `quantity` INT NOT NULL,
  `subtotal` DECIMAL(15, 2) NOT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_details_transaction_id` (`transaction_id`),
  KEY `idx_details_product_id` (`product_id`),
  CONSTRAINT `fk_details_transaction`
    FOREIGN KEY (`transaction_id`) REFERENCES `transactions` (`id`)
    ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_details_product`
    FOREIGN KEY (`product_id`) REFERENCES `products` (`id`)
    ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT `chk_details_price` CHECK (`price` >= 0),
  CONSTRAINT `chk_details_quantity` CHECK (`quantity` > 0),
  CONSTRAINT `chk_details_subtotal` CHECK (`subtotal` >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- Tabel: settings
-- Menyimpan pengaturan identitas toko dan footer struk
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `settings` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `store_name` VARCHAR(150) NOT NULL,
  `store_address` TEXT NOT NULL,
  `store_phone` VARCHAR(30) NOT NULL,
  `receipt_footer` TEXT NOT NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- Data Awal: Pengaturan Toko Default
-- -----------------------------------------------------------------------------
INSERT IGNORE INTO `settings` (`id`, `store_name`, `store_address`, `store_phone`, `receipt_footer`)
VALUES (
  1,
  'Toko Kasir Sederhana',
  'Jl. Merdeka No. 10, Jakarta',
  '021-5550123',
  'Terima kasih telah berbelanja!'
);

-- -----------------------------------------------------------------------------
-- Data Awal: Produk Contoh (12 produk ritel, termasuk stok menipis)
-- -----------------------------------------------------------------------------
INSERT IGNORE INTO `products` (`product_code`, `name`, `category`, `price`, `stock`) VALUES
('MNM-001', 'Air Mineral Botol 600ml', 'Minuman', 4000.00, 48),
('MNM-002', 'Teh Melati Botol 350ml', 'Minuman', 5500.00, 32),
('MNM-003', 'Kopi Susu Kaleng 240ml', 'Minuman', 9500.00, 4),
('MKN-001', 'Roti Tawar Kupas 400g', 'Makanan', 16500.00, 15),
('MKN-002', 'Mie Instan Goreng Original', 'Makanan', 3500.00, 60),
('MKN-003', 'Keripik Kentang 68g', 'Makanan', 11000.00, 20),
('MKN-004', 'Biskuit Cokelat 120g', 'Makanan', 8500.00, 3),
('SMB-001', 'Gula Pasir Premium 1kg', 'Sembako', 17500.00, 25),
('SMB-002', 'Minyak Goreng Pouch 1L', 'Sembako', 18000.00, 18),
('ATK-001', 'Pulpen Gel Hitam 0.5mm', 'Alat Tulis', 4500.00, 40),
('ATK-002', 'Buku Tulis 58 Lembar', 'Alat Tulis', 6000.00, 28),
('KBT-001', 'Tisu Wajah 250 Sheets', 'Kebutuhan Harian', 13500.00, 22);
