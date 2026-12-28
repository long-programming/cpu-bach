"""Optional KDE Google Cast output. Only expose the selected performance."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from ipaddress import IPv4Address
import re
import secrets
import socket
import struct
from threading import Event, Thread
from time import monotonic

from .sound import FRAME, RATE


def byte_range(value, size):
    """Return the half-open interval for a single HTTP byte range."""
    if value is None:
        return 0, size
    match = re.fullmatch(r"bytes=([0-9]{0,16})-([0-9]{0,16})", value.strip())
    if not match:
        raise ValueError
    left, right = match.groups()
    if left:
        start = int(left)
        end = min(size, int(right) + 1) if right else size
    else:
        start, end = max(0, size - int(right)), size
    if start >= end:
        raise ValueError
    return start, end


class WaveRequest(BaseHTTPRequestHandler):
    timeout = 10

    def log_message(self, *args):
        # Keep temporary URLs out of console output.
        pass

    def do_GET(self):
        if self.path != self.server.path:
            self.send_error(404)
            return
        size = self.server.size
        requested = self.headers.get("Range")
        try:
            start, end = byte_range(requested, size)
        except ValueError:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{size}")
            self.end_headers()
            return
        self.send_response(
            204 if self.command == "OPTIONS" else 206 if requested else 200
        )
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, HEAD, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Range")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Accept-Ranges", "bytes")
        if self.command != "OPTIONS":
            self.send_header("Content-Type", "audio/wav")
            self.send_header("Content-Length", str(end - start))
            if requested:
                self.send_header("Content-Range", f"bytes {start}-{end - 1}/{size}")
        self.end_headers()
        if self.command == "GET":
            try:
                for part in self.server.parts:
                    if end <= 0:
                        break
                    # Bound each write separately. A receiver can take minutes
                    # to drain a complete WAV as its playback buffer fills.
                    limit = min(end, len(part))
                    for offset in range(max(start, 0), limit, 65536):
                        if self.server.closed.is_set():
                            return
                        self.wfile.write(part[offset : min(limit, offset + 65536)])
                    start -= len(part)
                    end -= len(part)
            except OSError:
                pass  # Seeking cancels the old connection.

    do_HEAD = do_OPTIONS = do_GET


class WaveServer(ThreadingHTTPServer):
    def verify_request(self, request, address):
        return address[0] == self.peer


@contextmanager
def serve(peer, pcm):
    """Bind only to the route to this receiver. No files or extra PCM copies."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.connect((peer, 8009))
        local = probe.getsockname()[0]
    header = struct.pack(
        "<4sI8sIHHIIHH4sI",
        b"RIFF",
        36 + len(pcm),
        b"WAVEfmt ",
        16,
        1,
        2,
        RATE,
        RATE * FRAME,
        FRAME,
        16,
        b"data",
        len(pcm),
    )
    with WaveServer((local, 0), WaveRequest) as server:
        server.closed = Event()
        server.peer = peer
        server.parts = (header, memoryview(pcm))
        server.size = 44 + len(pcm)
        server.path = "/" + secrets.token_urlsafe(24) + ".wav"
        thread = Thread(target=server.serve_forever, args=(0.05,), daemon=True)
        thread.start()
        try:
            yield f"http://{local}:{server.server_port}{server.path}"
        finally:
            server.closed.set()
            server.shutdown()
            thread.join()


def discover(cancel):
    from pychromecast.discovery import CastBrowser, SimpleCastListener, create_zeroconf

    browser = CastBrowser(SimpleCastListener(), create_zeroconf())
    browser.start_discovery()
    try:
        cancel.wait(4)
        devices = list(browser.devices.values())
        return sorted(
            [d for d in devices if d.host and ":" not in d.host],
            key=lambda d: (d.friendly_name or d.host).casefold(),
        )
    finally:
        browser.stop_discovery()


def connect(device):
    from pychromecast import get_chromecast_from_host

    host = (
        device.host,
        device.port,
        device.uuid,
        device.model_name,
        device.friendly_name,
    )
    return get_chromecast_from_host(host, tries=1, timeout=5)


class Output:
    """Serialize receiver commands so an old stop cannot interrupt a new load."""

    def __init__(self, device):
        self.device = device
        self.name = device.friendly_name or device.host
        self.worker = ThreadPoolExecutor(1, thread_name_prefix="Cast")
        self.receiver = None

    def close(self):
        def disconnect():
            if self.receiver:
                self.receiver.disconnect(timeout=3)

        self.worker.submit(disconnect)
        self.worker.shutdown(wait=False)

    def stream(self, track):
        if track.cancel.is_set():
            return
        peer = str(IPv4Address(self.device.host))
        if self.receiver is None:
            self.receiver = connect(self.device)
            self.receiver.wait(timeout=8)
        if track.cancel.is_set():
            return
        media = self.receiver.media_controller
        with serve(peer, track.pcm) as url:
            try:
                media.play_media(
                    url,
                    "audio/wav",
                    stream_type="BUFFERED",
                    title=track.title,
                    current_time=track.position,
                    metadata={"metadataType": 3, "artist": "Partita"},
                )
                deadline = monotonic() + 20
                started = False
                while not track.cancel.wait(0.1):
                    status = media.status
                    if status.content_id != url:
                        if started:
                            raise RuntimeError(
                                "The receiver switched to another stream."
                            )
                    elif status.player_state == "IDLE":
                        if status.idle_reason == "FINISHED":
                            track.position = track.duration
                            return
                        raise RuntimeError("The receiver stopped playback.")
                    elif status.player_state in ("PLAYING", "PAUSED"):
                        started = True
                        deadline = monotonic() + 20
                        current = status.adjusted_current_time
                        if current is not None:
                            track.position = max(0, min(current, track.duration))
                        if not self.receiver.socket_client.is_connected:
                            raise RuntimeError("Lost contact with the receiver.")
                    if monotonic() > deadline:
                        raise RuntimeError(
                            "The receiver could not load the audio. Check Wi-Fi and firewall settings."
                        )
            finally:
                if (
                    media.status.content_id == url
                    and media.status.player_state != "IDLE"
                ):
                    media.stop(timeout=3)


class Track:
    def __init__(self, pcm, seconds, title):
        self.pcm = pcm
        self.duration = len(pcm) / (RATE * FRAME)
        self.position = seconds
        self.title = title
        self.cancel = Event()


class Player:
    """Same position and prepared-track interface as the SDL player."""

    def __init__(self, output, title):
        self.output = output
        self.title = title
        self.track = None
        self.following = None
        self.error = None

    def play(self, pcm, seconds):
        self.track = Track(pcm, seconds, self.title)
        self.task = self.output.worker.submit(self.output.stream, self.track)

    def elapsed(self):
        if self.task.done():
            self.error = self.task.exception()
        return self.track.position

    def append(self, pcm):
        self.following = pcm

    def advance(self):
        self.track.cancel.set()
        self.play(self.following, 0)
        self.following = None

    def close(self):
        if self.track:
            self.track.cancel.set()
        self.following = None
