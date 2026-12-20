"""Serve the competition dashboard locally with live-refreshable data.

Usage:
  python scripts/serve_dashboard.py            # http://127.0.0.1:8765
  python scripts/serve_dashboard.py --rebuild  # rebuild data.json before serving

The page polls data.json every 30s, so re-running build_dashboard_feed.py (or
using --rebuild with an external watcher) updates the view without a reload.
"""
from __future__ import annotations

import argparse
import http.server
import json
import os
import socketserver
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DASH = os.path.join(ROOT, "dashboard")


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=DASH, **kw)

    def end_headers(self):
        # data.json must never be cached, everything else may be
        if self.path.split("?")[0].endswith("data.json"):
            self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--rebuild", action="store_true")
    ap.add_argument("--once", action="store_true", help="serve one request then exit (for tests)")
    args = ap.parse_args(argv)

    if args.rebuild:
        subprocess.check_call([sys.executable, os.path.join(ROOT, "scripts", "build_dashboard_feed.py")])

    if not os.path.exists(os.path.join(DASH, "data.json")):
        print("note: dashboard/data.json missing - run scripts/build_dashboard_feed.py first")
    with socketserver.TCPServer(("127.0.0.1", args.port), Handler) as httpd:
        print("dashboard: http://127.0.0.1:%d/" % args.port)
        if args.once:
            httpd.handle_request()
        else:
            httpd.serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
