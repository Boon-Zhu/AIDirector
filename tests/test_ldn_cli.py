import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class LdnCliTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
