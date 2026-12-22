"""Closed local test programs. No service imports, database, user text, URLs or scripts."""
import base64
import json
import sys


def browser(profile):
    from playwright.sync_api import sync_playwright, TimeoutError
    with sync_playwright() as engine:
        chrome = engine.chromium.launch(channel="chrome", chromium_sandbox=True,
                                        args=["--disable-background-networking", "--no-first-run"])
        try:
            context = chrome.new_context(offline=True, service_workers="block", viewport={"width": 640, "height": 360})
            context.route("**/*", lambda route: route.abort())
            page = context.new_page()
            page.set_default_timeout(4000)
            button = "pay-now" if profile == "web-moved" else "pay"
            result = "Paid" if profile == "web-regression" else "Paid · Order #42"
            page.set_content(f"""<html lang="en"><title>Sample checkout</title>
                <style>body{{font:20px system-ui;margin:48px;color:#183555}}button{{font:inherit;padding:10px 20px}}</style>
                <h1>Sample checkout</h1><button id="{button}" onclick="document.querySelector('output').textContent='{result}'">
                Confirm payment</button><p><output></output></p></html>""")
            if page.locator("#pay").count() != 1:
                status = "locator_missing"
            else:
                page.locator("#pay").click()
                status = "order_42" if page.locator("output").inner_text() == "Paid · Order #42" else "missing_number"
            if status == "order_42":
                return {"status": status}
            return {"status": status, "png": base64.b64encode(page.screenshot()).decode()}
        except TimeoutError:
            return {"status": "timeout"}
        finally:
            chrome.close()


def run(command):
    profile = command["profile"]
    if profile in ("web", "web-regression", "web-moved"):
        return browser(profile)
    raise ValueError


if __name__ == "__main__":
    print(json.dumps(run(json.load(sys.stdin))))
