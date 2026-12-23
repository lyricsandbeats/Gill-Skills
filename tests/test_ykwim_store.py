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


class TestYkwimMeaningsStore(unittest.TestCase):
    def test_add_list_remove_and_project_override_precedence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ykwim_home = root / "global_ykwim"
            repo = root / "repo"
            repo.mkdir()
            init_git_repo(repo)
            run_cli("init", cwd=repo, ykwim_home=ykwim_home)
            run_cli("init", "--scope", "project", "--cwd", str(repo), cwd=repo, ykwim_home=ykwim_home)

            run_cli(
                "add",
                "--id",
                "ship-it",
                "--trigger",
                "ship it",
                "--mean",
                "Open a draft PR",
                "--not-mean",
                "Merge directly",
                "--scope",
                "global",
                "--cwd",
                str(repo),
                cwd=repo,
                ykwim_home=ykwim_home,
            )
            run_cli(
                "add",
                "--id",
                "ship-it",
                "--trigger",
                "ship it",
                "--mean",
                "Run tests and push to staging",
                "--scope",
                "project",
                "--cwd",
                str(repo),
                cwd=repo,
                ykwim_home=ykwim_home,
            )

            items = json.loads(run_cli("list", "--json", "--cwd", str(repo), cwd=repo, ykwim_home=ykwim_home).stdout)
            self.assertEqual(len(items), 1)
            self.assertEqual(items[0]["scope"], "project")
            self.assertTrue(items[0]["overrides_global"])
            self.assertEqual(items[0]["mean"], "Run tests and push to staging")

            run_cli("remove", "--id", "ship-it", "--scope", "project", "--cwd", str(repo), cwd=repo, ykwim_home=ykwim_home)
            items_after = json.loads(run_cli("list", "--json", "--cwd", str(repo), cwd=repo, ykwim_home=ykwim_home).stdout)
            self.assertEqual(len(items_after), 1)
            self.assertEqual(items_after[0]["scope"], "global")
            self.assertEqual(items_after[0]["mean"], "Open a draft PR")

    def test_hand_edited_markdown_roundtrip_and_missing_not_field(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ykwim_home = root / "global_ykwim"
            work = root / "work"
            work.mkdir()
            run_cli("init", cwd=work, ykwim_home=ykwim_home)

            hand_edited = """# YKWIM Meanings

<!-- My custom note -->

## Shorthand & Vocabulary

- **id:** `tighten-this-up`
  - **When I say:** "tighten this up"
  - **I mean:** Cut filler words while keeping sections.
  - **Updated:** 2026-12-01 | **Source:** manual

## Intent & Scope Defaults

## Communication & Output Style
"""
            (ykwim_home / "meanings.md").write_text(hand_edited, encoding="utf-8")

            run_cli(
                "add",
                "--trigger",
                "keep it brief",
                "--mean",
                "At most 3 bullets",
                "--category",
                "Communication & Output Style",
                "--cwd",
                str(work),
                cwd=work,
                ykwim_home=ykwim_home,
            )

            items = json.loads(run_cli("list", "--json", cwd=work, ykwim_home=ykwim_home).stdout)
            by_id = {e["id"]: e for e in items}
            self.assertIn("tighten-this-up", by_id)
            self.assertEqual(by_id["tighten-this-up"]["mean"], "Cut filler words while keeping sections.")
            self.assertEqual(by_id["tighten-this-up"]["not_mean"], "")
            self.assertIn("keep-it-brief", by_id)

    def test_add_sanitizes_multiline_and_quotes_and_updates_in_place(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ykwim_home = root / "global_ykwim"
            work = root / "work"
            work.mkdir()
            run_cli("init", cwd=work, ykwim_home=ykwim_home)

            run_cli(
                "add",
                "--trigger",
                'fix "this" bug\nnow',
                "--mean",
                "Line one\nLine two `code`",
                "--cwd",
                str(work),
                cwd=work,
                ykwim_home=ykwim_home,
            )
            items = json.loads(run_cli("list", "--json", cwd=work, ykwim_home=ykwim_home).stdout)
            self.assertEqual(len(items), 1)
            entry_id = items[0]["id"]
            self.assertNotIn("\n", items[0]["trigger"])
            self.assertNotIn("\n", items[0]["mean"])

            run_cli(
                "add",
                "--id",
                entry_id,
                "--trigger",
                'fix "this" bug now',
                "--mean",
                "Smallest fix only",
                "--cwd",
                str(work),
                cwd=work,
                ykwim_home=ykwim_home,
            )
            items_updated = json.loads(run_cli("list", "--json", cwd=work, ykwim_home=ykwim_home).stdout)
            self.assertEqual(len(items_updated), 1)
            self.assertEqual(items_updated[0]["mean"], "Smallest fix only")

    def test_move_between_global_and_project_and_undo_all_mutations(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ykwim_home = root / "global_ykwim"
            repo = root / "repo"
            repo.mkdir()
            init_git_repo(repo)
            run_cli("init", cwd=repo, ykwim_home=ykwim_home)
            run_cli("init", "--scope", "project", "--cwd", str(repo), cwd=repo, ykwim_home=ykwim_home)

            # add -> undo removes it
            run_cli("add", "--id", "rule-a", "--trigger", "rule a", "--mean", "v1", "--cwd", str(repo), cwd=repo, ykwim_home=ykwim_home)
            run_cli("undo", "--scope", "global", "--cwd", str(repo), cwd=repo, ykwim_home=ykwim_home)
            self.assertEqual(json.loads(run_cli("list", "--json", cwd=repo, ykwim_home=ykwim_home).stdout), [])

            # add -> update -> undo restores v1
            run_cli("add", "--id", "rule-a", "--trigger", "rule a", "--mean", "v1", "--cwd", str(repo), cwd=repo, ykwim_home=ykwim_home)
            run_cli("add", "--id", "rule-a", "--trigger", "rule a", "--mean", "v2", "--cwd", str(repo), cwd=repo, ykwim_home=ykwim_home)
            run_cli("undo", "--scope", "global", "--cwd", str(repo), cwd=repo, ykwim_home=ykwim_home)
            items = json.loads(run_cli("list", "--json", cwd=repo, ykwim_home=ykwim_home).stdout)
            self.assertEqual(items[0]["mean"], "v1")

            # remove -> undo restores v1
            run_cli("remove", "--id", "rule-a", "--scope", "global", "--cwd", str(repo), cwd=repo, ykwim_home=ykwim_home)
            self.assertEqual(json.loads(run_cli("list", "--json", cwd=repo, ykwim_home=ykwim_home).stdout), [])
            run_cli("undo", "--scope", "global", "--cwd", str(repo), cwd=repo, ykwim_home=ykwim_home)
            self.assertEqual(len(json.loads(run_cli("list", "--json", cwd=repo, ykwim_home=ykwim_home).stdout)), 1)

            # move global -> project
            run_cli("move", "--id", "rule-a", "--to", "project", "--cwd", str(repo), cwd=repo, ykwim_home=ykwim_home)
            g_items = json.loads(run_cli("list", "--scope", "global", "--json", "--cwd", str(repo), cwd=repo, ykwim_home=ykwim_home).stdout)
            p_items = json.loads(run_cli("list", "--scope", "project", "--json", "--cwd", str(repo), cwd=repo, ykwim_home=ykwim_home).stdout)
            self.assertEqual(len(g_items), 0)
            self.assertEqual(len(p_items), 1)
            self.assertEqual(p_items[0]["mean"], "v1")

    def test_render_respects_disabled_and_max_injected_entries_cap(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ykwim_home = root / "global_ykwim"
            repo = root / "repo"
            repo.mkdir()
            init_git_repo(repo)
            run_cli("init", cwd=repo, ykwim_home=ykwim_home)
            run_cli("init", "--scope", "project", "--cwd", str(repo), cwd=repo, ykwim_home=ykwim_home)

            cfg_path = ykwim_home / "config.json"
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            cfg["max_injected_entries"] = 3
            cfg_path.write_text(json.dumps(cfg), encoding="utf-8")

            for i in range(1, 4):
                run_cli("add", "--id", f"g-{i}", "--trigger", f"global {i}", "--mean", f"gmean {i}", "--cwd", str(repo), cwd=repo, ykwim_home=ykwim_home)
            for i in range(1, 3):
                run_cli("add", "--id", f"p-{i}", "--trigger", f"project {i}", "--mean", f"pmean {i}", "--scope", "project", "--cwd", str(repo), cwd=repo, ykwim_home=ykwim_home)

            rendered = run_cli("render", "--cwd", str(repo), cwd=repo, ykwim_home=ykwim_home).stdout
            self.assertIn("[project]", rendered)
            self.assertIn("pmean 1", rendered)
            self.assertIn("pmean 2", rendered)
            self.assertIn("and 2 more", rendered)

            run_cli("off", cwd=repo, ykwim_home=ykwim_home)
            rendered_off = run_cli("render", "--cwd", str(repo), cwd=repo, ykwim_home=ykwim_home).stdout
            self.assertEqual(rendered_off, "")


if __name__ == "__main__":
    unittest.main()
