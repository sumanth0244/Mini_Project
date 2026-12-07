-- Patient email OTP sign-in. Existing email column is reused; update old NULL values via caretaker.
CREATE TABLE IF NOT EXISTS patient_otps (
 id BIGINT AUTO_INCREMENT PRIMARY KEY, patient_id INT NOT NULL,
 otp_hash VARCHAR(255) NOT NULL, expires_at DATETIME NOT NULL,
 attempts INT NOT NULL DEFAULT 0, max_attempts INT NOT NULL DEFAULT 5,
 used BOOLEAN NOT NULL DEFAULT FALSE, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
 INDEX idx_patient_otp(patient_id,created_at),
 FOREIGN KEY(patient_id) REFERENCES patients(id) ON DELETE CASCADE
);
