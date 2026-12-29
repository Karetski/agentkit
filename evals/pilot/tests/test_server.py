import json, tempfile, threading, unittest, urllib.error, urllib.request

from courier.server import make_server
from courier.store import Store


class ServerTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.server = make_server(Store(folder.name), 0)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def request(self, path, body=None):
        url = "http://127.0.0.1:%d%s" % (self.server.server_port, path)
        try:
            with urllib.request.urlopen(url, body, timeout=5) as response:
                return response.status, response.read().decode()
        except urllib.error.HTTPError as error:
            with error:
                return error.code, error.read().decode()

    def test_accepted_event_is_listed(self):
        body = json.dumps({"target": "http://127.0.0.1:9/", "payload": [1]}).encode()
        status, text = self.request("/events", body)
        self.assertEqual(status, 202)
        event, = json.loads(self.request("/events")[1])
        self.assertEqual((event["id"], event["payload"]), (json.loads(text)["id"], [1]))

    def test_same_request_twice_returns_the_original_id(self):
        body = b'{"target": "http://127.0.0.1:9/", "payload": 1}'
        first = self.request("/events", body)
        second = self.request("/events", body)
        self.assertEqual((first[0], second[0]), (202, 200))
        self.assertEqual(first[1], second[1])

    def test_invalid_event_is_rejected(self):
        self.assertEqual(self.request("/events", b"nope")[0], 400)

    def test_status_page_counts_events(self):
        self.request("/events", b'{"target": "http://127.0.0.1:9/", "payload": 1}')
        self.assertIn("<td>pending</td><td>1</td>", self.request("/")[1])

    def test_health(self):
        self.assertEqual(json.loads(self.request("/health")[1])["status"], "ok")


if __name__ == "__main__":
    unittest.main()
