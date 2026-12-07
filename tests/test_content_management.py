"""Offline checks for the reusable question bank and duplicate detection."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import games  # noqa: E402
import question_bank as bank  # noqa: E402


GAME_KEYS = ("sequence", "missing_object", "association", "recognition")
LANGUAGES = ("en", "kn", "hi", "ml", "ta", "te")


class TestQuestionBank(unittest.TestCase):
    def test_ids_unique_and_metadata_complete(self):
        self.assertEqual(len({q["question_id"] for q in bank.QUESTIONS}), len(bank.QUESTIONS))
        required = ("question_id", "game_key", "category", "question_text", "question_type",
                    "item_ids", "answer_options", "correct_answer", "hint", "difficulty",
                    "cognitive_skill", "pattern_id", "image_ref")
        for q in bank.QUESTIONS:
            with self.subTest(question=q["question_id"]):
                for key in required:
                    self.assertIn(key, q)
                    self.assertNotEqual(q[key], "", f"empty {key}")
                self.assertIn(q["game_key"], GAME_KEYS)
                self.assertTrue(q["item_ids"])
                self.assertIn(q["correct_answer"], q["answer_options"])

    def test_every_game_has_multiple_distinct_patterns(self):
        for key in GAME_KEYS:
            qs = bank.for_game(key)
            patterns = {q["pattern_id"] for q in qs}
            types = {q["question_type"] for q in qs}
            self.assertGreaterEqual(len(patterns), 2, f"{key} has only one task pattern")
            self.assertGreaterEqual(len(types), 2, f"{key} patterns are only reworded copies")

    def test_exact_duplicate_detection(self):
        by_text = {}
        by_content = {}
        for q in bank.QUESTIONS:
            with self.subTest(question=q["question_id"]):
                self.assertNotIn(q["question_text"], by_text,
                                 "question text duplicated in the bank")
                by_text[q["question_text"]] = q["question_id"]
                # Same image + same task pattern + same underlying content is an
                # exact duplicate, even if the answer direction differs.
                key = (q["game_key"], q["pattern_id"], tuple(sorted(q["item_ids"])))
                self.assertNotIn(key, by_content,
                                 "same image and question content duplicated")
                by_content[key] = q["question_id"]

    def test_fingerprint_is_stable_and_separates_different_tasks(self):
        for q in bank.QUESTIONS:
            self.assertEqual(bank.fingerprint(q), bank.fingerprint(dict(q)))
        first = bank.for_game("sequence")[0]
        same_items_other_pattern = next(
            q for q in bank.for_game("sequence")
            if q["item_ids"] == first["item_ids"] and q["pattern_id"] != first["pattern_id"]
        )
        self.assertNotEqual(bank.fingerprint(first), bank.fingerprint(same_items_other_pattern))

    def test_pattern_prompts_are_translated(self):
        for pattern in bank.PATTERN_PROMPTS:
            for code in LANGUAGES:
                with self.subTest(pattern=pattern, language=code):
                    self.assertTrue(bank.prompt(pattern, code).strip())

    def test_content_is_defined_once(self):
        # Bank content must come from the game pools, not a second hardcoded list.
        known = {x["id"] for pool in (games.OBJECTS, games.ROUTINES, games.MEMORIES)
                 for x in pool}
        known |= {x["id"] for pair in games.PAIRS for x in pair}
        for q in bank.QUESTIONS:
            for item_id in q["item_ids"]:
                self.assertIn(item_id, known)
                self.assertIs(games.resolve(item_id), games.resolve(item_id))

    def test_legacy_and_bank_payloads_are_valid(self):
        for key in GAME_KEYS:
            legacy = games.make(key, {"count": 2, "remember": 2, "choices": 3, "delay": 1000})
            self.assertEqual(legacy["type"], key)
            for q in bank.for_game(key):
                p = games.make_from_question(q, {"count": 2, "remember": 2, "choices": 3, "delay": 1000})
                self.assertEqual(p["type"], key)
                self.assertEqual(p["pattern"], q["pattern_id"])
                self.assertTrue(p["prompt"])
                if key == "sequence":
                    self.assertEqual(len(p["sequence"]), len(p["display"]))
                elif key == "missing_object":
                    self.assertEqual(len(p["items"]) + 1, len(p["choices"]))
                    self.assertIn(q["correct_answer"], [x["id"] for x in p["choices"]])
                elif key == "association":
                    self.assertEqual(len(p["left"]), len(p["right"]))
                    for right in p["right"]:
                        self.assertIn(right["id"], p["answers"])
                else:
                    self.assertTrue(p["targets"] and p["descriptions"])


if __name__ == "__main__":
    unittest.main()
