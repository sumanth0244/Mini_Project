from .base import BaseAgent


class MissingObjectAgent(BaseAgent):
    categories = ("everyday_objects",)

    def parameters(self, l):
        return {"count": {"Easy": 3, "Medium": 4, "Hard": 5}[l]}
