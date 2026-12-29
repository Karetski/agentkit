"""HTTP API and status page."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .store import InvalidEvent, event_key, parse_event

PAGE = """<!doctype html>
<title>courier</title>
<h1>courier</h1>
<table>
<tr><th>State</th><th>Events</th></tr>
%s
</table>
"""


def public(event):
    return {
        "id": event["id"],
        "state": event["state"],
        "attempts": event["attempts"],
        "target": event["target"],
        "payload": json.loads(event["payload"]),
    }


def make_server(store, port):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/":
                rows = "\n".join("<tr><td>%s</td><td>%d</td></tr>" % item
                                 for item in store.counts().items())
                self.reply(200, PAGE % rows, "text/html; charset=utf-8")
            elif self.path == "/health":
                self.reply_json(200, {"status": "ok", "database": store.path})
            elif self.path == "/events":
                self.reply_json(200, [public(event) for event in store.events()])
            else:
                self.reply_json(404, {"error": "not found"})

        def do_POST(self):
            if self.path != "/events":
                return self.reply_json(404, {"error": "not found"})
            body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            try:
                event = parse_event(body)
            except InvalidEvent as error:
                return self.reply_json(400, {"error": str(error)})
            event_id, created = store.add(event, event_key(event))
            self.reply_json(202 if created else 200, {"id": event_id})

        def reply_json(self, status, value):
            self.reply(status, json.dumps(value) + "\n", "application/json")

        def reply(self, status, text, content_type):
            data = text.encode()
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)
