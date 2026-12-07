"""Shared adaptive-difficulty intelligence for every cognitive activity.

Every game agent inherits this implementation.  It is intentionally gradual:
a single incorrect answer never lowers the level, and one good session never
raises it.  Caregiver preferences can cap the level; game results are activity
metrics, never medical conclusions.
"""

LEVELS = ["Easy", "Medium", "Hard"]


class BaseAgent:
    # Content areas this agent's activity can draw from.  Used for caregiver
    # preferences; the question bank owns the actual question instances.
    categories = ("general",)

    def parameters(self, level):
        """Per-game numeric parameters (overridden by each game agent)."""
        raise NotImplementedError

    def recommend(self, current, sessions, preferences=None):
        """Recommend the next level from recent, per-patient sessions."""
        if len(sessions) < 3:
            return current, "Maintain", "Collecting more sessions before changing difficulty."
        recent = sessions[:3]
        avg = sum(float(s["accuracy"]) for s in recent) / 3
        completion = sum(bool(s["completed"]) for s in recent) / 3
        hints = sum(int(s["hints_used"]) for s in recent) / 3
        attempts = sum(int(s.get("attempts", 0)) for s in recent) / 3
        i = LEVELS.index(current)

        if avg < 55 or completion < .67 or hints >= 3 or attempts >= 6:
            new = LEVELS[max(0, i - 1)]
            decision = "Decrease" if new != current else "Maintain"
            reason = "Recent performance suggests a simpler level may be more comfortable."
        elif avg >= 85 and completion == 1 and hints <= 1 and attempts <= 3:
            new = LEVELS[min(2, i + 1)]
            decision = "Increase" if new != current else "Maintain"
            reason = "Consistently strong recent performance; offering a small increase."
        else:
            new, decision = current, "Maintain"
            reason = "Keeping the level stable while progress is observed."

        cap = (preferences or {}).get("max_level")
        if cap in LEVELS and LEVELS.index(new) > LEVELS.index(cap):
            new = cap
            decision = "Maintain"
            reason += " Caregiver difficulty preference was respected."
        return new, decision, reason
