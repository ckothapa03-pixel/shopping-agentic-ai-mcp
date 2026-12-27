"""Read-only MCP catalog and public policy server; no account or order tools."""

import logging
from mcp.server.fastmcp import FastMCP

from app.ai.tools.products_tool import search_products as search_products_from_db
from app.domains.catalog.products import (
    get_product_details as get_product_details_from_db,
    get_similar_products as get_similar_products_from_db,
    get_products_by_ids,
)
from app.ai.rag.retrieval import retrieve_chunks
from app.core.observability import configure_logging

mcp = FastMCP("Shopping Assistant")


@mcp.tool()
def search_products(
    search_term: str = "",
    max_price: float | None = None,
    min_rating: float | None = None,
    in_stock: bool = False,
    limit: int = 20,
) -> list[dict]:
    """
    Search products in the local shopping database.

    Args:
        search_term: Product name, keyword, SKU, brand, or category.
        max_price: Optional maximum selling price.
        min_rating: Optional minimum average rating.
        in_stock: If true, only return products with stock greater than zero.
        limit: Maximum number of products to return.
    """
    return search_products_from_db(
        search_term=search_term,
        max_price=max_price,
        min_rating=min_rating,
        in_stock=in_stock,
        limit=limit,
    )


@mcp.tool()
def get_product_details(product_id: int) -> dict | None:
    """Return one verified database product or none."""
    return get_product_details_from_db(product_id)


@mcp.tool()
def get_categories() -> list[str]:
    from app.domains.catalog.products import get_catalog_facets

    return get_catalog_facets()["categories"]


@mcp.tool()
def get_brands() -> list[str]:
    from app.domains.catalog.products import get_catalog_facets

    return get_catalog_facets()["brands"]


@mcp.tool()
def compare_products(product_ids: list[int]) -> list[dict]:
    if len(product_ids) < 2 or len(product_ids) > 4:
        raise ValueError("Compare between 2 and 4 products")
    if len(set(product_ids)) != len(product_ids):
        raise ValueError("Product ids must be unique")
    return get_products_by_ids(product_ids)


@mcp.tool()
def get_similar_products(product_id: int, limit: int = 6) -> list[dict]:
    return get_similar_products_from_db(product_id, limit)


@mcp.tool()
def search_policies(query: str, limit: int = 5) -> list[dict]:
    return retrieve_chunks(query, limit, public_only=True)


if __name__ == "__main__":
    configure_logging()
    logging.getLogger("app.ai.mcp").info("event=mcp_server_started")
    mcp.run()
