"""Offline content, translation, activity and static-asset checks.

These tests do not need a database or a network connection.  They verify that
the local dictionaries are complete, every activity level can be generated and
the optional local image pack is present.
"""

import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import translations  # noqa: E402  (applies translations_v2 overlay)
from communication_i18n import COMMUNICATION_I18N, language_pack  # noqa: E402
from activity_i18n import ACTIVITY_I18N, localize_activity  # noqa: E402
from games import MEMORIES, OBJECTS, PAIRS, ROUTINES, make  # noqa: E402
from agents import AGENTS  # noqa: E402
from agents.communication import CommunicationAgent  # noqa: E402
from engines import engine_status  # noqa: E402

SUPPORTED = [item["code"] for item in translations.SUPPORTED_LANGUAGES]
ACTIVITY_KEYS = ["sequence", "missing_object", "association", "recognition"]
LEVELS = ["Easy", "Medium", "Hard"]


class TestTranslations(unittest.TestCase):
    def test_supported_language_metadata(self):
        self.assertEqual(SUPPORTED, ["en", "kn", "hi", "ml", "ta", "te"])
        for item in translations.SUPPORTED_LANGUAGES:
            for field in ("code", "name", "native", "bcp47"):
                self.assertTrue(item.get(field), f"{item.get('code')} missing {field}")
            self.assertIn(item["code"], translations.VALID_LANGUAGE_CODES)

    def test_translation_keys_match_english(self):
        english = translations.TRANSLATIONS["en"]
        for code in SUPPORTED:
            pack = translations.TRANSLATIONS[code]
            self.assertEqual(set(pack), set(english), f"{code}: top-level keys differ")
            for game_key in ACTIVITY_KEYS:
                self.assertEqual(
                    set(pack["games"][game_key]),
                    set(english["games"][game_key]),
                    f"{code}/{game_key}: activity keys differ",
                )
            self.assertEqual(set(pack["voice"]), set(english["voice"]), f"{code}: voice keys differ")

    def test_required_patient_controls_are_translated(self):
        required = {
            "start_activity", "listen_instructions", "listen_again_short", "stop_audio",
            "mute_audio", "unmute_audio", "pause_activity", "resume_activity",
            "finish_activity", "back_to_activities", "home_screen", "choose_lang_title",
            "welcome_back", "caretaker_help", "progress_saved", "no_timer",
        }
        for code in SUPPORTED:
            pack = translations.TRANSLATIONS[code]
            missing = sorted(key for key in required if not str(pack.get(key, "")).strip())
            self.assertFalse(missing, f"{code}: missing or empty keys {missing}")

    def test_no_language_is_only_english(self):
        # A quick honesty check: non-English packs must actually contain
        # non-ASCII text rather than an English copy.
        for code in SUPPORTED[1:]:
            text = " ".join(
                str(value) for value in translations.TRANSLATIONS[code].values() if isinstance(value, str)
            )
            self.assertTrue(any(ord(ch) > 127 for ch in text), f"{code} looks like an English copy")

    def test_communication_packs_complete(self):
        english = COMMUNICATION_I18N["en"]
        for code in SUPPORTED:
            pack = COMMUNICATION_I18N[code]
            self.assertEqual(set(pack), set(english), f"{code}: communication sections differ")
            for section, values in english.items():
                if isinstance(values, dict):
                    self.assertEqual(
                        set(pack[section]), set(values),
                        f"{code}/{section}: communication keys differ",
                    )
            merged = language_pack(code)
            for key in ("tone", "topics", "messages", "strategy", "disclaimer"):
                self.assertIn(key, merged)

    def test_communication_agent_outputs_every_language(self):
        patient = {"full_name": "Test Patient", "patient_code": "T1"}
        questions = {
            "hobbies": "music, cooking, family, gardening",
            "mood": "sad",
            "behavior": "confused",
            "recent_events": "a family visit",
            "communication_preferences": "short sentences, speak slowly",
        }
        for code in SUPPORTED:
            plan = CommunicationAgent().generate_communication_plan(patient, questions, language=code)
            self.assertEqual(plan["language"], code)
            self.assertTrue(plan["tone"])
            self.assertTrue(plan["key_topics"])
            self.assertTrue(plan["message_templates"])
            self.assertTrue(plan["communication_strategy"])
            self.assertTrue(plan["special_considerations"])
            self.assertTrue(plan["engagement_activities"])
            self.assertTrue(plan["avoid"])
            self.assertTrue(plan["confusion_support"])
            self.assertTrue(plan["agitation_support"])
            self.assertTrue(plan["disclaimer"])
            if code == "en":
                self.assertIn("not a medical diagnosis", plan["disclaimer"].lower())
            self.assertEqual(plan["patient_name"], "Test Patient")

    def test_communication_agent_handles_unknown_inputs(self):
        plan = CommunicationAgent().generate_communication_plan(
            {"full_name": "Friend"}, {"mood": "nonsense", "behavior": "nonsense"}, language="en"
        )
        self.assertEqual(plan["language"], "en")
        self.assertTrue(plan["message_templates"])


