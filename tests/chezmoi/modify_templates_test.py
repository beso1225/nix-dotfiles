#!/usr/bin/env python3
"""Regression tests for chezmoi modify_ templates.

The tests render the templates directly, then perform one isolated apply to
verify the private Codex target keeps mode 600. They never touch the real home
directory or the main checkout.
"""

import json
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile


REPO = Path(__file__).resolve().parents[2]
SOURCE = REPO / "chezmoi"
CLAUDE_SETTINGS = "dot_claude/modify_settings.json"
CODEX_CONFIG = "dot_codex/modify_private_config.toml"
CODEX_CONFIG_OLD = "dot_codex/modify_config.toml"

_TEMP = tempfile.TemporaryDirectory(prefix="nix-dotfiles-modify-template-")
CONFIG = Path(_TEMP.name) / "chezmoi.toml"
CONFIG.touch()
CACHE = Path(_TEMP.name) / "cache"

CODEX_CUSTOM_NOOP = b"""# local comment
service_tier = "default"
personality = "pragmatic"
model = "custom-model"
model_reasoning_effort = "high"

[features]
reasoning_effort_override = true
js_repl = false
hooks = true

[features.context_management]
experimental_mode = true

[projects."/local/repo"]
trust_level = "trusted"

[mcp_servers.local]
command = "/local/mcp"
"""

CODEX_DEFAULT_NOOP = b"""model = "gpt-6.1-sol"
model_reasoning_effort = "medium"
personality = "pragmatic"
service_tier = "default"

[features]
hooks = true
js_repl = false
reasoning_effort_override = true

[features.context_management]
experimental_mode = true
"""


def run(command, input=None):
    result = subprocess.run(command, input=input, capture_output=True)
    if result.returncode:
        raise AssertionError(
            "command failed ({}): {}\nstderr: {}".format(
                result.returncode, " ".join(command),
                result.stderr.decode(errors="replace")))
    return result


def chezmoi(*args, input=None):
    return run(
        ["chezmoi", "--config", str(CONFIG), "--cache", str(CACHE),
         "--source", str(SOURCE), *args],
        input=input,
    )


def render(template, data):
    return chezmoi(
        "execute-template", "--with-stdin", "-f", str(SOURCE / template),
        input=data,
    ).stdout


def parse_toml(data):
    output = chezmoi(
        "execute-template", "--with-stdin",
        "{{ fromToml .chezmoi.stdin | toJson }}",
        input=data,
    ).stdout
    return json.loads(output)


def test_claude_settings_noop_is_byte_exact():
    samples = [
        b'{\n  "statusLine": {"type": "command"},\n  "theme": "dark",\n'
        b'  "hooks": {"SessionStart": [{"command": "herdr-session"}]}\n}\n',
        b'{"hooks":{},"theme":"dark","statusLine":{}}',
        b'{\n\t"theme": "dark"\n}\n',
    ]
    for sample in samples:
        assert render(CLAUDE_SETTINGS, sample) == sample, sample


def test_claude_settings_updates_changed_theme_and_preserves_unrelated():
    sample = b'{"theme":"light","localSetting":"preserved","nested":{"a":1}}'
    output = render(CLAUDE_SETTINGS, sample)
    assert output != sample
    result = json.loads(output)
    assert result == {
        "theme": "dark",
        "localSetting": "preserved",
        "nested": {"a": 1},
    }


def test_claude_settings_seeds_missing_theme():
    result = json.loads(render(CLAUDE_SETTINGS, b'{"localSetting": true}'))
    assert result == {"theme": "dark", "localSetting": True}
    assert json.loads(render(CLAUDE_SETTINGS, b"")) == {"theme": "dark"}


def test_codex_config_noop_is_byte_exact_for_custom_values():
    assert render(CODEX_CONFIG, CODEX_CUSTOM_NOOP) == CODEX_CUSTOM_NOOP


def test_codex_config_noop_is_byte_exact_for_default_values():
    assert render(CODEX_CONFIG, CODEX_DEFAULT_NOOP) == CODEX_DEFAULT_NOOP


