"""Public offer discovery; the checkout remains authoritative for eligibility."""

from contextlib import closing
from decimal import Decimal, InvalidOperation

from app.repositories.database import get_connection
from app.services.coupon_policy import validate_coupon_timestamp
from app.services.money import money


def available_coupons() -> list[dict]:
    with closing(get_connection()) as conn:
        rows = conn.execute(
            """SELECT code, discount_percent, min_order_value, max_discount, valid_until
               FROM coupons
               WHERE is_active=1 AND valid_until > datetime('now')
               ORDER BY valid_until, code"""
        ).fetchall()
    offers = []
    for row in rows:
        try:
            validate_coupon_timestamp(row["valid_until"])
            percent = Decimal(str(row["discount_percent"]))
            minimum = money(row["min_order_value"])
            maximum = money(row["max_discount"])
            if (
                not percent.is_finite()
                or not 0 < percent <= 100
                or minimum < 0
                or maximum <= 0
            ):
                continue
        except (InvalidOperation, ValueError, TypeError):
            continue
        offers.append(
            {
                "code": row["code"],
                "discount_percent": float(percent),
                "min_order_value": str(minimum),
                "max_discount": str(maximum),
                "valid_until": row["valid_until"],
            }
        )
    return offers
