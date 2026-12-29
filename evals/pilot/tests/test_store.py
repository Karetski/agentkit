import tempfile, unittest

from courier.store import InvalidEvent, Store, parse_event

EVENT = {"target": "http://127.0.0.1:9/", "payload": {"order": 1}}


class ParseEvent(unittest.TestCase):
    def test_accepts_a_target_and_payload(self):
        self.assertEqual(parse_event('{"target": "http://a/", "payload": 1}')["payload"], 1)

    def test_rejects_anything_else(self):
        for text in ("nope", "[]", '{"target": "http://a/"}', '{"target": "a", "payload": 1}'):
            with self.subTest(text), self.assertRaises(InvalidEvent):
                parse_event(text)


class StoreTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = Store(folder.name)

    def test_events_survive_reopening(self):
        self.store.add(EVENT, "a")
        self.assertEqual(len(Store(self.store.path.rsplit("/", 1)[0]).events()), 1)

    def test_known_key_returns_the_original_id(self):
        first, created = self.store.add(EVENT, "a")
        self.assertTrue(created)
        self.assertEqual(self.store.add(EVENT, "a"), (first, False))

    def test_claimed_event_is_not_claimed_twice(self):
        self.store.add(EVENT, "a")
        self.assertEqual(len(self.store.claim("one", 5)), 1)
        self.assertEqual(self.store.claim("two", 5), [])

    def test_claim_groups_events_by_target(self):
        self.store.add(EVENT, "a")
        self.store.add(dict(EVENT, target="http://127.0.0.1:10/"), "b")
        self.store.add(EVENT, "c")
        self.assertEqual([e["id"] for e in self.store.claim("one", 5)], [1, 3])

    def test_retry_applies_only_to_failed_events(self):
        event_id = self.store.add(EVENT, "a")[0]
        self.assertFalse(self.store.retry(event_id))
        self.store.claim("one", 1)
        self.store.finish("one", event_id, "failed")
        self.assertTrue(self.store.retry(event_id))
        event = self.store.events()[0]
        self.assertEqual((event["state"], event["attempts"]), ("pending", 0))


if __name__ == "__main__":
    unittest.main()
