"""Public product catalog HTTP endpoints."""

from typing import Annotated, Literal
from fastapi import APIRouter, HTTPException, Query
from app.schemas import models
from app.api.dependencies import User
from app.core import sessions
from app.domains.catalog import products
from app.domains.catalog import reviews


router = APIRouter()


@router.get("/api/v1/catalog")
def catalog(
    q: Annotated[str, Query(max_length=200)] = "",
    min_price: Annotated[float | None, Query(ge=0)] = None,
    max_price: Annotated[float | None, Query(ge=0)] = None,
    min_rating: Annotated[float | None, Query(ge=0, le=5)] = None,
    in_stock: bool = False,
    category: Annotated[str | None, Query(max_length=120)] = None,
    brand: Annotated[str | None, Query(max_length=120)] = None,
    sort_by: Literal[
        "relevance",
        "price_low_to_high",
        "price_high_to_low",
        "highest_rated",
        "name_ascending",
    ] = "relevance",
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=100000)] = 0,
):
    filters = dict(
        search_term=q,
        min_price=min_price,
        max_price=max_price,
        min_rating=min_rating,
        in_stock=in_stock,
        category=category,
        brand=brand,
    )
    return {
        "items": products.find_products(
            **filters, sort_by=sort_by, limit=limit, offset=offset
        ),
        "total": products.count_products(**filters),
        "limit": limit,
        "offset": offset,
    }


@router.get("/api/v1/catalog/facets")
def facets():
    return {
        **products.get_catalog_facets(),
        "price_bounds": products.get_catalog_price_bounds(),
    }


@router.post("/api/v1/catalog/compare")
def compare(data: models.Compare):
    if len(set(data.product_ids)) != len(data.product_ids):
        raise ValueError("Products must be unique.")
    result = products.get_products_by_ids(data.product_ids)
    if len(result) != len(data.product_ids):
        raise HTTPException(404, "One or more products not found.")
    return result


@router.get("/api/v1/catalog/{product_id}")
def product(product_id: int):
    result = products.get_product_details(product_id)
    if result is None:
        raise HTTPException(404, "Product not found.")
    return result


@router.get("/api/v1/catalog/{product_id}/similar")
def similar(product_id: int, limit: Annotated[int, Query(ge=1, le=20)] = 6):
    return products.get_similar_products(product_id, limit)


@router.get("/api/v1/catalog/{product_id}/reviews", response_model=models.ReviewPage)
def product_reviews(
    product_id: int,
    rating: Annotated[int | None, Query(ge=1, le=5)] = None,
    sort: reviews.ReviewSort = "newest",
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
    offset: Annotated[int, Query(ge=0, le=100000)] = 0,
):
    result = reviews.list_reviews(product_id, rating, sort, limit, offset)
    if result is None:
        raise HTTPException(404, "Product not found.")
    return result


@router.get(
    "/api/v1/catalog/{product_id}/my-review", response_model=models.ReviewEligibility
)
def my_review(product_id: int, user: User):
    result = reviews.review_eligibility(product_id, user["user_id"])
    if result is None:
        raise HTTPException(404, "Product not found.")
    return result


@router.put(
    "/api/v1/catalog/{product_id}/my-review", response_model=models.ReviewSubmission
)
def submit_review(product_id: int, data: models.ReviewInput, user: User):
    sessions.rate_limit("review:" + user["user_id"], 20)
    try:
        result = reviews.save_review(
            product_id, user["user_id"], data.rating, data.title, data.body
        )
    except reviews.ReviewNotEligible as error:
        raise HTTPException(403, str(error)) from None
    if result is None:
        raise HTTPException(404, "Product not found.")
    return result
