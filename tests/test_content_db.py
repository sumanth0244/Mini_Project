"""Database-backed checks for shared game management and repetition prevention.

Runs only with MINDCARE_TEST_DB=1 against a disposable test database.
"""

import os
import re
import sys
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

ENABLED = os.getenv("MINDCARE_TEST_DB") == "1"

if ENABLED:
    import mysql.connector
    from werkzeug.security import generate_password_hash

    host = os.getenv("MINDCARE_TEST_DB_HOST", "127.0.0.1")
    port = int(os.getenv("MINDCARE_TEST_DB_PORT", "3307"))
    user = os.getenv("MINDCARE_TEST_DB_USER", "root")
    password = os.getenv("MINDCARE_TEST_DB_PASSWORD", "testpass")
    name = os.getenv("MINDCARE_TEST_DB_NAME", "mindcare_test")
    if not re.match(r"^[A-Za-z0-9_]+$", name) or "test" not in name.lower():
        raise RuntimeError("Refusing destructive tests: database name must contain 'test'")
    os.environ.update(DB_HOST=host, DB_PORT=str(port), DB_USER=user, DB_PASSWORD=password,
                      DB_NAME=name, FLASK_SECRET_KEY="test-secret", SESSION_COOKIE_SECURE="false",
                      SMTP_HOST="", SMTP_USER="", SMTP_PASSWORD="", BREVO_API_KEY="",
                      ENABLE_XTTS="false", ENABLE_WHISPER="false")

    from app import app, NAMES  # noqa: E402
    from models import create_patient, one, run  # noqa: E402
    import game_manager  # noqa: E402
    import question_bank as bank  # noqa: E402


