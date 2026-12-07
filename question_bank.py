"""Reusable, deterministic question bank for the cognitive activities.

The content itself comes from :mod:`games` (the single source of truth for
items, routines, memories and pairs).  This module only adds a stable question
identity, a cognitive pattern and metadata so the shared game manager can track
repetition.  Nothing is defined twice and no Flask route contains questions.
"""

import hashlib
from typing import Dict, List

import games

LANGUAGES = ("en", "kn", "hi", "ml", "ta", "te")

# Local dictionaries for the instruction that accompanies each cognitive
# pattern.  These are genuinely different tasks, not reworded copies.
PATTERN_PROMPTS: Dict[str, Dict[str, str]] = {
    "sequence.order_recall": {
        "en": "Remember the order of these pictures. Then tap them in the same order.",
        "kn": "ಈ ಚಿತ್ರಗಳ ಕ್ರಮವನ್ನು ನೆನಪಿಡಿ. ನಂತರ ಅದೇ ಕ್ರಮದಲ್ಲಿ ಒತ್ತಿರಿ.",
        "hi": "इन चित्रों का क्रम याद रखें। फिर उसी क्रम में दबाएँ।",
        "ml": "ഈ ചിത്രങ്ങളുടെ ക്രമം ഓർമ്മിക്കുക. പിന്നെ അതേ ക്രമത്തിൽ തൊടുക.",
        "ta": "இந்தப் படங்களின் வரிசையை நினைவில் கொள்ளுங்கள். பின்னர் அதே வரிசையில் தொடுங்கள்.",
        "te": "ఈ చిత్రాల క్రమాన్ని గుర్తుంచుకోండి. తరువాత అదే క్రమంలో నొక్కండి.",
    },
    "sequence.routine_order": {
        "en": "These are daily activities. Put them in the order they usually happen.",
        "kn": "ಇವು ದಿನನಿತ್ಯದ ಚಟುವಟಿಕೆಗಳು. ಅವು ಸಾಮಾನ್ಯವಾಗಿ ನಡೆಯುವ ಕ್ರಮದಲ್ಲಿ ಇರಿಸಿ.",
        "hi": "ये रोज़ की गतिविधियाँ हैं। इन्हें उस क्रम में रखें जिसमें ये आमतौर पर होती हैं।",
        "ml": "ഇവ ദൈനംദിന പ്രവർത്തനങ്ങളാണ്. സാധാരണയായി നടക്കുന്ന ക്രമത്തിൽ ക്രമീകരിക്കുക.",
        "ta": "இவை தினசரி செயல்பாடுகள். அவை வழக்கமாக நடக்கும் வரிசையில் அமைக்கவும்.",
        "te": "ఇవి రోజువారీ కార్యకలాపాలు. ఇవి సాధారణంగా జరిగే క్రమంలో అమర్చండి.",
    },
    "missing_object.identify_missing": {
        "en": "Look at these objects. Which one is missing from the group?",
        "kn": "ಈ ವಸ್ತುಗಳನ್ನು ನೋಡಿ. ಗುಂಪಿನಿಂದ ಯಾವುದು ಕಾಣೆಯಾಗಿದೆ?",
        "hi": "इन वस्तुओं को देखें। समूह से कौन-सी वस्तु गायब है?",
        "ml": "ഈ വസ്തുക്കൾ നോക്കുക. ഗ്രൂപ്പിൽ നിന്ന് ഏതാണ് കാണാതായത്?",
        "ta": "இந்தப் பொருட்களைப் பாருங்கள். குழுவிலிருந்து எது காணாமல் போனது?",
        "te": "ఈ వస్తువులను చూడండి. ఈ గుంపు నుంచి ఏది తప్పిపోయింది?",
    },
    "missing_object.find_by_clue": {
        "en": "Read the clue. Which object does it describe?",
        "kn": "ಸುಳಿವನ್ನು ಓದಿ. ಇದು ಯಾವ ವಸ್ತುವನ್ನು ವಿವರಿಸುತ್ತದೆ?",
        "hi": "संकेत पढ़ें। यह किस वस्तु का वर्णन करता है?",
        "ml": "സൂചന വായിക്കുക. ഏത് വസ്തുവിനെക്കുറിച്ചാണ് ഇത്?",
        "ta": "குறிப்பைப் படிக்கவும். இது எந்தப் பொருளை விவரிக்கிறது?",
        "te": "సంకేతాన్ని చదవండి. ఇది ఏ వస్తువును వివరిస్తుంది?",
    },
    "association.match_pair": {
        "en": "Find the picture that belongs with this one.",
        "kn": "ಇದರ ಜೊತೆ ಸೇರುವ ಚಿತ್ರವನ್ನು ಕಂಡುಹಿಡಿಯಿರಿ.",
        "hi": "इसके साथ जुड़ने वाला चित्र खोजें।",
        "ml": "ഇതിനൊപ്പം ചേരുന്ന ചിത്രം കണ്ടെത്തുക.",
        "ta": "இதனுடன் பொருந்தும் படத்தைக் கண்டுபிடிக்கவும்.",
        "te": "దీనితో జతపడే చిత్రాన్ని కనుక్కోండి.",
    },
    "association.match_reversed": {
        "en": "This picture is shown first. Choose the picture that goes with it.",
        "kn": "ಈ ಚಿತ್ರ ಮೊದಲು ತೋರಿಸಲಾಗಿದೆ. ಇದಕ್ಕೆ ಸರಿಯಾದ ಜೊತೆಯನ್ನು ಆಯ್ಕೆಮಾಡಿ.",
        "hi": "यह चित्र पहले दिखाया गया है। इसके साथ जाने वाला चित्र चुनें।",
        "ml": "ഈ ചിത്രം ആദ്യം കാണിച്ചു. ഇതിനൊപ്പം പോകുന്ന ചിത്രം തിരഞ്ഞെടുക്കുക.",
        "ta": "இந்தப் படம் முதலில் காட்டப்பட்டது. இதனுடன் செல்லும் படத்தைத் தேர்ந்தெடுக்கவும்.",
        "te": "ఈ చిత్రం ముందుగా చూపబడింది. దీనికి సరిపోయే చిత్రాన్ని ఎంచుకోండి.",
    },
    "recognition.recall_seen": {
        "en": "Remember these pictures. Then select the ones you saw.",
        "kn": "ಈ ಚಿತ್ರಗಳನ್ನು ನೆನಪಿಡಿ. ನಂತರ ನೀವು ನೋಡಿದವುಗಳನ್ನು ಆಯ್ಕೆಮಾಡಿ.",
        "hi": "इन चित्रों को याद रखें। फिर वे चित्र चुनें जो आपने देखे थे।",
        "ml": "ഈ ചിത്രങ്ങൾ ഓർമ്മിക്കുക. പിന്നെ നിങ്ങൾ കണ്ടവ തിരഞ്ഞെടുക്കുക.",
        "ta": "இந்தப் படங்களை நினைவில் கொள்ளுங்கள். பின்னர் நீங்கள் கண்டவற்றைத் தேர்ந்தெடுக்கவும்.",
        "te": "ఈ చిత్రాలను గుర్తుంచుకోండి. తరువాత మీరు చూసిన వాటిని ఎంచుకోండి.",
    },
    "recognition.recall_by_description": {
        "en": "Listen to each description and choose the matching picture.",
        "kn": "ಪ್ರತಿ ವಿವರಣೆಯನ್ನು ಕೇಳಿ, ಸರಿಯಾದ ಚಿತ್ರವನ್ನು ಆಯ್ಕೆಮಾಡಿ.",
        "hi": "हर विवरण सुनें और मेल खाने वाला चित्र चुनें।",
        "ml": "ഓരോ വിവരണവും കേട്ട് അതിന് സരിയായ ചിത്രം തിരഞ്ഞെടുക്കുക.",
        "ta": "ஒவ்வொரு விவரிப்பையும் கேட்டு, பொருந்தும் படத்தைத் தேர்ந்தெடுக்கவும்.",
        "te": "ప్రతి వివరణను విని, సరిపోయే చిత్రాన్ని ఎంచుకోండి.",
    },
}


