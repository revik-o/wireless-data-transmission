from dataclasses import dataclass

from startup_metrics import FADE_MILLISECONDS, NANOSECONDS_PER_MILLISECOND

LIGHT_LUMA_THRESHOLD = 188
LIGHT_FRAME_SHARE = 0.02
DIFFERENCE_TOLERANCE = 3
WINDOW_APPEARANCE_SHARE = 0.05
SPLASH_APPEARANCE_SHARE = 0.001
RECTANGLE_SETTLING_FRAMES = 3

LIGHT_TABLE = bytes(1 if value >= LIGHT_LUMA_THRESHOLD else 0 for value in range(256))


@dataclass(frozen=True, kw_only=True)
class RecordedFrame:
    timestamp_nanoseconds: int
    pixels: bytes


@dataclass(frozen=True, kw_only=True)
class Rectangle:
    left: int
    top: int
    width: int
    height: int

    @property
    def area(self) -> int:
        return self.width * self.height


@dataclass(frozen=True, kw_only=True)
class FrameAnalysis:
    window_found: bool
    window_first_frame_nanoseconds: int | None
    splash_first_frame_nanoseconds: int | None
    window_rectangle: Rectangle | None
    examined_frame_count: int
    light_frame_count: int
    maximum_light_share: float


def changed_pixel_count(frame: bytes, reference: bytes) -> int:
    if frame == reference:
        return 0
    return sum(1 for value, base in zip(frame, reference) if abs(value - base) > DIFFERENCE_TOLERANCE)


def changed_rectangle(frame: bytes, reference: bytes, width: int, height: int) -> Rectangle | None:
    left, right, top, bottom = width, -1, height, -1
    for row in range(height):
        start = row * width
        row_frame = frame[start : start + width]
        row_reference = reference[start : start + width]
        if row_frame == row_reference:
            continue
        columns = [
            column
            for column, (value, base) in enumerate(zip(row_frame, row_reference))
            if abs(value - base) > DIFFERENCE_TOLERANCE
        ]
        if not columns:
            continue
        left = min(left, columns[0])
        right = max(right, columns[-1])
        top = min(top, row)
        bottom = max(bottom, row)
    if right < 0:
        return None
    return Rectangle(left=left, top=top, width=right - left + 1, height=bottom - top + 1)


def light_share(frame: bytes, width: int, rectangle: Rectangle) -> float:
    lit = 0
    for row in range(rectangle.top, rectangle.top + rectangle.height):
        start = row * width + rectangle.left
        lit += frame[start : start + rectangle.width].translate(LIGHT_TABLE).count(1)
    return lit / rectangle.area


def changed_share_within(frame: bytes, reference: bytes, width: int, rectangle: Rectangle) -> float:
    changed = 0
    for row in range(rectangle.top, rectangle.top + rectangle.height):
        start = row * width + rectangle.left
        changed += changed_pixel_count(frame[start : start + rectangle.width], reference[start : start + rectangle.width])
    return changed / rectangle.area


def analyse_frames(
    frames: list[RecordedFrame],
    width: int,
    height: int,
    interactive_nanoseconds: int,
) -> FrameAnalysis:
    not_found = FrameAnalysis(
        window_found=False,
        window_first_frame_nanoseconds=None,
        splash_first_frame_nanoseconds=None,
        window_rectangle=None,
        examined_frame_count=0,
        light_frame_count=0,
        maximum_light_share=0.0,
    )
    if len(frames) < 2:
        return not_found
    reference = frames[0].pixels
    screen_area = width * height
    first_window_index = None
    for index in range(1, len(frames)):
        if changed_pixel_count(frames[index].pixels, reference) / screen_area >= WINDOW_APPEARANCE_SHARE:
            first_window_index = index
            break
    if first_window_index is None:
        return not_found
    settled_index = min(first_window_index + RECTANGLE_SETTLING_FRAMES, len(frames) - 1)
    rectangle = changed_rectangle(frames[settled_index].pixels, reference, width, height)
    if rectangle is None:
        return not_found
    first_window_frame = frames[first_window_index]
    examination_end_nanoseconds = interactive_nanoseconds + FADE_MILLISECONDS * NANOSECONDS_PER_MILLISECOND
    splash_nanoseconds = None
    examined = 0
    light_frames = 0
    maximum_share = 0.0
    for frame in frames[first_window_index:]:
        if splash_nanoseconds is None and frame is not first_window_frame:
            if changed_share_within(frame.pixels, first_window_frame.pixels, width, rectangle) >= SPLASH_APPEARANCE_SHARE:
                splash_nanoseconds = frame.timestamp_nanoseconds
        if frame.timestamp_nanoseconds > examination_end_nanoseconds:
            continue
        examined += 1
        share = light_share(frame.pixels, width, rectangle)
        maximum_share = max(maximum_share, share)
        if share > LIGHT_FRAME_SHARE:
            light_frames += 1
    return FrameAnalysis(
        window_found=True,
        window_first_frame_nanoseconds=first_window_frame.timestamp_nanoseconds,
        splash_first_frame_nanoseconds=splash_nanoseconds,
        window_rectangle=rectangle,
        examined_frame_count=examined,
        light_frame_count=light_frames,
        maximum_light_share=maximum_share,
    )
