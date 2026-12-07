from .base import BaseAgent


class AssociationAgent(BaseAgent):
    categories = ("everyday_pairs",)

    def parameters(self, l):
        return {"count": {"Easy": 2, "Medium": 3, "Hard": 4}[l]}
