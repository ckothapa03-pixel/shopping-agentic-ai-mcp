"""Conversation presentation and catalog-backed product cards."""

from app.domains.catalog import products


def clean_legacy_message(message: dict) -> dict:
    """Preserve storage while withholding stale, unverified recommendation dumps."""
    if message.get("role") == "assistant" and "recommendations" not in message:
        text = (
            message.get("text", "")
            .split("Catalog results from shopping.db:", 1)[0]
            .strip()
        )
        return {
            **message,
            "text": text
            or "This older result is no longer shown. Ask again for updated recommendations.",
            "product_ids": [],
        }
    return message


def display(messages: list[dict]) -> list[dict]:
    cleaned = [clean_legacy_message(message) for message in messages]
    ids = list(
        dict.fromkeys(
            recommendation["product_id"]
            for message in cleaned
            for recommendation in message.get("recommendations", [])
        )
    )
    # One catalog query for the history, instead of one query per assistant reply.
    rows = {p["id"]: p for p in products.get_products_by_ids(ids)} if ids else {}
    result = []
    for message in cleaned:
        cards = [
            {**rows[recommendation["product_id"]], "reason": recommendation["reason"]}
            for recommendation in message.get("recommendations", [])
            if recommendation["product_id"] in rows
        ]
        result.append({**message, "products": cards})
    return result
