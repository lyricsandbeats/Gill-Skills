"""Offline tests for YKWIM optional harness adapter setup script."""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SETUP_SCRIPT = REPO_ROOT / "Skills" / "ykwim" / "adapters" / "setup-adapter.sh"


def run_setup(*args: str, home: Path, cwd: Path) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["HOME"] = str(home)
    proc = subprocess.run(
        ["bash", str(SETUP_SCRIPT), *args],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise AssertionError(
            f"setup-adapter.sh failed ({proc.returncode}): {' '.join(args)}\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    return proc


class TestYkwimAdapterSetup(unittest.TestCase):
    def test_setup_adapter_preserves_existing_configs_and_is_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = root / "home"
            (home / ".claude").mkdir(parents=True)
            (home / ".gemini" / "config").mkdir(parents=True)
            (home / ".codex").mkdir(parents=True)

            # Pre-populate configs
            cc_settings = home / ".claude" / "settings.json"
            cc_settings.write_text(
                json.dumps(
                    {
                        "env": {"MY_FLAG": "1"},
                        "hooks": {
                            "SessionStart": [
                                {"hooks": [{"type": "command", "command": "echo existing-cc"}]}
                            ]
                        },
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )

            ag_hooks = home / ".gemini" / "config" / "hooks.json"
            ag_hooks.write_text(
                json.dumps(
                    {
                        "lint-checker": {
                            "PostToolUse": [
                                {"matcher": "run_command", "hooks": [{"type": "command", "command": "./lint.sh"}]}
                            ]
                        }
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )

            codex_md = home / ".codex" / "AGENTS.md"
            codex_md.write_text("# My Codex Rules\n\n- Always be concise.\n", encoding="utf-8")

            gemini_md = home / ".gemini" / "GEMINI.md"
            gemini_md.write_text("# My Gemini Rules\n\n- Prefer Python.\n", encoding="utf-8")

            # Run twice to verify idempotency
            run_setup("--harness", "all", home=home, cwd=root)
            run_setup("--harness", "all", home=home, cwd=root)

            # Claude Code assertions
            cc_data = json.loads(cc_settings.read_text(encoding="utf-8"))
            self.assertEqual(cc_data["env"]["MY_FLAG"], "1")
            ss_entries = cc_data["hooks"]["SessionStart"]
            self.assertEqual(len(ss_entries), 2)
            ykwim_cc = [e for e in ss_entries if any("ykwim.py hook --harness claude-code" in h.get("command", "") for h in e.get("hooks", []))]
            self.assertEqual(len(ykwim_cc), 1)
            self.assertTrue(list((home / ".claude").glob("settings.json.bak.*")))

            # Antigravity assertions
            ag_data = json.loads(ag_hooks.read_text(encoding="utf-8"))
            self.assertIn("lint-checker", ag_data)
            self.assertIn("ykwim", ag_data)
            self.assertEqual(len(ag_data["ykwim"]["SessionStart"]), 1)
            self.assertTrue(list((home / ".gemini" / "config").glob("hooks.json.bak.*")))

            # Markdown snippets assertions
            for md_path, marker in ((codex_md, "# My Codex Rules"), (gemini_md, "# My Gemini Rules")):
                text = md_path.read_text(encoding="utf-8")
                self.assertIn(marker, text)
                self.assertEqual(text.count("<!-- ykwim:start -->"), 1)
                self.assertEqual(text.count("<!-- ykwim:end -->"), 1)
                self.assertTrue(list(md_path.parent.glob(f"{md_path.name}.bak.*")))

    def test_setup_adapter_project_scope_and_dry_run(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = root / "home"
            home.mkdir()
            repo = root / "repo"
            repo.mkdir()

            run_setup("--harness", "antigravity", "--scope", "project", "--cwd", str(repo), "--dry-run", home=home, cwd=repo)
            ag_proj = repo / ".agents" / "hooks.json"
            self.assertFalse(ag_proj.exists())

            run_setup("--harness", "antigravity", "--scope", "project", "--cwd", str(repo), home=home, cwd=repo)
            self.assertTrue(ag_proj.exists())
            data = json.loads(ag_proj.read_text(encoding="utf-8"))
            cmd = data["ykwim"]["SessionStart"][0]["command"]
            self.assertIn(str(REPO_ROOT / "Skills" / "ykwim" / "scripts" / "ykwim.py"), cmd)


if __name__ == "__main__":
    unittest.main()
