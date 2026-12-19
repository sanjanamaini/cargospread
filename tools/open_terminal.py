"""Open the Cargospread terminal: refresh market prices if they are stale, serve the page, open the browser.

    make open                       (or double-click "Open Cargospread.command")
    python tools/open_terminal.py --max-age-hours 6 --port 8761 [--no-browser] [--refresh-only]

Only the market prices (MON and DESK, from Yahoo Finance, kept on this machine) are refreshed here.
The study data behind the findings is refreshed on purpose with `make data all`, so results never change silently.
"""
import argparse
import functools
import http.server
import json
import socket
import sys
import threading
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def price_age_hours():
    meta = ROOT / "data" / "yahoo" / "meta.json"
    if not meta.exists() or not (ROOT / "web" / "desk.json").exists():
        return None
    m = json.loads(meta.read_text())
    if "fetched_at" not in m:
        return None
    return (time.time() - m["fetched_at"]) / 3600


def refresh_prices():
    from cargospread import desk, yahoo
    yahoo.main()
    desk.main()


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def port_in_use(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(("127.0.0.1", port)) == 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-age-hours", type=float, default=6)
    ap.add_argument("--port", type=int, default=8761)
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--refresh-only", action="store_true")
    a = ap.parse_args()

    age = price_age_hours()
    if age is None or age > a.max_age_hours:
        print("market prices", "missing" if age is None else f"{age:.1f} hours old", "- refreshing from Yahoo Finance (own research only)")
        try:
            refresh_prices()
        except Exception as e:  # no network: open with what is there
            print("refresh failed, opening with the last prices:", e)
    else:
        print(f"market prices are {age:.1f} hours old - fresh enough")
    if a.refresh_only:
        return

    url = f"http://127.0.0.1:{a.port}/#home"
    started = False
    if port_in_use(a.port):
        print("terminal already running:", url)
    else:
        handler = functools.partial(QuietHandler, directory=str(ROOT / "web"))
        server = http.server.ThreadingHTTPServer(("127.0.0.1", a.port), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        started = True
        print("Cargospread terminal:", url, "(press Ctrl+C to stop)")
    if not a.no_browser:
        webbrowser.open(url)
    if not started:  # another window already serves it: just open the page and leave
        return
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        print("stopped")


if __name__ == "__main__":
    main()