def prompt(pattern_id: str, language: str) -> str:
    pack = PATTERN_PROMPTS.get(pattern_id, {})
    return pack.get((language or "en").lower()) or pack.get("en") or ""


def _qid(*parts):
    raw = "|".join(str(p) for p in parts).encode("utf-8")
    return hashlib.sha1(raw).hexdigest()[:12]


def difficulty_for(game_key: str, item_count: int) -> str:
    n = item_count // 2 if game_key == "association" else item_count
    return "Easy" if n <= 3 else ("Medium" if n == 4 else "Hard")


def _question(game_key, pattern, order, category, skill, qtype, hint, answer=None, options=None):
    ids = [x["id"] for x in order]
    labels = ", ".join(x.get("label", str(x)) for x in order)
    return {
        "question_id": f"{game_key}:{pattern}:{_qid(pattern, *ids)}",
        "game_key": game_key,
        "pattern_id": f"{game_key}.{pattern}",
        "category": category,
        "cognitive_skill": skill,
        "question_type": qtype,
        "question_text": f"{prompt(f'{game_key}.{pattern}', 'en')} [{labels}]",
        "item_ids": ids,
        "answer_options": options or ids,
        "correct_answer": answer or ids[0],
        "hint": hint,
        "image_ref": ids[0],
        "difficulty": difficulty_for(game_key, len(ids)),
    }


