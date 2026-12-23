"""Offline tests for YKWIM read-only multi-harness transcript miner and secret redaction."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "Skills" / "ykwim" / "scripts" / "ykwim.py"


def run_mine(*args: str, home: Path) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["HOME"] = str(home)
    env["YKWIM_HOME"] = str(home / ".ykwim")
    proc = subprocess.run(
        [sys.executable, "-B", str(SCRIPT), "mine", *args],
        cwd=home,
        env=env,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise AssertionError(
            f"mine failed ({proc.returncode}): {' '.join(args)}\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    return proc


class TestYkwimMiner(unittest.TestCase):
    def test_mine_claude_code_jsonl_skips_tool_results_and_sidechains(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            proj = home / ".claude" / "projects" / "demo"
            proj.mkdir(parents=True)
            session = proj / "session.jsonl"
            records = [
                {
                    "type": "assistant",
                    "timestamp": "2026-12-20T10:00:00Z",
                    "message": {"role": "assistant", "content": [{"type": "text", "text": "Here is a 5-page design doc."}]},
                },
                {
                    "type": "user",
                    "isMeta": True,
                    "timestamp": "2026-12-20T10:00:05Z",
                    "message": {"role": "user", "content": "System meta: don't do anything"},
                },
                {
                    "type": "user",
                    "timestamp": "2026-12-20T10:00:10Z",
                    "message": {"role": "user", "content": [{"type": "tool_result", "content": "Error: instead of foo use bar"}]},
                },
                {
                    "type": "user",
                    "isSidechain": True,
                    "timestamp": "2026-12-20T10:00:15Z",
                    "message": {"role": "user", "content": "No, I meant sidechain subagent message"},
                },
                {
                    "type": "user",
                    "timestamp": "2026-12-20T10:01:00Z",
                    "message": {"role": "user", "content": "No, I meant a concise bullet summary, not a full doc"},
                },
            ]
            session.write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")

            sub_dir = proj / "subagents"
            sub_dir.mkdir()
            (sub_dir / "agent.jsonl").write_text(
                json.dumps({"type": "user", "message": {"role": "user", "content": "No, I meant subagent prompt"}}) + "\n",
                encoding="utf-8",
            )

            proc = run_mine("--auto", "--json", home=home)
            items = json.loads(proc.stdout)
            self.assertEqual(len(items), 1)
            self.assertEqual(items[0]["harness"], "claude-code")
            self.assertIn("concise bullet summary", items[0]["user_correction"])
            self.assertIn("5-page design doc", items[0]["prior_assistant"])

    def test_mine_codex_gemini_cli_antigravity_and_markdown_exports(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)

            # Codex
            codex_dir = home / ".codex" / "sessions" / "2026"
            codex_dir.mkdir(parents=True)
            (codex_dir / "rollout.jsonl").write_text(
                "\n".join(
                    [
                        json.dumps({
                            "type": "response_item",
                            "timestamp": "2026-12-21T09:00:00Z",
                            "payload": {"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": "Refactored three files."}]},
                        }),
                        json.dumps({
                            "type": "response_item",
                            "timestamp": "2026-12-21T09:00:10Z",
                            "payload": {"type": "function_call_output", "output": "stop doing that in tests"},
                        }),
                        json.dumps({
                            "type": "response_item",
                            "timestamp": "2026-12-21T09:01:00Z",
                            "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "Stop doing extra refactors when I ask for a bugfix."}]},
                        }),
                    ]
                ) + "\n",
                encoding="utf-8",
            )

            # Gemini CLI
            gem_dir = home / ".gemini" / "tmp" / "proj" / "chats"
            gem_dir.mkdir(parents=True)
            (gem_dir / "session.json").write_text(
                json.dumps({
                    "messages": [
                        {"type": "gemini", "timestamp": "2026-12-21T10:00:00Z", "content": "Pushed directly to main."},
                        {"type": "user", "timestamp": "2026-12-21T10:01:00Z", "content": "Instead of pushing to main, always open a draft PR."},
                    ]
                }),
                encoding="utf-8",
            )

            # Antigravity
            ag_dir = home / ".gemini" / "antigravity" / "brain" / "conv1"
            ag_dir.mkdir(parents=True)
            (ag_dir / "transcript.jsonl").write_text(
                "\n".join([
                    json.dumps({"role": "assistant", "content": "I rewrote the whole intro.", "timestamp": "2026-12-21T11:00:00Z"}),
                    json.dumps({"role": "user", "content": "Actually I wanted you to keep the structure and trim filler.", "timestamp": "2026-12-21T11:01:00Z"}),
                ]) + "\n",
                encoding="utf-8",
            )

            # Generic markdown export
            md_export = home / "chat.md"
            md_export.write_text(
                "Assistant: Here is a rewritten paragraph.\n\n"
                "User: When I say tighten this up, I mean cut fluff without rewriting.\n",
                encoding="utf-8",
            )

            auto_items = json.loads(run_mine("--auto", "--json", home=home).stdout)
            harnesses = {item["harness"] for item in auto_items}
            self.assertEqual(harnesses, {"codex", "gemini-cli", "antigravity"})
            self.assertEqual(len(auto_items), 3)

            md_items = json.loads(run_mine("--path", str(md_export), "--json", home=home).stdout)
            self.assertEqual(len(md_items), 1)
            self.assertEqual(md_items[0]["harness"], "generic")
            self.assertIn("tighten this up", md_items[0]["user_correction"])

    def test_mine_skips_corrupt_lines_system_injections_and_redacts_secrets(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            chat = home / "noisy.jsonl"
            lines = [
                "{not valid json at all",
                json.dumps({"role": "assistant", "content": "Done."}),
                json.dumps({"role": "user", "content": "<SYSTEM_MESSAGE>\nYou must don't do X\n</SYSTEM_MESSAGE>"}),
                json.dumps({
                    "role": "user",
                    "content": (
                        "What I mean is never log tokens like sk-live-1234567890abcdef1234567890 "
                        "or Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.abc.def"
                    ),
                }),
            ]
            chat.write_text("\n".join(lines) + "\n", encoding="utf-8")

            items = json.loads(run_mine("--path", str(chat), "--json", home=home).stdout)
            self.assertEqual(len(items), 1)
            text = items[0]["user_correction"]
            self.assertNotIn("sk-live-1234567890abcdef1234567890", text)
            self.assertNotIn("eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9", text)
            self.assertIn("[REDACTED]", text)

    def test_mine_enforces_limit_and_days_and_never_modifies_sources(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            old_file = home / "old.md"
            old_file.write_text("Assistant: hi\nUser: No, I meant old correction.\n", encoding="utf-8")
            old_ts = time.time() - (120 * 86400)
            os.utime(old_file, (old_ts, old_ts))

            recent_file = home / "recent.jsonl"
            recs = []
            for i in range(1, 6):
                recs.append(json.dumps({"role": "assistant", "content": f"reply {i}", "timestamp": f"2026-12-22T10:0{i}:00Z"}))
                recs.append(json.dumps({"role": "user", "content": f"No, I meant rule {i}", "timestamp": f"2026-12-22T10:0{i}:30Z"}))
            recent_file.write_text("\n".join(recs) + "\n", encoding="utf-8")
            before_hash = hashlib.sha256(recent_file.read_bytes()).hexdigest()

            items = json.loads(
                run_mine("--path", str(old_file), "--path", str(recent_file), "--days", "90", "--limit", "2", "--json", home=home).stdout
            )
            self.assertEqual(len(items), 2)
            self.assertTrue(all("old correction" not in it["user_correction"] for it in items))
            self.assertEqual(items[0]["user_correction"], "No, I meant rule 5")
            self.assertEqual(items[1]["user_correction"], "No, I meant rule 4")
            self.assertEqual(hashlib.sha256(recent_file.read_bytes()).hexdigest(), before_hash)


if __name__ == "__main__":
    unittest.main()
