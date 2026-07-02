"""
Diagnostic: is the SHL catalog table client-side rendered?
Run: python diagnose.py
"""
from playwright.sync_api import sync_playwright

url = "https://www.shl.com/solutions/products/product-catalog/"

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page()

    # domcontentloaded, not networkidle — this site has a persistent chat
    # widget + analytics pixels that may never let the network go fully
    # idle, which would just burn the whole timeout for nothing.
    page.goto(url, wait_until="domcontentloaded", timeout=30000)

    # Instead of a blind sleep, wait specifically for a product link to
    # show up (or give up after 20s so we get a clear answer either way).
    try:
        page.wait_for_selector('a[href*="/product-catalog/view/"]', timeout=20000)
        found = True
    except Exception:
        found = False

    print("TITLE:", page.title())
    print("LINK_COUNT:", page.locator('a[href*="/product-catalog/view/"]').count())
    print("SELECTOR_WAIT_SUCCESS:", found)
    print()
    print("BODY_SNIPPET:")
    print(page.locator("body").inner_text()[:2000])
    print()
    print("RAW_HTML_HEAD:")
    print(page.content()[:3000])

    browser.close()