def _windows(items, size):
    for i in range(max(1, len(items) - size + 1)):
        yield items[i:i + size]


def build_bank() -> List[dict]:
    """Build all question instances once, from the existing game content."""
    out: List[dict] = []

    # Sequence: display-order memory and everyday semantic sequencing.
    for group in _windows(games.ROUTINES, 3):
        out.append(_question("sequence", "order_recall", group, "daily_routine",
                             "sequential_memory", "order_recall",
                             "Think about what you usually do first, next and last."))
        out.append(_question("sequence", "routine_order", group, "daily_routine",
                             "everyday_sequencing", "semantic_order",
                             "Morning comes before afternoon and evening."))

    # Missing object: memory of a group and clue-based identification.
    objects = games.OBJECTS
    for i, anchor in enumerate(objects):
        group = [objects[(i + j) % len(objects)] for j in range(4)]
        out.append(_question("missing_object", "identify_missing", group, "everyday_objects",
                             "visual_attention", "identify_missing",
                             "One object was taken away. Think about the group you saw.",
                             answer=anchor["id"], options=[x["id"] for x in group]))
        out.append(_question("missing_object", "find_by_clue", group, "everyday_objects",
                             "clue_reasoning", "find_by_clue",
                             anchor["clue"], answer=anchor["id"], options=[x["id"] for x in group]))

    # Association: forward and reversed matching directions, with the number
    # of pairs varying by level (2/3/4) so the task grows gradually.
    for size in (2, 3, 4):
        for start in range(max(1, len(games.PAIRS) - size + 1)):
            group = games.PAIRS[start:start + size]
            flat = [x for pair in group for x in pair]
            for pattern, answer, hint in (
                ("match_pair", group[0][1]["id"], "Think about how these objects are used together."),
                ("match_reversed", group[0][0]["id"], "Look at the second picture and find its partner."),
            ):
                out.append(_question("association", pattern, flat, "everyday_pairs",
                                     "association", pattern, hint,
                                     answer=answer, options=[x["id"] for x in flat]))

    # Recognition: visual recall and verbal-description matching.
    for group in _windows(games.MEMORIES, 3):
        out.append(_question("recognition", "recall_seen", group, "family_memories",
                             "visual_recognition", "recall_seen",
                             "Think about the pictures you were shown."))
        out.append(_question("recognition", "recall_by_description", group, "family_memories",
                             "verbal_to_visual", "recall_by_description",
                             "Listen to the description and look for the matching picture."))


    # Additional dementia-friendly themed rounds. These are deliberately built
    # on the four existing interaction types and existing adaptive agents:
    # no agent implementation or decision logic is changed.
    extra_themes = [
        ("sequence", "order_recall", games.ROUTINES[0:3], "Morning routine"),
        ("sequence", "routine_order", games.ROUTINES[2:5], "A gentle start to the day"),
        ("sequence", "order_recall", games.ROUTINES[4:7], "Daily moments"),
        ("sequence", "routine_order", games.ROUTINES[6:9], "Afternoon and evening"),
        ("sequence", "order_recall", [games.ROUTINES[i] for i in (9, 0, 2)], "A familiar day"),
        ("sequence", "routine_order", [games.ROUTINES[i] for i in (1, 3, 9)], "Healthy habits"),
    ]
    for pattern, style, group, category in extra_themes:
        out.append(_question(pattern, style, group, "daily_routine",
                             "everyday_sequencing", "gentle_sequence",
                             "Take your time. Think about what usually happens first, next and last."))
        out[-1]["category"] = category

    object_themes = [
        ("Kitchen objects", [0, 1, 8, 11]),
        ("Things used at home", [1, 2, 3, 9]),
        ("Things we use every day", [0, 2, 7, 9]),
        ("Food and familiar items", [0, 8, 11, 1]),
        ("Objects around the house", [3, 5, 7, 11]),
        ("Useful everyday objects", [1, 2, 4, 8]),
    ]
    for category, indices in object_themes:
        group = [games.OBJECTS[i] for i in indices]
        for style in ("identify_missing", "find_by_clue"):
            anchor = group[0] if style == "identify_missing" else group[1]
            out.append(_question("missing_object", style, group, "everyday_objects",
                                 "visual_attention" if style == "identify_missing" else "clue_reasoning",
                                 style, "Look carefully. There is no need to hurry.",
                                 answer=anchor["id"], options=[x["id"] for x in group]))
            out[-1]["category"] = category

    pair_themes = [
        ("Getting ready", [0, 2]),
        ("Reading and writing", [3, 5]),
        ("At home", [1, 4]),
        ("Useful pairs", [0, 4]),
        ("Everyday connections", [2, 5]),
        ("Things that go together", [1, 3]),
    ]
    for category, indices in pair_themes:
        group = [games.PAIRS[i] for i in indices]
        flat = [x for pair in group for x in pair]
        out.append(_question("association", "match_pair", flat, "everyday_pairs",
                             "association", "match_pair",
                             "Think about how these familiar things are used together.",
                             answer=group[0][1]["id"], options=[x["id"] for x in flat]))
        out[-1]["category"] = category

    memory_themes = [
        ("Family and togetherness", [0, 1, 7]),
        ("Celebrations and special days", [1, 2, 9]),
        ("Home and familiar places", [3, 4, 8]),
        ("Peaceful moments", [4, 5, 6]),
        ("Food and family traditions", [3, 7, 2]),
        ("Favourite places and activities", [5, 8, 9]),
    ]
    for category, indices in memory_themes:
        group = [games.MEMORIES[i] for i in indices]
        for style in ("recall_seen", "recall_by_description"):
            out.append(_question("recognition", style, group, "family_memories",
                                 "visual_recognition" if style == "recall_seen" else "verbal_to_visual",
                                 style, "Take your time. It is okay if you need a hint.",
                                 options=[x["id"] for x in group]))
            out[-1]["category"] = category

    # Keep only genuinely distinct prompts and stable IDs. Some themed sets
    # intentionally overlap the original sliding windows; those duplicates
    # are omitted rather than presented as new content.
    unique = []
    seen_ids = set()
    seen_text = set()
    seen_content = set()
    for question in out:
        content_key = (question["game_key"], question["pattern_id"],
                       tuple(sorted(question["item_ids"])))
        if (question["question_id"] in seen_ids or
                question["question_text"] in seen_text or
                content_key in seen_content):
            continue
        seen_ids.add(question["question_id"])
        seen_text.add(question["question_text"])
        seen_content.add(content_key)
        unique.append(question)
    return unique


QUESTIONS = build_bank()
BY_ID = {q["question_id"]: q for q in QUESTIONS}


def for_game(game_key: str) -> List[dict]:
    return [q for q in QUESTIONS if q["game_key"] == game_key]


def fingerprint(q: dict) -> str:
    """Local, rule-based similarity key: same items, answer and task pattern."""
    body = "|".join([
        q["pattern_id"],
        ",".join(sorted(q["item_ids"])),
        str(q["correct_answer"]),
    ])
    return hashlib.sha1(body.encode("utf-8")).hexdigest()[:16]


def categories() -> List[str]:
    return sorted({q["category"] for q in QUESTIONS})


def availability() -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for q in QUESTIONS:
        counts[q["game_key"]] = counts.get(q["game_key"], 0) + 1
    return counts
