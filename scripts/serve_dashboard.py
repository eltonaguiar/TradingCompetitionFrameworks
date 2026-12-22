"""Serve the competition dashboard locally with live-refreshable data.

Usage:
  python scripts/serve_dashboard.py            # http://127.0.0.1:8765
  python scripts/serve_dashboard.py --rebuild  # rebuild data.json before serving
  python scripts/serve_dashboard.py --refresh-command "python scripts/refresh_dashboard.py"

The page polls data.json every 30s, so re-running build_dashboard_feed.py (or
using --rebuild with an external watcher) updates the view without a reload.
With --refresh-command, POST /refresh runs that command (git pull + rebuild +
open-PR scan) and the page grows a Refresh button.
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
REFRESH_COMMAND = None
DIGEST_COMMAND = None


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=DASH, **kw)

    def end_headers(self):
        # data.json must never be cached, everything else may be
        if self.path.split("?")[0].endswith(("data.json", "calendar.json", "open_prs.json", "deploy_status.json")):
            self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_POST(self):
        if self.path.split("?")[0] == "/digest":
            self._run_cmd(DIGEST_COMMAND, "digest", {"file": "digest_prompt.md"})
            return
        if self.path.split("?")[0] != "/refresh":
            self.send_error(404)
            return
        self._run_cmd(REFRESH_COMMAND, "refresh", {})

    def _run_cmd(self, command, name, extra):
        if not command:
            self._json(503, {"ok": False, "error": "server started without --%s-command" % name})
            return
        try:
            p = subprocess.run(command, shell=True, cwd=ROOT,
                               capture_output=True, text=True, timeout=600)
            out = ((p.stdout or "") + (p.stderr or ""))[-4000:]
            payload = {"ok": p.returncode == 0, "returncode": p.returncode, "output": out}
            payload.update(extra)
            self._json(200 if p.returncode == 0 else 500, payload)
        except subprocess.TimeoutExpired:
            self._json(504, {"ok": False, "error": "%s timed out after 600s" % name})
        except OSError as exc:
            self._json(500, {"ok": False, "error": str(exc)})

    def _json(self, code, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--rebuild", action="store_true")
    ap.add_argument("--digest-command", default=None,
                    help="shell command run by POST /digest (e.g. 'python scripts/digest_prompt.py --out digest_prompt.md')")
    ap.add_argument("--refresh-command", default=None,
                    help="shell command run by POST /refresh (e.g. 'python scripts/refresh_dashboard.py')")
    ap.add_argument("--once", action="store_true", help="serve one request then exit (for tests)")
    args = ap.parse_args(argv)

    global REFRESH_COMMAND, DIGEST_COMMAND
    REFRESH_COMMAND = args.refresh_command
    DIGEST_COMMAND = args.digest_command

    if args.rebuild:
        subprocess.check_call([sys.executable, os.path.join(ROOT, "scripts", "build_dashboard_feed.py")])
        subprocess.check_call([sys.executable, os.path.join(ROOT, "scripts", "build_calendar_feed.py")])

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