class TestActivityContentTranslations(unittest.TestCase):
    def _labels(self):
        labels = {x["label"] for x in OBJECTS + ROUTINES + MEMORIES}
        for left, right in PAIRS:
            labels.add(left["label"])
            labels.add(right["label"])
        return labels

    def test_every_item_has_a_translation(self):
        labels = self._labels()
        for code in SUPPORTED:
            with self.subTest(language=code):
                missing = sorted(labels - set(ACTIVITY_I18N[code]))
                self.assertFalse(missing, f"{code}: missing activity labels {missing}")
                for english in labels:
                    localized, clue = ACTIVITY_I18N[code][english]
                    self.assertTrue(localized.strip(), f"{code}/{english}: empty label")
                    self.assertTrue(clue.strip(), f"{code}/{english}: empty clue")

    def test_localize_activity_changes_labels_and_clues(self):
        for key in ACTIVITY_KEYS:
            for code in SUPPORTED[1:]:
                with self.subTest(activity=key, language=code):
                    data = make(key, AGENTS[key].parameters("Easy"))
                    localized = localize_activity(data, code)
                    if key == "sequence":
                        original = {x["id"]: x["label"] for x in data["display"]}
                        for item in localized["display"]:
                            self.assertNotEqual(item["label"], original[item["id"]])
                    elif key == "missing_object":
                        self.assertEqual(localized["answer_label"], ACTIVITY_I18N[code][data["answer_label"]][0])
                        self.assertEqual(localized["clue"], ACTIVITY_I18N[code][data["answer_label"]][1])
                        for item in localized["choices"]:
                            self.assertIn(item["label"], {v[0] for v in ACTIVITY_I18N[code].values()})
                    elif key == "association":
                        for item in localized["left"] + localized["right"]:
                            self.assertIn(item["label"], {v[0] for v in ACTIVITY_I18N[code].values()})
                    else:
                        for item in localized["targets"] + localized["choices"]:
                            self.assertIn(item["label"], {v[0] for v in ACTIVITY_I18N[code].values()})
                        for description, original in zip(localized["descriptions"], data["targets"]):
                            self.assertTrue(description["clue"])
                            self.assertNotEqual(description["clue"], original["clue"])

    def test_english_is_unchanged(self):
        data = make("missing_object", AGENTS["missing_object"].parameters("Easy"))
        self.assertEqual(localize_activity(data, "en"), data)


