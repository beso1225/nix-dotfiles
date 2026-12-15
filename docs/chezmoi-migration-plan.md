# Chezmoi Migration Plan

## Goal

This document outlines a migration from the current Nix-centric dotfile ownership model to a split model:

- `nix` / `nix-darwin` / `home-manager` own packages, system settings, and `programs.*`
- `chezmoi` owns per-user dotfile contents such as `nvim`, `~/.codex`, `~/.apm`, and selected `~/.config/*`

The intent is to make file-level dotfile editing independent from Nix module edits while preserving reproducible package and system configuration.

## Principles

### Single owner per file

Each path under `$HOME` should be owned by exactly one layer.

- Nix owns package installation, activation, and `programs.*`
- chezmoi owns concrete dotfile contents
- generated or third-party managed paths should be explicitly excluded from chezmoi if needed

### Keep bootstrap explicit

The recommended bootstrap flow is:

1. Install Nix and ensure that a system `git` is available
2. `git clone <repo-url> <repo-path>`
3. `nix profile install nixpkgs#chezmoi`
4. `chezmoi --source <repo-path>/chezmoi init --guess-repo-url=false`
5. `chezmoi --source <repo-path>/chezmoi apply`
6. `nix run nix-darwin -- switch --flake <repo-path>#TY`
7. `chezmoi --source <repo-path>/chezmoi apply`

`chezmoi apply` should be treated as a normal step, not as a recovery step.

### Prefer Nix for behavior, chezmoi for content

If Home Manager has a good `programs.*` abstraction, keep the behavior there.

Examples:

- keep `programs.zsh`, `programs.git`, `programs.direnv`, `programs.fzf`, `programs.zoxide` in Nix
- move editor config, plain shell snippets, prompt helper files, Codex/APM config, and content-heavy config trees to chezmoi

## Current State

Before Phase 3, this repository mixed package ownership and dotfile ownership.

Examples from the pre-Phase 3 tree:

- `home-manager/nvim` is linked into `~/.config/nvim`
- `home-manager/chezmoi` is linked into `~/.config/chezmoi`
- `.gitconfig` is managed via `home.file`
- `~/.config/zsh/functions/*` is managed via `home.file`
- `zsh-abbr` content is embedded inline in Nix

This works, but it makes file-level config edits depend on Nix structure and `home.file` ownership.

Phase 3 now gives the migrated paths a dedicated chezmoi source tree:

- `chezmoi/dot_config/nvim` owns `~/.config/nvim`
- `chezmoi/dot_config/zsh/functions/*` owns the zsh helper files
- `chezmoi/dot_config/zsh-abbr/user-abbreviations` owns zsh-abbr content
- `programs.zsh` remains Nix-owned and keeps the shell wiring
- `.gitconfig`, Codex/APM, and other user config remain outside this phase

