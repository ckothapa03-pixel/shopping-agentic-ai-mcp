"""Resolve independent, explicit shopping requests without merging their constraints."""

from dataclasses import dataclass
import re
from app.ai.agents.selection import (
    TOPICS,
    RELATED,
    budget_of,
    words,
    catalog_rows,
    MAX_CARDS,
)
from app.ai.mcp.mcp_tools import call_mcp_tool

SEPARATORS = re.compile(r"\s+(?:and|also|as well as|plus)\s+|;\s*", re.IGNORECASE)
MODIFIERS = {"gaming"}


@dataclass(frozen=True)
class ProductIntent:
    topics: frozenset[str]
    budget: float | None

    @property
    def label(self) -> str:
        return " ".join(sorted(self.topics, key=lambda t: (t not in MODIFIERS, t)))

    def matches(self, row: dict) -> bool:
        corpus = words(
            " ".join(
                str(row.get(key) or "")
                for key in ("name", "description", "category", "brand", "sku")
            )
        )
        name = words(row.get("name", ""))
        # A peripheral accessory is not the underlying device.
        if "mouse" in self.topics and name & {
            "pad",
            "mat",
            "skate",
            "grip",
            "bungee",
            "mousepad",
        }:
            return False
        return (
            all(corpus & RELATED.get(topic, {topic}) for topic in self.topics)
            and (self.budget is None or row["price"] <= self.budget)
            and row.get("stock", 0) > 0
        )


def split_intents(message: str, history=()) -> list[ProductIntent]:
    # Only split independent shopping categories, not bundles, comparisons,
    # negations, totals, or a product plus an attribute.
    if re.search(
        r"\b(compare|versus|vs|combo|bundle|set|total|combined|together|not|except|without)\b",
        message,
        re.I,
    ):
        return []
    if budget_of(message) is None and not re.search(
        r"\b(want|need|find|buy|show|recommend|looking|search|suggest)\b", message, re.I
    ):
        return []
    clauses = SEPARATORS.split(message)
    if not 2 <= len(clauses) <= 4:
        return []
    topics = [frozenset(words(clause) & TOPICS) for clause in clauses]
    if any(not group or not group - MODIFIERS for group in topics) or len(
        set(topics)
    ) != len(topics):
        return []
    individual = [budget_of(clause) for clause in clauses]
    available = {amount for amount in individual if amount is not None}
    # A single explicit budget may apply to both groups. Never apply one group's
    # lower budget to another group which explicitly specifies a different amount.
    explicit_shared = bool(re.search(
        r"\b(?:each|per item|per product|both under|for both|same budget)\b",
        message,
        re.IGNORECASE,
    ))
    shared = (
        next(iter(available))
        if explicit_shared and len(available) == 1
        else budget_of("", history)
        if explicit_shared and not available
        else None
    )
    return [
        ProductIntent(group, amount if amount is not None else shared)
        for group, amount in zip(topics, individual)
    ]


async def search_independent(session, intents: list[ProductIntent], performed=None):
    outcomes = []
    for intent in intents:
        # Search using canonical nouns from the existing catalog vocabulary.
        # The per-intent validator checks every explicit noun, budget and stock.
        nouns = sorted(intent.topics - MODIFIERS)
        terms = list(
            dict.fromkeys(
                [
                    intent.label,
                    nouns[0],
                    *sorted(RELATED.get(nouns[0], set()) - {nouns[0]}),
                ]
            )
        )
        matches = {}
        checked = False
        for term in terms:
            args = {"search_term": term, "in_stock": True, "limit": 20}
            if intent.budget is not None:
                args["max_price"] = intent.budget
            result = await call_mcp_tool(session, "search_products", args)
            if (
                getattr(result, "isError", False)
                or getattr(result, "structuredContent", None) is None
            ):
                continue
            checked = True
            if performed is not None:
                performed.append(True)
            for row in catalog_rows(result):
                if intent.matches(row):
                    matches[row["id"]] = row
            if matches:
                break
        outcomes.append((intent, checked, list(matches.values())))
    # Keep a fair share of the five-card limit for every successful category.
    selected = []
    seen = set()
    for rank in range(MAX_CARDS):
        for intent, _, matches in outcomes:
            if rank >= len(matches):
                continue
            row = matches[rank]
            if row["id"] in seen:
                continue
            reason = f"Matches your {intent.label} request."
            if intent.budget is not None:
                reason = (
                    f"Matches your {intent.label} request within the stated budget."
                )
            selected.append({**row, "reason": reason})
            seen.add(row["id"])
            if len(selected) >= MAX_CARDS:
                break
        if len(selected) >= MAX_CARDS:
            break
    lines = []
    for intent, checked, matches in outcomes:
        budget = (
            f" within ₹{intent.budget:,.0f}"
            if intent.budget is not None and intent.budget.is_integer()
            else (f" within ₹{intent.budget:,.2f}" if intent.budget is not None else "")
        )
        label = intent.label.capitalize()
        if matches:
            lines.append(f"{label}: matching products found{budget}.")
        elif checked:
            lines.append(f"{label}: no matching in-stock products found{budget}.")
        else:
            lines.append(
                f"{label}: catalog lookup unavailable. Please retry this category."
            )
    return "\n".join(lines), selected
