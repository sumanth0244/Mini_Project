"""Flask endpoint, database, authorization and activity-flow tests.

The tests run against an isolated MySQL database.  They refuse to run unless
``MINDCARE_TEST_DB=1`` is set and the configured database name contains
``test``; the database is dropped and recreated at the start of the run so no
production data is touched.

Example (PowerShell):

    $env:MINDCARE_TEST_DB = "1"
    $env:MINDCARE_TEST_DB_PORT = "3307"
    $env:MINDCARE_TEST_DB_PASSWORD = "testpass"
    python -m unittest discover -s tests -t . -v
"""

import os
import re
import sys
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

TEST_DB_ENABLED = os.getenv("MINDCARE_TEST_DB") == "1"

if TEST_DB_ENABLED:
    import mysql.connector
    from werkzeug.security import generate_password_hash

    test_host = os.getenv("MINDCARE_TEST_DB_HOST", "127.0.0.1")
    test_port = int(os.getenv("MINDCARE_TEST_DB_PORT", "3307"))
    test_user = os.getenv("MINDCARE_TEST_DB_USER", "root")
    test_password = os.getenv("MINDCARE_TEST_DB_PASSWORD", "testpass")
    test_db = os.getenv("MINDCARE_TEST_DB_NAME", "mindcare_test")

    if not re.match(r"^[A-Za-z0-9_]+$", test_db) or "test" not in test_db.lower():
        raise RuntimeError(
            "Refusing to run destructive tests: MINDCARE_TEST_DB_NAME must be a simple "
            "database name containing 'test'."
        )

    bootstrap = mysql.connector.connect(
        host=test_host, port=test_port, user=test_user, password=test_password, charset="utf8mb4"
    )
    cursor = bootstrap.cursor()
    cursor.execute(f"DROP DATABASE IF EXISTS `{test_db}`")
    cursor.execute(
        f"CREATE DATABASE `{test_db}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
    )
    bootstrap.commit()
    cursor.close()
    bootstrap.close()

    os.environ.update(
        DB_HOST=test_host,
        DB_PORT=str(test_port),
        DB_USER=test_user,
        DB_PASSWORD=test_password,
        DB_NAME=test_db,
        FLASK_SECRET_KEY="test-secret",
        SESSION_COOKIE_SECURE="false",
        SMTP_HOST="",
        SMTP_USER="",
        SMTP_PASSWORD="",
        BREVO_API_KEY="",
        ENABLE_XTTS="false",
        ENABLE_WHISPER="false",
    )

    import app as app_module  # noqa: E402
    from app import app, NAMES  # noqa: E402
    from models import create_patient, one, run  # noqa: E402


