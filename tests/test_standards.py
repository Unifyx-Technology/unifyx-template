"""Exercise real Git repositories with file transport only."""

import io
import os
import subprocess
import tempfile
import unittest
from contextlib import chdir
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from tools import standards

DOCS = "docs/unifyx-docs"
PLUGINS = "plugins/unifyx-plugins"


def git(*args: str, cwd: Path = Path(".")) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, check=True
    ).stdout.strip()


def commit(repo: Path, version: str) -> str:
    (repo / "guide.md").write_text(version, encoding="utf-8")
    git("add", "guide.md", cwd=repo)
    git("commit", "-m", version, cwd=repo)
    return git("rev-parse", "HEAD", cwd=repo)


class StandardsTest(unittest.TestCase):
    def setUp(self) -> None:
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        env = {
            "PATH": os.environ["PATH"],
            "HOME": str(root),
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_ALLOW_PROTOCOL": "file",
            "GIT_AUTHOR_NAME": "Fixture",
            "GIT_AUTHOR_EMAIL": "fixture@users.noreply.github.com",
            "GIT_COMMITTER_NAME": "Fixture",
            "GIT_COMMITTER_EMAIL": "fixture@users.noreply.github.com",
        }
        self.enterContext(patch.dict(os.environ, env, clear=True))
        self.output = self.enterContext(redirect_stdout(io.StringIO()))
        self.upstream = root / "upstream"
        self.project = root / "project"
        self.docs = self.project / DOCS
        for path in (self.upstream, self.project):
            git("init", "-b", "main", str(path), cwd=root)
        self.enterContext(chdir(self.project))
        self.enterContext(
            patch.dict(
                standards.SOURCES, {Path(DOCS): str(self.upstream)}, clear=True
            )
        )
        self.first = commit(self.upstream, "First")
        self.modules = Path(".gitmodules")
        self.modules.write_text(
            '[submodule "docs"]\n'
            f"  path = {DOCS}\n  url = {self.upstream}\n  branch = main\n",
            encoding="utf-8",
        )
        git("add", ".gitmodules")
        git("commit", "-m", "Template")

    def pin(self) -> None:
        git(
            "update-index",
            "--add",
            "--cacheinfo",
            f"160000,{self.first},{DOCS}",
        )
        git("commit", "-m", "Pin")

    def add_plugins(self) -> None:
        self.plugins = self.project / PLUGINS
        self.catalog = self.project.parent / "catalog"
        git("init", "-b", "main", str(self.catalog))
        self.plugin_pin = commit(self.catalog, "Plugin v1")
        standards.SOURCES[Path(PLUGINS)] = str(self.catalog)
        with self.modules.open("a", encoding="utf-8") as modules:
            modules.write(
                '[submodule "plugins"]\n'
                f"  path = {PLUGINS}\n  url = {self.catalog}\n  branch = main\n"
                f"  bootstrap = {self.plugin_pin}\n"
            )
        git("add", ".gitmodules")
        git("commit", "-m", "Include plugins")

    def test_verify_requires_both_pins_and_matching_bootstrap(self) -> None:
        self.add_plugins()
        git(
            "config",
            "-f",
            ".gitmodules",
            "submodule.docs.bootstrap",
            self.first,
        )
        with self.assertRaisesRegex(RuntimeError, "docs/unifyx-docs"):
            standards.verify_pins()
        self.assertEqual(git("diff", "--cached", "--name-only"), "")
        standards.sync("init")
        standards.verify_pins()
        git(
            "config",
            "-f",
            ".gitmodules",
            "submodule.plugins.bootstrap",
            self.first,
        )
        with self.assertRaisesRegex(RuntimeError, "plugins/unifyx-plugins"):
            standards.verify_pins()

    def test_dual_bootstrap_preview_and_selective_restore(self) -> None:
        self.add_plugins()
        plugin_next = commit(self.catalog, "Plugin v2")
        with patch("sys.argv", ["standards.py", "init"]):
            self.assertEqual(standards.main(), 0)
        self.assertEqual(
            git("diff", "--cached", "--name-only"), f"{DOCS}\n{PLUGINS}"
        )
        self.assertEqual(
            git("rev-parse", "HEAD", cwd=self.plugins), self.plugin_pin
        )
        git("commit", "-m", "Adopt both pins")
        docs_next = commit(self.upstream, "Docs v2")
        standards.sync("latest")
        self.assertEqual(git("rev-parse", "HEAD", cwd=self.docs), docs_next)
        self.assertEqual(
            git("rev-parse", "HEAD", cwd=self.plugins), plugin_next
        )
        self.assertEqual(standards.index_pin(), self.first)
        self.assertEqual(
            standards.index_pin(standards.PLUGINS), self.plugin_pin
        )
        with patch(
            "sys.argv", ["standards.py", "pinned", "--module", "plugins"]
        ):
            self.assertEqual(standards.main(), 0)
        self.assertEqual(
            git("rev-parse", "HEAD", cwd=self.plugins), self.plugin_pin
        )
        self.assertEqual(git("rev-parse", "HEAD", cwd=self.docs), docs_next)
        standards.sync("pinned")
        self.assertEqual(git("status", "--porcelain"), "")

    def test_plugin_bootstrap_required_before_staging_docs(self) -> None:
        self.add_plugins()
        key = "submodule.plugins.bootstrap"
        git("config", "-f", ".gitmodules", "--unset", key)
        with self.assertRaisesRegex(RuntimeError, key):
            standards.sync("init")
        self.assertEqual(git("diff", "--cached", "--name-only"), "")
        self.assertFalse(self.docs.exists())
        standards.sync("init", "docs")
        self.assertEqual(git("rev-parse", f":{DOCS}"), self.first)
        self.assertFalse(self.plugins.exists())

    def test_plugin_preflight_protects_both_checkouts(self) -> None:
        self.pin()
        self.add_plugins()
        git("config", "submodule.plugins.url", str(self.upstream))
        with self.assertRaisesRegex(RuntimeError, "override"):
            standards.sync("init")
        self.assertFalse(self.docs.exists())
        git("config", "--unset", "submodule.plugins.url")
        standards.sync("init")
        self.assertEqual(git("diff", "--cached", "--name-only"), PLUGINS)
        commit(self.upstream, "Docs v2")
        draft = self.plugins / "guide.md"
        draft.write_text("Draft")
        with self.assertRaisesRegex(RuntimeError, "local changes"):
            standards.sync("latest")
        self.assertEqual(git("rev-parse", "HEAD", cwd=self.docs), self.first)
        self.assertEqual(draft.read_text(), "Draft")
        local = commit(self.plugins, "Local")
        with self.assertRaisesRegex(RuntimeError, "local plugins commits"):
            standards.sync("latest")
        self.assertEqual(git("rev-parse", "HEAD", cwd=self.docs), self.first)
        self.assertEqual(git("rev-parse", "HEAD", cwd=self.plugins), local)

    def test_clone_preview_and_restore_index(self) -> None:
        self.pin()
        second = commit(self.upstream, "Second")
        standards.sync("init")
        self.assertEqual(git("rev-parse", "HEAD", cwd=self.docs), self.first)
        self.assertEqual(
            git("rev-parse", "--absolute-git-dir", cwd=self.docs),
            str(self.project / ".git/modules/docs"),
        )
        draft = self.docs.parent / "README.md"
        draft.write_text("local")
        parent = git("rev-parse", "HEAD")
        standards.sync("latest")
        self.assertEqual(git("rev-parse", "HEAD", cwd=self.docs), second)
        self.assertEqual(git("rev-parse", f":{DOCS}"), self.first)
        self.assertIn(f"{self.first} -> {second}", self.output.getvalue())
        self.assertIn("Review", self.output.getvalue())
        standards.sync("pinned")
        self.assertEqual(git("status", "--porcelain"), "?? docs/README.md")
        self.assertEqual(draft.read_text(), "local")
        standards.sync("latest")
        git("add", DOCS)
        commit(self.upstream, "Third")
        standards.sync("latest")
        standards.sync("pinned")
        self.assertEqual(git("rev-parse", "HEAD", cwd=self.docs), second)
        self.assertEqual(git("rev-parse", "HEAD"), parent)

    def test_template_stages_only_missing_gitlink(self) -> None:
        for action in ("latest", "pinned"):
            with self.assertRaisesRegex(RuntimeError, "init first"):
                standards.sync(action)
        self.docs.parent.mkdir()
        readme = self.docs.parent / "README.md"
        readme.write_text("project")
        git("add", "docs/README.md")
        git("commit", "-m", "Project docs without the gitlink")
        self.modules.write_text(self.modules.read_text() + "# Keep\n")
        readme.write_text("draft")
        Path("docs/extra").write_text("preserve")
        git("add", "docs/extra")
        standards.sync("init")
        self.assertEqual(git("rev-parse", f":{DOCS}"), self.first)
        self.assertEqual(git("rev-parse", "HEAD", cwd=self.docs), self.first)
        self.assertEqual(
            git("diff", "--cached", "--name-only"), f"docs/extra\n{DOCS}"
        )
        self.assertEqual(readme.read_text(), "draft")
        self.assertEqual(
            git("diff", "--name-only"), ".gitmodules\ndocs/README.md"
        )
        self.assertIn("commit", self.output.getvalue())

    def test_local_changes_and_commits_are_preserved(self) -> None:
        self.pin()
        standards.sync("init")
        commit(self.upstream, "Upstream")
        (self.docs / "guide.md").write_text("work")
        with self.assertRaisesRegex(RuntimeError, "local changes"):
            standards.sync("latest")
        self.assertEqual((self.docs / "guide.md").read_text(), "work")
        local = commit(self.docs, "Local")
        for action in ("init", "latest", "pinned"):
            with self.assertRaisesRegex(RuntimeError, "local docs commits"):
                standards.sync(action)
            self.assertEqual(git("rev-parse", "HEAD", cwd=self.docs), local)
        (self.docs / "notes").write_text("draft")
        with self.assertRaisesRegex(RuntimeError, "local changes"):
            standards.sync("pinned")

    def test_unmanaged_docs_is_untouched(self) -> None:
        self.docs.mkdir(parents=True)
        (self.docs / "notes").write_text("draft")
        with self.assertRaisesRegex(RuntimeError, "existing docs"):
            standards.sync("init")
        self.assertEqual((self.docs / "notes").read_text(), "draft")
        self.assertEqual(git("ls-files", DOCS), "")

    def test_untrusted_configuration_is_rejected(self) -> None:
        for key in ("url", "branch", "path"):
            name = f"submodule.docs.{key}"
            original = git("config", "-f", ".gitmodules", name)
            git("config", "-f", ".gitmodules", name, "unexpected")
            with self.assertRaisesRegex(RuntimeError, name):
                standards.sync("init")
            git("config", "-f", ".gitmodules", name, original)
        git("config", "submodule.docs.url", "unexpected")
        with self.assertRaisesRegex(RuntimeError, "override"):
            standards.sync("init")
        self.assertFalse(self.docs.exists())

    def test_reject_changed_origin(self) -> None:
        self.pin()
        standards.sync("init")
        git("remote", "set-url", "origin", "unexpected", cwd=self.docs)
        with self.assertRaisesRegex(RuntimeError, "docs origin"):
            standards.sync("latest")

    def test_reject_url_rewrite(self) -> None:
        git("config", "url.unexpected.insteadOf", str(self.upstream))
        with self.assertRaisesRegex(RuntimeError, "URL rewriting"):
            standards.sync("init")
        self.assertEqual(git("ls-files", DOCS), "")

    def test_protect_ignored_files(self) -> None:
        self.pin()
        standards.sync("init")
        excludes = self.project / "excludes"
        excludes.write_text("draft\n")
        git("config", "core.excludesFile", str(excludes), cwd=self.docs)
        (self.docs / "draft").write_text("my notes")
        self.assertEqual(git("status", "--porcelain", cwd=self.docs), "")
        with self.assertRaisesRegex(RuntimeError, "extra files"):
            standards.sync("latest")
        self.assertEqual((self.docs / "draft").read_text(), "my notes")

    def test_reject_duplicate_path(self) -> None:
        for path in ("docs", DOCS):
            git("config", "-f", ".gitmodules", "submodule.other.path", path)
            with self.assertRaisesRegex(RuntimeError, "duplicate"):
                standards.sync("init")
            self.assertFalse(self.docs.exists())

    def test_reject_symlink(self) -> None:
        self.docs.parent.mkdir()
        self.docs.symlink_to(self.upstream, target_is_directory=True)
        with self.assertRaisesRegex(RuntimeError, "symlink"):
            standards.sync("init")
        self.assertTrue(self.docs.is_symlink())

    def test_reject_parent_symlink_before_staging(self) -> None:
        self.docs.parent.symlink_to(self.upstream, target_is_directory=True)
        with self.assertRaisesRegex(RuntimeError, "symlink"):
            standards.sync("init")
        self.assertFalse(self.docs.exists())
        self.assertEqual(git("diff", "--cached", "--name-only"), "")

    def test_reject_legacy_checkout_before_staging(self) -> None:
        git("init", "-b", "main", "docs")
        commit(self.docs.parent, "Local")
        with self.assertRaisesRegex(RuntimeError, "docs/.git"):
            standards.sync("init")
        self.assertFalse(self.docs.exists())
        self.assertEqual(git("diff", "--cached", "--name-only"), "")

    def test_reject_legacy_parent_gitlink(self) -> None:
        git("update-index", "--add", "--cacheinfo", f"160000,{self.first},docs")
        with self.assertRaisesRegex(RuntimeError, "index entry at docs"):
            standards.sync("init")
        self.assertEqual(git("rev-parse", ":docs"), self.first)
        self.assertFalse(self.docs.exists())

    def test_do_not_reassign_another_worktree(self) -> None:
        self.pin()
        standards.sync("init")
        backup = self.docs.parent / "backup"
        self.docs.rename(backup)
        git(
            "config",
            "-f",
            ".git/modules/docs/config",
            "core.worktree",
            str(backup),
        )
        with self.assertRaisesRegex(RuntimeError, "worktree"):
            standards.sync("init")
        self.assertEqual(
            git("rev-parse", "--show-toplevel", cwd=backup), str(backup)
        )
        self.assertFalse(self.docs.exists())

    def test_reinitialize_deactivated_submodule(self) -> None:
        self.pin()
        standards.sync("init")
        git("submodule", "deinit", "--", DOCS)
        standards.sync("init")
        self.assertEqual(git("rev-parse", "HEAD", cwd=self.docs), self.first)

    def test_reject_tracked_files_even_if_worktree_is_empty(self) -> None:
        self.docs.mkdir(parents=True)
        guide = self.docs / "guide.md"
        guide.write_text("project")
        git("add", DOCS)
        guide.rename(self.docs.parent / "guide.md")
        with self.assertRaisesRegex(RuntimeError, "ordinary files"):
            standards.sync("init")
        self.assertEqual(git("show", f":{DOCS}/guide.md"), "project")

    def test_reject_staged_deletion(self) -> None:
        self.pin()
        git("read-tree", "HEAD^")
        with self.assertRaisesRegex(RuntimeError, "staged deletion"):
            standards.sync("init")
        self.assertEqual(git("ls-files", DOCS), "")

    def test_restore_new_pin_absent_locally(self) -> None:
        self.pin()
        standards.sync("init")
        second = commit(self.upstream, "Second")
        git("update-index", "--cacheinfo", f"160000,{second},{DOCS}")
        standards.sync("pinned")
        self.assertEqual(git("rev-parse", "HEAD", cwd=self.docs), second)
        git("update-index", "--cacheinfo", f"160000,{self.first},{DOCS}")
        standards.sync("pinned")
        self.assertEqual(git("rev-parse", "HEAD", cwd=self.docs), self.first)

    def test_bootstrap_uses_published_snapshot_and_does_not_downgrade(self):
        git("switch", "-c", "1.0.1", cwd=self.upstream)
        candidate = commit(self.upstream, "Candidate")
        git("switch", "main", cwd=self.upstream)
        git(
            "config", "-f", ".gitmodules", "submodule.docs.bootstrap", candidate
        )
        standards.sync("init")
        self.assertEqual(git("rev-parse", f":{DOCS}"), candidate)
        standards.sync("latest")
        self.assertEqual(git("rev-parse", "HEAD", cwd=self.docs), candidate)
        git("merge", "--ff-only", candidate, cwd=self.upstream)
        future = commit(self.upstream, "Next")
        standards.sync("latest")
        self.assertEqual(git("rev-parse", "HEAD", cwd=self.docs), future)

    def test_invalid_bootstrap_never_stages_a_pointer(self):
        git("config", "-f", ".gitmodules", "submodule.docs.bootstrap", "main")
        with self.assertRaisesRegex(RuntimeError, "bootstrap"):
            standards.sync("init")
        self.assertEqual(git("ls-files", DOCS), "")
