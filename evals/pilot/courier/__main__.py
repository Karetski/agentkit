"""Command line: python3 -m courier <command>."""
import argparse, json, sys, threading, urllib.error, urllib.request

from .export import write_csv
from .server import make_server
from .store import InvalidEvent, Store, event_key, parse_event
from .worker import DEFAULT_MODE, MODES, Worker


def serve(args):
    if args.lease <= args.timeout:
        sys.exit("--lease must be longer than --timeout")
    store = Store(args.data)
    server = make_server(store, args.port)
    worker = Worker(store, args.mode, args.timeout, args.lease, args.backoff, args.max_attempts)
    threading.Thread(target=worker.run_forever, daemon=True).start()
    print("courier listening on http://127.0.0.1:%d" % server.server_port, flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


def send(args):
    try:
        payload = json.loads(args.payload)
    except ValueError:
        sys.exit("payload is not valid JSON")
    body = json.dumps({"target": args.target, "payload": payload}).encode()
    url = "http://127.0.0.1:%d/events" % args.port
    try:
        with urllib.request.urlopen(urllib.request.Request(url, body), timeout=10) as response:
            print(json.load(response)["id"])
    except urllib.error.HTTPError as error:
        sys.exit(json.load(error)["error"])
    except OSError as error:
        sys.exit("cannot reach courier at %s: %s" % (url, error))


def import_file(args):
    store = Store(args.data)
    added = known = 0
    with open(args.file, encoding="utf-8") as lines:
        for number, line in enumerate(lines, 1):
            if not line.strip():
                continue
            try:
                event = parse_event(line)
            except InvalidEvent as error:
                sys.exit("line %d: %s (%d events added before it)" % (number, error, added))
            created = store.add(event, event_key(event))[1]
            added += created
            known += not created
    print("added %d, already known %d" % (added, known))


def list_events(args):
    for event in Store(args.data).events():
        print("%(id)d\t%(state)s\tattempts=%(attempts)d\t%(target)s" % event)


def retry(args):
    if not Store(args.data).retry(args.id):
        sys.exit("event %d is not a failed event" % args.id)
    print("event %d is pending" % args.id)


def export(args):
    write_csv(Store(args.data).events(), sys.stdout)


def main():
    parser = argparse.ArgumentParser(prog="courier")
    commands = parser.add_subparsers(dest="command", required=True)
    data = argparse.ArgumentParser(add_help=False)
    data.add_argument("--data", default="data", help="data directory (default: data)")
    port = argparse.ArgumentParser(add_help=False)
    port.add_argument("--port", type=int, default=8080)

    p = commands.add_parser("serve", parents=[data, port], help="run the server and its worker")
    p.add_argument("--mode", choices=MODES, default=DEFAULT_MODE)
    p.add_argument("--timeout", type=float, default=3, help="seconds to wait for a target")
    p.add_argument("--lease", type=float, default=5, help="seconds before a claim is released")
    p.add_argument("--backoff", type=float, default=1, help="seconds before the first retry")
    p.add_argument("--max-attempts", type=int, default=4)
    p.set_defaults(run=serve)

    p = commands.add_parser("send", parents=[port], help="send one event to a running server")
    p.add_argument("target")
    p.add_argument("payload", help="JSON value")
    p.set_defaults(run=send)

    p = commands.add_parser("import", parents=[data], help="add events from a JSON Lines file")
    p.add_argument("file")
    p.set_defaults(run=import_file)

    p = commands.add_parser("list", parents=[data], help="list events")
    p.set_defaults(run=list_events)

    p = commands.add_parser("retry", parents=[data], help="queue a failed event again")
    p.add_argument("id", type=int)
    p.set_defaults(run=retry)

    p = commands.add_parser("export", parents=[data], help="print all events")
    p.add_argument("--csv", action="store_true", required=True)
    p.set_defaults(run=export)

    args = parser.parse_args()
    args.run(args)


main()
