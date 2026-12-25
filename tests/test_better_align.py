#!/usr/bin/env python3
"""Unit and LSP stdio integration tests for Better Align."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "lsp"))

import better_align_lsp as bal  # noqa: E402


class AlignmentUnitTests(unittest.TestCase):
    def test_assignment_and_compound_operator_padding_right(self) -> None:
        text = (
            "const a = 1;\n"
            "const longerName += 20;\n"
            "const b = 3;\n"
        )
        rng = {"start": {"line": 0, "character": 0}, "end": {"line": 0, "character": 0}}
        edit = bal.compute_alignment_edit(
            text, "typescript", rng, bal.normalize_settings({})
        )
        self.assertIsNotNone(edit)
        self.assertEqual(
            edit["newText"],
            (
                "const a          =  1;\n"
                "const longerName += 20;\n"
                "const b          =  3;"
            ),
        )

    def test_assignment_operator_padding_left(self) -> None:
        text = "a = 1\nlonger += 2\n"
        settings = bal.normalize_settings({"operatorPadding": "left"})
        rng = {"start": {"line": 0, "character": 0}, "end": {"line": 0, "character": 0}}
        edit = bal.compute_alignment_edit(text, "python", rng, settings)
        self.assertIsNotNone(edit)
        self.assertEqual(edit["newText"], "a       = 1\nlonger += 2")

    def test_colon_negative_left_space_and_skip_double_colon(self) -> None:
        text = (
            "struct Config {\n"
            "  a: std::string,\n"
            "  very_long_key: i32,\n"
            "}\n"
        )
        settings = bal.normalize_settings({"surroundSpace": {"colon": [-1, 1]}})
        rng = {"start": {"line": 1, "character": 2}, "end": {"line": 1, "character": 2}}
        edit = bal.compute_alignment_edit(text, "rust", rng, settings)
        self.assertIsNotNone(edit)
        self.assertEqual(edit["range"]["start"]["line"], 1)
        self.assertEqual(edit["range"]["end"]["line"], 2)
        self.assertEqual(
            edit["newText"],
            "  a:             std::string,\n  very_long_key: i32,",
        )

    def test_ignores_operators_inside_strings_and_rust_lifetimes(self) -> None:
        text = (
            "let a: &'a str = \"x=1:2\";\n"
            "let longer: &'static str = \"ok\";\n"
        )
        rng = {"start": {"line": 0, "character": 0}, "end": {"line": 0, "character": 0}}
        edit = bal.compute_alignment_edit(
            text, "rust", rng, bal.normalize_settings({})
        )
        self.assertIsNotNone(edit)
        self.assertEqual(
            edit["newText"],
            (
                "let a: &'a str           = \"x=1:2\";\n"
                "let longer: &'static str = \"ok\";"
            ),
        )

    def test_arrow_and_trailing_comment_alignment(self) -> None:
        text = (
            "$arr = [\n"
            "    'a' => 1, // first\n"
            "    'longer' => 200, // second\n"
            "];\n"
        )
        rng = {"start": {"line": 1, "character": 4}, "end": {"line": 1, "character": 4}}
        edit = bal.compute_alignment_edit(
            text, "php", rng, bal.normalize_settings({})
        )
        self.assertIsNotNone(edit)
        self.assertEqual(
            edit["newText"],
            (
                "    'a'      => 1,    // first\n"
                "    'longer' => 200,  // second"
            ),
        )

    def test_align_comments_only(self) -> None:
        text = (
            "let a = 1; // one\n"
            "let veryLongName = 2; // two\n"
        )
        rng = {"start": {"line": 0, "character": 0}, "end": {"line": 0, "character": 0}}
        edit = bal.compute_alignment_edit(
            text, "javascript", rng, bal.normalize_settings({}), mode="comments"
        )
        self.assertIsNotNone(edit)
        self.assertEqual(
            edit["newText"],
            (
                "let a = 1;             // one\n"
                "let veryLongName = 2;  // two"
            ),
        )

    def test_multi_column_comma_and_pipe_alignment(self) -> None:
        text = (
            "| Name | Role | Note |\n"
            "| Alice | Admin | Full |\n"
            "| Bob | Dev | Ok |\n"
        )
        rng = {"start": {"line": 0, "character": 0}, "end": {"line": 2, "character": 18}}
        edit = bal.compute_alignment_edit(
            text,
            "markdown",
            rng,
            bal.normalize_settings({}),
            mode="delimiter",
            delimiter="|",
        )
        self.assertIsNotNone(edit)
        self.assertEqual(
            edit["newText"],
            (
                "| Name  | Role  | Note |\n"
                "| Alice | Admin | Full |\n"
                "| Bob   | Dev   | Ok   |"
            ),
        )

        arr = "[1, \"apple\", true],\n[100, \"fig\", false],\n"
        arr_rng = {"start": {"line": 0, "character": 0}, "end": {"line": 1, "character": 20}}
        arr_edit = bal.compute_alignment_edit(
            arr, "python", arr_rng, bal.normalize_settings({}), mode="delimiter", delimiter=","
        )
        self.assertIsNotNone(arr_edit)
        self.assertEqual(
            arr_edit["newText"],
            "[1,   \"apple\", true],\n[100, \"fig\",   false],",
        )

    def test_cjk_visual_width_alignment(self) -> None:
        text = "名前 = \"Alice\"\nid = \"1\"\n"
        rng = {"start": {"line": 0, "character": 0}, "end": {"line": 0, "character": 0}}
        edit = bal.compute_alignment_edit(
            text, "python", rng, bal.normalize_settings({})
        )
        self.assertIsNotNone(edit)
        # '名前' has visual width 4, 'id' has visual width 2 -> 'id' gets 2 extra spaces
        self.assertEqual(edit["newText"], "名前 = \"Alice\"\nid   = \"1\"")

    def test_align_first_word_and_indent_base(self) -> None:
        text = "  int a = 1;\n    string longer = \"x\";\n"
        settings = bal.normalize_settings(
            {"alignFirstWord": True, "indentBase": "firstline"}
        )
        rng = {"start": {"line": 0, "character": 0}, "end": {"line": 1, "character": 24}}
        edit = bal.compute_alignment_edit(text, "cpp", rng, settings)
        self.assertIsNotNone(edit)
        self.assertEqual(
            edit["newText"],
            "  int    a      = 1;\n  string longer = \"x\";",
        )

    def test_import_from_alignment(self) -> None:
        text = (
            "import { a } from './a';\n"
            "import { veryLongThing } from './long';\n"
        )
        rng = {"start": {"line": 0, "character": 0}, "end": {"line": 0, "character": 0}}
        edit = bal.compute_alignment_edit(
            text, "typescript", rng, bal.normalize_settings({})
        )
        self.assertIsNotNone(edit)
        self.assertEqual(
            edit["newText"],
            (
                "import { a }             from './a';\n"
                "import { veryLongThing } from './long';"
            ),
        )


class LspStdioIntegrationTests(unittest.TestCase):
    def _send(self, proc: subprocess.Popen, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        header = f"Content-Length: {len(body)}\r\n\r\n".encode("ascii")
        proc.stdin.write(header + body)
        proc.stdin.flush()

    def _recv(self, proc: subprocess.Popen) -> dict:
        headers = {}
        while True:
            line = proc.stdout.readline().decode("ascii").strip()
            if not line:
                break
            k, v = line.split(":", 1)
            headers[k.strip().lower()] = v.strip()
        length = int(headers["content-length"])
        raw = proc.stdout.read(length)
        return json.loads(raw.decode("utf-8"))

    def test_lsp_lifecycle_code_action_and_range_formatting(self) -> None:
        lsp_path = str(ROOT / "lsp" / "better_align_lsp.py")
        proc = subprocess.Popen(
            [sys.executable, lsp_path],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        try:
            self._send(
                proc,
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {"processId": None, "rootUri": None, "capabilities": {}},
                },
            )
            init_resp = self._recv(proc)
            self.assertEqual(init_resp["id"], 1)
            self.assertTrue(init_resp["result"]["capabilities"]["documentRangeFormattingProvider"])
            self.assertTrue(init_resp["result"]["capabilities"]["codeActionProvider"])

            self._send(proc, {"jsonrpc": "2.0", "method": "initialized", "params": {}})

            uri = "file:///tmp/demo.ts"
            self._send(
                proc,
                {
                    "jsonrpc": "2.0",
                    "method": "textDocument/didOpen",
                    "params": {
                        "textDocument": {
                            "uri": uri,
                            "languageId": "typescript",
                            "version": 1,
                            "text": "const x = 1; // one\nconst longVar = 2; // two\n",
                        }
                    },
                },
            )

            # Incremental change: add a third line
            self._send(
                proc,
                {
                    "jsonrpc": "2.0",
                    "method": "textDocument/didChange",
                    "params": {
                        "textDocument": {"uri": uri, "version": 2},
                        "contentChanges": [
                            {
                                "range": {
                                    "start": {"line": 2, "character": 0},
                                    "end": {"line": 2, "character": 0},
                                },
                                "text": "const mid = 3; // three\n",
                            }
                        ],
                    },
                },
            )

            self._send(
                proc,
                {
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": "textDocument/codeAction",
                    "params": {
                        "textDocument": {"uri": uri},
                        "range": {
                            "start": {"line": 0, "character": 0},
                            "end": {"line": 0, "character": 0},
                        },
                        "context": {"diagnostics": []},
                    },
                },
            )
            ca_resp = self._recv(proc)
            titles = [a["title"] for a in ca_resp["result"]]
            self.assertIn("Better Align: Align", titles)
            self.assertIn("Better Align: Align Comments Only", titles)

            align_action = next(
                a for a in ca_resp["result"] if a["title"] == "Better Align: Align"
            )
            edits = align_action["edit"]["changes"][uri]
            self.assertEqual(
                edits[0]["newText"],
                (
                    "const x       = 1;  // one\n"
                    "const longVar = 2;  // two\n"
                    "const mid     = 3;  // three"
                ),
            )

            self._send(
                proc,
                {
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "textDocument/rangeFormatting",
                    "params": {
                        "textDocument": {"uri": uri},
                        "range": {
                            "start": {"line": 0, "character": 0},
                            "end": {"line": 2, "character": 23},
                        },
                        "options": {"tabSize": 2, "insertSpaces": True},
                    },
                },
            )
            fmt_resp = self._recv(proc)
            self.assertEqual(len(fmt_resp["result"]), 1)
            self.assertEqual(fmt_resp["result"][0]["newText"], edits[0]["newText"])

            self._send(proc, {"jsonrpc": "2.0", "id": 4, "method": "shutdown", "params": None})
            shut_resp = self._recv(proc)
            self.assertEqual(shut_resp["id"], 4)
            self._send(proc, {"jsonrpc": "2.0", "method": "exit", "params": None})
            proc.wait(timeout=5)
            self.assertEqual(proc.returncode, 0)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            for stream in (proc.stdin, proc.stdout, proc.stderr):
                if stream is not None:
                    stream.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
