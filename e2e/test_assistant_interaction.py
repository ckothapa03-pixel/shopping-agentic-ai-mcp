"""Browser check of assistant UI with controlled responses, no live AI calls."""
import os
from playwright.sync_api import sync_playwright, expect

URL = os.getenv("SHOPWISE_TEST_URL", "http://127.0.0.1:4200")

with sync_playwright() as pw:
    executable = os.getenv("SHOPWISE_CHROMIUM")
    browser = pw.chromium.launch(headless=True, **({"executable_path": executable} if executable else {}))
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    requests = []
    page.route("**/api/v1/chat/status", lambda route: route.fulfill(json={"available": True, "message": "Test provider"}))
    page.route("**/api/v1/chat", lambda route: route.fulfill(json={"messages": []}))
    page.route("**/api/v1/chat/message", lambda route: requests.append(route))
    page.goto(URL + "/catalog")
    expect(page.locator(".product-card").first).to_be_visible()
    catalog = page.request.get(URL + "/api/v1/catalog?limit=1&in_stock=true").json()
    product = catalog["items"][0]
    launch = page.get_by_role("button", name="Shopping assistant", exact=True)
    launch.click()
    message = page.locator("#assistant-message")
    expect(message).to_be_enabled()
    prompt = "Find a product within my budget"
    message.fill(prompt)
    page.get_by_role("button", name="Send", exact=True).click()
    expect(page.locator(".assistant-message.my-message").last).to_have_text("You" + prompt)
    expect(page.locator(".assistant-thinking")).to_be_visible()
    page.get_by_role("button", name="Close assistant").click()
    launch.click()
    expect(page.locator(".assistant-thinking")).to_be_visible()
    assert len(requests) == 1
    requests[0].fulfill(json={"messages": [
        {"role": "user", "text": prompt, "products": []},
        {"role": "assistant", "text": "Here is a matching product.", "products": [
            {**product, "reason": "Matches the selected catalog and budget."}
        ]}
    ]})
    card = page.locator(".assistant-recommendation")
    expect(card).to_be_visible()
    expect(card.get_by_text("Matches the selected catalog and budget.")).to_be_visible()
    card.get_by_role("button", name="Add to cart").click()
    expect(card.get_by_role("button", name="Increase quantity")).to_be_visible()
    for width in (375, 320):
        page.set_viewport_size({"width": width, "height": 812})
        expect(page.locator(".assistant-panel")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        assert page.locator(".assistant-panel").evaluate("(e) => e.scrollWidth <= e.clientWidth + 1")
    page.keyboard.press("Escape")
    expect(page.locator(".assistant-panel")).to_have_count(0)
    browser.close()
print("Assistant pending response, hide/show, card quantity and mobile checks passed.")
