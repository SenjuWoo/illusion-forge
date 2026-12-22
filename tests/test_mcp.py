"""Stdio MCP initialize and tools/list. No game launch."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / ".venv" / "Scripts" / "python.exe"


def _frame(payload: dict) -> bytes:
    raw = json.dumps(payload).encode("utf-8")
    return f"Content-Length: {len(raw)}\r\n\r\n".encode("ascii") + raw


def _read(stream) -> dict:
    headers = {}
    while True:
        line = stream.readline()
        if line in (b"\r\n", b"\n"):
            break
        key, value = line.decode("ascii").split(":", 1)
        headers[key.strip().lower()] = value.strip()
    length = int(headers["content-length"])
    return json.loads(stream.read(length).decode("utf-8"))


def _server() -> subprocess.Popen:
    python = PYTHON if PYTHON.is_file() else sys.executable
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src")
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.Popen(
        [str(python), "-m", "illusionforge", "mcp"],
        cwd=str(ROOT),
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )


class McpTests(unittest.TestCase):
    def test_newline_json_handshake(self) -> None:
        """The MCP stdio transport: one JSON object per line, answered the same way."""
        proc = _server()
        assert proc.stdin and proc.stdout
        lines = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize",
             "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "0"}}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
             "params": {"name": "illusion_capabilities", "arguments": {}}},
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "no_such_tool", "arguments": {}}},
        ]
        try:
            out, _ = proc.communicate(("\n".join(json.dumps(line) for line in lines) + "\n").encode("utf-8"), timeout=30)
        finally:
            if proc.poll() is None:
                proc.kill()
        self.assertEqual(proc.returncode, 0)
        self.assertNotIn(b"Content-Length", out)
        replies = [json.loads(line) for line in out.decode("utf-8").splitlines() if line.strip()]
        self.assertEqual([reply["id"] for reply in replies], [1, 2, 3, 4])
        self.assertEqual(replies[0]["result"]["protocolVersion"], "2025-06-18")
        self.assertEqual(replies[0]["result"]["serverInfo"]["name"], "illusionforge")
        names = {tool["name"] for tool in replies[1]["result"]["tools"]}
        self.assertEqual(len(names), 12)
        self.assertIn("illusion_make", names)
        self.assertFalse(replies[2]["result"]["isError"])
        caps = json.loads(replies[2]["result"]["content"][0]["text"])
        self.assertEqual(caps["forge"], "illusionforge")
        self.assertEqual(replies[3]["error"]["code"], -32602)

    def test_unknown_protocol_gets_the_server_version(self) -> None:
        from illusionforge.mcp.server import PROTOCOL, handle

        reply = handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "1999-01-01"}})
        self.assertEqual(reply["result"]["protocolVersion"], PROTOCOL)

    def test_missing_argument_is_a_tool_error_not_an_unknown_tool(self) -> None:
        from illusionforge.mcp.server import handle

        reply = handle({"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": {"name": "illusion_sniff", "arguments": {}}})
        self.assertTrue(reply["result"]["isError"])
        self.assertIn("path", reply["result"]["content"][0]["text"])

    def test_content_length_framing_still_works(self) -> None:
        proc = _server()
        assert proc.stdin and proc.stdout
        proc.stdin.write(_frame({
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "test", "version": "0"}},
        }))
        proc.stdin.write(_frame({"jsonrpc": "2.0", "method": "notifications/initialized"}))
        proc.stdin.write(_frame({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}))
        proc.stdin.write(_frame({
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "illusion_compile", "arguments": {"prompt": "koikatsu short woman", "game": "kk"}},
        }))
        proc.stdin.close()
        try:
            init = _read(proc.stdout)
            tools = _read(proc.stdout)
            compiled = _read(proc.stdout)
        finally:
            proc.stdout.close()
            proc.wait(timeout=20)
        self.assertEqual(init["result"]["serverInfo"]["name"], "illusionforge")
        names = [tool["name"] for tool in tools["result"]["tools"]]
        self.assertIn("illusion_apply", names)
        self.assertIn("illusion_bridge", names)
        body = json.loads(compiled["result"]["content"][0]["text"])
        self.assertEqual(body["game"], "kk")
        self.assertEqual(body["body_sliders"]["Height"], 0.25)
        self.assertFalse(compiled["result"]["isError"])
        self.assertEqual(proc.returncode, 0)
