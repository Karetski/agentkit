#!/usr/bin/env python3
"""Compare delivery modes against a local target that takes 2 ms per event.

Usage: python3 -m tools.benchmark [events]
"""
import os, sys, tempfile, threading, time

from courier.store import Store
from courier.worker import MODES, Worker
from tools.sink import make_sink


def measure(mode, count):
    with tempfile.TemporaryDirectory() as folder:
        sink = make_sink(0, os.path.join(folder, "sink.jsonl"), delay=0.002)
        threading.Thread(target=sink.serve_forever, daemon=True).start()
        store = Store(folder)
        for number in range(count):
            event = {"target": "http://127.0.0.1:%d/" % sink.server_port,
                     "payload": {"number": number}}
            store.add(event, key=str(number))
        worker = Worker(store, mode)
        start = time.perf_counter()
        while store.counts()["pending"]:
            worker.run_once()
        elapsed = time.perf_counter() - start
        sink.shutdown()
        sink.server_close()
    return count / elapsed


def main():
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    rates = {mode: measure(mode, count) for mode in MODES}
    for mode, rate in rates.items():
        print("%-6s %8.0f events/s" % (mode, rate))
    print("batch is %.1fx as fast as single" % (rates["batch"] / rates["single"]))


if __name__ == "__main__":
    main()
