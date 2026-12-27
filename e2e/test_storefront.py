"""Read-only smoke checks, run while local servers are running.
Optional dependency: playwright + installed Chromium. No live AI requests.
"""
import os
from playwright.sync_api import sync_playwright, expect
URL=os.getenv("SHOPWISE_TEST_URL","http://127.0.0.1:4200")
with sync_playwright() as pw:
    executable=os.getenv("SHOPWISE_CHROMIUM")
    browser=pw.chromium.launch(headless=True,**({"executable_path":executable} if executable else {}))
    page=browser.new_page(viewport={"width":1440,"height":900})
    page.goto(URL+"/catalog")
    expect(page.locator(".product-card").first).to_be_visible()
    page.get_by_role("button",name="Shopping assistant",exact=True).click()
    expect(page.locator(".assistant-panel")).to_be_visible()
    page.set_viewport_size({"width":375,"height":812})
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
    browser.close()
print("Storefront and mobile assistant smoke checks passed.")
