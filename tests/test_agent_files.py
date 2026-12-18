"""Exercise the repository's agent settings without starting a client."""

import tempfile
import unittest
from contextlib import chdir
from pathlib import Path

from tools.quality import registry
from tools.quality import validate

BASE = {"mode": "template", "profile": "base"}
CONFIG = ".codex/config.toml"
LIMITS = "[agents]\nmax_concurrent_threads_per_session = 2"
SUBAGENT = ".codex/agents/review.toml"
ENV = ".codex/environments/environment.toml"
ROOT = ".agents/skills/brief/"
SKILL = ROOT + "SKILL.md"
UI = ROOT + "agents/openai.yaml"
INTRO = "---\nname: brief\ndescription: Show callers\n---\nRead the API."
DISPLAY = """interface:
  display_name: Brief
  short_description: Trace callers
  default_prompt: Use $brief to explain this API.
"""
REVIEW = """name = "review"
description = "Review changes"
developer_instructions = "Check the diff"
[features]
shell_tool = false
apps = false
plugins = false
request_permissions_tool = false
"""
ACTION = """version = 1
name = "Unifyx"
[setup]
script = ""
[[actions]]
name = "Check"
icon = "test"
command = "make check"
"""


class AgentFilesTest(unittest.TestCase):
    def setUp(self):
        self.enterContext(
            chdir(self.enterContext(tempfile.TemporaryDirectory()))
        )

    def check(self, files):
        for name, content in files.items():
            path = Path(name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        return validate(BASE, set(files))

    def test_accept_limits_restricted_reviewers_and_manual_actions(self):
        self.check({CONFIG: LIMITS, SUBAGENT: REVIEW, ENV: ACTION})

    def test_refuse_extra_permissions_or_unbounded_delegation(self):
        for change in (
            "[agents",
            "[agents]\nmax_depth = 1",
            LIMITS.replace("2", "true"),
            LIMITS.replace("2", "0"),
            LIMITS.replace("2", "7"),
            LIMITS + '\n[mcp_servers.remote]\ncommand = "example"',
        ):
            with self.subTest(config=change), self.assertRaises(ValueError):
                self.check({CONFIG: change})
        for change in (
            REVIEW.replace("review", "wrong"),
            REVIEW.replace("false", "true", 1),
            REVIEW.replace("apps = false", ""),
            REVIEW.replace("plugins = false", "plugins = 0"),
            REVIEW.replace("Check the diff", "   "),
            'sandbox_mode = "read-only"\n' + REVIEW,
            REVIEW + "other = true",
        ):
            with self.subTest(agent=change), self.assertRaises(ValueError):
                self.check({SUBAGENT: change})

    def test_claude_reviewer_cannot_request_write_or_shell_access(self):
        path = ".claude/agents/unifyx-reviewer.md"
        review = (
            "---\nname: unifyx-reviewer\ndescription: Review changes\n"
            "tools: Read, Grep, Glob\n---\nCheck the supplied diff."
        )
        self.check({path: review})
        for header in (
            "tools: Read, Grep, Glob, Bash",
            "tools: Read, Grep, Glob\ntools: Write",
            "tools: Read, Grep, Glob\nhooks: {}",
            "tools: Read, Grep, Glob\npermissionMode: bypassPermissions",
            "tools: Read, Grep, Glob\nmcpServers: [external]",
            "tools: Read, Grep, Glob\nname: other",
        ):
            with self.subTest(header=header), self.assertRaises(ValueError):
                self.check(
                    {path: review.replace("tools: Read, Grep, Glob", header)}
                )

    def test_claude_guide_remains_manual_without_implicit_permissions(self):
        path = ".claude/skills/unifyx-start/SKILL.md"
        guide = (
            "---\nname: unifyx-start\ndescription: Brief\n"
            "argument-hint: topic\ndisable-model-invocation: true\n---\nRead."
        )
        self.check({path: guide})
        for value in (
            "false",
            "'true'",
            "yes",
            "on",
            "true\nallowed-tools: Bash",
            "true\nhooks: {}",
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.check({path: guide.replace("true", value)})

    def test_claude_settings_must_not_hide_in_other_directories(self):
        for name in (
            ".claude/settings.json",
            "tools/.claude/settings.json",
            "tests/.claude/commands/run.md",
            "tools/.CLAUDE/skills/brief/SKILL.md",
        ):
            with self.subTest(path=name), self.assertRaises(ValueError):
                self.check({name: "{}"})

    def test_actions_cannot_chain_commands_or_run_at_setup(self):
        for change in (
            ACTION.replace('script = ""', 'script = "make test"'),
            ACTION.replace("make check", "make check && make setup"),
            ACTION.replace("make check", "make setup"),
            ACTION + '\n[setup.windows]\nscript = "make test"',
            ACTION.replace("version = 1", "version = true"),
        ):
            with self.subTest(action=change), self.assertRaises(ValueError):
                self.check({ENV: change})

    def test_skill_resources_are_never_executed(self):
        self.check(
            {
                SKILL: INTRO,
                UI: DISPLAY,
                ROOT + "references/API.md": "Read this first.",
                ROOT + "assets/example.json": "{}",
                ROOT + "scripts/show.py": "raise RuntimeError",
                ROOT + "scripts/show.sh": "exit 1",
                ROOT + "scripts/show.js": "throw Error()",
            }
        )

    def test_require_unambiguous_skill_name_description_and_instructions(self):
        for change in (
            INTRO.replace("brief", "other"),
            INTRO.replace("Show callers", "   "),
            INTRO.replace("Show callers", "["),
            INTRO.replace("brief", "other\nname: brief"),
            INTRO.replace("Read the API.", "  "),
            INTRO.replace("---\n", "", 1),
        ):
            with self.subTest(skill=change), self.assertRaises(ValueError):
                self.check({SKILL: change})
        for change in (
            DISPLAY.replace("Brief", "null"),
            DISPLAY + "dependencies: {}\n",
            DISPLAY + "  display_name: Shadow\n",
        ):
            with self.subTest(ui=change), self.assertRaises(ValueError):
                self.check({SKILL: INTRO, UI: change})

    def test_reject_orphans_unexpected_types_and_private_files(self):
        with self.assertRaises(ValueError):
            self.check({ROOT + "references/API.md": "# API"})
        for name in (
            ".codex/hooks.json",
            ".codex/auth.json",
            ".agent/skills/brief/SKILL.md",
            ROOT + "assets/run.py",
            ROOT + "scripts/.env.sh",
            ROOT + "scripts/secrets/token.sh",
            ROOT + "references/run.js",
        ):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.check({SKILL: INTRO, name: INTRO})

    def test_reject_yaml_aliases_and_merge_keys_before_expansion(self):
        for header in (
            "name: &id brief\ndescription: *id",
            "name: &id brief\ndescription: Description",
            "<<: {name: brief, description: Description}",
        ):
            with self.subTest(header=header), self.assertRaises(ValueError):
                self.check({SKILL: f"---\n{header}\n---\nRead the docs."})

    def test_reject_links_and_executable_files(self):
        name = ROOT + "scripts/show.sh"
        files = {SKILL: INTRO, name: "exit 0"}
        self.check(files)
        path = Path(name)
        path.chmod(0o755)
        with self.assertRaises(ValueError):
            validate(BASE, set(files))
        path.chmod(0o644)
        path.rename("target")
        path.symlink_to(Path("target").absolute())
        with self.assertRaises(ValueError):
            validate(BASE, set(files))

    def test_nested_client_settings_cannot_bypass_checks(self):
        config = dict(
            BASE,
            mode="project",
            owner="team",
            register="test",
            component=[
                dict(path="apps/web", lint=["a"], build=["b"], test=["c"])
            ],
        )
        for directory in (".agent", ".agents", ".codex", ".CODEX"):
            with self.subTest(profile=directory), self.assertRaises(ValueError):
                registry(dict(BASE, profile=directory))
            bad = dict(config["component"][0], path=f"apps/{directory}")
            with (
                self.subTest(component=directory),
                self.assertRaises(ValueError),
            ):
                registry(dict(config, component=[bad]))
        for name in (
            "apps/web/.codex/config.toml",
            "apps/web/src/.agents/skills/brief/SKILL.md",
            "apps/web/.agent/skills/brief/SKILL.md",
            "apps/web/.CODEX/agents/review.toml",
        ):
            path = Path(name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("sample")
            with self.subTest(path=name), self.assertRaises(ValueError):
                validate(config, {name})
