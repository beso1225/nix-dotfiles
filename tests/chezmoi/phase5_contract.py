#!/usr/bin/env python3
"""Verify Phase 5 home.file ownership audit and zsh parent/child boundary."""

from pathlib import Path
import re
import shutil
import subprocess
import tempfile


REPO = Path(__file__).resolve().parents[2]
SHELL_NIX = REPO / "nix/home/shell.nix"
CHEZMOI_SOURCE = REPO / "chezmoi"
CHEZMOI_IGNORE = CHEZMOI_SOURCE / ".chezmoiignore"
LOCAL_ZSH_SOURCE = CHEZMOI_SOURCE / "dot_config/zsh/create_local.zsh"


def check_home_file_audit() -> None:
    nix_files = sorted(REPO.glob("nix/**/*.nix")) + [REPO / "flake.nix"]
    home_file_declarers: list[Path] = []
    for nix_file in nix_files:
        text = nix_file.read_text()
        assert not re.search(r"\bxdg\.configFile\b", text), (
            f"unexpected xdg.configFile declaration in {nix_file.relative_to(REPO)}"
        )
        if re.search(r"\bhome\.file\b", text):
            home_file_declarers.append(nix_file)

    assert home_file_declarers == [SHELL_NIX], (
        f"home.file must only be declared in nix/home/shell.nix, got: {home_file_declarers}"
    )

    shell_text = SHELL_NIX.read_text()
    match = re.search(r"(?ms)^  home\.file = \{\n(.*?)^  \};", shell_text)
    assert match, "expected home.file block in nix/home/shell.nix"
    block = match.group(1)

    declared_paths: list[str] = []
    for raw_line in block.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        key_match = re.match(r'^"([^"]+)"\.', line)
        assert key_match, f"unexpected home.file entry syntax: {line!r}"
        declared_paths.append(key_match.group(1))

    assert declared_paths == [".gitconfig"], (
        f"only .gitconfig may remain in home.file; found {declared_paths}"
    )


def extract_local_zsh_source_block() -> str:
    shell_text = SHELL_NIX.read_text()
    assert re.search(r"(?m)^\s*programs\.zsh\s*=\s*\{", shell_text)
    assert re.search(r"(?m)^\s*enable\s*=\s*true;", shell_text)
    assert re.search(r"(?m)^\s*dotDir\s*=\s*config\.home\.homeDirectory;", shell_text), (
        "programs.zsh.dotDir must be pinned to config.home.homeDirectory"
    )
    assert not re.search(r"\binitExtra\b", shell_text), (
        "use programs.zsh.initContent instead of removed initExtra"
    )
    assert re.search(r"(?m)^\s*initContent\s*=\s*lib\.mkMerge\s*\[", shell_text), (
        "programs.zsh.initContent must use lib.mkMerge to order local.zsh last"
    )
    mk_after_match = re.search(
        r"(?ms)\(lib\.mkAfter\s+''\n(.*?)''\)",
        shell_text,
    )
    assert mk_after_match, (
        "local.zsh must be sourced inside a lib.mkAfter block so user overrides run last"
    )
    mk_after_body = mk_after_match.group(1)

    match = re.search(
        r'(?ms)^([ \t]*if \[ -f "\$HOME/\.config/zsh/local\.zsh" \][^\n]*\n'
        r'[ \t]*source "\$HOME/\.config/zsh/local\.zsh"\n'
        r'[ \t]*fi)$',
        mk_after_body,
    )
    assert match, (
        "nix/home/shell.nix must conditionally source $HOME/.config/zsh/local.zsh inside lib.mkAfter"
    )
    return match.group(1)


def check_chezmoi_boundaries() -> None:
    assert LOCAL_ZSH_SOURCE.is_file(), f"missing {LOCAL_ZSH_SOURCE.relative_to(REPO)}"
    assert LOCAL_ZSH_SOURCE.read_text().strip(), "create_local.zsh must not be empty"

    ignore_lines = {
        line.strip()
        for line in CHEZMOI_IGNORE.read_text().splitlines()
        if line.strip() and not line.strip().startswith("#")
    }
    for nix_owned in (".gitconfig", ".zshenv", ".zprofile", ".zshrc"):
        assert nix_owned in ignore_lines, f"{nix_owned} must remain in .chezmoiignore"


def run_chezmoi(home: Path, config: Path, state: Path, *args: str, force: bool = False) -> str:
    cmd = [
        "chezmoi",
        "--config",
        str(config),
        "--source",
        str(CHEZMOI_SOURCE),
        "--destination",
        str(home),
        "--persistent-state",
        str(state),
    ]
    if force:
        cmd.append("--force")
    cmd.extend(args)
    result = subprocess.run(cmd, stdin=subprocess.DEVNULL, text=True, capture_output=True)
    if result.returncode != 0:
        raise RuntimeError(
            f"chezmoi {' '.join(args)} failed ({result.returncode}): {result.stderr or result.stdout}"
        )
    return result.stdout


def run_zsh_snippet(home: Path, snippet: str, extra: str = "") -> subprocess.CompletedProcess[str]:
    zsh = shutil.which("zsh")
    assert zsh, "zsh must be available in PATH"
    script = f"setopt errexit nounset\n{snippet}\n{extra}\n"
    return subprocess.run(
        [zsh, "-f"],
        input=script,
        text=True,
        capture_output=True,
        env={"HOME": str(home), "PATH": "/usr/bin:/bin"},
    )


