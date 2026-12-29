import io, unittest

from courier.export import write_csv


class ExportTest(unittest.TestCase):
    def test_writes_a_header_and_one_row_per_event(self):
        out = io.StringIO()
        write_csv([{"id": 1, "state": "failed", "attempts": 4, "payload": '"é"',
                    "created_at": 12.5, "target": "http://a/"}], out)
        self.assertEqual(out.getvalue(),
                         "id,state,bytes,created_at,target\n1,failed,4,12.5,http://a/\n")


if __name__ == "__main__":
    unittest.main()
