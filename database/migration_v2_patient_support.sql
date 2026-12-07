-- CareVoice MindCare v2 migration
-- Safe to run on an existing database. It only creates missing tables and
-- never drops or rewrites patient data.
USE mindcare_db;

-- Needed on older installations that predate multilingual patient preferences.
CREATE TABLE IF NOT EXISTS patient_preferences (
 patient_id INT PRIMARY KEY,
 preferred_language VARCHAR(10) NULL,
 voice_enabled BOOLEAN NOT NULL DEFAULT TRUE,
 auto_repeat_enabled BOOLEAN NOT NULL DEFAULT TRUE,
 repetition_interval INT NOT NULL DEFAULT 30,
 speech_speed DECIMAL(3,2) NOT NULL DEFAULT 1.00,
 speech_volume DECIMAL(3,2) NOT NULL DEFAULT 1.00,
 updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
 FOREIGN KEY(patient_id) REFERENCES patients(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS patient_observations (
 id BIGINT AUTO_INCREMENT PRIMARY KEY,
 patient_id INT NOT NULL,
 caretaker_id INT NOT NULL,
 mood VARCHAR(30) NULL,
 preferred_activities VARCHAR(500) NULL,
 hobbies VARCHAR(500) NULL,
 communication_preferences VARCHAR(500) NULL,
 notes TEXT NULL,
 created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
 INDEX idx_observation_patient(patient_id,created_at),
 FOREIGN KEY(patient_id) REFERENCES patients(id) ON DELETE CASCADE,
 FOREIGN KEY(caretaker_id) REFERENCES caretakers(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS engagement_reminders (
 id BIGINT AUTO_INCREMENT PRIMARY KEY,
 patient_id INT NOT NULL,
 caretaker_id INT NOT NULL,
 reminder_time TIME NOT NULL,
 days_of_week VARCHAR(30) NOT NULL DEFAULT '1,2,3,4,5,6,7',
 message VARCHAR(500) NULL,
 enabled BOOLEAN NOT NULL DEFAULT TRUE,
 created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
 updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
 INDEX idx_reminder_patient(patient_id,enabled),
 FOREIGN KEY(patient_id) REFERENCES patients(id) ON DELETE CASCADE,
 FOREIGN KEY(caretaker_id) REFERENCES caretakers(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS communication_plans (
 id BIGINT AUTO_INCREMENT PRIMARY KEY,
 patient_id INT NOT NULL,
 caretaker_id INT NOT NULL,
 language VARCHAR(10) NOT NULL DEFAULT 'en',
 plan_json LONGTEXT NOT NULL,
 inputs_json LONGTEXT NULL,
 created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
 INDEX idx_plan_patient(patient_id,created_at),
 FOREIGN KEY(patient_id) REFERENCES patients(id) ON DELETE CASCADE,
 FOREIGN KEY(caretaker_id) REFERENCES caretakers(id) ON DELETE CASCADE
);
