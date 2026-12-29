import tempfile, unittest
from unittest import mock

from courier import worker
from courier.store import Store


class WorkerTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = Store(folder.name)
        for number in range(3):
            self.store.add({"target": "http://127.0.0.1:9/", "payload": number}, str(number))

    def run_worker(self, statuses, **options):
        with mock.patch.object(worker, "post", side_effect=statuses) as post:
            subject = worker.Worker(self.store, backoff=0, **options)
            while subject.run_once():
                pass
        return post.call_args_list

    def states(self):
        return [event["state"] for event in self.store.events()]

    def test_single_mode_sends_one_event_per_request(self):
        calls = self.run_worker([200] * 3)
        self.assertEqual([c[0][1]["payload"] for c in calls], [0, 1, 2])
        self.assertEqual(self.states(), ["delivered"] * 3)

    def test_batch_mode_sends_events_together(self):
        calls = self.run_worker([200], mode="batch")
        self.assertEqual([m["payload"] for m in calls[0][0][1]], [0, 1, 2])
        self.assertEqual(self.states(), ["delivered"] * 3)

    def test_failure_is_retried_until_it_succeeds(self):
        self.run_worker([500, None, 200, 200, 200])
        self.assertEqual(self.states(), ["delivered"] * 3)
        self.assertEqual(sum(e["attempts"] for e in self.store.events()), 5)

    def test_event_fails_after_the_last_attempt(self):
        self.run_worker([500] * 6, max_attempts=2)
        self.assertEqual(self.states(), ["failed"] * 3)


if __name__ == "__main__":
    unittest.main()