def test_codex_config_updates_real_difference_and_preserves_unrelated():
    sample = b"""model = "custom-model"
model_reasoning_effort = "high"
notify = ["/local/app"]
personality = "concise"

[features]
hooks = false
local_feature = true

[projects."/local/repo"]
trust_level = "trusted"

[mcp_servers.local]
command = "/local/mcp"
"""
    output = render(CODEX_CONFIG, sample)
    assert output != sample
    result = parse_toml(output)
    assert result["model"] == "custom-model"
    assert result["model_reasoning_effort"] == "high"
    assert result["personality"] == "pragmatic"
    assert result["service_tier"] == "default"
    assert result["notify"] == ["/local/app"]
    assert result["features"] == {
        "hooks": True,
        "js_repl": False,
        "reasoning_effort_override": True,
        "context_management": {"experimental_mode": True},
        "local_feature": True,
    }
    assert result["projects"]["/local/repo"]["trust_level"] == "trusted"
    assert result["mcp_servers"]["local"]["command"] == "/local/mcp"


def test_codex_config_seeds_defaults_only_when_missing_or_empty():
    for sample in (b"", b'model = ""\nmodel_reasoning_effort = ""\n'):
        result = parse_toml(render(CODEX_CONFIG, sample))
        assert result["model"] == "gpt-6.1-sol", sample
        assert result["model_reasoning_effort"] == "medium", sample


def test_codex_config_preserves_nonempty_model_overrides():
    result = parse_toml(render(
        CODEX_CONFIG,
        b'model = "custom-model"\nmodel_reasoning_effort = "low"\n'))
    assert result["model"] == "custom-model"
    assert result["model_reasoning_effort"] == "low"


def test_private_config_maps_to_mode_600_codex_target_without_reserializing():
    assert (SOURCE / CODEX_CONFIG).is_file()
    assert not (SOURCE / CODEX_CONFIG_OLD).exists()

    with tempfile.TemporaryDirectory(prefix="nix-dotfiles-modify-") as temporary:
        root = Path(temporary)
        source = root / "source"
        shutil.copytree(SOURCE, source)
        home = root / "home"
        target = home / ".codex/config.toml"
        target.parent.mkdir(parents=True)
        target.write_bytes(CODEX_CUSTOM_NOOP)
        target.chmod(0o644)
        config = root / "chezmoi.toml"
        config.touch()
        base = [
            "chezmoi",
            "--config", str(config),
            "--source", str(source),
            "--destination", str(home),
            "--persistent-state", str(root / "chezmoistate.boltdb"),
            "--force",
        ]

        run(base + ["init", "--guess-repo-url=false"])
        mapped = Path(run(
            base + ["target-path", str(source / CODEX_CONFIG)]
        ).stdout.decode().strip())
        assert mapped == target, mapped
        assert ".codex/config.toml" in run(
            base + ["managed", "--include=files"]
        ).stdout.decode().splitlines()

        run(base + ["apply", str(target)])
        assert stat.S_IMODE(target.stat().st_mode) == 0o600
        assert target.read_bytes() == CODEX_CUSTOM_NOOP
        assert run(base + ["status", str(target)]).stdout == b""


def main():
    tests = [
        test_claude_settings_noop_is_byte_exact,
        test_claude_settings_updates_changed_theme_and_preserves_unrelated,
        test_claude_settings_seeds_missing_theme,
        test_codex_config_noop_is_byte_exact_for_custom_values,
        test_codex_config_noop_is_byte_exact_for_default_values,
        test_codex_config_updates_real_difference_and_preserves_unrelated,
        test_codex_config_seeds_defaults_only_when_missing_or_empty,
        test_codex_config_preserves_nonempty_model_overrides,
        test_private_config_maps_to_mode_600_codex_target_without_reserializing,
    ]
    for test in tests:
        test()
        print("ok {}".format(test.__name__))
    print("chezmoi modify template contract: ok ({} tests)".format(len(tests)))


if __name__ == "__main__":
    main()