class TestActivities(unittest.TestCase):
    def test_every_activity_at_every_level(self):
        for key in ACTIVITY_KEYS:
            for level in LEVELS:
                with self.subTest(activity=key, level=level):
                    data = make(key, AGENTS[key].parameters(level))
                    self.assertEqual(data["type"], key)
                    if key == "sequence":
                        self.assertEqual(len(data["sequence"]), len(data["display"]))
                        self.assertEqual(len(data["sequence"]), AGENTS[key].parameters(level)["count"])
                        self.assertGreaterEqual(len(data["choices"]), len(data["sequence"]))
                    elif key == "missing_object":
                        params = AGENTS[key].parameters(level)
                        self.assertEqual(len(data["items"]), params["count"] - 1)
                        self.assertEqual(len(data["choices"]), params["count"])
                        self.assertIn(data["answer"], {x["id"] for x in data["choices"]})
                        self.assertTrue(data["clue"])
                    elif key == "association":
                        params = AGENTS[key].parameters(level)
                        self.assertEqual(len(data["left"]), params["count"])
                        self.assertEqual(len(data["right"]), params["count"])
                        self.assertEqual(set(data["answers"].values()), {x["id"] for x in data["left"]})
                    elif key == "recognition":
                        params = AGENTS[key].parameters(level)
                        self.assertEqual(len(data["targets"]), params["remember"])
                        self.assertEqual(len(data["choices"]), params["choices"])
                        self.assertTrue({x["id"] for x in data["targets"]} <= {x["id"] for x in data["choices"]})
                        self.assertEqual(len(data["descriptions"]), params["remember"])

    def test_agent_parameters_are_gentle(self):
        # The dementia-friendly levels keep the number of steps small.
        self.assertLessEqual(AGENTS["sequence"].parameters("Hard")["count"], 4)
        self.assertLessEqual(AGENTS["missing_object"].parameters("Hard")["count"], 5)
        self.assertLessEqual(AGENTS["association"].parameters("Hard")["count"], 4)
        self.assertLessEqual(AGENTS["recognition"].parameters("Hard")["choices"], 6)

    def test_recommendation_returns_valid_level(self):
        for key in ACTIVITY_KEYS:
            agent = AGENTS[key]
            level, decision, reason = agent.recommend("Easy", [])
            self.assertEqual(level, "Easy")
            self.assertEqual(decision, "Maintain")
            self.assertTrue(reason)
            level, decision, reason = agent.recommend(
                "Medium",
                [
                    {"accuracy": 95, "completed": True, "hints_used": 0},
                    {"accuracy": 90, "completed": True, "hints_used": 0},
                    {"accuracy": 92, "completed": True, "hints_used": 0},
                ],
            )
            self.assertIn(level, LEVELS)
            self.assertIn(decision, {"Increase", "Maintain", "Decrease"})
            self.assertTrue(reason)


class TestImages(unittest.TestCase):
    def _assert_image(self, item):
        image = item.get("image")
        self.assertTrue(image, f"{item['id']} has no image path")
        path = ROOT / image.lstrip("/")
        self.assertTrue(path.is_file(), f"missing image: {path}")

    def test_every_activity_image_exists(self):
        for item in OBJECTS + ROUTINES + MEMORIES:
            self._assert_image(item)
        for left, right in PAIRS:
            self._assert_image(left)
            self._assert_image(right)

    def test_image_pack_has_attribution(self):
        attribution = ROOT / "static" / "images" / "ATTRIBUTION.md"
        self.assertTrue(attribution.is_file())
        self.assertGreater(len(attribution.read_text(encoding="utf-8")), 200)


class TestVoiceEngines(unittest.TestCase):
    def test_engine_status_is_honest(self):
        status = engine_status()
        self.assertEqual(status["indicf5_kannada"], "not_configured")
        self.assertIn(status["xtts"], {"configured", "disabled"})
        self.assertIn(status["speech_recognition"], {"configured", "disabled"})


class TestJavaScriptSyntax(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Node.js is not installed")
    def test_javascript_files_parse(self):
        for name in ("patient.js", "game.js", "caregiver.js", "voice_guide.js"):
            with self.subTest(file=name):
                result = subprocess.run(
                    ["node", "--check", str(ROOT / "static" / name)],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
