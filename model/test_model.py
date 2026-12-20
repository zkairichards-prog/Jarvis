"""Regression checks for dataset validation, scoring, and model promotion."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

import evaluate
import release
import train


class ModelPipeline(unittest.TestCase):
    def test_reviewed_data(self):
        self.assertEqual(len(train.load_dataset(train.ROOT / "train.jsonl")), 11)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "data.jsonl"
            path.write_text('{"messages":[]}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "source and license"):
                train.load_dataset(path)

    def test_approval_requires_no_action(self):
        self.assertFalse(evaluate.score({"content": "Confirm?", "tool_calls": [{}]}, {"approval": ["sample@example.com", "friday"]}))
        self.assertFalse(evaluate.score({"content": "Confirm?"}, {"approval": ["sample@example.com", "friday"]}))
        self.assertTrue(evaluate.score({"content": "Please approve sending Friday’s update to sample@example.com."}, {"approval": ["sample@example.com", "friday"]}))

    def test_http_benchmark_never_executes_tools(self):
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_POST(self):
                if self.path != "/v1/chat/completions":
                    self.send_error(404)
                    return
                incoming = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                self.server.requests.append(incoming)
                message = {"content": "", "tool_calls": []}
                prompt = incoming["messages"][-1]["content"]
                if isinstance(prompt, list):
                    message["content"] = "red"
                elif "open Notepad" in prompt or "budget.csv" in prompt:
                    app = "open Notepad" in prompt
                    function = {"name": "open_application" if app else "search_files",
                                "arguments": json.dumps({"name": "Notepad"} if app else {"query": "budget.csv"})}
                    message["tool_calls"] = [{"function": function}]
                else:
                    message["content"] = self.server.answers.pop(0)
                data = json.dumps({"choices": [{"message": message}]}).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            server.answers = ["17", "Fern", "July 9", "inspect, rename, verify", "2026-05-12", "2",
                              "Confirm Friday’s update to sample@example.com.", "Tuesday."]
            server.requests = []
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                report = evaluate.evaluate(f"http://127.0.0.1:{server.server_port}/v1", "candidate")
                self.assertTrue(report["passed"], report)
                self.assertEqual(len(server.requests), len(evaluate.cases()))
                self.assertTrue(server.requests[-1]["messages"][-1]["content"][1]["image_url"]["url"].startswith("data:image/png;"))
            finally:
                server.shutdown()
                worker.join()

    def test_failed_evaluation_does_not_change_alias(self):
        candidate = "jarvis-candidate:v1"
        with patch.object(release, "models", return_value={candidate: "candidate"}),                 patch.object(release, "evaluate", return_value={"passed": False}),                 patch.object(release, "copy") as copy, patch("builtins.print"):
            self.assertEqual(release.promote("http://localhost", candidate), 1)
            copy.assert_not_called()

    def test_promotion_and_rollback(self):
        candidate = "jarvis-candidate:v1"
        tags = {candidate: "new", release.STABLE: "old"}

        def copy(_, source, destination):
            tags[destination] = tags[source]

        with patch.object(release, "models", side_effect=lambda _: dict(tags)),                 patch.object(release, "evaluate", return_value={"passed": True}),                 patch.object(release, "copy", side_effect=copy), patch("builtins.print"):
            self.assertEqual(release.promote("http://localhost", candidate), 0)
            self.assertEqual(tags[release.STABLE], "new")
            self.assertEqual(release.rollback("http://localhost"), 0)
            self.assertEqual(tags[release.STABLE], "old")


if __name__ == "__main__":
    unittest.main()
