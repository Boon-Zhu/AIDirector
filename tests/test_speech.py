import io
import json
import subprocess
import sys
import tempfile
import threading
import unittest
import wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


class SpeechCLI(unittest.TestCase):
    def test_unreachable_service_reports_failure_and_preserves_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("ref.wav", "gpt.ckpt", "sovits.pth"):
                (root / name).write_bytes(b"asset")
            config = root / "config.toml"
            config.write_text('''[speech]
url = "http://127.0.0.1:1"
gpt_weights = "gpt.ckpt"
sovits_weights = "sovits.pth"
ref_audio = "ref.wav"
prompt_text = "参考文本"
prompt_lang = "zh"
text_lang = "zh"
''', encoding="utf-8")
            output = root / "out.wav"
            result = subprocess.run([sys.executable, "-m", "aidirector.speech", "--config", str(config), "--text", "你好。", "--output", str(output)], capture_output=True, text=True, encoding="utf-8")
            self.assertNotEqual(result.returncode, 0)
            self.assertTrue(json.loads(result.stderr)["error"])
            self.assertFalse(output.exists())

    def test_missing_asset_reports_error_without_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / "config.toml"
            config.write_text('[speech]\nurl = "http://127.0.0.1:19880"\ngpt_weights = "missing.ckpt"\n', encoding="utf-8")
            output = root / "out.wav"
            result = subprocess.run([sys.executable, "-m", "aidirector.speech", "--config", str(config), "--text", "你好。", "--output", str(output)], capture_output=True, text=True, encoding="utf-8")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("gpt_weights file not found", json.loads(result.stderr)["error"])
            self.assertFalse(output.exists())

    def test_synthesizes_wav_and_records_actual_duration(self):
        audio = io.BytesIO()
        with wave.open(audio, "wb") as wav:
            wav.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
            wav.writeframes(b"\x00\x00" * 4000)
        requests = []

        class Service(BaseHTTPRequestHandler):
            def do_GET(self):
                requests.append(self.path)
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"message":"success"}')

            def do_POST(self):
                requests.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(audio.getvalue())

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Service)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("ref.wav", "gpt.ckpt", "sovits.pth"):
                (root / name).write_bytes(b"asset")
            config = root / "config.toml"
            config.write_text(f'''[speech]
url = "http://127.0.0.1:{server.server_port}"
gpt_weights = "gpt.ckpt"
sovits_weights = "sovits.pth"
ref_audio = "ref.wav"
prompt_text = "参考文本"
prompt_lang = "zh"
text_lang = "zh"
[speech.parameters]
seed = 7
''', encoding="utf-8")
            output = root / "out.wav"
            result = subprocess.run([sys.executable, "-m", "aidirector.speech", "--config", str(config), "--text", "今天很好。", "--output", str(output)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 0, result.stderr)
            record = json.loads(result.stdout)
            self.assertEqual(record["duration_seconds"], 0.5)
            self.assertEqual(output.read_bytes(), audio.getvalue())
            self.assertEqual(requests[-1]["text"], "今天很好。")
            self.assertEqual(requests[-1]["seed"], 7)
            self.assertEqual(json.loads(output.with_suffix(".json").read_text(encoding="utf-8")), record)


if __name__ == "__main__":
    unittest.main()
