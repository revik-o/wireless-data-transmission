import unittest

from frame_recorder import RecordingError, RecordingSettings, pair_frames_with_timestamps

SETTINGS = RecordingSettings(
    ffmpeg_path="ffmpeg",
    display=":9",
    screen_width=1600,
    screen_height=1000,
    frames_per_second=60,
    scale_divisor=2,
)


class FrameRecorderTest(unittest.TestCase):
    def test_the_command_keeps_frames_unduplicated_so_they_pair_with_their_timestamps(self):
        command = SETTINGS.command()

        option_position = command.index("-fps_mode")
        self.assertEqual(command[option_position + 1], "passthrough")
        self.assertLess(option_position, command.index("pipe:1"))

    def test_the_command_records_the_whole_screen_as_a_scaled_gray_plane(self):
        command = SETTINGS.command()

        self.assertIn("1600x1000", command)
        self.assertIn("scale=800:500:flags=area,format=gray,showinfo", command)
        self.assertEqual(command[command.index("-framerate") + 1], "60")

    def test_equal_counts_pair_in_order(self):
        frames = pair_frames_with_timestamps([b"a", b"b"], [10, 20])

        self.assertEqual([(frame.timestamp_nanoseconds, frame.pixels) for frame in frames], [(10, b"a"), (20, b"b")])

    def test_one_trailing_timestamp_without_a_complete_frame_is_allowed(self):
        frames = pair_frames_with_timestamps([b"a", b"b"], [10, 20, 30])

        self.assertEqual(len(frames), 2)

    def test_more_frames_than_timestamps_is_refused(self):
        with self.assertRaisesRegex(RecordingError, "60 frames but 50 timestamps"):
            pair_frames_with_timestamps([b"x"] * 60, list(range(50)))

    def test_two_missing_frames_are_refused(self):
        with self.assertRaises(RecordingError):
            pair_frames_with_timestamps([b"a"], [10, 20, 30])


if __name__ == "__main__":
    unittest.main()
