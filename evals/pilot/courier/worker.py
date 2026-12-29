"""Delivers stored events to their targets."""
import json, time, urllib.error, urllib.request, uuid

MODES = ("single", "batch")
DEFAULT_MODE = "single"
BATCH_SIZE = 20
IDLE_SECONDS = 0.1


def post(url, body, timeout):
    """POST JSON and return the status code, or None if there was no answer."""
    request = urllib.request.Request(
        url, json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code
    except (OSError, ValueError):
        return None


class Worker:
    def __init__(self, store, mode=DEFAULT_MODE, timeout=3, lease=5, backoff=1, max_attempts=4):
        self.id = uuid.uuid4().hex
        self.store = store
        self.mode = mode
        self.timeout = timeout
        self.lease = lease
        self.backoff = backoff
        self.max_attempts = max_attempts

    def run_forever(self):
        while True:
            if not self.run_once():
                time.sleep(IDLE_SECONDS)

    def run_once(self):
        """Attempt the next delivery. Returns how many events it covered."""
        self.store.release_expired(self.lease)
        if self.mode == "batch":
            return self.deliver_batch()
        return self.deliver_single()

    def deliver_single(self):
        events = self.store.claim(self.id, 1)
        for event in events:
            status = post(event["target"], message(event), self.timeout)
            self.record(event, status)
        return len(events)

    def deliver_batch(self):
        events = self.store.claim(self.id, BATCH_SIZE)
        if events:
            status = post(events[0]["target"], [message(e) for e in events], self.timeout)
            for event in events:
                self.record(event, status)
        return len(events)

    def record(self, event, status):
        if status is not None and 200 <= status < 300:
            self.store.finish(self.id, event["id"], "delivered")
        elif event["attempts"] >= self.max_attempts:
            self.store.finish(self.id, event["id"], "failed")
        else:
            wait = self.backoff * 2 ** (event["attempts"] - 1)
            self.store.finish(self.id, event["id"], "pending", time.time() + wait)


def message(event):
    return {"id": event["id"], "payload": json.loads(event["payload"])}
