"""Test the KDE WAV endpoint and Cast state machine without a network speaker."""

import http.client
import io
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from urllib.parse import urlsplit
import wave
from time import monotonic, sleep

from partita import cast


def fetch(url, method="GET", byte_range=None):
    path = urlsplit(url)
    conn = http.client.HTTPConnection(path.hostname, path.port, timeout=2)
    try:
        conn.request(
            method,
            path.path,
            headers={} if byte_range is None else {"Range": byte_range},
        )
        response = conn.getresponse()
        return response.status, dict(response.getheaders()), response.read()
    finally:
        conn.close()


def until(check):
    end = monotonic() + 3
    while not check():
        if monotonic() > end:
            raise AssertionError("Timed out waiting for Cast")
        sleep(0.01)


class Receiver:
    def __init__(self):
        self.media_controller = self
        self.status = SimpleNamespace(
            content_id=None, player_state="IDLE", idle_reason=None
        )
        self.socket_client = SimpleNamespace(is_connected=True)
        self.loads = []
        self.stops = 0
        self.closed = False

    def wait(self, timeout):
        pass

    def play_media(self, url, kind, **options):
        status, headers, pcm = fetch(url)
        assert status == 200 and kind == headers["Content-Type"] == "audio/wav"
        self.status.content_id = url
        self.status.player_state = "PLAYING"
        self.status.adjusted_current_time = options["current_time"]
        self.loads.append((url, options, pcm[44:]))

    def stop(self, timeout):
        self.stops += 1
        self.status.player_state = "IDLE"

    def disconnect(self, timeout):
        self.closed = True


class CastTests(TestCase):
    def test_stream(self):
        pcm = bytes(range(256)) * 1024
        with cast.serve("127.0.0.1", pcm) as url:
            status, headers, full = fetch(url)
            self.assertEqual(status, 200)
            self.assertEqual(int(headers["Content-Length"]), len(full))
            with wave.open(io.BytesIO(full)) as w:
                self.assertEqual(
                    (w.getnchannels(), w.getsampwidth(), w.getframerate()),
                    (2, 2, 44100),
                )
                self.assertEqual(w.readframes(w.getnframes()), pcm)
            self.assertEqual(fetch(url, "HEAD")[2], b"")
            self.assertEqual(fetch(url, "OPTIONS")[0], 204)
            self.assertEqual(fetch(url + "x")[0], 404)
            for r, expected in [
                ("0-43", full[:44]),
                ("40-70", full[40:71]),
                ("111-", full[111:]),
                ("-111", full[-111:]),
                ("100-999999", full[100:]),
            ]:
                code, headers, data = fetch(url, byte_range="bytes=" + r)
                self.assertEqual(code, 206)
                self.assertEqual(data, expected)
                self.assertTrue(headers["Content-Range"].endswith("/" + str(len(full))))
            for r in ["999999-", "100-3", "-0", "0-1,3-5", "-", "nonsense"]:
                self.assertEqual(fetch(url, byte_range="bytes=" + r)[0], 416)
        with self.assertRaises(OSError):
            fetch(url)
        self.assertFalse(
            cast.WaveServer.verify_request(
                SimpleNamespace(peer="127.0.0.1"), None, ("127.0.0.2", 3)
            )
        )

    def setUp(self):
        self.receiver = Receiver()
        self.output = cast.Output(
            SimpleNamespace(host="127.0.0.1", friendly_name="Test speaker")
        )
        self.addCleanup(self.output.close)
        self.player = cast.Player(self.output, "Study")
        self.addCleanup(self.player.close)
        patcher = patch("partita.cast.connect", return_value=self.receiver)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_play_advance_disconnect(self):
        p, r = self.player, self.receiver
        pcm = bytes(44100 * 4)
        p.play(pcm, 0.2)
        until(lambda: len(r.loads) == 1)
        self.assertEqual(r.loads[0][2], pcm)
        self.assertEqual(r.loads[0][1]["current_time"], 0.2)
        r.status.adjusted_current_time = 0.45
        until(lambda: p.elapsed() == 0.45)
        p.append(pcm[:500])
        r.status.idle_reason = "FINISHED"
        r.status.player_state = "IDLE"
        until(lambda: p.elapsed() == 1)
        p.advance()
        until(lambda: len(r.loads) == 2)
        self.assertNotEqual(r.loads[0][0], r.loads[1][0])
        self.assertEqual(r.loads[1][2], pcm[:500])
        p.close()
        p.task.result(2)
        self.assertEqual(r.stops, 1)
        with self.assertRaises(OSError):
            fetch(r.loads[1][0])

    def test_receiver_takeover(self):
        p, r = self.player, self.receiver
        p.play(bytes(44100 * 4), 0)
        until(lambda: r.loads)
        r.status.adjusted_current_time = 0.45
        until(lambda: p.elapsed() == 0.45)
        r.status.content_id = "another-app"
        with self.assertRaisesRegex(RuntimeError, "switched"):
            p.task.result(2)
        self.assertEqual(r.stops, 0)
        self.assertEqual(p.elapsed(), 0.45)
        self.assertIsNotNone(p.error)
