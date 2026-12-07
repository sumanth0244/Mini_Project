from .base import BaseAgent


class SequenceAgent(BaseAgent):
    categories = ("daily_routine",)

    def parameters(self, l):
        return {"count": {"Easy": 2, "Medium": 3, "Hard": 4}[l],
                "delay": {"Easy": 1500, "Medium": 1200, "Hard": 1000}[l]}