@unittest.skipUnless(ENABLED, "Set MINDCARE_TEST_DB=1 to run database tests")
class TestSharedGameManagement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = app
        cls.app.config["TESTING"] = True
        cls.client = cls.app.test_client()
        cls.prefix = "CNT" + uuid.uuid4().hex[:8].upper()
        cls.c1 = run("INSERT INTO caretakers(caretaker_code,full_name,email,password_hash,is_verified) "
                     "VALUES(%s,%s,%s,%s,1)",
                     (cls.prefix + "C1", "Content Caretaker", cls.prefix.lower() + "c@example.com",
                      generate_password_hash("secret123")))
        cls.c2 = run("INSERT INTO caretakers(caretaker_code,full_name,email,password_hash,is_verified) "
                     "VALUES(%s,%s,%s,%s,1)",
                     (cls.prefix + "C2", "Other Caretaker", cls.prefix.lower() + "o@example.com",
                      generate_password_hash("secret123")))
        cls.p1 = create_patient(cls.prefix + "P1", "Content Patient One", None, 78, "Care One", NAMES.keys())
        cls.p2 = create_patient(cls.prefix + "P2", "Content Patient Two", None, 80, "Care One", NAMES.keys())
        for pid in (cls.p1, cls.p2):
            run("INSERT INTO caretaker_patients(caretaker_id,patient_id) VALUES(%s,%s)", (cls.c1, pid))

    @classmethod
    def tearDownClass(cls):
        run("DELETE FROM patients WHERE patient_code LIKE %s", (cls.prefix + "%",))
        run("DELETE FROM caretakers WHERE caretaker_code LIKE %s", (cls.prefix + "%",))

    def setUp(self):
        with self.client.session_transaction() as sess:
            sess.clear()
        run("DELETE FROM patient_question_history WHERE patient_id IN (%s,%s)", (self.p1, self.p2))
        run("DELETE FROM patient_content_settings WHERE patient_id IN (%s,%s)", (self.p1, self.p2))

    def login_patient(self, pid):
        with self.client.session_transaction() as sess:
            sess.clear()
            sess["role"] = "patient"
            sess["patient_id"] = pid

    def login_caretaker(self, cid):
        with self.client.session_transaction() as sess:
            sess.clear()
            sess["role"] = "caretaker"
            sess["caretaker_id"] = cid

    def start(self, key, pid=None):
        if pid:
            self.login_patient(pid)
        r = self.client.post("/api/game/start", json={"game_key": key})
        self.assertEqual(r.status_code, 200, r.get_data(as_text=True))
        return r.get_json()

    def submit(self, key, hid, correct=0):
        r = self.client.post("/api/game/submit", json={
            "game_key": key, "history_id": hid, "total_questions": 1,
            "correct_answers": correct, "completed": True, "attempts": 1, "hints_used": 0,
        })
        self.assertEqual(r.status_code, 200, r.get_data(as_text=True))
        return r.get_json()

    def rows(self, pid):
        return one("SELECT COUNT(*) n FROM patient_question_history WHERE patient_id=%s", (pid,))["n"]

    def test_patient_histories_are_independent_and_persist(self):
        a = self.start("missing_object", self.p1)
        b = self.start("missing_object", self.p2)
        self.assertEqual(a["type"], "missing_object")
        self.assertEqual(b["type"], "missing_object")
        self.assertEqual(self.rows(self.p1), 1)
        self.assertEqual(self.rows(self.p2), 1)
        # Simulate logout/login by clearing only the session, not the database.
        with self.client.session_transaction() as sess:
            sess.clear()
        self.login_patient(self.p1)
        again = self.start("missing_object")
        self.assertNotEqual(again["question_id"], a["question_id"])
        self.assertEqual(self.rows(self.p1), 2)
        self.assertEqual(self.rows(self.p2), 1)

    def test_no_repeat_within_or_across_recent_sessions(self):
        game_manager.set_settings(self.p1, {"recent_window": 30, "reuse_enabled": False})
        seen = []
        for _ in range(5):
            data = self.start("missing_object", self.p1)
            seen.append(data["question_id"])
            self.submit("missing_object", data["history_id"])
        self.assertEqual(len(seen), len(set(seen)), "a question was repeated")
        self.assertEqual(self.rows(self.p1), 5)

    def test_skipped_questions_are_tracked_and_not_reused(self):
        game_manager.set_settings(self.p1, {"recent_window": 30, "reuse_enabled": False})
        first = self.start("sequence", self.p1)
        r = self.client.post("/api/game/question-status", json={
            "game_key": "sequence", "history_id": first["history_id"], "status": "skipped"})
        self.assertEqual(r.status_code, 200, r.get_data(as_text=True))
        row = one("SELECT status,completed FROM patient_question_history WHERE id=%s",
                  (first["history_id"],))
        self.assertEqual(row["status"], "skipped")
        self.assertEqual(int(row["completed"]), 0)
        second = self.start("sequence")
        self.assertNotEqual(second["question_id"], first["question_id"])

    def test_completed_questions_are_recorded_separately(self):
        data = self.start("recognition", self.p1)
        self.submit("recognition", data["history_id"], correct=1)
        row = one("SELECT status,completed,session_id FROM patient_question_history WHERE id=%s",
                  (data["history_id"],))
        self.assertEqual(row["status"], "completed")
        self.assertEqual(int(row["completed"]), 1)
        self.assertGreater(row["session_id"], 0)

    def test_pattern_diversity(self):
        game_manager.set_settings(self.p1, {"recent_window": 30, "reuse_enabled": False})
        patterns = []
        for _ in range(4):
            data = self.start("missing_object", self.p1)
            patterns.append(data["pattern_id"])
            self.submit("missing_object", data["history_id"])
        self.assertGreater(len(set(patterns)), 1, "the same task pattern was repeated every round")

    def test_exhaustion_flags_new_content_instead_of_silent_repeat(self):
        eligible = bank.for_game("association")
        for q in eligible:
            run("""INSERT INTO patient_question_history
                   (patient_id,game_id,question_id,question_ref,image_ref,category,pattern_id,
                    difficulty,fingerprint,status) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,'presented')""",
                (self.p1, game_manager._game_id("association"), q["question_id"], q["question_text"],
                 q["image_ref"], q["category"], q["pattern_id"], "Easy", bank.fingerprint(q)))
        data = self.start("association", self.p1)
        self.assertTrue(data["needs_new_content"])
        self.assertEqual(data["type"], "association")

    def test_caretaker_visibility_and_settings(self):
        self.login_caretaker(self.c1)
        r = self.client.get(f"/api/patients/{self.p1}/content-history")
        self.assertEqual(r.status_code, 200, r.get_data(as_text=True))
        summary = r.get_json()
        for key in ("recent_games", "recent_questions", "categories_explored",
                    "difficulty_levels", "content_availability", "repetition_prevention", "settings"):
            self.assertIn(key, summary)
        self.assertTrue(summary["repetition_prevention"]["enabled"])
        r = self.client.get(f"/api/patients/{self.p2}/content-history")
        self.assertEqual(r.status_code, 200)
        self.login_caretaker(self.c2)
        self.assertEqual(self.client.get(f"/api/patients/{self.p1}/content-history").status_code, 403)
        self.login_caretaker(self.c1)
        r = self.client.put(f"/api/patients/{self.p1}/content-settings", json={
            "recent_window": 7, "reuse_enabled": True, "cooldown_days": 14,
            "preferred_categories": "everyday_objects"})
        self.assertEqual(r.status_code, 200, r.get_data(as_text=True))
        cfg = r.get_json()["settings"]
        self.assertEqual(cfg["recent_window"], 7)
        self.assertTrue(cfg["reuse_enabled"])
        r = self.client.post("/api/content/refresh", json={})
        self.assertEqual(r.status_code, 200)
        self.assertGreater(sum(r.get_json()["available"].values()), 0)

    def test_all_four_games_and_adaptive_difficulty_keep_working(self):
        for key in NAMES:
            data = self.start(key, self.p1)
            self.assertIn("history_id", data)
            result = self.submit(key, data["history_id"])
            self.assertEqual(result["previous_level"], "Easy")
            self.assertIn(result["next_level"], ("Easy", "Medium", "Hard"))
        decisions = one("SELECT COUNT(*) n FROM agent_decisions WHERE patient_id=%s", (self.p1,))["n"]
        self.assertGreaterEqual(decisions, 4)


if __name__ == "__main__":
    unittest.main()
