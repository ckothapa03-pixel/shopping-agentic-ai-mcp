"""Customer reviews and verified-buyer submissions; never expose reviewer account identifiers."""

from contextlib import closing
from typing import Literal

from app.core.database import get_connection, get_writable_connection

ReviewSort = Literal["newest", "highest", "lowest"]


def list_reviews(
    product_id: int, rating: int | None, sort: ReviewSort, limit: int, offset: int
) -> dict | None:
    """Return verified reviews from one product, with bounded pagination."""
    with closing(get_connection()) as conn:
        if not conn.execute(
            "SELECT 1 FROM products WHERE id=?", (product_id,)
        ).fetchone():
            return None
        params = (product_id, rating, rating)
        total = conn.execute(
            """SELECT count(*) FROM reviews
               WHERE product_id=? AND rating BETWEEN 1 AND 5 AND (? IS NULL OR rating=?)""",
            params,
        ).fetchone()[0]
        rows = conn.execute(
            """SELECT id,rating,title,body,created_at FROM reviews
               WHERE product_id=? AND rating BETWEEN 1 AND 5 AND (? IS NULL OR rating=?)
               ORDER BY CASE WHEN ?='highest' THEN rating END DESC,
                        CASE WHEN ?='lowest' THEN rating END ASC,
                        created_at DESC, id DESC
               LIMIT ? OFFSET ?""",
            (*params, sort, sort, limit, offset),
        ).fetchall()
    return {
        "items": [dict(row) for row in rows],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


def _eligibility(conn, product_id: int, user_id: str) -> dict | None:
    if not conn.execute("SELECT 1 FROM products WHERE id=?", (product_id,)).fetchone():
        return None
    delivered = conn.execute(
        """
        SELECT 1 FROM orders o JOIN order_items i ON i.order_id=o.id
        WHERE o.user_id=? AND i.product_id=? AND lower(trim(o.status))='delivered'
        LIMIT 1
        """,
        (user_id, product_id),
    ).fetchone()
    own = conn.execute(
        """SELECT id,rating,title,body,created_at FROM reviews
        WHERE product_id=? AND user_id=? AND rating BETWEEN 1 AND 5
        ORDER BY id DESC LIMIT 1""",
        (product_id, user_id),
    ).fetchone()
    return {"eligible": bool(delivered), "review": dict(own) if own else None}


def review_eligibility(product_id: int, user_id: str) -> dict | None:
    with closing(get_connection()) as conn:
        return _eligibility(conn, product_id, user_id)


class ReviewNotEligible(ValueError):
    pass


def save_review(
    product_id: int, user_id: str, rating: int, title: str, body: str
) -> dict | None:
    # One write transaction protects ownership, prevents new duplicate reviews and
    # keeps the product summary synchronized with the persisted reviews.
    with closing(get_writable_connection()) as conn:
        conn.execute("BEGIN IMMEDIATE")
        try:
            eligibility = _eligibility(conn, product_id, user_id)
            if eligibility is None:
                return None
            if not eligibility["eligible"]:
                raise ReviewNotEligible(
                    "A delivered order is required to review this product."
                )
            own = eligibility["review"]
            if own:
                review_id = own["id"]
                conn.execute(
                    "UPDATE reviews SET rating=?, title=?, body=? WHERE id=? AND user_id=?",
                    (rating, title, body, review_id, user_id),
                )
            else:
                cursor = conn.execute(
                    """INSERT INTO reviews(product_id,user_id,rating,title,body,created_at)
                    VALUES(?,?,?,?,?,CURRENT_TIMESTAMP)""",
                    (product_id, user_id, rating, title, body),
                )
                review_id = cursor.lastrowid
            count, average = conn.execute(
                "SELECT COUNT(*),AVG(rating) FROM reviews WHERE product_id=? AND rating BETWEEN 1 AND 5",
                (product_id,),
            ).fetchone()
            conn.execute(
                "UPDATE products SET rating_count=?,rating_avg=? WHERE id=?",
                (count, average, product_id),
            )
            review = conn.execute(
                "SELECT id,rating,title,body,created_at FROM reviews WHERE id=?",
                (review_id,),
            ).fetchone()
            conn.commit()
            return {
                "review": dict(review),
                "rating_count": count,
                "rating_avg": average,
            }
        except Exception:
            conn.rollback()
            raise
