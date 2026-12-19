"""Initialize, preview, or restore the shared submodules from the project root."""

import argparse
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

DOCS = Path("docs/unifyx-docs")
PLUGINS = Path("plugins/unifyx-plugins")
# Names in .gitmodules match their top-level directories, not the nested paths.
SOURCES = {
    DOCS: "https://github.com/Unifyx-Technology/unifyx-docs.git",
    PLUGINS: "https://github.com/Unifyx-Technology/unifyx-plugins.git",
}
MAIN = "refs/remotes/origin/main"


def git(*args: str, cwd: Path = Path("."), optional: bool = False) -> str:
    result = subprocess.run(
        ["git", "-c", "submodule.recurse=false", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    if optional and result.returncode == 1:
        return ""
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or f"git {args[0]} failed")
    return result.stdout.removesuffix("\n")


def validate_config(path: Path = DOCS) -> None:
    module = path.parent.name
    url = SOURCES[path]
    if git("rev-parse", "--show-toplevel") != str(Path.cwd()):
        raise RuntimeError("Run this command from the repository root.")
    modules = Path(".gitmodules")
    if modules.is_symlink() or not modules.is_file():
        raise RuntimeError("Restore the project's .gitmodules file first.")
    for key, value in (("path", str(path)), ("url", url), ("branch", "main")):
        name = f"submodule.{module}.{key}"
        actual = git(
            "config", "--file", ".gitmodules", "--get-all", name, optional=True
        )
        if actual != value:
            raise RuntimeError(f"Expected {name} = {value} in .gitmodules.")
        override = git("config", "--get-all", name, optional=True)
        if override and override != value:
            raise RuntimeError(f"Check the Git config override for {name}.")
    owner = git(
        "config",
        "--file",
        ".gitmodules",
        "--get-regexp",
        r"^submodule\..*\.path$",
        f"^{path.parent}(/{path.name})?$",
    )
    if owner != f"submodule.{module}.path {path}":
        raise RuntimeError(f"Resolve duplicate {module} paths in .gitmodules.")
    if git("ls-remote", "--get-url", url) != url:
        raise RuntimeError(f"Check Git URL rewriting for {url}.")


def index_pin(path: Path = DOCS) -> str:
    """Read a gitlink SHA, returning an empty string only for a missing pin."""
    entry = git("ls-files", "--stage", "--", str(path))
    if not entry:
        # Never turn a legacy gitlink, file or symlink into a directory.
        parent = str(path.parent)
        if parent in git("ls-files", "--", parent).splitlines():
            raise RuntimeError(f"Resolve the index entry at {parent} first.")
        if git("rev-parse", "--verify", "--quiet", "HEAD", optional=True):
            if git("ls-tree", "HEAD", "--", str(path)) or git(
                "ls-tree", "HEAD", "--", parent
            ).startswith("160000 "):
                raise RuntimeError(
                    f"Review the staged deletion of {path} first."
                )
        return ""
    fields = entry.split()
    if (
        len(fields) != 4
        or fields[0] != "160000"
        or fields[2:] != ["0", str(path)]
    ):
        raise RuntimeError(
            f"Resolve ordinary files or conflicts in {path} first."
        )
    return fields[1]


def check_layout(path: Path = DOCS) -> None:
    for candidate in (path.parent, path):
        if candidate.is_symlink() or (
            candidate.exists() and not candidate.is_dir()
        ):
            raise RuntimeError(
                f"Move the file or symlink at {candidate} to a safe place."
            )
    legacy = path.parent / ".git"
    if legacy.exists() or legacy.is_symlink():
        raise RuntimeError(f"Resolve the existing checkout at {legacy} first.")


def check_checkout(pin: str, path: Path = DOCS) -> bool:
    check_layout(path)
    module = path.parent.name
    url = SOURCES[path]
    populated = path.exists() and any(path.iterdir())
    metadata = Path(
        git("rev-parse", "--git-path", f"modules/{module}")
    ).resolve()
    if populated:
        link = path / ".git"
        if not pin or link.is_symlink() or not link.is_file():
            raise RuntimeError(
                f"Move existing {path} contents to a safe place."
            )
        git_dir = Path(git("rev-parse", "--absolute-git-dir", cwd=path))
        top = Path(git("rev-parse", "--show-toplevel", cwd=path))
        if git_dir != metadata or top != path.resolve():
            raise RuntimeError(f"Check {link} before updating this worktree.")
        if git(
            "status",
            "--porcelain",
            "--untracked-files=all",
            "--ignored",
            "--ignore-submodules=none",
            cwd=path,
        ):
            raise RuntimeError(f"Save local changes and extra files in {path}.")
    if metadata.exists():
        # A deinitialized submodule can still have an unpublished HEAD.
        repo = f"--git-dir={metadata}"
        if not populated:
            # A reused checkout must still point to this worktree.
            worktree = git(
                repo, "config", "--get-all", "core.worktree", optional=True
            )
            if worktree and (metadata / worktree).resolve() != path.resolve():
                raise RuntimeError(
                    f"Check the existing worktree in {metadata}."
                )
        if git(repo, "remote", "get-url", "--all", "origin") != url:
            raise RuntimeError(f"Restore the {module} origin to {url}.")
        head = git(repo, "rev-parse", "HEAD")
        if head != pin and git(repo, "rev-list", "-1", f"{MAIN}..HEAD"):
            # Fetching a newer pin by SHA leaves origin/main stale. Refresh
            # before treating it as unpublished work on the return trip.
            git(repo, "fetch", "--no-tags", "origin", f"refs/heads/main:{MAIN}")
            if git(repo, "rev-list", "-1", f"{MAIN}..HEAD"):
                raise RuntimeError(
                    f"Save local {module} commits on a branch, then check out the pin."
                )
    return populated


@dataclass(frozen=True)
class Checkout:
    path: Path
    pin: str
    populated: bool
    restore: bool


def prepare(action: str, path: Path) -> Checkout:
    validate_config(path)
    pin = index_pin(path)
    populated = check_checkout(pin, path)
    if pin:
        return Checkout(path, pin, populated, False)
    if action != "init":
        raise RuntimeError("Run python3 tools/standards.py init first.")

    # GitHub template copies may omit gitlinks. Only older docs snapshots
    # without an explicit bootstrap can fall back to the upstream main.
    key = f"submodule.{path.parent.name}.bootstrap"
    pin = git("config", "-f", ".gitmodules", "--get-all", key, optional=True)
    if not pin and path == DOCS:
        pin = git(
            "ls-remote", "--exit-code", SOURCES[path], "refs/heads/main"
        ).split()[0]
    if not re.fullmatch("[0-9a-f]{40}", pin) or pin == "0" * 40:
        raise RuntimeError(f"Invalid or missing {key} SHA.")
    return Checkout(path, pin, populated, True)


def checkout(action: str, plan: Checkout) -> None:
    path, pin = plan.path, plan.pin
    if plan.restore:
        git("update-index", "--add", "--cacheinfo", f"160000,{pin},{path}")
        print(
            f"Restored {path} at {pin}. Review and commit the staged gitlink."
        )
    if not plan.populated:
        git("submodule", "update", "--init", "--checkout", "--", str(path))
        if not check_checkout(pin, path):
            raise RuntimeError("Check whether the submodule is active.")
    old = git("rev-parse", "HEAD", cwd=path)
    target = pin
    if old != pin and not git(
        "rev-parse",
        "--verify",
        "-q",
        f"{pin}^{{commit}}",
        cwd=path,
        optional=True,
    ):
        git("fetch", "--no-tags", "origin", pin, cwd=path)
    if action == "latest":
        git("fetch", "--no-tags", "origin", f"refs/heads/main:{MAIN}", cwd=path)
        if git("rev-list", "-1", f"{MAIN}..{pin}", cwd=path):
            print(f"{path} main does not yet include the pin. Keeping the pin.")
        else:
            target = git("rev-parse", MAIN, cwd=path)
    if old != target:
        git("checkout", "--detach", "--no-overwrite-ignore", target, cwd=path)
    current = git("rev-parse", "HEAD", cwd=path)
    if current != target:
        raise RuntimeError(f"Check the configuration for {path} and retry.")
    print(f"{path}: {old} -> {current}")
    if current != pin:
        print(f"Review with git diff --submodule=log -- {path}.")
        print(
            f"Run git add {path} to accept or use pinned to restore the index."
        )
    else:
        print(f"{path} matches the index.")


def verify_pins() -> None:
    """Check committed inputs before CI attempts to restore missing gitlinks."""
    for path in SOURCES:
        validate_config(path)
        pin = index_pin(path)
        key = f"submodule.{path.parent.name}.bootstrap"
        value = git(
            "config", "-f", ".gitmodules", "--get-all", key, optional=True
        )
        if not pin or pin != value:
            raise RuntimeError(f"Expected {path} gitlink to match {key}.")


def sync(action: str, module: str | None = None) -> None:
    """Preflight all requested modules before staging or checking out either."""
    plans = [
        prepare(action, path)
        for path in SOURCES
        if module is None or module == path.parent.name
    ]
    for plan in plans:
        checkout(action, plan)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action", choices=("init", "latest", "pinned", "verify")
    )
    parser.add_argument(
        "--module", choices=[path.parent.name for path in SOURCES]
    )
    args = parser.parse_args()
    try:
        if args.action == "verify":
            if args.module:
                parser.error("verify checks both submodules")
            verify_pins()
        else:
            sync(args.action, args.module)
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
        print(f"standards: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
