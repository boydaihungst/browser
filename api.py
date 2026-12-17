"""POST /content: URL in, rendered HTML out, using SeleniumBase's Pure CDP Mode.

Each request runs in its own worker process with a fresh browser, so a hung or
crashed browser can be killed without affecting the server.
"""

import hmac
import json
import os
import signal
import subprocess
import sys
import tempfile
import threading
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

PORT = int(os.environ.get("API_PORT", "3000"))
TOKEN = os.environ.get("API_TOKEN", "")
TIMEOUT = int(os.environ.get("API_TIMEOUT", "120"))
SLOTS = threading.BoundedSemaphore(int(os.environ.get("API_CONCURRENCY", "1")))
CHROME = os.environ.get("CHROME_PATH", "/usr/bin/chromium")
DISPLAY = ":99"


def worker() -> None:
    """Render one URL using SeleniumBase UC Mode."""
    from seleniumbase import SB

    body = json.load(sys.stdin)
    status, text = 502, "browser worker exited early, see the container logs"

    try:
        with SB(
            uc=True,
            headless=False,
            incognito=True,
            binary_location=CHROME,
            proxy=os.environ.get("PROXY") or None,
            xvfb=True,
            window_size="1920,1080",
            locale="en",
        ) as sb:
            sb.goto(body["url"])  # in UC Mode this activates CDP Mode

            if delay := body.get("waitForTimeout"):
                sb.sleep(min(float(delay), 60_000) / 1000)

            if body.get("solve") is True:
                sb.solve_captcha()

            # Support both string and object formats.
            wait = body.get("waitForSelector")
            if wait:
                if isinstance(wait, str):
                    selector = wait
                    timeout = 30_000
                elif isinstance(wait, dict):
                    selector = wait.get("selector")
                    timeout = wait.get("timeout", 30_000)
                else:
                    raise ValueError("waitForSelector must be a string or object")

                if not selector:
                    raise ValueError("waitForSelector selector is required")

                try:
                    sb.wait_for_element_visible(
                        selector,
                        timeout=float(timeout) / 1000,
                    )
                except Exception:
                    status = 408
                    text = f"selector not found: {selector}"

            if sb.get_current_url().startswith("chrome-error://"):
                status, text = 502, "the browser could not load the page"
            elif status != 408:
                # Not sb.driver.page_source: WebDriver is disconnected here.
                status, text = 200, sb.get_page_source()

    except Exception as exc:
        traceback.print_exc()  # also show it in the container logs
        status = 502
        text = f"browser worker error: {type(exc).__name__}: {exc}"

    finally:
        Path("result.json").write_text(json.dumps([status, text]))


def render(body: dict) -> tuple[int, str]:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        process = subprocess.Popen(
            [sys.executable, os.path.abspath(__file__), "--worker"],
            cwd=tmp,  # SeleniumBase writes its working files here
            stdin=subprocess.PIPE,
            stdout=sys.stderr,
            start_new_session=True,
        )
        try:
            process.communicate(json.dumps(body).encode(), timeout=TIMEOUT)
        except subprocess.TimeoutExpired:
            return 408, f"no result within {TIMEOUT} seconds"
        finally:
            try:  # also removes any browser process left behind
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()

        try:
            status, text = json.loads(Path(tmp, "result.json").read_text())
        except FileNotFoundError:
            return 502, "browser worker failed, see the container logs"
        return status, text


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # for slow or stalled clients

    def reply(self, status, text, content_type="text/plain"):
        data = text.encode("utf-8", "replace")
        self.send_response(status)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        url = urlsplit(self.path)
        if url.path != "/content":
            return self.reply(404, "not found")
        token = parse_qs(url.query).get("token", [""])[0]
        if TOKEN and not hmac.compare_digest(token.encode(), TOKEN.encode()):
            return self.reply(401, "bad or missing token")

        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= 65536:
                raise ValueError
            body = json.loads(self.rfile.read(length))
            # http(s) only, so file:// can't read the container's files.
            if urlsplit(body["url"]).scheme not in ("http", "https"):
                raise ValueError
        except (ValueError, KeyError, TypeError, AttributeError):
            return self.reply(400, 'send JSON like {"url": "https://example.com"}')

        if not SLOTS.acquire(timeout=30):
            return self.reply(429, "busy, try again")
        try:
            status, text = render(body)
        finally:
            SLOTS.release()
        self.reply(status, text, "text/html" if status == 200 else "text/plain")

    def log_request(self, code="-", size="-"):
        # The default log line would include ?token=.
        self.log_message("%s %s %s", self.command, urlsplit(self.path).path, code)


def main() -> None:
    # A restarted container keeps /tmp, and a stale lock would stop Xvfb.
    Path(f"/tmp/.X{DISPLAY[1:]}-lock").unlink(missing_ok=True)
    xvfb = subprocess.Popen(
        ["Xvfb", DISPLAY, "-screen", "0", "1920x1080x24", "-nolisten", "tcp"]
    )
    os.environ["DISPLAY"] = DISPLAY

    def stop_with_xvfb() -> None:
        xvfb.wait()  # without a display nothing works: exit and get restarted
        os._exit(1)

    threading.Thread(target=stop_with_xvfb, daemon=True).start()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()


if __name__ == "__main__":
    worker() if "--worker" in sys.argv else main()