Phase 4 (issue #64) now represents Codex/APM and selected user configuration in
chezmoi. See [User Config Ownership](user-config-ownership.md) for the file-level
inventory, APM exclusions, partial-file handling, and restoration commands.
`.gitconfig` remains Home Manager-owned; generated application state and credentials
remain outside chezmoi. Nix ownership of `programs.*` does not change.

Phase 5 (issue #62) finalizes the `home.file` audit and zsh parent/child boundary:
`.gitconfig` is the only remaining `home.file` entry, `programs.zsh.initContent`
in Nix conditionally sources `~/.config/zsh/local.zsh`, and chezmoi seeds that
fragment once via `chezmoi/dot_config/zsh/create_local.zsh` so user-local edits
survive repeated `chezmoi apply` and `darwin-rebuild switch` runs.

## Target Ownership Model

### Keep in Nix

- `flake.nix`
- Nix overlays and custom packages
- `nix-darwin` host configuration
- `home-manager` package list
- `programs.*` declarations
- shell integration wiring such as `direnv`, completion, `zoxide`, and `starship`

### Move to chezmoi

- Neovim config tree
- selected `~/.codex` preferences, hooks, and manual skills (exclude app state)
- `~/.apm` manifest, lockfile, and config (exclude APM modules and deployments)
- plain `~/.config/*` trees that are content-oriented
- shell helper files
- `zsh-abbr` user abbreviations
- optionally `.gitconfig` if it stays mostly static and content-driven

### Hybrid handling for zsh

Do not fully migrate `.zshrc` to chezmoi.

Recommended split:

- Nix owns the main `programs.zsh` setup
- chezmoi owns user shell fragments such as `~/.config/zsh/local.zsh` (seeded via `create_local.zsh`) and `~/.config/zsh/functions/*`
- Nix sources the chezmoi-managed shell fragment from `programs.zsh.initContent` (replacing the removed `initExtra` option)

This avoids double ownership of `.zshrc` while still allowing fast user-level edits.

## Proposed Repository Layout

```text
.
├── flake.nix
├── flake.lock
├── Taskfile.pkl
├── justfile
├── docs/
│   └── chezmoi-migration-plan.md
├── nix/
│   ├── darwin/
│   │   ├── configuration.nix
│   │   └── homebrew.nix
│   ├── home/
│   │   ├── default.nix
│   │   ├── packages.nix
│   │   ├── programs.nix
│   │   └── shell.nix
│   ├── overlays/
│   │   └── default.nix
│   └── pkgs/
│       └── cargo-compete.nix
└── chezmoi/
    ├── .chezmoi.toml.tmpl
    ├── .chezmoiignore
    ├── dot_apm/
    ├── dot_codex/
    ├── dot_claude/
    ├── dot_copilot/
    ├── dot_config/
    │   ├── chezmoi/
    │   ├── nvim/
    │   ├── zsh/
    │   └── zsh-abbr/
    └── dot_latexmkrc
```

## Why this layout

- `nix/` becomes the configuration root for system and Home Manager logic
- `chezmoi/` becomes the source root for files materialized into `$HOME`
- the top-level `flake.nix` remains stable and can import from `./nix/...`
- the split is visible from the directory tree itself

## Bootstrap Design

### Baseline flow

This repository keeps the Nix flake at its root and uses `chezmoi/` as an
explicit source subtree. The first-machine setup is:

1. Install Nix
2. Ensure that a system `git` is available
3. `git clone <repo-url> <repo-path>`
4. `nix profile install nixpkgs#chezmoi`
5. `chezmoi --source <repo-path>/chezmoi init --guess-repo-url=false`
6. `chezmoi --source <repo-path>/chezmoi apply`
7. `nix run nix-darwin -- switch --flake <repo-path>#TY`
8. `chezmoi --source <repo-path>/chezmoi apply`

### Flake path options

#### Option A: keep the flake root and chezmoi source subtree in one repository

This is the chosen design for the initial migration.

Example:

- clone the repository with Git to `<repo-path>`
- use `chezmoi --source <repo-path>/chezmoi apply` for dotfiles
- run `nix run nix-darwin -- switch --flake <repo-path>#TY` for Nix

Advantages:

- Nix files are not interpreted as chezmoi targets
- the flake remains available before the first chezmoi apply
- Nix and dotfile ownership are visible from the repository tree

#### Option B: use a target path such as `~/.config/home-manager`

This is possible, but then `chezmoi apply` before the first switch becomes mandatory because the target tree does not exist until chezmoi writes it.

For the initial migration, Option A is simpler and lower-risk.

## Do We Need a Bootstrap Shell Script?

Probably not with the current repository.

The reference repository `mizchi/chezmoi-dotfiles` includes `run_once_before_install-brew.sh` because its `nix-darwin` Homebrew setup depends on a custom `~/brew` prefix existing before the first switch.

This repository currently:

- uses `nix-homebrew`
- does not define a custom `~/brew` prefix in the checked-in Nix config
- still expects the standard `/opt/homebrew/bin/brew` in shell initialization

So the exact bootstrap dependency from the reference repository does not exist here.

Recommendation:

- do not add a bootstrap shell script yet
- add one only if a real pre-switch dependency appears

Examples of valid reasons to add a script:

- a custom Homebrew prefix must exist before activation
- a required file must be generated before `darwin-rebuild switch`
- a non-Nix prerequisite must be prepared before the first activation

## Migration Plan

### Phase 1: separate Nix layout from dotfile content

1. Create `nix/` and move current Nix-owned directories under it
2. Update `flake.nix` imports to point at `./nix/...`
3. Split the current `home-manager/home.nix` into smaller modules

Suggested split:

- `nix/home/default.nix`
- `nix/home/packages.nix`
- `nix/home/programs.nix`
- `nix/home/shell.nix`

### Phase 2: introduce chezmoi source layout

1. Create `chezmoi/`
2. Add `.chezmoi.toml.tmpl`
3. Add `.chezmoiignore`
4. Keep this repository as the Nix flake and use `chezmoi/` as an explicit source subtree

### Phase 3: move file-owned config trees

Recommended order:

1. Move `home-manager/nvim` to `chezmoi/dot_config/nvim`
2. Move `home-manager/zsh/functions/*` to `chezmoi/dot_config/zsh/functions/*`
3. Move `zsh-abbr` content from inline Nix text to `chezmoi/dot_config/zsh-abbr/user-abbreviations`
4. Move `~/.codex`
5. Move `~/.apm`
6. Move other selected `~/.config/*` trees

### Phase 4: reduce `home.file` ownership

Issue #64 adds Codex/APM and the selected user configuration described in
[User Config Ownership](user-config-ownership.md). None of those new targets
were owned by `home.file`; `.gitconfig` is intentionally retained in Nix.

As each path moves to chezmoi, delete the corresponding `home.file` entry from Nix.

Important rule:

- never let the same target path be owned by both `home.file` and chezmoi

### Phase 5: settle zsh ownership

Keep `programs.zsh` in Nix (with `dotDir = config.home.homeDirectory;` pinned so
future `home.stateVersion` upgrades do not relocate `.zshrc` into
`~/.config/zsh`), and source a chezmoi-managed fragment from Nix using
`programs.zsh.initContent` (Home Manager's successor to the removed `initExtra`
option). Wrap the `local.zsh` guard in `lib.mkAfter` inside `lib.mkMerge` so
user-local overrides run last, after Nix-managed integrations (`starship`,
`sheldon`, `carapace`):

```nix
programs.zsh.initContent = lib.mkMerge [
  ''
    # Core Nix-managed zsh setup...
  ''
  (lib.mkAfter ''
    if [ -f "$HOME/.config/zsh/local.zsh" ] && [ -r "$HOME/.config/zsh/local.zsh" ]; then
      source "$HOME/.config/zsh/local.zsh"
    fi
  '')
];
```

Chezmoi seeds `~/.config/zsh/local.zsh` with `chezmoi/dot_config/zsh/create_local.zsh`
so fresh machines receive the fragment while subsequent `chezmoi apply` runs
preserve user-local edits. `.gitconfig` remains the only `home.file` declaration
in `nix/home/shell.nix`.

This preserves Nix-controlled shell behavior while allowing direct edits to user shell content.

### Phase 6: document steady-state operations

Add a short operations guide for:

- first bootstrap
- updating Nix only
- updating dotfiles only
- updating both

Suggested steady-state rules:

- dotfile-only changes: `chezmoi apply`
- Nix-only changes: `darwin-rebuild switch --flake <path>#TY`
- mixed changes: `chezmoi apply && darwin-rebuild switch --flake <path>#TY && chezmoi apply`

## Open Decisions

Phase 4 resolves the initial choices as follows:

1. Keep `chezmoi/` as the explicit source subtree in this repository.
2. Keep `.gitconfig` in Home Manager.
3. Manage the selected files listed in [User Config Ownership](user-config-ownership.md).
4. Exclude APM deployments, caches, credentials, and generated application state.
5. Keep the flake at the repository root.

## Recommended Next Step

Continue with Phase 6's general operations guide. `.zshrc` main ownership
remains in Nix with `~/.config/zsh/local.zsh` wired as the chezmoi-seeded user
fragment. The Phase 4 restore and update workflow is already documented in
[User Config Ownership](user-config-ownership.md).
