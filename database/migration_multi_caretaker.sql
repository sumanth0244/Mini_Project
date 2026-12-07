-- Run this once on an existing CareVoice MindCare database.
USE mindcare_db;
CREATE TABLE IF NOT EXISTS caretakers (
 id INT AUTO_INCREMENT PRIMARY KEY, caretaker_code VARCHAR(40) NOT NULL UNIQUE,
 full_name VARCHAR(120) NOT NULL, email VARCHAR(190) NOT NULL UNIQUE,
 password_hash VARCHAR(255) NOT NULL DEFAULT '', is_verified BOOLEAN NOT NULL DEFAULT FALSE,
 created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS caretaker_otps (
 id BIGINT AUTO_INCREMENT PRIMARY KEY, caretaker_id INT NOT NULL, otp_hash VARCHAR(255) NOT NULL,
 expires_at DATETIME NOT NULL, attempts INT NOT NULL DEFAULT 0, max_attempts INT NOT NULL DEFAULT 5,
 used BOOLEAN NOT NULL DEFAULT FALSE, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
 INDEX idx_caretaker_otp(caretaker_id,created_at), FOREIGN KEY(caretaker_id) REFERENCES caretakers(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS caretaker_patients (
 caretaker_id INT NOT NULL, patient_id INT NOT NULL, linked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(caretaker_id,patient_id), FOREIGN KEY(caretaker_id) REFERENCES caretakers(id) ON DELETE CASCADE,
 FOREIGN KEY(patient_id) REFERENCES patients(id) ON DELETE CASCADE
);
