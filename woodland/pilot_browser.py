"""Loopback browser input for a paused human study."""

from base64 import b64encode
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from queue import Empty, Queue
from secrets import token_urlsafe
from threading import Event, Lock, Thread

from . import shared_decisions as shared
from .pilot_briefing import DECISION_SCRIPT, STYLE, render_briefing


REFRESH_SCRIPT = "setTimeout(() => location.reload(), 1500);"
SCRIPT_HASHES = " ".join(
    "'sha256-" + b64encode(sha256(script.encode()).digest()).decode() + "'"
    for script in (DECISION_SCRIPT, REFRESH_SCRIPT)
)
CSP = (f"default-src 'none'; style-src 'unsafe-inline'; script-src {SCRIPT_HASHES}; "
       "connect-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
MAX_REQUEST = 12_000


class _Handler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(3)
        super().setup()

    def log_message(self, *args):
        # The unguessable session URL is private to the local participant.
        pass

    def _allowed(self):
        browser = self.server.browser
        return self.headers.get_all("Host") == [browser.host] and self.path == browser.path

    def _respond(self, status, body, content_type):
        wire = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(wire)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", CSP)
        self.end_headers()
        self.wfile.write(wire)

    def do_GET(self):
        if not self._allowed():
            self.send_error(404)
            return
        page, finished = self.server.browser.page()
        self._respond(200, page, "text/html")
        if finished:
            self.server.browser.finished_seen.set()

    def do_POST(self):
        browser = self.server.browser
        if not self._allowed() or self.headers.get_all("Origin") != [browser.origin]:
            self.send_error(403)
            return
        try:
            [size] = self.headers.get_all("Content-Length", [])
            length = int(size)
            if not 0 < length <= MAX_REQUEST or self.headers.get_content_type() != "application/json":
                raise ValueError
            body = self.rfile.read(length)
            if len(body) != length:
                raise ValueError
            payload = json.loads(body)
        except (ValueError, RecursionError, OSError):
            self._respond(400, '{"error":"The decision could not be read."}', "application/json")
            return
        status, error = browser.confirm(payload)
        self._respond(status, json.dumps({"error": error}), "application/json")


class BrowserParticipant:
    show = staticmethod(print)

    def __init__(self):
        self.path = "/" + token_urlsafe(24)
        self.lock = Lock()
        self.pending = Queue(maxsize=1)
        self.observation = None
        self.corrections = []
        self.finished = False
        self.finished_seen = Event()

    def __enter__(self):
        self.server = HTTPServer(("127.0.0.1", 0), _Handler)
        self.server.browser = self
        self.host = f"127.0.0.1:{self.server.server_port}"
        self.origin = "http://" + self.host
        self.url = self.origin + self.path
        self.worker = Thread(target=self.server.serve_forever, daemon=True)
        self.worker.start()
        return self

    def __exit__(self, *exc):
        self.server.shutdown()
        self.server.server_close()
        self.worker.join()

    def page(self):
        with self.lock:
            observation, finished = self.observation, self.finished
        if observation is not None:
            return render_briefing(observation, interactive=True), False
        message = "Session complete" if finished else "Preparing the next woodland view"
        detail = ("Your decisions and replays are saved. You can close this tab."
                  if finished else "The simulation is working. The briefing will appear here automatically.")
        refresh = "" if finished else f"<script>{REFRESH_SCRIPT}</script>"
        return (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
                f'<meta name="viewport" content="width=device-width, initial-scale=1">'
                f'<title>EVOLVE · {message}</title><style>{STYLE}</style></head>'
                f'<body><main><h1>{message}</h1><p>{detail}</p></main>{refresh}</body></html>'), finished

    def confirm(self, payload):
        with self.lock:
            if not isinstance(payload, dict) or set(payload) != {"tick", "choice"} or type(payload["tick"]) is not int:
                return 400, "The decision could not be read."
            if self.observation is None or payload["tick"] != self.observation["tick"]:
                return 409, "This decision has already moved on. Loading the current briefing."
            try:
                choice, _ = shared.validate(payload["choice"], self.observation)
            except (ValueError, TypeError, KeyError) as error:
                message = str(error) if isinstance(error, ValueError) else "Check the decision fields."
                if len(self.corrections) < 50:
                    self.corrections.append({"field": "confirmation", "reason": message})
                return 400, message
            self.pending.put_nowait((choice, {
                "human_workflow": "local_browser",
                "input_corrections": self.corrections,
            }))
            self.observation = None
            return 200, None

    def propose(self, observation):
        with self.lock:
            self.observation = observation
            self.corrections = []
        while True:
            try:
                return self.pending.get(timeout=.25)
            except Empty:
                pass

    def finish(self):
        with self.lock:
            self.finished = True
        self.finished_seen.wait(timeout=30)
