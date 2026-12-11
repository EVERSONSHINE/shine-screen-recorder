import tempfile
import unittest
from pathlib import Path
from capture_geometry import CaptureRect
from recorder import video_command, export_command, export_percent, join_segments

class RecorderCommands(unittest.TestCase):
    def test_capture_draws_cursor_and_limits_validation(self):
        cmd = video_command("ffmpeg", "title=Teste", Path("video.mkv"), 30)
        self.assertEqual(cmd[cmd.index("-draw_mouse") + 1], "1")
        self.assertEqual(cmd[cmd.index("-t") + 1], "30")

    def test_scaled_secondary_region_preserves_negative_origin(self):
        screen = CaptureRect(-1920, 0, 1920, 1080)
        area = screen.map_selection(80, 100, 200, 140, 1536, 864)
        self.assertEqual(area, CaptureRect(-1820, 125, 250, 175))
        cmd = video_command("ffmpeg", area, Path("video.mkv"))
        for option, expected in (("-offset_x", "-1820"), ("-offset_y", "125"),
                                 ("-video_size", "250x175"), ("-i", "desktop")):
            self.assertEqual(cmd[cmd.index(option) + 1], expected)

    def test_two_sources_are_mixed_and_preserved(self):
        cmd = export_command("ffmpeg", Path("video"), [Path("mic"), Path("system")], Path("clip.mp4"))
        self.assertIn("[1:a][2:a]amix=inputs=2:duration=longest:normalize=1[mix]", cmd)
        self.assertIn("1:a", cmd)
        self.assertIn("2:a", cmd)

    def test_export_progress_uses_duration_and_reserves_completion(self):
        self.assertEqual(export_percent("out_time_us=1500000", 3.0), 50)
        self.assertEqual(export_percent("out_time_us=3100000", 3.0), 99)
        self.assertEqual(export_percent("out_time_us=-2000", 3.0), 0)
        self.assertIsNone(export_percent("out_time_us=N/A", 3.0))
        self.assertIsNone(export_percent("out_time_us=1000000", None))

    def test_publish_returns_the_saved_path(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            work = root / "session"
            work.mkdir()
            part = work / "parte-0000.mp4"
            part.write_bytes(b"mp4")
            output = root / "video.mp4"
            self.assertEqual(join_segments([part], output), output)
            self.assertEqual(output.read_bytes(), b"mp4")


if __name__ == "__main__":
    unittest.main()