def check_chezmoi_and_zsh_runtime(source_block: str) -> None:
    expected_seed = LOCAL_ZSH_SOURCE.read_bytes()

    with tempfile.TemporaryDirectory(prefix="nix-dotfiles-phase5-") as temporary:
        root = Path(temporary)

        # 1. Fresh home: absent local.zsh -> zsh starts cleanly; chezmoi seeds it;
        # repeated apply is idempotent; user-local edits survive subsequent apply.
        fresh_home = root / "fresh"
        fresh_home.mkdir()
        absent_res = run_zsh_snippet(fresh_home, source_block)
        assert absent_res.returncode == 0, absent_res.stderr
        assert absent_res.stdout == "" and absent_res.stderr == ""

        fresh_cfg = root / "fresh.toml"
        fresh_cfg.touch()
        fresh_state = root / "fresh.boltdb"

        run_chezmoi(fresh_home, fresh_cfg, fresh_state, "init", "--guess-repo-url=false")
        run_chezmoi(fresh_home, fresh_cfg, fresh_state, "apply")

        managed = set(
            run_chezmoi(
                fresh_home, fresh_cfg, fresh_state, "managed", "--include=files,symlinks"
            ).splitlines()
        )
        assert ".config/zsh/local.zsh" in managed
        assert ".config/zsh/functions/ccnew" in managed
        assert ".config/zsh/functions/oprun" in managed
        assert ".config/zsh/functions/y" in managed
        for nix_owned in (".zshrc", ".zshenv", ".zprofile", ".gitconfig"):
            assert nix_owned not in managed, f"double ownership detected for {nix_owned}"

        local_zsh = fresh_home / ".config/zsh/local.zsh"
        assert local_zsh.is_file()
        assert local_zsh.read_bytes() == expected_seed
        assert run_chezmoi(fresh_home, fresh_cfg, fresh_state, "status").strip() == ""
        assert run_chezmoi(fresh_home, fresh_cfg, fresh_state, "diff").strip() == ""

        seeded_res = run_zsh_snippet(fresh_home, source_block)
        assert seeded_res.returncode == 0, seeded_res.stderr
        assert seeded_res.stdout == "" and seeded_res.stderr == ""

        # Repeated apply (without --force) must be idempotent.
        run_chezmoi(fresh_home, fresh_cfg, fresh_state, "apply")
        assert local_zsh.read_bytes() == expected_seed
        assert run_chezmoi(fresh_home, fresh_cfg, fresh_state, "status").strip() == ""
        assert run_chezmoi(fresh_home, fresh_cfg, fresh_state, "diff").strip() == ""

        # User-local edits must produce no diff and survive non-forced and forced apply.
        custom_content = (
            expected_seed.decode()
            + '\nexport PHASE5_MARKER="from-local-zsh"\n'
            + 'phase5_probe() { print -r -- "loaded:$PHASE5_MARKER"; }\n'
        )
        local_zsh.write_text(custom_content)
        assert run_chezmoi(fresh_home, fresh_cfg, fresh_state, "status").strip() == ""
        assert run_chezmoi(fresh_home, fresh_cfg, fresh_state, "diff").strip() == ""
        run_chezmoi(fresh_home, fresh_cfg, fresh_state, "apply")
        assert local_zsh.read_text() == custom_content
        run_chezmoi(fresh_home, fresh_cfg, fresh_state, "apply", force=True)
        assert local_zsh.read_text() == custom_content

        loaded_res = run_zsh_snippet(fresh_home, source_block, "phase5_probe")
        assert loaded_res.returncode == 0, loaded_res.stderr
        assert loaded_res.stdout.strip() == "loaded:from-local-zsh"
        assert loaded_res.stderr == ""

        # 2. Populated home: pre-existing local.zsh must not be overwritten or prompt.
        existing_home = root / "existing"
        existing_local = existing_home / ".config/zsh/local.zsh"
        existing_local.parent.mkdir(parents=True)
        preexisting = 'export PREEXISTING_ZSH_LOCAL="kept"\n'
        existing_local.write_text(preexisting)

        existing_cfg = root / "existing.toml"
        existing_cfg.touch()
        existing_state = root / "existing.boltdb"

        run_chezmoi(existing_home, existing_cfg, existing_state, "init", "--guess-repo-url=false")
        run_chezmoi(existing_home, existing_cfg, existing_state, "apply")
        assert existing_local.read_text() == preexisting
        assert run_chezmoi(existing_home, existing_cfg, existing_state, "status").strip() == ""
        assert run_chezmoi(existing_home, existing_cfg, existing_state, "diff").strip() == ""
        run_chezmoi(existing_home, existing_cfg, existing_state, "apply")
        assert existing_local.read_text() == preexisting


def main() -> None:
    check_home_file_audit()
    source_block = extract_local_zsh_source_block()
    check_chezmoi_boundaries()
    check_chezmoi_and_zsh_runtime(source_block)
    print("chezmoi phase 5 ownership & zsh boundary contract: ok")


if __name__ == "__main__":
    main()
