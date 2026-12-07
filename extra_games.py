"""Additional local cognitive activities using the existing shared history tables."""
import hashlib, random
import games
from models import all, one, run

EXTRA_NAMES = {
    "object_riddle": "Name That Object",
    "word_completion": "Complete the Word",
    "grocery_choice": "Grocery Shopping",
    "food_sort": "Sort by Category",
    "count_objects": "Count the Objects",
    "daily_routine_order": "Daily Routine Order",
}

def _item(i, label, emoji):
    return {"id": i, "label": label, "emoji": emoji, "image": None, "clue": ""}

FOODS = [
    _item("food_apple","Apple","🍎"), _item("food_bread","Bread","🍞"),
    _item("food_banana","Banana","🍌"), _item("food_carrot","Carrot","🥕"),
    _item("food_milk","Milk","🥛"), _item("food_rice","Rice","🍚"),
    _item("food_grapes","Grapes","🍇"), _item("food_egg","Egg","🥚"),
]
NONFOODS = [
    _item("thing_key","Key","🔑"), _item("thing_book","Book","📘"),
    _item("thing_shoe","Shoe","👟"), _item("thing_clock","Clock","🕒"),
    _item("thing_cup","Cup","☕"), _item("thing_ball","Ball","⚽"),
]
OBJECTS = [_item(x["id"],x["label"],x["emoji"]) for x in games.OBJECTS]
ROUTINES = [_item(x["id"],x["label"],x["emoji"]) for x in games.ROUTINES]

def _build():
    out = {k: [] for k in EXTRA_NAMES}
    rng = random.Random(20261206)
    # Object riddles: identify from a practical clue.
    for obj in games.OBJECTS:
        choices = [obj] + rng.sample([x for x in games.OBJECTS if x["id"] != obj["id"]], 3)
        rng.shuffle(choices)
        out["object_riddle"].append({
            "question_id": f"object_riddle:{obj['id']}", "pattern_id":"object_riddle.clue_identification",
            "category":"everyday_objects", "question_text":f"What object matches this clue: {obj['clue']}",
            "prompt":f"What object matches this clue: {obj['clue']}", "clue":obj["clue"],
            "choices":[games.item(x) for x in choices], "answer":obj["id"], "answer_options":[x["id"] for x in choices],
            "correct_ids":[obj["id"]], "type":"object_riddle"
        })
    # Complete the word: fill the missing letter, choosing the full word.
    word_items = [x for x in games.OBJECTS if len(x["label"]) >= 4]
    for obj in word_items:
        word = obj["label"].upper()
        pos = max(1, len(word)//2)
        masked = word[:pos] + "_" + word[pos+1:]
        choices = [obj] + rng.sample([x for x in word_items if x["id"] != obj["id"]], min(3,len(word_items)-1))
        rng.shuffle(choices)
        out["word_completion"].append({
            "question_id":f"word_completion:{obj['id']}", "pattern_id":"word_completion.fill_missing_letter",
            "category":"words", "question_text":f"Complete the word: {masked}", "prompt":f"Complete the word: {masked}",
            "masked_word":masked, "choices":[games.item(x) for x in choices], "answer":obj["id"],
            "answer_options":[x["id"] for x in choices], "correct_ids":[obj["id"]], "type":"word_completion"
        })
    # Grocery baskets: choose the requested shopping items from mixed objects.
    for i in range(16):
        wanted = rng.sample(FOODS, 2 + (i % 2))
        distractors = rng.sample(NONFOODS + [x for x in FOODS if x not in wanted], 4)
        choices = wanted + distractors
        rng.shuffle(choices)
        out["grocery_choice"].append({
            "question_id":f"grocery_choice:list_{i+1}", "pattern_id":"grocery_choice.build_basket",
            "category":"daily_living", "question_text":"Choose only the items on the shopping list.",
            "prompt":"Choose only the items on the shopping list.",
            "requested":[x["label"] for x in wanted], "choices":choices,
            "correct_ids":[x["id"] for x in wanted], "answer_options":[x["id"] for x in choices],
            "type":"grocery_choice"
        })
    # Food sorting: select food items from a mixed group.
    for i in range(16):
        food = rng.sample(FOODS, 3)
        nonfood = rng.sample(NONFOODS, 3)
        choices = food + nonfood
        rng.shuffle(choices)
        out["food_sort"].append({
            "question_id":f"food_sort:group_{i+1}", "pattern_id":"food_sort.food_or_not",
            "category":"categorisation", "question_text":"Select all the foods. Leave the other objects unselected.",
            "prompt":"Select all the foods. Leave the other objects unselected.",
            "choices":choices, "correct_ids":[x["id"] for x in food],
            "answer_options":[x["id"] for x in choices], "type":"food_sort"
        })
    # Count repeated objects; the visual group is the interaction, not just a clue.
    for i in range(20):
        obj = rng.choice(FOODS + NONFOODS)
        count = 2 + (i % 6)
        options = sorted(set([max(1,count-1),count,count+1,count+2]))
        out["count_objects"].append({
            "question_id":f"count_objects:{obj['id']}:{count}", "pattern_id":"count_objects.visual_count",
            "category":"attention", "question_text":f"How many {obj['label'].lower()} do you see?",
            "prompt":f"Count the pictures. How many {obj['label'].lower()} do you see?",
            "count_emoji":obj["emoji"], "count_label":obj["label"], "count":count,
            "choices":[{"id":str(n),"label":str(n),"emoji":"🔢","image":None} for n in options],
            "answer":str(count), "correct_ids":[str(count)], "answer_options":[str(n) for n in options],
            "type":"count_objects"
        })
    # Put everyday actions in a meaningful order.
    for i in range(12):
        start = i % 5
        ordered = ROUTINES[start:start+4]
        if len(ordered) < 4: ordered = ROUTINES[:4]
        shuffled = list(ordered); rng.shuffle(shuffled)
        out["daily_routine_order"].append({
            "question_id":f"daily_routine_order:routine_{i+1}", "pattern_id":"daily_routine_order.semantic_sequence",
            "category":"daily_routine", "question_text":"Put these familiar daily activities in a sensible order.",
            "prompt":"Put these familiar daily activities in a sensible order, from first to last.",
            "choices":shuffled, "sequence":[x["id"] for x in ordered],
            "answer_options":[x["id"] for x in ordered], "correct_ids":[x["id"] for x in ordered],
            "type":"daily_routine_order"
        })
    return out

BANK = _build()

def select(patient_id, game_key, level, language="en"):
    pool = BANK[game_key]
    recent = all("SELECT question_id,fingerprint FROM patient_question_history WHERE patient_id=%s ORDER BY presented_at DESC,id DESC LIMIT 100",(patient_id,))
    seen = {r["question_id"] for r in recent}
    fresh = [q for q in pool if q["question_id"] not in seen]
    needs_new = not bool(fresh)
    q = random.choice(fresh or pool)
    fingerprint = hashlib.sha1((game_key+"|"+q["question_id"]).encode()).hexdigest()[:16]
    gid = one("SELECT id FROM games WHERE game_key=%s",(game_key,))["id"]
    hid = run("""INSERT INTO patient_question_history
        (patient_id,game_id,question_id,question_ref,image_ref,answer_options_json,
         pattern_id,category,difficulty,fingerprint,status,presented_at)
        VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'presented',NOW())""",
        (patient_id,gid,q["question_id"],q["question_text"],None,
         __import__("json").dumps(q["answer_options"]),q["pattern_id"],q["category"],
         level,fingerprint))
    payload = dict(q)
    payload.update({"level":level,"history_id":hid,"needs_new_content":needs_new})
    return payload,hid,needs_new
