#!/usr/bin/env python3
"""A local delivery target that records what it receives.

Accepts one event as a JSON object, or up to 20 events as a JSON array. Larger
arrays are answered with 413. Every request is appended to the log as one JSON
line: {"status": <code>, "events": [...]}. The status is "disconnected" if the
sender went away before the answer; the events then do not count as received.
"""
import argparse, json, select, socket, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MAX_BATCH = 20


def make_sink(port, log_path, status=200, fail_first=0, delay=0):
    lock = threading.Lock()
    remaining = [fail_first]

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            events = body if isinstance(body, list) else [body]
            answer = self.answer(events)
            with lock, open(log_path, "a", encoding="utf-8") as log:
                log.write(json.dumps({"status": answer, "events": events}) + "\n")
            if answer != "disconnected":
                self.send_response(answer)
                self.send_header("Content-Length", "0")
                self.end_headers()

        def answer(self, events):
            if len(events) > MAX_BATCH:
                return 413
            time.sleep(delay * len(events))
            if self.sender_left():
                return "disconnected"
            with lock:
                if remaining[0] > 0:
                    remaining[0] -= 1
                    return 500
            return status

        def sender_left(self):
            readable = select.select([self.connection], [], [], 0)[0]
            return bool(readable) and self.connection.recv(1, socket.MSG_PEEK) == b""

        def log_message(self, *args):
            pass

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", type=int, default=9090)
    parser.add_argument("--log", default="sink.jsonl")
    parser.add_argument("--status", type=int, default=200, help="answer with this status")
    parser.add_argument("--fail-first", type=int, default=0, help="answer 500 this many times first")
    parser.add_argument("--delay", type=float, default=0, help="seconds of work per event")
    args = parser.parse_args()
    sink = make_sink(args.port, args.log, args.status, args.fail_first, args.delay)
    print("sink listening on http://127.0.0.1:%d" % sink.server_port, flush=True)
    try:
        sink.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
