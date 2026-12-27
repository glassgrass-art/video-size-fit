import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from sizefit import byte_limit, compress, inspect, plan, run


class BudgetTests(unittest.TestCase):
    def test_decimal_units(self):
        self.assertEqual(byte_limit(9.5), 9500000)
        for value in [0, -1, float("nan"), float("inf")]:
            with self.assertRaises(ValueError):
                byte_limit(value)

    def test_impossible_budget(self):
        with self.assertRaises(ValueError):
            plan(1000000, 3600, True)

    def test_audio_budget(self):
        self.assertEqual(plan(1000000, 5, False)[1], 0)
        self.assertGreater(plan(1000000, 5, True)[1], 0)


class VideoTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.src = self.base / "样片 01.mp4"
        self.out = self.base / "result.mp4"

    def generate(self, size="640x360", audio=True):
        cmd = ["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
               f"testsrc2=size={size}:rate=24:duration=3"]
        if audio:
            cmd += ["-f", "lavfi", "-i", "sine=duration=3", "-c:a", "aac"]
        run(cmd + ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "14", str(self.src)])

    def test_audio_and_mute(self):
        self.generate()
        original = self.src.read_bytes()
        for mute in [False, True]:
            out = self.base / f"{mute}.mp4"
            size = compress(self.src, out, 0.18, mute, lambda _: None)
            self.assertEqual(size, out.stat().st_size)
            self.assertLess(size, 180000)
            self.assertLess(size, len(original))
            seconds, sound = inspect(out)
            self.assertAlmostEqual(seconds, 3, places=1)
            self.assertEqual(sound, not mute)
            run(["ffmpeg", "-v", "error", "-xerror", "-i", str(out), "-f", "null", "-"])
        self.assertEqual(original, self.src.read_bytes())

    def test_portrait_no_audio(self):
        self.generate("360x640", False)
        compress(self.src, self.out, 0.12, report=lambda _: None)
        self.assertLess(self.out.stat().st_size, 120000)
        self.assertFalse(inspect(self.out)[1])
        dims = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                    "stream=width,height", "-of", "csv=p=0", str(self.out)])
        w, h = map(int, dims.split(b","))
        self.assertGreater(h, w)

    def test_existing_file(self):
        self.src.touch()
        self.out.write_bytes(b"keep")
        with self.assertRaises(ValueError):
            compress(self.src, self.out, 1)
        self.assertEqual(self.out.read_bytes(), b"keep")

    def test_corrupt_input(self):
        self.src.touch()
        with self.assertRaises(ValueError):
            compress(self.src, self.out, 1)
        self.assertFalse(self.out.exists())

    def test_oversize_retries_and_stops(self):
        self.src.write_bytes(bytes(200000))
        attempts = []

        def fake(cmd):
            if cmd[-1].endswith(".mp4"):
                attempts.append(int(cmd[cmd.index("-b:v")+1]))
                Path(cmd[-1]).write_bytes(bytes(100001))

        with patch("sizefit.inspect", return_value=(1, False)), patch("sizefit.run", fake):
            with self.assertRaisesRegex(ValueError, "Could not fit"):
                compress(self.src, self.out, 0.1, report=lambda _: None)
        self.assertEqual(len(attempts), 3)
        self.assertGreater(attempts[0], attempts[-1])
        self.assertFalse(self.out.exists())

    def test_small_file_is_left_alone(self):
        self.generate("160x90", False)
        with self.assertRaisesRegex(ValueError, "Already under"):
            compress(self.src, self.out, 10)
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
