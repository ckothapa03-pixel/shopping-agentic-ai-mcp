"""Exercise review filters and coupon checkout on disposable demo data only."""

import os
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright

if os.getenv("SHOPWISE_DISPOSABLE_FIXTURE") != "1":
    raise SystemExit("Use only disposable fixture databases.")

BASE = os.getenv("SHOPWISE_TEST_URL", "http://127.0.0.1:4200")
HEADERS = {"X-Shopwise-Request": "1"}

with sync_playwright() as playwright:
    browser = playwright.chromium.launch(
        executable_path=os.getenv("SHOPWISE_CHROMIUM"),
        headless=True,
        args=["--no-sandbox", "--disable-dev-shm-usage"],
    )
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    page = context.new_page()
    page.set_default_timeout(15000)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(BASE + "/product/1")
    expect(page.get_by_role("heading", name="Customer reviews")).to_be_visible()
    expect(page.locator(".customer-review")).to_have_count(2)
    page.get_by_label("Rating", exact=True).select_option("5")
    expect(page.locator(".customer-review")).to_have_count(1)
    expect(page.locator(".customer-review")).to_contain_text("Great demo mouse")
    page.get_by_label("Rating", exact=True).select_option("")
    page.get_by_label("Sort by", exact=True).select_option("lowest")
    expect(page.locator(".customer-review").first).to_contain_text("Needs improvement")
    page.set_viewport_size({"width": 375, "height": 812})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
    page.set_viewport_size({"width": 1440, "height": 900})
    print("PASS customer review filtering, sorting, responsive page", flush=True)

    email = f"quality-{uuid4().hex}@example.com"
    password = "Fixture-pass-123!"
    api = context.request
    for route, payload in [
        (
            "/auth/register",
            {"email": email, "password": password, "full_name": "Fixture Shopper"},
        ),
        ("/auth/login", {"email": email, "password": password}),
        (
            "/addresses",
            {
                "label": "Home",
                "line1": "Fixture Lane",
                "city": "Pune",
                "state": "Maharashtra",
                "pincode": "411001",
                "is_default": True,
            },
        ),
    ]:
        response = api.post(BASE + "/api/v1" + route, headers=HEADERS, data=payload)
        assert response.ok, (route, response.status, response.text())
    response = api.put(BASE + "/api/v1/cart/1", headers=HEADERS, data={"quantity": 1})
    assert response.ok, response.text()
    page.goto(BASE + "/checkout")
    page.get_by_role("button", name="View available coupons").click()
    expect(page.locator(".coupon-offer")).to_contain_text("DEMO10")
    page.get_by_role("button", name="Use code").click()
    expect(page.get_by_label("Coupon code")).to_have_value("DEMO10")
    with page.expect_response(
        lambda response: response.url.endswith("/checkout/review")
    ) as reviewed:
        page.get_by_role("button", name="Review order").click()
    assert reviewed.value.json()["discount"] == "69.90"
    expect(page.get_by_role("button", name="Place order")).to_be_visible()
    page.get_by_role("button", name="Remove coupon").click()
    expect(page.get_by_label("Coupon code")).to_have_value("")
    expect(page.get_by_role("button", name="Place order")).to_have_count(0)
    with page.expect_response(
        lambda response: response.url.endswith("/checkout/review")
    ) as reviewed:
        page.get_by_role("button", name="Review order").click()
    assert reviewed.value.json()["discount"] == "0.00"
    expect(page.get_by_role("button", name="Place order")).to_be_visible()
    assert not errors, errors
    print("PASS coupon discovery, review, removal and recalculation", flush=True)
    browser.close()
