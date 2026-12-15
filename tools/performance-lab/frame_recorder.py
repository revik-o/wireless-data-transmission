import re
import signal
import subprocess
import threading
import time
from dataclasses import dataclass

from frame_analysis import RecordedFrame

NANOSECONDS_PER_MICROSECOND = 1_000
PRESENTATION_TIMESTAMP_PATTERN = re.compile(r"\bpts:(\d+)\b")


class RecordingError(Exception):
    pass


def pair_frames_with_timestamps(frame_pixels: list[bytes], timestamps_nanoseconds: list[int]) -> list[RecordedFrame]:
    missing_frames = len(timestamps_nanoseconds) - len(frame_pixels)
    if missing_frames not in (0, 1):
        raise RecordingError(
            f"the recording has {len(frame_pixels)} frames but {len(timestamps_nanoseconds)} timestamps, "
            "so frames and times cannot be paired"
        )
    return [
        RecordedFrame(timestamp_nanoseconds=timestamp, pixels=pixels)
        for timestamp, pixels in zip(timestamps_nanoseconds, frame_pixels)
    ]


@dataclass(frozen=True, kw_only=True)
class RecordingSettings:
    ffmpeg_path: str
    display: str
    screen_width: int
    screen_height: int
    frames_per_second: int
    scale_divisor: int

    @property
    def frame_width(self) -> int:
        return self.screen_width // self.scale_divisor

    @property
    def frame_height(self) -> int:
        return self.screen_height // self.scale_divisor

    def command(self) -> list[str]:
        return [
            self.ffmpeg_path,
            "-hide_banner",
            "-nostats",
            "-loglevel",
            "info",
            "-f",
            "x11grab",
            "-framerate",
            str(self.frames_per_second),
            "-video_size",
            f"{self.screen_width}x{self.screen_height}",
            "-draw_mouse",
            "0",
            "-i",
            f"{self.display}.0",
            "-copyts",
            "-fps_mode",
            "passthrough",
            "-vf",
            f"scale={self.frame_width}:{self.frame_height}:flags=area,format=gray,showinfo",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "gray",
            "pipe:1",
        ]


class FrameRecorder:
    STOP_TIMEOUT_SECONDS = 10

    def __init__(self, settings: RecordingSettings):
        self._settings = settings
        self._process: subprocess.Popen | None = None
        self._condition = threading.Condition()
        self._frame_pixels: list[bytes] = []
        self._timestamps_nanoseconds: list[int] = []
        self._realtime_to_monotonic_nanoseconds = 0
        self._readers: list[threading.Thread] = []

    @property
    def frame_width(self) -> int:
        return self._settings.frame_width

    @property
    def frame_height(self) -> int:
        return self._settings.frame_height

    def start(self, first_frame_timeout_seconds: float) -> None:
        self._realtime_to_monotonic_nanoseconds = time.clock_gettime_ns(time.CLOCK_REALTIME) - time.clock_gettime_ns(
            time.CLOCK_MONOTONIC
        )
        try:
            self._process = subprocess.Popen(
                self._settings.command(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL
            )
        except OSError as failure:
            raise RecordingError(f"ffmpeg could not be started: {failure}") from failure
        self._readers = [
            threading.Thread(target=self._read_frames, daemon=True),
            threading.Thread(target=self._read_timestamps, daemon=True),
        ]
        for reader in self._readers:
            reader.start()
        with self._condition:
            first_frame_arrived = self._condition.wait_for(
                lambda: bool(self._timestamps_nanoseconds) and bool(self._frame_pixels), timeout=first_frame_timeout_seconds
            )
        if not first_frame_arrived:
            self.stop()
            raise RecordingError("ffmpeg produced no frame in time")

    def _read_frames(self) -> None:
        frame_size = self._settings.frame_width * self._settings.frame_height
        stream = self._process.stdout
        while True:
            pixels = stream.read(frame_size)
            if len(pixels) < frame_size:
                break
            with self._condition:
                self._frame_pixels.append(pixels)
                self._condition.notify_all()

    def _read_timestamps(self) -> None:
        for line in self._process.stderr:
            match = PRESENTATION_TIMESTAMP_PATTERN.search(line.decode(errors="replace"))
            if match is None:
                continue
            realtime_nanoseconds = int(match.group(1)) * NANOSECONDS_PER_MICROSECOND
            with self._condition:
                self._timestamps_nanoseconds.append(realtime_nanoseconds - self._realtime_to_monotonic_nanoseconds)
                self._condition.notify_all()

    def wait_until_recorded(self, monotonic_nanoseconds: int, timeout_seconds: float) -> bool:
        with self._condition:
            return self._condition.wait_for(
                lambda: bool(self._timestamps_nanoseconds) and self._timestamps_nanoseconds[-1] >= monotonic_nanoseconds,
                timeout=timeout_seconds,
            )

    def stop(self) -> list[RecordedFrame]:
        process = self._process
        if process is None:
            return []
        if process.poll() is None:
            process.send_signal(signal.SIGINT)
        try:
            process.wait(timeout=self.STOP_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
        for reader in self._readers:
            reader.join(timeout=self.STOP_TIMEOUT_SECONDS)
        self._process = None
        with self._condition:
            return pair_frames_with_timestamps(self._frame_pixels, self._timestamps_nanoseconds)
