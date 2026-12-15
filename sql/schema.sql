-- SmartProcure MySQL 8.0 Schema
-- Matches Slide 11 Theoretical Analysis: Farmer, Centre, Queue/Token, Procurement, Payment, Historical Data

CREATE DATABASE IF NOT EXISTS smartprocure
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE smartprocure;

CREATE TABLE IF NOT EXISTS farmers (
  id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(120) NOT NULL,
  phone VARCHAR(20) NOT NULL UNIQUE,
  village VARCHAR(120) NOT NULL,
  district VARCHAR(120) NOT NULL,
  state VARCHAR(80) NOT NULL DEFAULT 'Madhya Pradesh',
  preferred_language VARCHAR(10) NOT NULL DEFAULT 'hi',
  lat DOUBLE NOT NULL,
  lng DOUBLE NOT NULL,
  kisan_id VARCHAR(40) NOT NULL UNIQUE,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS centres (
  id INT AUTO_INCREMENT PRIMARY KEY,
  code VARCHAR(20) NOT NULL UNIQUE,
  name VARCHAR(160) NOT NULL,
  district VARCHAR(120) NOT NULL,
  state VARCHAR(80) NOT NULL DEFAULT 'Madhya Pradesh',
  lat DOUBLE NOT NULL,
  lng DOUBLE NOT NULL,
  total_counters INT NOT NULL DEFAULT 6,
  active_counters INT NOT NULL DEFAULT 4,
  daily_capacity INT NOT NULL DEFAULT 120,
  avg_service_minutes DOUBLE NOT NULL DEFAULT 12.0,
  is_peak_season BOOLEAN NOT NULL DEFAULT TRUE,
  supported_crops VARCHAR(255) NOT NULL DEFAULT 'Wheat,Paddy,Soybean,Gram,Mustard'
);

CREATE TABLE IF NOT EXISTS tokens (
  id INT AUTO_INCREMENT PRIMARY KEY,
  token_number VARCHAR(32) NOT NULL UNIQUE,
  farmer_id INT NOT NULL,
  centre_id INT NOT NULL,
  crop_type VARCHAR(60) NOT NULL,
  quantity_quintals DOUBLE NOT NULL,
  slot_date VARCHAR(20) NOT NULL,
  slot_window VARCHAR(40) NOT NULL,
  queue_position INT NOT NULL,
  predicted_wait_minutes DOUBLE NOT NULL,
  delay_risk VARCHAR(20) NOT NULL,
  status VARCHAR(30) NOT NULL DEFAULT 'WAITING',
  booked_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  called_at DATETIME NULL,
  completed_at DATETIME NULL,
  CONSTRAINT fk_tokens_farmer FOREIGN KEY (farmer_id) REFERENCES farmers(id) ON DELETE CASCADE,
  CONSTRAINT fk_tokens_centre FOREIGN KEY (centre_id) REFERENCES centres(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS procurements (
  id INT AUTO_INCREMENT PRIMARY KEY,
  token_id INT NOT NULL UNIQUE,
  farmer_id INT NOT NULL,
  centre_id INT NOT NULL,
  officer_name VARCHAR(120) NOT NULL DEFAULT 'Officer Portal',
  crop_type VARCHAR(60) NOT NULL,
  declared_qty_qtl DOUBLE NOT NULL,
  weighed_qty_qtl DOUBLE NOT NULL,
  moisture_pct DOUBLE NOT NULL DEFAULT 11.5,
  quality_grade VARCHAR(20) NOT NULL DEFAULT 'A',
  msp_rate_per_qtl DOUBLE NOT NULL,
  total_amount DOUBLE NOT NULL,
  verification_status VARCHAR(30) NOT NULL DEFAULT 'VERIFIED',
  verified_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_proc_token FOREIGN KEY (token_id) REFERENCES tokens(id) ON DELETE CASCADE,
  CONSTRAINT fk_proc_farmer FOREIGN KEY (farmer_id) REFERENCES farmers(id) ON DELETE CASCADE,
  CONSTRAINT fk_proc_centre FOREIGN KEY (centre_id) REFERENCES centres(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS payments (
  id INT AUTO_INCREMENT PRIMARY KEY,
  procurement_id INT NOT NULL UNIQUE,
  farmer_id INT NOT NULL,
  amount DOUBLE NOT NULL,
  payment_mode VARCHAR(40) NOT NULL DEFAULT 'DBT / NEFT',
  transaction_ref VARCHAR(64) NOT NULL,
  payment_status VARCHAR(30) NOT NULL DEFAULT 'INITIATED',
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT fk_pay_proc FOREIGN KEY (procurement_id) REFERENCES procurements(id) ON DELETE CASCADE,
  CONSTRAINT fk_pay_farmer FOREIGN KEY (farmer_id) REFERENCES farmers(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS historical_queue_logs (
  id INT AUTO_INCREMENT PRIMARY KEY,
  centre_id INT NOT NULL,
  recorded_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  hour_of_day INT NOT NULL,
  day_of_week INT NOT NULL,
  is_peak_season BOOLEAN NOT NULL DEFAULT TRUE,
  crop_type VARCHAR(60) NOT NULL,
  queue_size INT NOT NULL,
  active_counters INT NOT NULL,
  centre_capacity INT NOT NULL,
  avg_processing_time_min DOUBLE NOT NULL,
  actual_wait_minutes DOUBLE NOT NULL,
  delay_risk_label VARCHAR(20) NOT NULL,
  CONSTRAINT fk_hist_centre FOREIGN KEY (centre_id) REFERENCES centres(id) ON DELETE CASCADE
);
