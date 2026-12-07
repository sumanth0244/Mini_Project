"""Personalized caregiver-to-patient communication planning agent.

The agent is deliberately local and rule-driven.  It uses no external model,
no paid API and no patient diagnosis.  All wording comes from the local
``communication_i18n`` dictionaries.
"""

from datetime import datetime
from typing import Dict, List

from communication_i18n import language_pack


MOODS = {"normal", "happy", "calm", "sad", "tired", "agitated", "withdrawn", "engaged"}
BEHAVIORS = {"normal", "calm", "alert", "confused", "resistant", "agitated", "sleepy"}


class CommunicationAgent:
    """Create supportive communication suggestions from caregiver inputs."""

    def generate_communication_plan(
        self,
        patient: Dict,
        questions: Dict,
        recent_activity: Dict | None = None,
        language: str = "en",
    ) -> Dict:
        questions = questions or {}
        pack = language_pack(language)
        hobbies = str(questions.get("hobbies", "") or "").lower()
        mood = str(questions.get("mood", "normal") or "normal").lower()
        behavior = str(questions.get("behavior", "normal") or "normal").lower()
        recent_events = str(questions.get("recent_events", "") or "").strip()
        communication_preferences = str(questions.get("communication_preferences", "") or "").strip()
        name = str(patient.get("full_name") or "friend")

        if mood not in MOODS:
            mood = "normal"
        if behavior not in BEHAVIORS:
            behavior = "normal"

        topic_keys = self._topic_keys(hobbies, mood, behavior, communication_preferences)
        message_keys = self._message_keys(hobbies, mood, behavior, topic_keys)
        strategy_keys = self._strategy_keys(hobbies, mood, behavior)
        consideration_keys = self._consideration_keys(mood, behavior)
        engagement_keys = self._engagement_keys(hobbies, mood, behavior)
        avoid_keys = self._avoid_keys(mood, behavior)
        confusion_keys = self._confusion_keys(mood, behavior)
        agitation_keys = self._agitation_keys(mood, behavior)

        if mood in {"sad", "agitated", "withdrawn"} or behavior in {"agitated", "resistant", "confused"}:
            tone_key = "calm"
        elif mood == "tired" or behavior == "sleepy":
            tone_key = "gentle"
        else:
            tone_key = "warm"

        messages: List[str] = []
        if recent_events:
            messages.append(pack["messages"]["recent_event"].format(name=name, event=recent_events))
        for key in message_keys:
            text = pack["messages"].get(key, "")
            if text:
                text = text.format(name=name, event=recent_events or "your day")
                if text not in messages:
                    messages.append(text)
        messages = messages[:5]

        topics = [pack["topics"].get(key, key) for key in topic_keys]
        strategy = " | ".join(pack["strategy"].get(key, key) for key in strategy_keys)
        considerations = [pack["considerations"].get(key, key) for key in consideration_keys]
        engagement = [pack["engagement"].get(key, key) for key in engagement_keys]
        avoid = [pack["avoid"].get(key, key) for key in avoid_keys]
        confusion = [pack["confusion"].get(key, key) for key in confusion_keys]
        agitation = [pack["agitation"].get(key, key) for key in agitation_keys]

        activity = recent_activity or {}
        engagement_level = activity.get("engagement_level", "unknown")
        insight = activity.get("suggestion", "")
        if insight:
            strategy = f"{strategy} | {insight}" if strategy else insight

        return {
            "patient_name": name,
            "language": (language or "en").lower(),
            "tone": pack["tone"].get(tone_key, pack["tone"]["warm"]),
            "key_topics": topics,
            "message_templates": messages,
            "communication_strategy": strategy or pack["strategy"]["clear_language"],
            "special_considerations": considerations,
            "engagement_activities": engagement,
            "avoid": avoid,
            "confusion_support": confusion,
            "agitation_support": agitation,
            "activity_insight": insight,
            "engagement_level": engagement_level,
            "disclaimer": pack["disclaimer"],
            "generated_at": datetime.now().isoformat(timespec="seconds"),
        }

    @staticmethod
    def _topic_keys(hobbies: str, mood: str, behavior: str, preferences: str) -> List[str]:
        text = f"{hobbies} {preferences}".lower()
        topics: List[str] = []
        if any(word in text for word in ("music", "song", "sing", "radio")):
            topics.append("music")
        if any(word in text for word in ("cook", "bake", "food", "tea", "kitchen")):
            topics.append("food")
        if any(word in text for word in ("family", "grandchild", "children", "daughter", "son")):
            topics.append("family")
        if any(word in text for word in ("read", "book", "story", "poem")):
            topics.append("stories")
        if any(word in text for word in ("garden", "plant", "nature", "walk", "flower")):
            topics.append("nature")
        if any(word in text for word in ("game", "puzzle", "activity", "card")):
            topics.append("games")
        if any(word in text for word in ("photo", "picture", "album")):
            topics.append("photographs")
        if any(word in text for word in ("routine", "morning", "evening")):
            topics.append("daily_routine")
        if mood in {"happy", "engaged"}:
            topics.append("positive_memories")
        if mood in {"sad", "tired", "withdrawn"}:
            topics.append("comfort")
        if behavior in {"agitated", "resistant"}:
            topics.append("calming")
        if behavior in {"withdrawn"} or mood == "withdrawn":
            topics.append("gentle_engagement")
        if not topics:
            topics = ["family", "food", "music", "positive_memories"]
        # preserve order, remove duplicates
        return list(dict.fromkeys(topics))[:6]

    @staticmethod
    def _message_keys(hobbies: str, mood: str, behavior: str, topics: List[str]) -> List[str]:
        keys: List[str] = []
        if "music" in topics:
            keys.append("music_question")
        if "food" in topics:
            keys.append("food_question")
        if "family" in topics:
            keys.append("family_question")
        if "games" in topics:
            keys.append("games_invite")
        if "stories" in topics:
            keys.append("story_invite")
        if "nature" in topics:
            keys.append("nature_question")
        if mood in {"sad", "withdrawn"}:
            keys.append("sad_support")
        if mood == "tired" or behavior == "sleepy":
            keys.append("tired_support")
        if behavior in {"agitated", "resistant"} or mood == "agitated":
            keys.append("agitated_support")
        keys.extend(["default_greeting", "default_encouragement", "closing"])
        return list(dict.fromkeys(keys))[:6]

    @staticmethod
    def _strategy_keys(hobbies: str, mood: str, behavior: str) -> List[str]:
        keys: List[str] = []
        if mood in {"sad", "withdrawn"}:
            keys.extend(["validate_feelings", "gentle_language", "positive_memories"])
        if behavior in {"agitated", "resistant"} or mood == "agitated":
            keys.extend(["stay_calm", "simple_choices", "short_instructions"])
        if behavior == "confused":
            keys.extend(["short_questions", "familiar_activity"])
        if mood in {"happy", "engaged"}:
            keys.extend(["build_positive", "ask_interests"])
        if "music" in hobbies:
            keys.append("music")
        if "family" in hobbies:
            keys.append("family")
        if "game" in hobbies or "puzzle" in hobbies:
            keys.append("games")
        keys.extend(["clear_language", "patience", "end_positive"])
        return list(dict.fromkeys(keys))[:5]

    @staticmethod
    def _consideration_keys(mood: str, behavior: str) -> List[str]:
        keys = ["simple_sentences", "response_time", "repeat_info", "end_positive"]
        if mood in {"sad", "withdrawn"}:
            keys.append("reassurance")
        if behavior in {"agitated", "resistant"}:
            keys.extend(["quiet_break", "avoid_overwhelm"])
        keys.append("observe_support")
        return list(dict.fromkeys(keys))[:6]

    @staticmethod
    def _engagement_keys(hobbies: str, mood: str, behavior: str) -> List[str]:
        keys: List[str] = []
        if "music" in hobbies or "song" in hobbies:
            keys.append("music_activity")
        if "photo" in hobbies or "family" in hobbies:
            keys.append("photo_album")
        if "game" in hobbies or "puzzle" in hobbies:
            keys.append("simple_game")
        if "garden" in hobbies or "plant" in hobbies or "walk" in hobbies:
            keys.append("garden_walk")
        if "cook" in hobbies or "bake" in hobbies or "food" in hobbies:
            keys.append("cooking_together")
        if "read" in hobbies or "book" in hobbies or "story" in hobbies:
            keys.append("story_reading")
        if behavior in {"agitated", "resistant"} or mood == "agitated":
            keys.append("breathing_break")
        keys.extend(["tea_together", "simple_game", "photo_album"])
        return list(dict.fromkeys(keys))[:3]

    @staticmethod
    def _avoid_keys(mood: str, behavior: str) -> List[str]:
        keys = ["argue", "correct_memory", "rapid_questions", "complex_instructions"]
        if behavior in {"agitated", "resistant"} or mood == "agitated":
            keys.extend(["loud_media", "distressing_topics"])
        keys.append("talk_over")
        return list(dict.fromkeys(keys))[:5]

    @staticmethod
    def _confusion_keys(mood: str, behavior: str) -> List[str]:
        keys = ["orient_gently", "repeat_simple", "use_names", "visual_cue", "allow_time", "reassure"]
        if behavior == "confused" or mood == "withdrawn":
            return keys
        return keys[:4]

    @staticmethod
    def _agitation_keys(mood: str, behavior: str) -> List[str]:
        if behavior in {"agitated", "resistant"} or mood == "agitated":
            return ["lower_stimuli", "calm_voice", "offer_choice", "change_topic", "safe_space", "reassure"]
        return ["lower_stimuli", "calm_voice", "offer_choice", "reassure"]
