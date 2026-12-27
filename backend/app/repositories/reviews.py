"""Read-only customer reviews; never expose reviewer account identifiers."""

from contextlib import closing
from typing import Literal

from app.repositories.database import get_connection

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