@unittest.skipUnless(TEST_DB_ENABLED, "Set MINDCARE_TEST_DB=1 to run database tests")
class TestMindCareApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = app
        cls.app.config["TESTING"] = True
        cls.client = cls.app.test_client()
        cls.prefix = "TST" + uuid.uuid4().hex[:8].upper()
        cls.caretaker_one_name = "Test Caretaker One"
        cls.caretaker_two_name = "Test Caretaker Two"

        cls.c1 = run(
            "INSERT INTO caretakers(caretaker_code,full_name,email,password_hash,is_verified) VALUES(%s,%s,%s,%s,1)",
            (
                cls.prefix + "C1",
                cls.caretaker_one_name,
                cls.prefix.lower() + "c1@example.com",
                generate_password_hash("secret123"),
            ),
        )
        cls.c2 = run(
            "INSERT INTO caretakers(caretaker_code,full_name,email,password_hash,is_verified) VALUES(%s,%s,%s,%s,1)",
            (
                cls.prefix + "C2",
                cls.caretaker_two_name,
                cls.prefix.lower() + "c2@example.com",
                generate_password_hash("secret123"),
            ),
        )

        cls.p_games = create_patient(cls.prefix + "P1", "Test Patient Games", None, 78, "Care One", NAMES.keys())
        cls.p_compare = create_patient(cls.prefix + "P2", "Test Patient Compare", None, 81, "Care One", NAMES.keys())
        cls.p_note = create_patient(cls.prefix + "P3", "Test Patient Note", None, 76, "Care One", NAMES.keys())
        cls.p_lang = create_patient(cls.prefix + "P4", "Test Patient Language", cls.prefix.lower() + "patient@example.com", 79, "Care One", NAMES.keys())
        cls.p_pref = create_patient(cls.prefix + "P5", "Test Patient Preference", None, 82, "Care One", NAMES.keys())
        cls.p_unlink = create_patient(cls.prefix + "P6", "Test Patient Unlink", None, 74, "Care One", NAMES.keys())
        cls.p_other = create_patient(cls.prefix + "P7", "Test Patient Other", None, 85, "Care Two", NAMES.keys())

        for pid in (cls.p_games, cls.p_compare, cls.p_note, cls.p_lang, cls.p_pref, cls.p_unlink):
            run(
                "INSERT INTO caretaker_patients(caretaker_id,patient_id) VALUES(%s,%s)",
                (cls.c1, pid),
            )
        run(
            "INSERT INTO caretaker_patients(caretaker_id,patient_id) VALUES(%s,%s)",
            (cls.c2, cls.p_other),
        )

    @classmethod
    def tearDownClass(cls):
        # Cascading foreign keys remove levels, sessions, preferences, links,
        # observations, reminders and saved plans created by these tests.
        run("DELETE FROM patients WHERE patient_code LIKE %s", (cls.prefix + "%",))
        run("DELETE FROM caretakers WHERE caretaker_code LIKE %s", (cls.prefix + "%",))

    def setUp(self):
        with self.client.session_transaction() as sess:
            sess.clear()

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def login_caretaker(self, caretaker_id):
        with self.client.session_transaction() as sess:
            sess.clear()
            sess["role"] = "caretaker"
            sess["caretaker_id"] = caretaker_id

    def login_patient(self, patient_id):
        with self.client.session_transaction() as sess:
            sess.clear()
            sess["role"] = "patient"
            sess["patient_id"] = patient_id

    def post(self, url, payload=None, headers=None):
        return self.client.post(url, json=payload or {}, headers=headers)

    def assert_status(self, response, expected):
        if response.status_code != expected:
            try:
                detail = response.get_data(as_text=True)[:500]
            except UnicodeDecodeError:
                detail = repr(response.data[:200])
            self.fail(
                f"Expected {expected}, got {response.status_code} for {response.request.method} "
                f"{response.request.path}: {detail}"
            )

    # ------------------------------------------------------------------
    # Pages, static assets and public API
    # ------------------------------------------------------------------
    def test_pages_and_static_files(self):
        for path in ("/", "/patient", "/caretaker/login", "/caretaker/register", "/caretaker/verify-otp"):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assert_status(response, 200)
                self.assertIn(b"<html", response.data.lower())
        for path in ("/static/style.css", "/static/patient.js", "/static/images/objects/apple.jpg"):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assert_status(response, 200)
                response.close()

    def test_patient_page_has_dementia_friendly_navigation(self):
        html = self.client.get("/patient").get_data(as_text=True)
        for marker in ('id="langIndicator"', 'id="dash"', 'id="voiceControls"', 'aria-live'):
            self.assertIn(marker, html)
        # The protected page redirects when signed out, so inspect the template
        # directly for the Back and Home controls.
        template = (ROOT / "templates" / "game.html").read_text(encoding="utf-8")
        self.assertIn('id="backDashLink"', template)
        self.assertIn('href="/patient"', template)
        self.assertIn('aria-live="polite"', template)
        self.assertIn('No time limit', template)
        self.assertNotIn("setTimeout(() => { location.href", html)  # no auto-advance in patient page

    def test_public_api_and_friendly_errors(self):
        response = self.client.get("/api/voice/status")
        self.assert_status(response, 200)
        self.assertIn("engines", response.get_json())
        response = self.client.get("/api/does-not-exist")
        self.assert_status(response, 404)
        self.assertIn("error", response.get_json())

    def test_protected_routes_require_the_right_role(self):
        response = self.client.get("/caretaker")
        self.assert_status(response, 302)
        self.assertIn("/caretaker/login", response.headers["Location"])
        response = self.client.get("/play/sequence")
        self.assert_status(response, 302)
        self.assertIn("/patient", response.headers["Location"])
        self.assert_status(self.client.get("/api/patients"), 401)
        self.assert_status(self.client.get("/api/patient/context"), 401)
        self.assert_status(self.client.get("/api/progress/1"), 401)

    def test_cross_site_state_change_is_rejected(self):
        response = self.post(
            "/api/patient/login",
            {"patient_code": self.prefix + "P1"},
            headers={"Origin": "https://evil.example"},
        )
        self.assert_status(response, 403)
        self.assertIn("origin", response.get_json()["error"].lower())

    # ------------------------------------------------------------------
    # Patient login, language persistence and validation
    # ------------------------------------------------------------------
    def test_patient_login_and_language_persistence(self):
        self.assert_status(self.post("/api/patient/login", {}), 404)
        self.assert_status(self.post("/api/patient/login", {"patient_code": "NO-SUCH-PATIENT"}), 404)

        with patch("app.send_patient_otp") as send_otp, patch("app.secrets.randbelow", return_value=123456):
            response = self.post("/api/patient/login", {"patient_code": self.prefix + "P4"})
            self.assert_status(response, 200)
            self.assertTrue(response.get_json()["otp_required"])
            self.assertEqual(response.get_json()["masked_email"], self.prefix.lower()[:1] + "***@example.com")
            send_otp.assert_called_once()
            self.assert_status(self.client.get("/api/patient/preferences"), 401)
            response = self.post("/api/patient/verify-otp", {"otp": "123456"})
        self.assert_status(response, 200)
        body = response.get_json()
        self.assertEqual(body["patient_code"], self.prefix + "P4")
        self.assertTrue(body["needs_language_selection"])
        self.assertIn("preferences", body)

        response = self.client.get("/api/patient/preferences")
        self.assert_status(response, 200)
        prefs = response.get_json()
        self.assertEqual(len(prefs["languages"]), 6)
        self.assertIn("kn", prefs["translations"])

        self.assert_status(
            self.client.put("/api/patient/preferences", json={"preferred_language": "xx"}), 400
        )
        self.assert_status(
            self.client.put("/api/patient/preferences", json={"repetition_interval": "not-a-number"}), 400
        )

        response = self.client.put(
            "/api/patient/preferences",
            json={
                "preferred_language": "kn",
                "voice_enabled": True,
                "auto_repeat_enabled": False,
                "repetition_interval": 45,
                "speech_speed": 9,
                "speech_volume": 0,
            },
        )
        self.assert_status(response, 200)
        saved = response.get_json()["preferences"]
        self.assertEqual(saved["preferred_language"], "kn")
        self.assertEqual(saved["repetition_interval"], 45)
        self.assertEqual(saved["speech_speed"], 1.5)
        self.assertEqual(saved["speech_volume"], 0.1)
        self.assertFalse(saved["auto_repeat_enabled"])

        self.assert_status(self.post("/api/patient/logout"), 200)
        self.assert_status(self.client.get("/api/patient/preferences"), 401)

        with patch("app.send_patient_otp"), patch("app.secrets.randbelow", return_value=123456):
            response = self.post("/api/patient/login", {"patient_code": self.prefix + "P4"})
            self.assert_status(response, 200)
            response = self.post("/api/patient/verify-otp", {"otp": "123456"})
        self.assert_status(response, 200)
        body = response.get_json()
        self.assertFalse(body["needs_language_selection"])
        self.assertEqual(body["preferences"]["preferred_language"], "kn")

    # ------------------------------------------------------------------
    # Games and adaptive agents
    # ------------------------------------------------------------------
    def _start_and_submit(self, key, correct=None, completed=True):
        started = self.post("/api/game/start", {"game_key": key})
        self.assert_status(started, 200)
        data = started.get_json()
        if key == "sequence":
            total = len(data["sequence"])
        elif key == "missing_object":
            total = 1
        elif key == "association":
            total = len(data["left"])
        else:
            total = len(data["targets"])
        score = total if correct is None else max(0, min(total, correct))
        submitted = self.post(
            "/api/game/submit",
            {
                "game_key": key,
                "total_questions": total,
                "correct_answers": score,
                "reaction_time": 12.5,
                "attempts": total,
                "hints_used": 0,
                "completed": completed,
            },
        )
        self.assert_status(submitted, 200)
        return data, submitted.get_json()

    def test_game_flow_all_activities_and_levels(self):
        self.login_patient(self.p_games)

        games = self.client.get("/api/games")
        self.assert_status(games, 200)
        self.assertEqual({row["game_key"] for row in games.get_json()}, set(NAMES))

        for level in ("Easy", "Medium", "Hard"):
            run(
                "UPDATE patient_game_levels SET current_level=%s WHERE patient_id=%s",
                (level, self.p_games),
            )
            for key in NAMES:
                with self.subTest(level=level, activity=key):
                    response = self.post("/api/game/start", {"game_key": key})
                    self.assert_status(response, 200)
                    data = response.get_json()
                    self.assertEqual(data["type"], key)
                    self.assertEqual(data["level"], level)
                    if key == "sequence":
                        self.assertEqual(len(data["sequence"]), len(data["display"]))
                    elif key == "missing_object":
                        self.assertEqual(len(data["items"]) + 1, len(data["choices"]))
                    elif key == "association":
                        self.assertEqual(len(data["left"]), len(data["right"]))
                    else:
                        self.assertTrue(data["targets"])
                        self.assertTrue(data["descriptions"])

        run("UPDATE patient_game_levels SET current_level='Easy' WHERE patient_id=%s", (self.p_games,))
        for key in NAMES:
            with self.subTest(activity=key):
                data, result = self._start_and_submit(key, correct=None)
                self.assertEqual(result["accuracy"], 100.0)
                self.assertEqual(result["previous_level"], "Easy")
                self.assertIn(result["next_level"], ("Easy", "Medium", "Hard"))
                self.assertIn(result["decision"], ("Increase", "Maintain", "Decrease"))
                self.assertTrue(result["reason"])

        self.assert_status(self.post("/api/game/start", {"game_key": "unknown"}), 400)
        self.assert_status(
            self.post("/api/game/submit", {"game_key": "unknown", "total_questions": 1}), 400
        )
        count = one(
            "SELECT COUNT(*) AS n FROM game_sessions WHERE patient_id=%s", (self.p_games,)
        )["n"]
        self.assertGreaterEqual(count, 4)

    def test_patient_context_and_optional_voice(self):
        self.login_patient(self.p_games)
        response = self.client.get("/api/patient/context")
        self.assert_status(response, 200)
        context = response.get_json()
        self.assertIn(self.caretaker_one_name, context["caretakers"])
        self.assertIsNone(context["latest_note"])

        response = self.client.get("/api/voice/patient-status")
        self.assert_status(response, 200)
        self.assertFalse(response.get_json()["available"])

        self.assert_status(self.post("/api/voice/speak", {"text": "Hello", "language": "en"}), 404)
        self.assert_status(self.post("/api/patient/tts", {"text": "", "language": "en"}), 400)
        self.assert_status(self.post("/api/patient/tts", {"text": "Hello", "language": "xx"}), 400)

    # ------------------------------------------------------------------
    # Caretaker account, observations, reminders and preferences
    # ------------------------------------------------------------------
    def test_caretaker_account_and_patient_list(self):
        self.login_caretaker(self.c1)
        response = self.client.get("/api/caretaker/me")
        self.assert_status(response, 200)
        self.assertEqual(response.get_json()["full_name"], self.caretaker_one_name)

        response = self.client.get("/api/patients")
        self.assert_status(response, 200)
        codes = {row["patient_code"] for row in response.get_json()}
        for pid_code in ("P1", "P2", "P3", "P4", "P5", "P6"):
            self.assertIn(self.prefix + pid_code, codes)
        self.assertNotIn(self.prefix + "P7", codes)

        self.assert_status(self.client.get("/api/voice/profile"), 200)
        self.assert_status(self.client.delete("/api/voice/profile/no-such-profile"), 404)

    def test_observations_and_patient_context(self):
        note = "Test note: enjoyed looking at family photographs today."
        self.login_caretaker(self.c1)
        response = self.post(
            f"/api/patients/{self.p_note}/observations",
            {
                "mood": "happy",
                "preferred_activities": "music, short walks",
                "hobbies": "gardening and old songs",
                "communication_preferences": "short sentences, speak slowly",
                "notes": note,
            },
        )
        self.assert_status(response, 201)
        self.assertTrue(response.get_json()["id"])

        response = self.client.get(f"/api/patients/{self.p_note}/observations")
        self.assert_status(response, 200)
        self.assertTrue(any(row["notes"] == note for row in response.get_json()))

        self.assert_status(
            self.post(f"/api/patients/{self.p_note}/observations", {"mood": "invalid"}), 400
        )
        self.assert_status(
            self.post(f"/api/patients/{self.p_other}/observations", {"notes": "not allowed"}), 404
        )
        self.assert_status(self.client.get(f"/api/patients/{self.p_other}/observations"), 404)

        self.login_patient(self.p_note)
        context = self.client.get("/api/patient/context")
        self.assert_status(context, 200)
        body = context.get_json()
        self.assertEqual(body["latest_note"], note)
        self.assertIn(self.caretaker_one_name, body["caretakers"])

    def test_reminders(self):
        self.login_caretaker(self.c1)
        response = self.post(
            f"/api/patients/{self.p_note}/reminders",
            {"reminder_time": "09:30", "days_of_week": ["1", "2", "3"], "message": "Try a short activity after tea."},
        )
        self.assert_status(response, 201)
        reminder_id = response.get_json()["id"]

        response = self.client.get(f"/api/patients/{self.p_note}/reminders")
        self.assert_status(response, 200)
        rows = response.get_json()
        saved = [row for row in rows if row["id"] == reminder_id]
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0]["reminder_time"], "09:30")
        self.assertEqual(saved[0]["days_of_week"], "1,2,3")

        self.assert_status(
            self.post(
                f"/api/patients/{self.p_note}/reminders",
                {"reminder_time": "25:00", "days_of_week": "1"},
            ),
            400,
        )
        self.assert_status(
            self.post(
                f"/api/patients/{self.p_note}/reminders",
                {"reminder_time": "10:00", "days_of_week": "9"},
            ),
            400,
        )
        self.assert_status(
            self.post(
                f"/api/patients/{self.p_other}/reminders",
                {"reminder_time": "10:00", "days_of_week": "1"},
            ),
            404,
        )

        self.assert_status(
            self.client.delete(f"/api/patients/{self.p_note}/reminders/{reminder_id}"), 200
        )
        response = self.client.get(f"/api/patients/{self.p_note}/reminders")
        self.assertFalse(any(row["id"] == reminder_id for row in response.get_json()))

    def test_caretaker_can_update_patient_preferences(self):
        self.login_caretaker(self.c1)
        response = self.client.get(f"/api/patients/{self.p_pref}/preferences")
        self.assert_status(response, 200)
        self.assertEqual(len(response.get_json()["languages"]), 6)

        response = self.client.put(
            f"/api/patients/{self.p_pref}/preferences",
            json={
                "preferred_language": "ta",
                "voice_enabled": False,
                "auto_repeat_enabled": False,
                "repetition_interval": 60,
                "speech_speed": 1.2,
                "speech_volume": 0.8,
            },
        )
        self.assert_status(response, 200)
        saved = response.get_json()["preferences"]
        self.assertEqual(saved["preferred_language"], "ta")
        self.assertFalse(saved["voice_enabled"])
        self.assertEqual(saved["repetition_interval"], 60)

        self.assert_status(
            self.client.put(
                f"/api/patients/{self.p_pref}/preferences",
                json={"preferred_language": "xx"},
            ),
            400,
        )
        self.assert_status(
            self.client.put(
                f"/api/patients/{self.p_pref}/preferences",
                json={"repetition_interval": "not-a-number"},
            ),
            400,
        )

        self.login_patient(self.p_pref)
        response = self.client.get("/api/patient/preferences")
        self.assert_status(response, 200)
        self.assertEqual(response.get_json()["preferences"]["preferred_language"], "ta")

    # ------------------------------------------------------------------
    # Communication Agent
    # ------------------------------------------------------------------
    def test_communication_plan_all_languages_and_save(self):
        self.login_caretaker(self.c1)
        payload = {
            "hobbies": "music, cooking, family, gardening",
            "mood": "sad",
            "behavior": "confused",
            "recent_events": "a family visit",
            "communication_preferences": "short sentences, speak slowly",
        }
        for language in ("en", "hi", "kn", "ml", "ta", "te"):
            with self.subTest(language=language):
                response = self.post(
                    f"/api/patients/{self.p_note}/communication-plan",
                    {**payload, "language": language, "save": language == "en"},
                )
                self.assert_status(response, 200)
                plan = response.get_json()
                self.assertEqual(plan["language"], language)
                self.assertTrue(plan["tone"])
                self.assertTrue(plan["key_topics"])
                self.assertTrue(plan["message_templates"])
                self.assertTrue(plan["communication_strategy"])
                self.assertTrue(plan["avoid"])
                self.assertTrue(plan["confusion_support"])
                self.assertTrue(plan["agitation_support"])
                if language == "en":
                    self.assertIn("not a medical diagnosis", plan["disclaimer"].lower())

        response = self.post(
            f"/api/patients/{self.p_note}/communication-plan",
            {**payload, "language": "xx"},
        )
        self.assert_status(response, 200)
        self.assertEqual(response.get_json()["language"], "en")

        response = self.client.get(f"/api/patients/{self.p_note}/communication-plans")
        self.assert_status(response, 200)
        rows = response.get_json()
        self.assertGreaterEqual(len(rows), 1)
        self.assertTrue(any(row["language"] == "en" and row["plan"].get("tone") for row in rows))

        self.assert_status(
            self.post(f"/api/patients/{self.p_other}/communication-plan", payload), 404
        )
        self.assert_status(self.post("/api/patients/99999999/communication-plan", payload), 404)

    # ------------------------------------------------------------------
    # Reports, comparison and authorization
    # ------------------------------------------------------------------
    def test_progress_and_comparison(self):
        self.login_patient(self.p_games)
        for _ in range(3):
            self._start_and_submit("sequence", correct=None)
        self.login_patient(self.p_compare)
        self._start_and_submit("association", correct=None)

        self.login_caretaker(self.c1)
        response = self.client.get(f"/api/progress/{self.p_games}")
        self.assert_status(response, 200)
        report = response.get_json()
        self.assertEqual(report["patient"]["id"], self.p_games)
        self.assertEqual(len(report["games"]), 4)
        self.assertGreaterEqual(len(report["sessions"]), 3)
        self.assertGreaterEqual(len(report["decisions"]), 3)

        response = self.post(
            "/api/progress/compare", {"patient_ids": [self.p_games, self.p_compare]}
        )
        self.assert_status(response, 200)
        rows = response.get_json()
        self.assertEqual(len(rows), 2)
        self.assertEqual({row["id"] for row in rows}, {self.p_games, self.p_compare})
        self.assertTrue(all(row["sessions"] >= 1 for row in rows))

        self.assert_status(self.post("/api/progress/compare", {"patient_ids": [self.p_games]}), 400)
        self.assert_status(
            self.post("/api/progress/compare", {"patient_ids": [self.p_games, self.p_other]}), 403
        )
        self.assert_status(
            self.post("/api/progress/compare", {"patient_ids": ["bad", "values"]}), 400
        )

    def test_other_caretaker_cannot_access_patients(self):
        self.login_caretaker(self.c2)
        response = self.client.get("/api/patients")
        self.assert_status(response, 200)
        codes = {row["patient_code"] for row in response.get_json()}
        self.assertEqual(codes, {self.prefix + "P7"})

        self.assert_status(self.client.get(f"/api/progress/{self.p_games}"), 403)
        self.assert_status(self.client.get(f"/api/patients/{self.p_games}/observations"), 404)
        self.assert_status(self.client.get(f"/api/patients/{self.p_games}/reminders"), 404)
        self.assert_status(self.client.get(f"/api/patients/{self.p_games}/preferences"), 404)
        self.assert_status(
            self.client.get(f"/api/patients/{self.p_games}/communication-plans"), 404
        )
        self.assert_status(
            self.post(f"/api/patients/{self.p_games}/communication-plan", {"language": "en"}), 404
        )
        self.assert_status(self.client.delete(f"/api/patients/{self.p_games}/link"), 404)

    def test_unlink_and_relink_patient(self):
        self.login_caretaker(self.c1)
        self.assert_status(self.client.delete(f"/api/patients/{self.p_unlink}/link"), 200)
        codes = {
            row["patient_code"] for row in self.client.get("/api/patients").get_json()
        }
        self.assertNotIn(self.prefix + "P6", codes)

        response = self.post(
            "/api/patients/link", {"patient_code": self.prefix + "P6"}
        )
        self.assert_status(response, 200)
        codes = {
            row["patient_code"] for row in self.client.get("/api/patients").get_json()
        }
        self.assertIn(self.prefix + "P6", codes)
        self.assert_status(self.client.delete(f"/api/patients/{self.p_other}/link"), 404)

    def test_add_patient_validation(self):
        self.login_caretaker(self.c1)
        self.assert_status(self.post("/api/patients", {}), 400)
        self.assert_status(
            self.post("/api/patients", {"patient_code": self.prefix + "PX", "full_name": "X", "age": 200}),
            400,
        )
        self.assert_status(
            self.post("/api/patients", {"patient_code": self.prefix + "PX", "full_name": "X", "email": "bad-email"}),
            400,
        )
        self.assert_status(
            self.post("/api/patients", {"patient_code": self.prefix + "P1", "full_name": "Duplicate"}),
            409,
        )
        response = self.post(
            "/api/patients",
            {
                "patient_code": self.prefix + "PNEW",
                "full_name": "Test Patient New",
                "email": self.prefix.lower() + "new@example.com",
                "age": 75,
                "caregiver_name": "Care One",
            },
        )
        self.assert_status(response, 201)
        self.assertEqual(response.get_json()["patient_code"], self.prefix + "PNEW")
        codes = {
            row["patient_code"] for row in self.client.get("/api/patients").get_json()
        }
        self.assertIn(self.prefix + "PNEW", codes)

    # ------------------------------------------------------------------
    # Registration, OTP and login validation
    # ------------------------------------------------------------------
    def test_caretaker_registration_validation_and_otp_cleanup(self):
        valid = {
            "full_name": "New Test Caretaker",
            "caretaker_code": self.prefix + "NEW",
            "email": self.prefix.lower() + "new-caretaker@example.com",
            "password": "secret123",
            "confirm_password": "secret123",
        }
        self.assert_status(self.post("/api/caretaker/register", {**valid, "full_name": "X"}), 400)
        self.assert_status(self.post("/api/caretaker/register", {**valid, "caretaker_code": "bad code!"}), 400)
        self.assert_status(self.post("/api/caretaker/register", {**valid, "email": "bad"}), 400)
        self.assert_status(self.post("/api/caretaker/register", {**valid, "password": "123"}), 400)
        self.assert_status(
            self.post("/api/caretaker/register", {**valid, "confirm_password": "different"}), 400
        )
        self.assert_status(
            self.post("/api/caretaker/register", {**valid, "caretaker_code": self.prefix + "C1"}), 409
        )
        self.assert_status(
            self.post(
                "/api/caretaker/register",
                {**valid, "caretaker_code": self.prefix + "NEW2", "email": self.prefix.lower() + "c1@example.com"},
            ),
            409,
        )

        # SMTP is deliberately disabled in the test environment.  A valid
        # registration must fail cleanly and remove the unverified account.
        with self.assertLogs("app", level="ERROR"):
            response = self.post("/api/caretaker/register", valid)
        self.assert_status(response, 503)
        self.assertIn("Could not send verification OTP", response.get_json()["error"])
        self.assertIsNone(
            one("SELECT id FROM caretakers WHERE caretaker_code=%s", (self.prefix + "NEW",))
        )

    def test_otp_and_login_validation(self):
        self.assert_status(self.post("/api/caretaker/verify-otp", {"otp": "123456"}), 400)
        self.assert_status(self.post("/api/caretaker/resend-otp"), 400)
        self.assert_status(
            self.post(
                "/api/caretaker/login",
                {"caretaker_code": "NO-SUCH", "email": "nobody@example.com"},
            ),
            401,
        )
        self.assert_status(
            self.post(
                "/api/caretaker/login",
                {"caretaker_code": self.prefix + "C1", "email": "wrong@example.com"},
            ),
            401,
        )
        # Correct credentials reach the SMTP step, which is disabled here.
        with self.assertLogs("app", level="ERROR"):
            response = self.post(
                "/api/caretaker/login",
                {"caretaker_code": self.prefix + "C1", "email": self.prefix.lower() + "c1@example.com"},
            )
        self.assert_status(response, 503)
        self.assertIn("Could not send email OTP", response.get_json()["error"])


if __name__ == "__main__":
    unittest.main()
