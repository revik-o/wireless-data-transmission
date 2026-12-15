import unittest

from frame_analysis import (
    LIGHT_FRAME_SHARE,
    RecordedFrame,
    Rectangle,
    analyse_frames,
    changed_rectangle,
    light_share,
)

WIDTH = 40
HEIGHT = 25
WINDOW = Rectangle(left=5, top=3, width=30, height=18)
FRAME_INTERVAL_NANOSECONDS = 16_666_667
START_NANOSECONDS = 1_000_000_000
ROOT_LEVEL = 0
CANVAS_LEVEL = 13
LOGO_LEVEL = 60
WHITE_LEVEL = 255


def frame_pixels(window_level: int | None, spots: list[tuple[int, int, int]] | None = None) -> bytes:
    pixels = bytearray([ROOT_LEVEL] * (WIDTH * HEIGHT))
    if window_level is not None:
        for row in range(WINDOW.top, WINDOW.top + WINDOW.height):
            start = row * WIDTH + WINDOW.left
            pixels[start : start + WINDOW.width] = bytes([window_level]) * WINDOW.width
    for column, row, level in spots or []:
        pixels[row * WIDTH + column] = level
    return bytes(pixels)


def timeline(pixel_frames: list[bytes]) -> list[RecordedFrame]:
    return [
        RecordedFrame(timestamp_nanoseconds=START_NANOSECONDS + index * FRAME_INTERVAL_NANOSECONDS, pixels=pixels)
        for index, pixels in enumerate(pixel_frames)
    ]


def spots_of_level(count: int, level: int) -> list[tuple[int, int, int]]:
    return [(WINDOW.left + 1 + position, WINDOW.top + 1, level) for position in range(count)]


def interactive_after(frame_count: int) -> int:
    return START_NANOSECONDS + frame_count * FRAME_INTERVAL_NANOSECONDS


class FrameAnalysisTest(unittest.TestCase):
    def test_the_window_rectangle_is_the_area_that_differs_from_the_empty_desktop(self):
        rectangle = changed_rectangle(frame_pixels(CANVAS_LEVEL), frame_pixels(None), WIDTH, HEIGHT)

        self.assertEqual(rectangle, WINDOW)

    def test_identical_frames_have_no_changed_rectangle(self):
        self.assertIsNone(changed_rectangle(frame_pixels(None), frame_pixels(None), WIDTH, HEIGHT))

    def test_canvas_then_splash_frames_have_no_light_frame(self):
        frames = timeline(
            [frame_pixels(None)] * 2
            + [frame_pixels(CANVAS_LEVEL)] * 3
            + [frame_pixels(CANVAS_LEVEL, spots_of_level(6, LOGO_LEVEL))] * 4
        )

        analysis = analyse_frames(frames, WIDTH, HEIGHT, interactive_after(9))

        self.assertTrue(analysis.window_found)
        self.assertEqual(analysis.light_frame_count, 0)
        self.assertEqual(analysis.window_first_frame_nanoseconds, frames[2].timestamp_nanoseconds)
        self.assertEqual(analysis.splash_first_frame_nanoseconds, frames[5].timestamp_nanoseconds)
        self.assertEqual(analysis.window_rectangle, WINDOW)

    def test_white_frames_before_the_canvas_are_counted_as_light_frames(self):
        frames = timeline(
            [frame_pixels(None)] * 2
            + [frame_pixels(WHITE_LEVEL)] * 3
            + [frame_pixels(CANVAS_LEVEL)] * 4
            + [frame_pixels(CANVAS_LEVEL, spots_of_level(6, LOGO_LEVEL))] * 2
        )

        analysis = analyse_frames(frames, WIDTH, HEIGHT, interactive_after(11))

        self.assertEqual(analysis.light_frame_count, 3)
        self.assertEqual(analysis.maximum_light_share, 1.0)

    def test_a_small_light_logo_stays_under_the_light_frame_share(self):
        logo_pixels = int(WINDOW.area * LIGHT_FRAME_SHARE)
        frames = timeline(
            [frame_pixels(None), frame_pixels(CANVAS_LEVEL)]
            + [frame_pixels(CANVAS_LEVEL, spots_of_level(logo_pixels, WHITE_LEVEL))] * 3
        )

        analysis = analyse_frames(frames, WIDTH, HEIGHT, interactive_after(5))

        self.assertEqual(analysis.light_frame_count, 0)
        self.assertGreater(analysis.maximum_light_share, 0)

    def test_a_light_share_above_two_percent_is_a_light_frame(self):
        light_pixels = int(WINDOW.area * LIGHT_FRAME_SHARE) + 1
        frames = timeline(
            [frame_pixels(None), frame_pixels(CANVAS_LEVEL)]
            + [frame_pixels(CANVAS_LEVEL, spots_of_level(light_pixels, WHITE_LEVEL))] * 2
        )

        analysis = analyse_frames(frames, WIDTH, HEIGHT, interactive_after(4))

        self.assertEqual(analysis.light_frame_count, 2)

    def test_the_light_threshold_sits_at_half_of_the_relative_luminance(self):
        window = Rectangle(left=0, top=0, width=WIDTH, height=HEIGHT)

        self.assertEqual(light_share(bytes([187] * (WIDTH * HEIGHT)), WIDTH, window), 0.0)
        self.assertEqual(light_share(bytes([188] * (WIDTH * HEIGHT)), WIDTH, window), 1.0)

    def test_frames_after_the_interactive_mark_plus_the_fade_are_not_examined(self):
        frames = timeline(
            [frame_pixels(None), frame_pixels(CANVAS_LEVEL), frame_pixels(CANVAS_LEVEL)]
            + [frame_pixels(WHITE_LEVEL)] * 3
        )
        interactive_nanoseconds = frames[2].timestamp_nanoseconds - 150_000_000

        analysis = analyse_frames(frames, WIDTH, HEIGHT, interactive_nanoseconds)

        self.assertEqual(analysis.light_frame_count, 0)
        self.assertEqual(analysis.examined_frame_count, 2)

    def test_a_recording_in_which_the_window_never_appears_finds_no_window(self):
        frames = timeline([frame_pixels(None)] * 5)

        analysis = analyse_frames(frames, WIDTH, HEIGHT, interactive_after(5))

        self.assertFalse(analysis.window_found)
        self.assertIsNone(analysis.splash_first_frame_nanoseconds)

    def test_a_recording_of_one_frame_finds_no_window(self):
        analysis = analyse_frames(timeline([frame_pixels(None)]), WIDTH, HEIGHT, interactive_after(1))

        self.assertFalse(analysis.window_found)

    def test_a_canvas_only_window_has_no_splash_frame(self):
        frames = timeline([frame_pixels(None)] + [frame_pixels(CANVAS_LEVEL)] * 4)

        analysis = analyse_frames(frames, WIDTH, HEIGHT, interactive_after(5))

        self.assertTrue(analysis.window_found)
        self.assertIsNone(analysis.splash_first_frame_nanoseconds)


if __name__ == "__main__":
    unittest.main()
