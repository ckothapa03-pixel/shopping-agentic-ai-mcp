import unittest

from app.db.products import (
    count_products,
    find_products,
    get_catalog_facets,
    get_products_by_ids,
)
from app.ui.catalog_data import load_featured_products
import app.db.database as database
from scripts.seed_demo_data import seed_demo_data
from tests.database_fixture import (
    create_shopwise_databases,
    isolated_database_path,
)


class ProductCatalogTests(unittest.TestCase):
    def setUp(self) -> None:
        original_db_path = database.DB_PATH
        self.addCleanup(setattr, database, "DB_PATH", original_db_path)
        self.shopping_db, _account_db = create_shopwise_databases(self)
        database.DB_PATH = self.shopping_db
        self.catalog = find_products(limit=1000)
        if not self.catalog:
            raise AssertionError("The isolated fixture catalog is empty")

    def test_search_returns_matching_catalog_products(self) -> None:
        product = self.catalog[0]

        results = find_products(search_term=product["sku"], limit=1000)

        self.assertEqual([row["id"] for row in results], [product["id"]])

    def test_category_brand_price_rating_and_stock_filters_combine(self) -> None:
        product = next(
            item for item in self.catalog
            if item["stock"] > 0 and item["category"] and item["brand"]
        )

        results = find_products(
            search_term=product["sku"],
            min_price=product["price"],
            max_price=product["price"],
            min_rating=product["rating_avg"],
            in_stock=True,
            category=product["category"],
            brand=product["brand"],
            limit=1000,
        )

        self.assertEqual([row["id"] for row in results], [product["id"]])

    def test_price_boundaries_include_equal_prices(self) -> None:
        price = self.catalog[0]["price"]
        expected = {
            product["id"]
            for product in self.catalog
            if product["price"] == price
        }

        results = find_products(
            min_price=price,
            max_price=price,
            limit=1000,
        )

        self.assertEqual({product["id"] for product in results}, expected)

    def test_sort_options_reorder_actual_catalog_rows(self) -> None:
        low_to_high = find_products(sort_by="price_low_to_high", limit=1000)
        high_to_low = find_products(sort_by="price_high_to_low", limit=1000)
        highest_rated = find_products(sort_by="highest_rated", limit=1000)
        names = find_products(sort_by="name_ascending", limit=1000)

        self.assertEqual(
            [product["price"] for product in low_to_high],
            sorted(product["price"] for product in self.catalog),
        )
        self.assertEqual(
            [product["price"] for product in high_to_low],
            sorted(
                (product["price"] for product in self.catalog),
                reverse=True,
            ),
        )
        self.assertEqual(
            [product["rating_avg"] for product in highest_rated],
            sorted(
                (product["rating_avg"] for product in self.catalog),
                reverse=True,
            ),
        )
        self.assertEqual(
            [product["name"].casefold() for product in names],
            sorted(product["name"].casefold() for product in self.catalog),
        )

    def test_invalid_price_ranges_and_ratings_are_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "Minimum price"):
            find_products(min_price=500, max_price=100)
        with self.assertRaisesRegex(ValueError, "non-negative"):
            find_products(min_price=-1)
        with self.assertRaisesRegex(ValueError, "between 0 and 5"):
            find_products(min_rating=5.1)

    def test_catalog_facets_and_fresh_product_lookup_use_fixture_rows(self) -> None:
        facets = get_catalog_facets()
        product = self.catalog[0]

        self.assertIn(product["category"], facets["categories"])
        self.assertIn(product["brand"], facets["brands"])
        self.assertEqual(
            get_products_by_ids([product["id"]]),
            [product],
        )
        self.assertEqual(get_products_by_ids([]), [])

    def test_no_match_returns_an_empty_list(self) -> None:
        self.assertEqual(
            find_products(search_term="__no_shopwise_match__", limit=1000),
            [],
        )

    def test_count_and_offset_pages_match_filtered_sorted_results(self) -> None:
        category = self.catalog[0]["category"]
        expected = find_products(category=category, sort_by="name_ascending", limit=1000)
        self.assertEqual(count_products(category=category), len(expected))

        paged = []
        for offset in range(0, len(expected), 15):
            paged.extend(
                find_products(
                    category=category,
                    sort_by="name_ascending",
                    limit=15,
                    offset=offset,
                )
            )

        self.assertEqual([row["id"] for row in paged], [row["id"] for row in expected])
        self.assertEqual(len({row["id"] for row in paged}), len(expected))

    def test_offset_must_be_a_non_negative_integer(self) -> None:
        with self.assertRaisesRegex(ValueError, "offset"):
            find_products(offset=-1)


class FeaturedProductTests(unittest.TestCase):
    def setUp(self) -> None:
        original_db_path = database.DB_PATH
        self.addCleanup(setattr, database, "DB_PATH", original_db_path)
        load_featured_products.clear()
        self.addCleanup(load_featured_products.clear)

    def test_preferred_featured_products_keep_their_order(self) -> None:
        shopping_db, _account_db = create_shopwise_databases(self)
        database.DB_PATH = shopping_db

        featured = load_featured_products()

        self.assertEqual(
            [product["id"] for product in featured],
            [100, 64, 81, 80, 53, 60],
        )

    def test_demo_seed_fills_six_featured_product_slots(self) -> None:
        shopping_db = isolated_database_path(self, suffix="-demo-shopping.db")
        account_db = isolated_database_path(self, suffix="-demo-accounts.sqlite3")
        seed_demo_data(shopping_db, account_db, force=True)
        database.DB_PATH = shopping_db

        featured = load_featured_products()

        self.assertEqual(len(featured), 6)
        self.assertEqual(len({product["id"] for product in featured}), 6)
        self.assertTrue(all(product["stock"] > 0 for product in featured))
        self.assertEqual(
            [product["id"] for product in featured],
            [
                product["id"]
                for product in sorted(
                    featured,
                    key=lambda product: (-product["rating_avg"], product["id"]),
                )
            ],
        )


if __name__ == "__main__":
    unittest.main()
