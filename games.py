"""Local, offline-friendly cognitive activity content.

Every item has an optional local photograph path.  The browser falls back to
the emoji when an image is not present, so the application still works if the
optional image pack has not been installed.
"""

import random


def _obj(item_id, label, emoji, image, clue=""):
    return {
        "id": item_id,
        "label": label,
        "emoji": emoji,
        "image": f"/static/images/{image}" if image else None,
        "clue": clue,
    }


OBJECTS = [
    _obj("apple", "Apple", "🍎", "objects/apple.jpg", "It is a red fruit."),
    _obj("cup", "Cup", "☕", "objects/cup.jpg", "You drink from it."),
    _obj("key", "Key", "🔑", "objects/key.jpg", "It opens a lock."),
    _obj("book", "Book", "📘", "objects/book.jpg", "You read it."),
    _obj("flower", "Flower", "🌼", "objects/flower.jpg", "It grows in a garden."),
    _obj("clock", "Clock", "🕒", "objects/clock.jpg", "It shows the time."),
    _obj("ball", "Ball", "⚽", "objects/ball.jpg", "You can play with it."),
    _obj("hat", "Hat", "🧢", "objects/hat.jpg", "You wear it on your head."),
    _obj("bread", "Bread", "🍞", "objects/bread.jpg", "It is baked food."),
    _obj("phone", "Phone", "📱", "objects/phone.jpg", "You use it to call someone."),
    _obj("car", "Car", "🚗", "objects/car.jpg", "It has wheels and takes you places."),
    _obj("fish", "Fish", "🐟", "objects/fish.jpg", "It lives in water."),
]

ROUTINES = [
    _obj("wake_up", "Wake up", "🌅", "routines/wake_up.jpg", "The day begins."),
    _obj("brush_teeth", "Brush teeth", "🪥", "routines/brush_teeth.jpg", "You do this in the morning."),
    _obj("breakfast", "Breakfast", "🥣", "routines/breakfast.jpg", "The first meal of the day."),
    _obj("walk", "Morning walk", "🚶", "routines/walk.jpg", "A gentle walk outside."),
    _obj("tea", "Tea time", "🫖", "routines/tea.jpg", "A warm drink in the morning."),
    _obj("read", "Read", "📖", "routines/read.jpg", "Quiet time with a book."),
    _obj("lunch", "Lunch", "🍛", "routines/lunch.jpg", "A meal in the middle of the day."),
    _obj("rest", "Rest", "🛋️", "routines/rest.jpg", "A quiet pause."),
    _obj("dinner", "Dinner", "🍽️", "routines/dinner.jpg", "The evening meal."),
    _obj("sleep", "Sleep", "🌙", "routines/sleep.jpg", "The day ends."),
]

MEMORIES = [
    _obj("family_photo", "Family photograph", "👨‍👩‍👧", "memories/family_photo.jpg", "A family gathered together."),
    _obj("wedding", "Wedding day", "💍", "memories/wedding.jpg", "A celebration with loved ones."),
    _obj("festival", "Festival", "🪔", "memories/festival.jpg", "A happy cultural celebration."),
    _obj("kitchen", "Kitchen", "🍳", "memories/kitchen.jpg", "A familiar place for cooking."),
    _obj("garden", "Garden", "🌳", "memories/garden.jpg", "Plants and flowers at home."),
    _obj("temple", "Temple", "🛕", "memories/temple.jpg", "A peaceful place of worship."),
    _obj("music", "Music", "🎵", "memories/music.jpg", "A favourite song or instrument."),
    _obj("cooking", "Cooking together", "🥘", "memories/cooking.jpg", "Preparing a family meal."),
    _obj("childhood_home", "Childhood home", "🏠", "memories/childhood_home.jpg", "A familiar house from the past."),
    _obj("picnic", "Picnic", "🧺", "memories/picnic.jpg", "A meal outdoors with family."),
]

PAIRS = [
    (OBJECTS[1], _obj("tea", "Tea", "🫖", "pairs/tea.jpg", "It is poured into a cup.")),
    (OBJECTS[2], _obj("lock", "Lock", "🔒", "pairs/lock.jpg", "It is opened by a key.")),
    (_obj("toothbrush", "Toothbrush", "🪥", "pairs/toothbrush.jpg", "You use it to clean teeth."),
     _obj("toothpaste", "Toothpaste", "🧴", "pairs/toothpaste.jpg", "You put it on a toothbrush.")),
    (OBJECTS[3], _obj("reading", "Reading glasses", "👓", "pairs/reading.jpg", "They help you read a book.")),
    (_obj("shoe", "Shoe", "👟", "pairs/shoe.jpg", "You wear it on your foot."),
     _obj("sock", "Sock", "🧦", "pairs/sock.jpg", "You wear it inside a shoe.")),
    (_obj("pen", "Pen", "🖊️", "pairs/pen.jpg", "You write with it."),
     _obj("paper", "Paper", "📄", "pairs/paper.jpg", "You write on it.")),
]


def item(obj):
    return {
        "id": obj["id"],
        "label": obj["label"],
        "emoji": obj["emoji"],
        "image": obj.get("image"),
        "clue": obj.get("clue", ""),
    }


