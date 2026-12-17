"""Open a URL in the running Camoucat server and solve the captcha on it."""

import json
import os
import sys
from urllib.request import urlopen

from captchakraken import solve_captcha_on_page
from playwright.sync_api import sync_playwright


def ws_endpoint() -> str:
    """CAMOUCAT_WS if set, otherwise ask the local server for its path."""
    if ws := os.environ.get("CAMOUCAT_WS"):
        return ws
    port = os.environ.get("CAMOUCAT_PORT", "9222")
    with urlopen(f"http://127.0.0.1:{port}/json", timeout=10) as response:
        path = json.load(response)["wsEndpointPath"]
    return f"ws://127.0.0.1:{port}{path}"


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("usage: solve <url>")

    with sync_playwright() as p:
        browser = p.firefox.connect(ws_endpoint())
        try:
            page = browser.new_page()
            page.goto(sys.argv[1])
            print(solve_captcha_on_page(page))
        finally:
            browser.close()


if __name__ == "__main__":
    main()
