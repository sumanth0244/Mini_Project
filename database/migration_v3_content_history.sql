-- CareVoice MindCare v3 migration: shared question bank and per-patient
-- question history.  Backward compatible: creates tables only, no existing
-- columns or patient records are changed.
USE mindcare_db;

CREATE TABLE IF NOT EXISTS content_questions (
  question_id VARCHAR(90) NOT NULL PRIMARY KEY,
  game_id INT NOT NULL,
  game_key VARCHAR(40) NOT NULL,
  category VARCHAR(60) NOT NULL,
  question_type VARCHAR(40) NOT NULL,
  pattern_id VARCHAR(90) NOT NULL,
  cognitive_skill VARCHAR(60) NOT NULL,
  hint VARCHAR(500) NULL,
  content_fingerprint CHAR(16) NOT NULL,
  difficulty ENUM('Easy','Medium','Hard') NOT NULL DEFAULT 'Easy',
  active BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_content_game(game_id,active),
  INDEX idx_content_fingerprint(content_fingerprint),
  FOREIGN KEY(game_id) REFERENCES games(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS patient_question_history (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  patient_id INT NOT NULL,
  game_id INT NOT NULL,
  question_id VARCHAR(90) NOT NULL,
  question_ref VARCHAR(500) NULL,
  image_ref VARCHAR(200) NULL,
  answer_options_json TEXT NULL,
  category VARCHAR(60) NOT NULL,
  pattern_id VARCHAR(90) NOT NULL,
  difficulty ENUM('Easy','Medium','Hard') NOT NULL DEFAULT 'Easy',
  fingerprint CHAR(16) NOT NULL,
  status ENUM('presented','completed','skipped') NOT NULL DEFAULT 'presented',
  completed BOOLEAN NOT NULL DEFAULT FALSE,
  attempts INT NOT NULL DEFAULT 0,
  session_id BIGINT NOT NULL DEFAULT 0,
  presented_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_history_session(patient_id,session_id),
  INDEX idx_history_patient_game(patient_id,game_id,presented_at),
  INDEX idx_history_fingerprint(patient_id,fingerprint,presented_at),
  INDEX idx_history_pattern(patient_id,pattern_id,presented_at),
  INDEX idx_history_status(patient_id,status),
  FOREIGN KEY(patient_id) REFERENCES patients(id) ON DELETE CASCADE,
  FOREIGN KEY(game_id) REFERENCES games(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS patient_content_settings (
  patient_id INT NOT NULL PRIMARY KEY,
  reuse_enabled BOOLEAN NOT NULL DEFAULT FALSE,
  cooldown_days INT NOT NULL DEFAULT 30,
  recent_window INT NOT NULL DEFAULT 5,
  preferred_categories VARCHAR(500) NULL,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  FOREIGN KEY(patient_id) REFERENCES patients(id) ON DELETE CASCADE
);