def make(key, p):
    if key == "sequence":
        count = p["count"]
        seq = random.sample(ROUTINES, count)
        choice_pool = list(seq)
        remaining = [x for x in ROUTINES if x not in seq]
        choice_pool += random.sample(remaining, max(0, min(len(remaining), 6 - count)))
        random.shuffle(choice_pool)
        return {
            "type": key,
            "sequence": [x["id"] for x in seq],
            "display": [item(x) for x in seq],
            "choices": [item(x) for x in choice_pool],
            "delay": p.get("delay", 1200),
        }

    if key == "missing_object":
        chosen = random.sample(OBJECTS, p["count"])
        missing = random.choice(chosen)
        return {
            "type": key,
            "items": [item(x) for x in chosen if x != missing],
            "choices": [item(x) for x in chosen],
            "answer": missing["id"],
            "answer_label": missing["label"],
            "clue": missing["clue"],
        }

    if key == "association":
        pairs = random.sample(PAIRS, p["count"])
        left = [item(x[0]) for x in pairs]
        right = [item(x[1]) for x in pairs]
        random.shuffle(right)
        return {
            "type": key,
            "left": left,
            "right": right,
            "answers": {x[1]["id"]: x[0]["id"] for x in pairs},
        }

    if key == "recognition":
        n = p["remember"]
        target = random.sample(MEMORIES, n)
        distract = random.sample([x for x in MEMORIES if x not in target], p["choices"] - n)
        choices = target + distract
        random.shuffle(choices)
        return {
            "type": key,
            "targets": [item(x) for x in target],
            "choices": [item(x) for x in choices],
            "descriptions": [{"label": x["label"], "clue": x["clue"]} for x in target],
        }

    raise ValueError(f"Unknown activity: {key}")


# The single source of truth for resolving a question bank item reference.
_BY_ID = {}
for _pool in (OBJECTS, ROUTINES, MEMORIES):
    for _x in _pool:
        _BY_ID[_x["id"]] = _x
for _left, _right in PAIRS:
    _BY_ID[_left["id"]] = _left
    _BY_ID[_right["id"]] = _right


def resolve(item_id):
    obj = _BY_ID.get(item_id)
    if obj is None:
        raise ValueError(f"Unknown activity item: {item_id}")
    return obj


def make_from_question(q, p):
    """Build a game payload from a bank question using shared item structures.

    This is the only bridge between the content bank and the interaction
    layer.  Existing :func:`make` remains untouched for backward compatibility.
    """
    ids = q["item_ids"]
    items = [resolve(x) for x in ids]
    key = q["game_key"]
    pattern = q["pattern_id"]

    if key == "sequence":
        if pattern.endswith("routine_order"):
            order = sorted(ids, key=lambda x: ROUTINE_ORDER.get(x, 99))
            shown = list(ids)
            random.shuffle(shown)
            sequence_ids = order
        else:
            sequence_ids = list(ids)
            shown = list(ids)
        pool = [x for x in ROUTINES if x["id"] not in ids]
        distractors = random.sample(pool, min(len(pool), max(0, 6 - len(ids))))
        choices = [resolve(x) for x in shown] + distractors
        random.shuffle(choices)
        return {
            "type": key,
            "pattern": pattern,
            "prompt": q["question_text"],
            "sequence": sequence_ids,
            "display": [item(resolve(x)) for x in shown],
            "choices": [item(x) for x in choices],
            "delay": p.get("delay", 1200),
        }

    if key == "missing_object":
        answer_id = q["correct_answer"]
        options = [resolve(x) for x in q["answer_options"]]
        random.shuffle(options)
        return {
            "type": key,
            "pattern": pattern,
            "prompt": q["question_text"],
            "items": [item(x) for x in options if x["id"] != answer_id],
            "choices": [item(x) for x in options],
            "answer": answer_id,
            "answer_label": resolve(answer_id)["label"],
            "clue": q["hint"],
        }

    if key == "association":
        pairs = [(items[i], items[i + 1]) for i in range(0, len(items) - 1, 2)]
        left_items, right_items, answers = [], [], {}
        for a, b in pairs:
            if pattern.endswith("match_reversed"):
                a, b = b, a
            left_items.append(item(a))
            right_items.append(item(b))
            answers[b["id"]] = a["id"]
        random.shuffle(right_items)
        return {
            "type": key,
            "pattern": pattern,
            "prompt": q["question_text"],
            "left": left_items,
            "right": right_items,
            "answers": answers,
        }

    if key == "recognition":
        targets = items
        pool = [x for x in MEMORIES if x["id"] not in ids]
        distract = random.sample(pool, min(len(pool), max(0, p["choices"] - len(targets))))
        choices = list(targets) + distract
        random.shuffle(choices)
        return {
            "type": key,
            "pattern": pattern,
            "prompt": q["question_text"],
            "targets": [item(x) for x in targets],
            "choices": [item(x) for x in choices],
            "descriptions": [{"label": x["label"], "clue": x["clue"]} for x in targets],
        }

    raise ValueError(f"Unknown activity: {key}")


ROUTINE_ORDER = {x["id"]: i for i, x in enumerate(ROUTINES)}
