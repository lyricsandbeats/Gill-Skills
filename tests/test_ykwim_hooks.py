"""Offline contract tests for YKWIM SessionStart hooks (Claude Code & Antigravity)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "Skills" / "ykwim" / "scripts" / "ykwim.py"


def run_cli(
    *args: str,
    cwd: Path,
    ykwim_home: Path,
    stdin_text: str | None = None,
) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["YKWIM_HOME"] = str(ykwim_home)
    env.pop("YKWIM_ENABLED", None)
    proc = subprocess.run(
        [sys.executable, "-B", str(SCRIPT), *args],
        cwd=cwd,
        env=env,
        input=stdin_text,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise AssertionError(
            f"CLI failed ({proc.returncode}): {' '.join(args)}\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    return proc


class TestYkwimHooks(unittest.TestCase):
    def test_claude_code_hook_enabled_and_disabled(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ykwim_home = root / "global_ykwim"
            repo = root / "repo"
            repo.mkdir()
            run_cli("init", cwd=repo, ykwim_home=ykwim_home)
            run_cli(
                "add",
                "--trigger",
                "tighten this up",
                "--mean",
                "Trim filler without rewriting sections",
                cwd=repo,
                ykwim_home=ykwim_home,
            )

            proc = run_cli(
                "hook",
                "--harness",
                "claude-code",
                cwd=root,
                ykwim_home=ykwim_home,
                stdin_text=json.dumps({"cwd": str(repo)}),
            )
            payload = json.loads(proc.stdout)
            self.assertEqual(payload["hookSpecificOutput"]["hookEventName"], "SessionStart")
            ctx = payload["hookSpecificOutput"]["additionalContext"]
            self.assertIn("tighten this up", ctx)
            self.assertIn("hybrid", ctx.lower())

            run_cli("off", cwd=repo, ykwim_home=ykwim_home)
            proc_off = run_cli(
                "hook",
                "--harness",
                "claude-code",
                cwd=root,
                ykwim_home=ykwim_home,
                stdin_text=json.dumps({"cwd": str(repo)}),
            )
            self.assertEqual(json.loads(proc_off.stdout), {})

    def test_antigravity_hook_protojson_contract_enabled_and_disabled(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ykwim_home = root / "global_ykwim"
            repo = root / "repo"
            repo.mkdir()
            run_cli("init", cwd=repo, ykwim_home=ykwim_home)
            run_cli(
                "add",
                "--trigger",
                "fix this bug",
                "--mean",
                "Minimal targeted fix only",
                cwd=repo,
                ykwim_home=ykwim_home,
            )

            proc = run_cli(
                "hook",
                "--harness",
                "antigravity",
                cwd=root,
                ykwim_home=ykwim_home,
                stdin_text=json.dumps({"cwd": str(repo), "hookEventName": "SessionStart"}),
            )
            payload = json.loads(proc.stdout)
            self.assertEqual(list(payload.keys()), ["injectSteps"])
            msg = payload["injectSteps"][0]["systemMessage"]["systemMessage"]
            self.assertIn("fix this bug", msg)

            run_cli("off", cwd=repo, ykwim_home=ykwim_home)
            proc_off = run_cli(
                "hook",
                "--harness",
                "antigravity",
                cwd=root,
                ykwim_home=ykwim_home,
                stdin_text=json.dumps({"cwd": str(repo)}),
            )
            self.assertEqual(json.loads(proc_off.stdout), {})

    def test_hook_handles_malformed_or_empty_stdin_and_workspace_paths_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ykwim_home = root / "global_ykwim"
            repo = root / "repo"
            repo.mkdir()
            run_cli("init", cwd=repo, ykwim_home=ykwim_home)
            run_cli("init", "--scope", "project", "--cwd", str(repo), cwd=repo, ykwim_home=ykwim_home)
            run_cli(
                "add",
                "--trigger",
                "deploy it",
                "--mean",
                "Deploy to staging only",
                "--scope",
                "project",
                "--cwd",
                str(repo),
                cwd=repo,
                ykwim_home=ykwim_home,
            )

            # Empty stdin + --cwd
            p_empty = run_cli("hook", "--harness", "claude-code", "--cwd", str(repo), cwd=root, ykwim_home=ykwim_home, stdin_text="")
            self.assertIn("deploy it", json.loads(p_empty.stdout)["hookSpecificOutput"]["additionalContext"])

            # Malformed JSON stdin fails open with valid JSON
            p_bad = run_cli("hook", "--harness", "antigravity", "--cwd", str(repo), cwd=root, ykwim_home=ykwim_home, stdin_text="{bad json")
            self.assertIn("injectSteps", json.loads(p_bad.stdout))

            # workspacePaths fallback when cwd missing in stdin
            p_ws = run_cli(
                "hook",
                "--harness",
                "antigravity",
                cwd=root,
                ykwim_home=ykwim_home,
                stdin_text=json.dumps({"workspacePaths": [str(repo)]}),
            )
            msg = json.loads(p_ws.stdout)["injectSteps"][0]["systemMessage"]["systemMessage"]
            self.assertIn("[project]", msg)
            self.assertIn("deploy it", msg)

    def test_hook_enabled_with_empty_meanings_still_injects_watching_directive(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ykwim_home = root / "global_ykwim"
            repo = root / "repo"
            repo.mkdir()
            run_cli("init", cwd=repo, ykwim_home=ykwim_home)

            proc = run_cli(
                "hook",
                "--harness",
                "claude-code",
                cwd=repo,
                ykwim_home=ykwim_home,
                stdin_text=json.dumps({"cwd": str(repo)}),
            )
            ctx = json.loads(proc.stdout)["hookSpecificOutput"]["additionalContext"]
            self.assertIn("YKWIM", ctx)
            self.assertIn("corrections", ctx.lower())


if __name__ == "__main__":
    unittest.main()
