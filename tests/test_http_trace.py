import io
import unittest

from matchpulse.http_trace import read_event_ids


class HttpTrace(unittest.TestCase):
    def test_fails_on_eof_before_the_sample(self):
        with self.assertRaisesRegex(RuntimeError, "ended before the expected sample"):
            read_event_ids(io.BytesIO(b"id: 7\n\n"))

    def test_fails_on_eof_inside_a_recovery_frame(self):
        with self.assertRaisesRegex(RuntimeError, "ended inside a recovery frame"):
            read_event_ids(io.BytesIO(b"id: 7\nevent: recovery\ndata: report\n"))

    def test_recovery_consumes_exactly_one_frame_for_lf_and_crlf(self):
        for separator in (b"\n", b"\r\n"):
            with self.subTest(separator=separator):
                wire = io.BytesIO(separator.join(
                    (b"id: 7", b"event: recovery", b"data: report", b"", b"id: 8", b"")
                ))
                self.assertEqual(read_event_ids(wire), [7])
                self.assertEqual(wire.readline(), b"id: 8" + separator)

    def test_regular_event_sampling_stops_after_the_requested_count(self):
        wire = io.BytesIO(b"id: 7\n\nid: 9\n\nid: 11\n\n")
        self.assertEqual(read_event_ids(wire, count=2), [7, 9])
        self.assertEqual(wire.read(), b"\nid: 11\n\n")
