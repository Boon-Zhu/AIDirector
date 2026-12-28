from integration import integration
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class LdnCliTests(unittest.TestCase):
    @unittest.skipUnless(os.getenv("AIDIRECTOR_LDN_SOURCE"), "requires LDN script features")
    @integration('official')
    def test_export_visemes_uses_inclusive_word_frames_and_preserves_existing_file(self):
        with tempfile.TemporaryDirectory() as directory:
            timeline = Path(directory) / "timeline.json"
            out = Path(directory) / "visemes.json"
            word = {"w": "碰", "start_frame": 1, "end_frame": 7}
            timeline.write_text(json.dumps({
                "status": "ok", "hz": 30, "n_frames": 9,
                "script": {"language": "zh", "words": [word], "marks": []},
            }), encoding="utf-8")
            command = [sys.executable, "-m", "aidirector", "ldn", "visemes",
                       "--source", os.environ["AIDIRECTOR_LDN_SOURCE"],
                       "--timeline", timeline, "--out", out]
            result = json.loads(subprocess.check_output(command, text=True))
            self.assertEqual(result["frames"], 9)
            self.assertEqual(json.loads(out.read_text()),
                             ["sil", "PP", "PP", "EE", "EE", "EE", "KK", "KK", "sil"])
            out.write_text("keep")
            repeated = subprocess.run(command, capture_output=True)
            self.assertNotEqual(repeated.returncode, 0)
            self.assertEqual(out.read_text(), "keep")

    def test_top_level_help_succeeds(self):
        result = subprocess.run([sys.executable, "-m", "aidirector", "--help"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        index = Path('docs/README.md').read_text(encoding='utf-8').split('## 设备与性能')[0]
        commands = [line.split(maxsplit=1) for line in result.stdout.splitlines() if line.startswith('  ')]
        self.assertIn('ldn', [row[0] for row in commands])
        for name, purpose in commands:
            self.assertTrue(purpose)
            self.assertIn(f'`{name}`', index)

    def test_missing_checkpoint_is_a_json_error(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / "config.toml"
            config.write_text('[ldn]\nsource = "missing-source"\n', encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "-m", "aidirector", "ldn", "generate", "--config", str(config),
                 "--checkpoint", str(root / "missing.pt"), "--notes", str(root / "notes.json"),
                 "--script", str(root / "script.json"), "--out", str(root / "motion.npz")],
                capture_output=True, text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("checkpoint", json.loads(result.stdout)["error"].lower())

    def test_missing_source_is_a_json_error(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / "config.toml"
            config.write_text('[ldn]\nsource = "missing-source"\n', encoding="utf-8")
            for name in ("checkpoint.pt", "notes.json", "script.json"):
                (root / name).touch()
            result = subprocess.run(
                [sys.executable, "-m", "aidirector", "ldn", "generate", "--config", str(config),
                 "--checkpoint", str(root / "checkpoint.pt"), "--notes", str(root / "notes.json"),
                 "--script", str(root / "script.json"), "--out", str(root / "motion.npz")],
                capture_output=True, text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("source", json.loads(result.stdout)["error"].lower())
            self.assertFalse((root / "motion.npz").exists())

    @unittest.skipUnless(os.environ.get("AIDIRECTOR_LDN_TEST_ROOT"), "requires official sample and GPU")
    @integration('ldn')
    def test_official_sample_produces_finite_63_channel_motion(self):
        import numpy as np

        root = Path(os.environ["AIDIRECTOR_LDN_TEST_ROOT"])
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "motion.npz"
            result = subprocess.run(
                [sys.executable, "-m", "aidirector", "ldn", "generate", "--config", str(root / "config.toml"),
                 "--checkpoint", str(root / "checkpoints/strata_s0.pt"), "--notes", str(root / "sample/notes.json"),
                 "--script", str(root / "sample/script.json"), "--out", str(output), "--seed", "17"],
                capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            record = json.loads(result.stdout)
            expected_frames = json.loads((root / "sample/notes.json").read_text(encoding="utf-8"))["n_frames"]
            with np.load(output) as artifact:
                self.assertEqual(artifact["x"].shape, (expected_frames, 63))
                self.assertTrue(np.isfinite(artifact["x"]).all())
            self.assertEqual(record["seed"], 17)
            self.assertEqual(record, json.loads(Path(record["metadata"]).read_text(encoding="utf-8")))


if __name__ == "__main__":
    unittest.main()
