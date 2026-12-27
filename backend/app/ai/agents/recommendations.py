import re
from typing import Any

BUDGET_INTENT = re.compile(r"\b(?:budget|afford\w*)\b", re.IGNORECASE)
BUDGET_AMOUNT = re.compile(
    r"(?:₹|rs\.?|inr)\s*\d"
    r"|\b(?:budget|afford\w*)\D{0,24}\d"
    r"|\b(?:under|below|up to|less than|maximum|max)\D{0,12}\d",
    re.IGNORECASE,
)
BUDGET_CLARIFICATION = "What is your maximum budget in rupees?"


def needs_budget_clarification(message: str) -> bool:
    return bool(BUDGET_INTENT.search(message) and not BUDGET_AMOUNT.search(message))

