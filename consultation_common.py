"""Consultation advice collection; answer loading is shared across result types."""
from case_answers import load_active_pages as active_answers


class AdviceList:
    """Stable IDs deduplicate advice and retain rule/source traceability."""
    def __init__(self):
        self.items = {}

    def add(self, key, text, *, inputs=(), sources=(), kind="preparation"):
        self.items.setdefault(key, {"id": key, "text": text, "input_ids": list(inputs),
                                    "source_ids": list(sources), "kind": kind})

    def result(self):
        return list(self.items.values())
