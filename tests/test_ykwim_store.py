"""Offline unit and CLI integration tests for YKWIM config, store, CRUD, undo, and render."""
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
    extra_env: dict[str, str] | None = None,
    expect_ok: bool = True,
) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["YKWIM_HOME"] = str(ykwim_home)
    env.pop("YKWIM_ENABLED", None)
    if extra_env:
        env.update(extra_env)
    proc = subprocess.run(
        [sys.executable, "-B", str(SCRIPT), *args],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
    )
    if expect_ok and proc.returncode != 0:
        raise AssertionError(
            f"CLI failed ({proc.returncode}): {' '.join(args)}\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    if not expect_ok and proc.returncode == 0:
        raise AssertionError(
            f"CLI unexpectedly succeeded: {' '.join(args)}\nSTDOUT:\n{proc.stdout}"
        )
    return proc


def init_git_repo(repo: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo, check=True)


class TestYkwimConfigAndInit(unittest.TestCase):
    def test_uninitialized_defaults_to_disabled_even_in_shared_repo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ykwim_home = root / "global_ykwim"
            repo = root / "repo"
            repo.mkdir()
            init_git_repo(repo)
            shared = repo / ".ykwim"
            shared.mkdir()
            (shared / "config.json").write_text(json.dumps({"enabled": True}), encoding="utf-8")
            (shared / "meanings.md").write_text("# YKWIM Meanings\n", encoding="utf-8")

            proc = run_cli("status", "--json", cwd=repo, ykwim_home=ykwim_home)
            data = json.loads(proc.stdout)
            self.assertFalse(data["enabled"])
            self.assertEqual(data["enabled_source"], "uninitialized")
            self.assertFalse(data["global_initialized"])

    def test_init_global_creates_config_and_meanings_and_enables(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ykwim_home = root / "global_ykwim"
            work = root / "work"
            work.mkdir()

            run_cli("init", cwd=work, ykwim_home=ykwim_home)
            cfg = json.loads((ykwim_home / "config.json").read_text(encoding="utf-8"))
            self.assertEqual(cfg["enabled"], True)
            self.assertEqual(cfg["capture_mode"], "hybrid")
            self.assertEqual(cfg["max_injected_entries"], 40)

            meanings = (ykwim_home / "meanings.md").read_text(encoding="utf-8")
            self.assertIn("## Shorthand & Vocabulary", meanings)
            self.assertIn("## Intent & Scope Defaults", meanings)
            self.assertIn("## Communication & Output Style", meanings)

            status = json.loads(run_cli("status", "--json", cwd=work, ykwim_home=ykwim_home).stdout)
            self.assertTrue(status["enabled"])
            self.assertEqual(status["enabled_source"], "global")

    def test_toggle_precedence_env_over_project_over_global(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ykwim_home = root / "global_ykwim"
            repo = root / "repo"
            repo.mkdir()
            init_git_repo(repo)

            run_cli("init", cwd=repo, ykwim_home=ykwim_home)
            run_cli("init", "--scope", "project", "--cwd", str(repo), cwd=repo, ykwim_home=ykwim_home)

            run_cli("off", "--scope", "project", "--cwd", str(repo), cwd=repo, ykwim_home=ykwim_home)
            st = json.loads(run_cli("status", "--json", cwd=repo, ykwim_home=ykwim_home).stdout)
            self.assertFalse(st["enabled"])
            self.assertEqual(st["enabled_source"], "project")

            st_env = json.loads(
                run_cli(
                    "status",
                    "--json",
                    cwd=repo,
                    ykwim_home=ykwim_home,
                    extra_env={"YKWIM_ENABLED": "1"},
                ).stdout
            )
            self.assertTrue(st_env["enabled"])
            self.assertEqual(st_env["enabled_source"], "env")

            (repo / ".ykwim" / "config.json").unlink()
            run_cli("off", cwd=repo, ykwim_home=ykwim_home)
            st_global = json.loads(run_cli("status", "--json", cwd=repo, ykwim_home=ykwim_home).stdout)
            self.assertFalse(st_global["enabled"])
            self.assertEqual(st_global["enabled_source"], "global")

    def test_init_project_private_uses_git_info_exclude(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ykwim_home = root / "global_ykwim"
            repo = root / "repo"
            repo.mkdir()
            init_git_repo(repo)

            run_cli("init", "--scope", "project", "--cwd", str(repo), cwd=repo, ykwim_home=ykwim_home)
            exclude = (repo / ".git" / "info" / "exclude").read_text(encoding="utf-8")
            self.assertIn(".ykwim/", exclude)
            self.assertFalse((repo / ".gitignore").exists())

            # Running init a second time should not duplicate exclude line.
            run_cli("init", "--scope", "project", "--cwd", str(repo), cwd=repo, ykwim_home=ykwim_home)
            exclude_after = (repo / ".git" / "info" / "exclude").read_text(encoding="utf-8")
            self.assertEqual(exclude_after.count(".ykwim/"), 1)

    def test_init_project_shared_writes_local_gitignore_and_detects_tracked(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ykwim_home = root / "global_ykwim"
            repo = root / "repo"
            repo.mkdir()
            init_git_repo(repo)

            run_cli("init", cwd=repo, ykwim_home=ykwim_home)
            run_cli(
                "init",
                "--scope",
                "project",
                "--shared",
                "--cwd",
                str(repo),
                cwd=repo,
                ykwim_home=ykwim_home,
            )
            local_gi = (repo / ".ykwim" / ".gitignore").read_text(encoding="utf-8")
            self.assertIn(".history.jsonl", local_gi)
            self.assertIn("config.json", local_gi)

            st_untracked = json.loads(run_cli("status", "--json", cwd=repo, ykwim_home=ykwim_home).stdout)
            self.assertFalse(st_untracked["project_tracked_shared"])

            subprocess.run(["git", "add", ".ykwim/meanings.md"], cwd=repo, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "add shared meanings"], cwd=repo, check=True)

            st_tracked = json.loads(run_cli("status", "--json", cwd=repo, ykwim_home=ykwim_home).stdout)
            self.assertTrue(st_tracked["project_tracked_shared"])


if __name__ == "__main__":
    unittest.main()
