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
            button = "pay-now" if profile in ("web-moved", "web-verify") else "pay"
            result = "Paid" if profile == "web-regression" else "Paid · Order #42"
            page.set_content(f"""<html lang="en"><title>Sample checkout</title>
                <style>body{{font:20px system-ui;margin:48px;color:#183555}}button{{font:inherit;padding:10px 20px}}</style>
                <h1>Sample checkout</h1><button id="{button}" onclick="document.querySelector('output').textContent='{result}'">
                Confirm payment</button><p><output></output></p></html>""")
            if profile == "access":
                return {"compliant": page.get_by_role("button", name="Confirm payment", exact=True).count() == 1}
            selector = "#pay-now" if profile == "web-verify" else "#pay"
            if page.locator(selector).count() != 1:
                if (page.locator("#pay-now").count() != 1
                        or page.locator("#pay-now").inner_text() != "Confirm payment"):
                    raise ValueError
                status = "locator_missing"
            else:
                page.locator(selector).click()
                status = "order_42" if page.locator("output").inner_text() == "Paid · Order #42" else "missing_number"
            if status == "order_42":
                return {"status": status}
            return {"status": status, "png": base64.b64encode(page.screenshot()).decode()}
        except TimeoutError:
            return {"status": "timeout"}
        finally:
            chrome.close()


def api(profile):
    from http.client import HTTPConnection
    from http.server import BaseHTTPRequestHandler, HTTPServer
    import secrets
    from threading import Thread
    import time

    bearer = "Bearer " + secrets.token_urlsafe(32)
    method, path = ("POST", "/checkout") if profile == "api-empty" else ("GET", "/orders/42")

    class Checkout(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def handle_order(self):
            if self.path != path or self.command != method or self.headers.get("Authorization") != bearer:
                self.send_error(403)
                return
            if method == "POST" and self.rfile.read(2) != b"{}":
                self.send_error(400)
                return
            if profile == "latency-slow":
                time.sleep(.2)
            if profile == "api-timeout":
                time.sleep(.35)
                return
            self.send_response(201 if method == "POST" else 200)
            self.send_header("Content-Type", "application/json")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(b'{"paid":true}' if method == "POST" else b'{"paid":true,"order":42}')

        do_GET = do_POST = handle_order

    with HTTPServer(("127.0.0.1", 0), Checkout) as target:
        target.timeout = 2
        thread = Thread(target=target.handle_request, daemon=True)
        thread.start()
        conn = HTTPConnection(*target.server_address, timeout=.15 if profile == "api-timeout" else 2)
        start = time.monotonic()
        try:
            conn.request(method, path, b"{}" if method == "POST" else None, {"Authorization": bearer})
            response = conn.getresponse()
            body = json.loads(response.read(1024))
            if profile == "headers":
                return {"compliant": response.getheader("X-Content-Type-Options") == "nosniff"}
            return {"code": response.status, "order": body.get("order", 0),
                    "milliseconds": round((time.monotonic() - start) * 1000)}
        except TimeoutError:
            return {"status": "timeout"}
        finally:
            conn.close()
            thread.join(timeout=2)


def mobile(command):
    import os
    from pathlib import Path
    import re
    import subprocess
    target = command["target"]
    if not re.fullmatch(r"emulator-55[5-8][02468]", target):
        raise ValueError
    adb = Path(os.environ["ANDROID_HOME"]) / "platform-tools/adb.exe"

    def read(*args):
        return subprocess.check_output([adb, "-s", target, "shell", *args], timeout=12, text=True).strip()

    if read("getprop", "ro.kernel.qemu") != "1" or read("getprop", "sys.boot_completed") != "1":
        raise ValueError
    package = "com.qualivern.app"
    for name, expected in zip([package, package + ".test"], command["build"].split(":"), strict=True):
        path = read("pm", "path", name).removeprefix("package:")
        if not re.fullmatch(r"/data/app/[A-Za-z0-9_=./~-]+/base.apk", path) or ".." in path:
            raise ValueError
        if read("sha256sum", path).split()[0] != expected:
            raise ValueError
    log = read("am", "instrument", "-w", "-e", "class", package + ".CheckoutLabTest",
               package + ".test/androidx.test.runner.AndroidJUnitRunner")
    image = re.search(r"^INSTRUMENTATION_STATUS: qv_checkout=([a-zA-Z0-9+/=]+)", log, re.M)
    if not image or "INSTRUMENTATION_CODE: -1" not in log or package in read("dumpsys", "activity", "top"):
        raise ValueError
    return {"status": "passed" if "OK (1 test)" in log else "failed", "clean": True, "png": image[1]}


def run(command):
    profile = command["profile"]
    if profile == "mobile":
        return mobile(command)
    if profile in ("latency", "latency-slow", "headers", "api", "api-empty", "api-timeout"):
        return api(profile)
    if profile in ("web-verify", "access", "web", "web-regression", "web-moved"):
        return browser(profile)
    raise ValueError


if __name__ == "__main__":
    print(json.dumps(run(json.load(sys.stdin))))
