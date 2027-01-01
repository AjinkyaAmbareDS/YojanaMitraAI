-- =============================================================================
-- YojanaMitra AI — MySQL 8.0 Database Schema (utf8mb4 for EN / HI / MR)
-- Privacy rule: NO Aadhaar numbers, bank account numbers, IFSC, or PAN stored.
-- =============================================================================

CREATE DATABASE IF NOT EXISTS yojanamitra_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE yojanamitra_db;

SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS application_history;
DROP TABLE IF EXISTS applications;
DROP TABLE IF EXISTS profile_document_status;
DROP TABLE IF EXISTS citizen_profiles;
DROP TABLE IF EXISTS scheme_documents;
DROP TABLE IF EXISTS documents;
DROP TABLE IF EXISTS eligibility_rules;
DROP TABLE IF EXISTS schemes;
DROP TABLE IF EXISTS admin_users;
SET FOREIGN_KEY_CHECKS = 1;

-- 1. Government Schemes Catalog
CREATE TABLE schemes (
  id INT AUTO_INCREMENT PRIMARY KEY,
  slug VARCHAR(100) NOT NULL UNIQUE,
  level ENUM('central', 'state') NOT NULL,
  state_scope VARCHAR(80) NOT NULL DEFAULT 'All India',
  category_tag VARCHAR(60) NOT NULL,
  ministry_en VARCHAR(200) NOT NULL,
  ministry_hi VARCHAR(200) NOT NULL,
  ministry_mr VARCHAR(200) NOT NULL,
  title_en VARCHAR(255) NOT NULL,
  title_hi VARCHAR(255) NOT NULL,
  title_mr VARCHAR(255) NOT NULL,
  summary_en TEXT NOT NULL,
  summary_hi TEXT NOT NULL,
  summary_mr TEXT NOT NULL,
  benefit_en VARCHAR(255) NOT NULL,
  benefit_hi VARCHAR(255) NOT NULL,
  benefit_mr VARCHAR(255) NOT NULL,
  apply_mode VARCHAR(120) NOT NULL DEFAULT 'Online Portal / CSC',
  apply_url VARCHAR(500) NOT NULL,
  source_url VARCHAR(500) NOT NULL,
  last_checked_date DATE NOT NULL,
  verification_status ENUM('verified', 'partial', 'unverified') NOT NULL DEFAULT 'verified',
  verification_note_en VARCHAR(500) NULL,
  verification_note_hi VARCHAR(500) NULL,
  verification_note_mr VARCHAR(500) NULL,
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX idx_schemes_level_state (level, state_scope),
  INDEX idx_schemes_category (category_tag),
  INDEX idx_schemes_active (is_active)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. Deterministic Eligibility Rules (never AI-guessed)
CREATE TABLE eligibility_rules (
  id INT AUTO_INCREMENT PRIMARY KEY,
  scheme_id INT NOT NULL,
  rule_code VARCHAR(80) NOT NULL,
  field_name VARCHAR(80) NOT NULL,
  operator ENUM(
    'eq', 'neq', 'in', 'not_in', 'lte', 'gte', 'between',
    'is_true', 'is_false', 'conditional_lte', 'any_of_bypass'
  ) NOT NULL,
  rule_value_json TEXT NOT NULL,
  is_mandatory TINYINT(1) NOT NULL DEFAULT 1,
  weight INT NOT NULL DEFAULT 10,
  display_order INT NOT NULL DEFAULT 1,
  explanation_en VARCHAR(400) NOT NULL,
  explanation_hi VARCHAR(400) NOT NULL,
  explanation_mr VARCHAR(400) NOT NULL,
  missing_hint_en VARCHAR(300) NOT NULL,
  missing_hint_hi VARCHAR(300) NOT NULL,
  missing_hint_mr VARCHAR(300) NOT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_rules_scheme FOREIGN KEY (scheme_id) REFERENCES schemes(id) ON DELETE CASCADE,
  UNIQUE KEY uq_scheme_rule_code (scheme_id, rule_code),
  INDEX idx_rules_scheme (scheme_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. Master Document Catalog (stores metadata only — never document numbers)
CREATE TABLE documents (
  id INT AUTO_INCREMENT PRIMARY KEY,
  doc_code VARCHAR(60) NOT NULL UNIQUE,
  name_en VARCHAR(200) NOT NULL,
  name_hi VARCHAR(200) NOT NULL,
  name_mr VARCHAR(200) NOT NULL,
  description_en VARCHAR(400) NOT NULL,
  description_hi VARCHAR(400) NOT NULL,
  description_mr VARCHAR(400) NOT NULL,
  issuing_authority_en VARCHAR(200) NOT NULL,
  issuing_authority_hi VARCHAR(200) NOT NULL,
  issuing_authority_mr VARCHAR(200) NOT NULL,
  estimated_days INT NOT NULL DEFAULT 7,
  prep_tier TINYINT NOT NULL DEFAULT 1,
  depends_on_doc_id INT NULL,
  portal_url VARCHAR(500) NULL,
  is_sensitive_id_note VARCHAR(255) NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_doc_dependency FOREIGN KEY (depends_on_doc_id) REFERENCES documents(id) ON DELETE SET NULL,
  INDEX idx_docs_tier (prep_tier)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. Scheme <-> Document Mapping
CREATE TABLE scheme_documents (
  id INT AUTO_INCREMENT PRIMARY KEY,
  scheme_id INT NOT NULL,
  document_id INT NOT NULL,
  is_required TINYINT(1) NOT NULL DEFAULT 1,
  sort_order INT NOT NULL DEFAULT 1,
  note_en VARCHAR(300) NULL,
  note_hi VARCHAR(300) NULL,
  note_mr VARCHAR(300) NULL,
  CONSTRAINT fk_sd_scheme FOREIGN KEY (scheme_id) REFERENCES schemes(id) ON DELETE CASCADE,
  CONSTRAINT fk_sd_document FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE,
  UNIQUE KEY uq_scheme_document (scheme_id, document_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. Citizen Profiles (strictly non-sensitive attributes — NO Aadhaar / Bank #)
CREATE TABLE citizen_profiles (
  id INT AUTO_INCREMENT PRIMARY KEY,
  profile_token VARCHAR(64) NOT NULL UNIQUE,
  display_name VARCHAR(120) NOT NULL DEFAULT 'Citizen Profile',
  age INT NULL,
  gender ENUM('Male', 'Female', 'Other') NULL,
  state VARCHAR(80) NULL,
  category ENUM('General', 'OBC', 'SC', 'ST', 'VJNT', 'SBC', 'SEBC', 'EWS') NULL,
  annual_income INT NULL,
  occupation VARCHAR(80) NULL,
  education VARCHAR(80) NULL,
  disability_status ENUM('Yes', 'No') NULL,
  owns_cultivable_land ENUM('Yes', 'No') NULL,
  has_pucca_house ENUM('Yes', 'No') NULL,
  is_income_tax_payer ENUM('Yes', 'No') NULL,
  is_govt_employee ENUM('Yes', 'No') NULL,
  is_artisan_trade ENUM('Yes', 'No') NULL,
  cap_admission ENUM('Yes', 'No') NULL,
  class12_above_80_pct ENUM('Yes', 'No') NULL,
  preferred_lang VARCHAR(5) NOT NULL DEFAULT 'en',
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. Profile Document Readiness Status (checklists only — no uploads or numbers)
CREATE TABLE profile_document_status (
  id INT AUTO_INCREMENT PRIMARY KEY,
  profile_id INT NOT NULL,
  document_id INT NOT NULL,
  status ENUM('not_started', 'in_progress', 'ready') NOT NULL DEFAULT 'not_started',
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT fk_pds_profile FOREIGN KEY (profile_id) REFERENCES citizen_profiles(id) ON DELETE CASCADE,
  CONSTRAINT fk_pds_document FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE,
  UNIQUE KEY uq_profile_document (profile_id, document_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. Manual Application Tracker
CREATE TABLE applications (
  id INT AUTO_INCREMENT PRIMARY KEY,
  profile_id INT NOT NULL,
  scheme_id INT NOT NULL,
  status ENUM('Preparing', 'Submitted', 'Under Review', 'Approved', 'Rejected') NOT NULL DEFAULT 'Preparing',
  reference_note VARCHAR(255) NULL,
  submission_date DATE NULL,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_app_profile FOREIGN KEY (profile_id) REFERENCES citizen_profiles(id) ON DELETE CASCADE,
  CONSTRAINT fk_app_scheme FOREIGN KEY (scheme_id) REFERENCES schemes(id) ON DELETE CASCADE,
  UNIQUE KEY uq_profile_scheme_app (profile_id, scheme_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 8. Application Status History Log
CREATE TABLE application_history (
  id INT AUTO_INCREMENT PRIMARY KEY,
  application_id INT NOT NULL,
  old_status VARCHAR(40) NULL,
  new_status VARCHAR(40) NOT NULL,
  note VARCHAR(255) NULL,
  changed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_hist_app FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE,
  INDEX idx_hist_app (application_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 9. Admin Users
CREATE TABLE admin_users (
  id INT AUTO_INCREMENT PRIMARY KEY,
  username VARCHAR(80) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  role VARCHAR(40) NOT NULL DEFAULT 'admin',
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
