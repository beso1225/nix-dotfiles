# User Config Ownership

Issue [#64](https://github.com/beso1225/nix-dotfiles/issues/64) adds the following
content to the `chezmoi/` source tree. Import individual files, not entire home
directories: applications often store credentials and session data beside config.

## Managed content

| Target under `$HOME` | Chezmoi-owned content | Other owner / excluded content |
| --- | --- | --- |
| `.codex` | `AGENTS.md` with Notion shared-context rules, selected preferences in `config.toml`, RunCat registration in `hooks.json`, `runcat-hook.py`, the customized `herdr` skill | Codex owns auth, sessions, databases, plugins, bundled `.system` skills, generated rules, runtimes, project trust, and app integration settings; herdr owns its integration script and hook registrations |
| `.apm` | `apm.yml`, `apm.lock.yaml`, `config.json` | APM owns `apm_modules` and deployed skills |
| `.agents` | `AGENTS.md` contains the shared personal instructions | APM deploys the 39 dependencies in `apm.yml` |
| `.dsh` | `AGENTS.md` points pstack workflows to the DSH mapping | DSH owns credentials, profiles, sessions, and runtime data |
| `.gemini` | `AGENTS.md` directs Gemini/Antigravity to `~/.agents/AGENTS.md` and Notion shared memory | Gemini/Antigravity owns `antigravity-cli`, `config`, `sandbox`, and runtime data |
| `.claude` | `settings.json`: `theme` only; `CLAUDE.md` symlink to `../.agents/AGENTS.md` | Preserve all other settings, including herdr hooks; ignore hooks, caches, and backups |
| `.copilot` | `settings.json`: `showReasoning` only | Preserve other settings; ignore auth/config state, permissions, sessions, and herdr scripts |
| `.latexmkrc` | LuaLaTeX/Biber commands and output directories | Backup files |
| `.config/btop` | `btop.conf` | Downloaded themes |
| `.config/gh` | `config.yml` | `hosts.yml`, authentication |
| `.config/git` | `ignore` | `.gitconfig` remains Home Manager-owned |
| `.config/ghostty` | `config` | Other application files |
| `.config/herdr` | `config.toml` | Sockets, logs, sessions/snapshots, integration scripts |
| `.config/hunk` | `config.toml` | `state.json` |
| `.config/karabiner` | `karabiner.json` | Automatic backups and downloaded modification assets |
| `.config/op-env` | Sample and any explicitly shared profiles containing only 1Password secret references | 1Password owns API key values. Personal profiles can stay local |
| `.config/pstack` | `dsh-tools.md` contains the DSH tool mapping | APM owns deployed pstack skills |
| `.config/rstudio` | `rstudio-prefs.json` | Dictionaries and other app data |
| `.config/yazi` | `init.lua`, `keymap.toml`, `package.toml`, `theme.toml`, `yazi.toml` | `ya pkg` owns `plugins` and `flavors` |
| `.config/zed` | `settings.json`, `keymap.json` | Conversations, prompt databases, downloaded themes |
| `.config/zellij` | `config.kdl`, `themes/tokyonight.kdl` | Full default-config dump and other themes |
| `.config/zsh` | `functions/*`, `local.zsh` (seeded once via `create_local.zsh` so local edits are preserved) | `.zshenv`, `.zprofile`, and `.zshrc` remain Home Manager-owned via `programs.zsh` |

Previously migrated Neovim, AeroSpace, zsh functions, and zsh-abbr content stay
chezmoi-owned. `.gitconfig` is the only remaining `home.file` entry in Nix; no
migrated chezmoi paths remain in `home.file`. `nix/home/shell.nix` pins
`programs.zsh.dotDir = config.home.homeDirectory;` so future `home.stateVersion`
upgrades keep `.zshrc`/`.zshenv`/`.zprofile` in `$HOME` rather than moving them
into `~/.config/zsh`, and `programs.zsh.initContent` conditionally sources
`~/.config/zsh/local.zsh` via `lib.mkAfter` so Nix owns shell wiring while
chezmoi owns user shell fragments.

nix-darwin declares the Homebrew `1password-cli` cask. Home Manager registers
the chezmoi-managed `oprun` function for zsh autoload. See [API key setup and use](secrets.md).

### Files shared with applications

Codex stores user defaults in `~/.codex/config.toml`
([OpenAI configuration documentation](https://learn.chatgpt.com/docs/config-file/config-basic)).
The installed desktop app also writes machine-specific integration entries there.
`dot_codex/modify_private_config.toml` is a `private_` modify template, so the
managed `~/.codex/config.toml` keeps mode `600`. It updates only these user
preferences:

- `model`, `model_reasoning_effort`, `personality`, `service_tier`
- `features.hooks`, `features.js_repl`, `features.reasoning_effort_override`
- `features.context_management.experimental_mode`

`model` and `model_reasoning_effort` are seeded with `gpt-6.1-sol` and `medium`
only when missing or empty; existing non-empty values are kept as-is.
Every other TOML value is preserved, including `notify`, MCP servers,
marketplaces, plugins, and trusted projects. Fresh homes receive just the managed
preferences, without paths to uninstalled desktop runtimes. Edit the modify
template to change these preferences; do not recursively re-add `.codex`.

The modify templates for `.claude/settings.json` and `.codex/config.toml` emit
stdin byte-for-byte unchanged when every managed key already has the intended
value, so key order, whitespace, formatting, and comments are not rewritten.
They reserialize only when a managed key actually needs to change.

The JSON modify templates preserve unrelated settings and herdr registrations.
Codex's RunCat hook uses `$HOME` at execution time and replaces existing RunCat
commands without adding duplicates. The other AI clients do not receive hooks
pointing to herdr scripts that might not be installed yet.

`~/.agents/AGENTS.md` contains the shared personal instructions as a regular
file. Edit `chezmoi/dot_agents/AGENTS.md` to change the content. APM continues to
own `.agents/skills`.

`~/.claude/CLAUDE.md` is a chezmoi-managed symlink to `../.agents/AGENTS.md`,
declared in `chezmoi/dot_claude/symlink_CLAUDE.md`. The `.chezmoiignore` exception
`!.claude/CLAUDE.md` keeps this link managed alongside `settings.json`.

`~/.codex/AGENTS.md` explicitly directs Codex to read `~/.agents/AGENTS.md`.
It also contains Codex-specific Coding-Memory guidance and the Notion
shared-context rules, including the
existing Agent Operating Guide URL and `instructions_version="0.0.6"` for Notion
MCP calls. Its source file is `chezmoi/dot_codex/AGENTS.md`.

`~/.gemini/AGENTS.md` directs Gemini/Antigravity to read `~/.agents/AGENTS.md`
and use Notion shared memory with the Agent Operating Guide URL and
`instructions_version="0.0.6"`. Its source file is `chezmoi/dot_gemini/AGENTS.md`.

These templates use chezmoi's documented
[partial-file management](https://www.chezmoi.io/user-guide/manage-different-types-of-file/).
When a managed key changes, TOML/JSON serialization can change formatting and
remove comments; values outside the selected keys remain local. Invalid existing
TOML/JSON fails the apply instead of discarding it.

### Skill dependencies and local changes

Store install inputs for external skills instead of copying their bodies into
dotfiles. OpenAI skills use the latest official versions verified during this
migration, including their instructions and supporting resources. Customizations
to those six skills, `grilling`, and `domain-modeling` are superseded by upstream;
back them up before migrating an existing installation. The customized `herdr`
skill remains locally maintained.

| Skills | Source / restore method | Content stored in this repository |
| --- | --- | --- |
| `apm-usage`, `pkfire` | `mizchi/skills/apm-usage#main` and `mizchi/pkfire/skills/pkfire#main` | Manifest and lockfile only |
| `typesafe-ai` | `typesafe-ai/skills/skills/typesafe-ai#main` | Manifest and lockfile only; installed contents matched the pinned source |
| `tenbin-astra-diff-review` | Private `beso1225/agent-skills/skills/tenbin-astra-diff-review#main` | Manifest and lockfile only; installed contents matched the existing source repo |
| `define-goal`, `gh-address-comments`, `gh-fix-ci`, `hatch-pet`, `playwright`, `yeet` | Official `openai/skills/skills/.curated/<name>#main`; exact commits recorded in the APM lockfile | Manifest and lockfile only; complete official skills, without local overrides |
| `herdr` | Local customized instructions and command reference | Only `SKILL.md`, `references/commands.md`, and the installed `LICENSE`; no full upstream checkout |
| `grilling` | `mattpocock/skills/skills/productivity/grilling#main`; exact commit recorded in the APM lockfile | Manifest and lockfile only; upstream instructions and agent metadata replace the local copy |
| `domain-modeling` | `mattpocock/skills/skills/engineering/domain-modeling#main`; exact commit recorded in the APM lockfile | Manifest and lockfile only; complete upstream instructions, glossary/ADR formats, and agent metadata |

Upstream `domain-modeling` uses `GLOSSARY.md` and `GLOSSARY-MAP.md`, with
`GLOSSARY-FORMAT.md` replacing the old local `CONTEXT-FORMAT.md`. Adopt this
convention when using the updated skill; migration of existing project documents
is separate from installing the skill.

The explicit APM target is `agent-skills`, which deploys to the shared
`~/.agents/skills` directory used by the harnesses. APM 0.35's native `codex`
target requires Codex CLI 0.163.0 and rejects other versions, so it is not used
for these shared file deployments.

All 39 APM dependencies track upstream branches in `apm.yml`: the nine
`moonbitlang/skills` dependencies track `master`, and the remaining dependencies
track `main`. `apm.lock.yaml` records the exact resolved commits, deployed paths,
and file hashes. An update advances the branch refs; a frozen installation
reproduces the recorded revisions.

The `yomiyasu` dependency uses the repository-root Claude plugin manifest,
which declares `skills/`, to deploy the same skill through `agent-skills`.
The nested `skills/yomiyasu` entry now has a Codex-only native manifest and
cannot be projected to the shared target by APM 0.35.

Only the three customized `herdr` skill files are stored directly in dotfiles.
`.chezmoiignore` excludes module caches, deployed `.agents/skills`, and relocated
legacy `.codex/skills` paths. Codex manages bundled `.system` skills and plugin
caches separately.

## Paths intentionally left outside this phase

| Category | Paths / reason |
| --- | --- |
| Application config excluded by user preference | `.arduinoIDE`, `.keras`, `.docker`; all Arduino IDE, Keras, and Docker settings, including CLI auth, context selection, and runtime state, remain local |
| Nix-generated configuration | `.gitconfig`, `.zshenv`, `.zprofile`, `.zshrc`, `.config/starship.toml`, `.config/sheldon`, `.config/tmux`; keep shell wiring and prompt/plugin behavior in `programs.*` |
| Inactive shell config and backups | `.p10k.zsh`, `.profile` (Docker/rustup-generated PATH setup), `.tmux.conf.back`, `.latexmkrc.back`, `*.backup`, `*.hm-backup`, `chezmoi.back`, `nvim.back`, `zshenv.before-nix-darwin` |
| Credentials and app databases | `.ssh`, `.claude.json`, `.dsh` runtime data, `.pgadmin`, `.plastic4`, `.config/github-copilot`, `.config/jotworthy/env`, `.config/configstore`, `.config/containers`, `.config/raycast`, `.config/iterm2` |
| Mixed preferences and local state | `.psychopy3`, `.config/fontforge/prefs` (includes recent private document paths), `.config/gtk-2.0/gtkfilechooser.ini`, `.gtk-bookmarks`, `.vscode/argv.json`; need a separate selection/partial-file decision |
| Installed tools, dependencies, and caches | `.cargo`, `.rustup`, `.npm`, `.pyenv`, `.moon`, `.ollama`, `.pkl`, `.swiftpm`, `.texlive2025`, `.nix-defexpr`, `.nix-profile`, `.local`, `.cache`, `.ServiceHub`, `.Library`, `.vscode*/extensions`, `.tmux/plugins`, `Applications`, `bin`, `etc`, `go`, `ghq`, `LizzieYzy-2.5.4-non_RTX` |
| Generated histories and metadata | Shell/Python/R/Node histories, `.bash_sessions`, `.zsh_sessions`, `.zcompdump*`, `.viminfo`, `.vim/.netrwhist`, `.chpwd-recent-dirs`, `.wget-hsts`, `.DS_Store`, `.CFUserTextEncoding`, `.cups`, `.Trash`, `.obsidian-cli.sock`, `.matplotlib/fontlist-*`, `.ipython` runtime files, `.vscode-R`, `.vscode-server`, `.vscode-shared`, `.config/cagent`, `.config/ghc` |
| Personal data and ad hoc scripts | `Desktop`, `Documents`, `Downloads`, `Library`, `Movies`, `Music`, `Pictures`, `Public`, `vault-curator-backups`, `file.txt`, `watch-file.sh`; not application dotfiles |

The `.gitconfig` decision is to keep it in Nix: it is already generated from
`home-manager/git/.gitconfig` and configures behavior (identity, initial branch,
pager). Moving it brings no file-editing benefit in this phase. The separate XDG
ignore file can be owned by chezmoi without overlapping it.

## Restore and update

After the bootstrap in [the migration plan](chezmoi-migration-plan.md), restore
external content explicitly:

```sh
cd <repo-path>
pkf run chezmoi-diff
pkf run chezmoi-apply
GITHUB_APM_PAT="$(gh auth token)" apm install --global --frozen
ya pkg install
```

The chezmoi tasks run from the repository root and use its `chezmoi/` source,
independently of the default source configured on the machine. Both run every
time without caching. Review the diff before applying.

The APM install needs GitHub access to the private `beso1225/agent-skills` repo.
Authenticate with `gh auth login` first; the command above passes the existing
token through the process environment, not a checked-in file. `--frozen` is the
flag exposed by the installed APM CLI. Keep dependency updates intentional.
After an APM update, copy the revised manifest and lockfile into
`chezmoi/dot_apm/`; do not add `apm_modules` or deployment directories.

Check and update all managed skills with:

```sh
apm outdated --global
apm update --global --dry-run
apm update --global --yes
```

Keep the manifest refs as `#main` or `#master`, matching the upstream branch.
Review the regenerated lockfile and verify the deployed files before committing.
A branch ref permits future updates; it does not schedule them. Ordinary and
frozen installs reuse locked revisions instead of advancing to upstream heads.
See the [APM lockfile specification](https://microsoft.github.io/apm/reference/lockfile-spec/).
Do not recursively re-add restored skill trees.
Yazi's checked-in `package.toml` records plugin/flavor revisions and hashes.
Chezmoi apply needs no skill downloads; APM and Yazi installation remain explicit.

The `agent-browser` and `workers-best-practices` skills also install through APM.
Homebrew manages the `agent-browser` CLI through `nix/darwin/homebrew.nix`.
After installing the CLI on a new machine, download its dedicated Chrome and
load the usage guide that matches the installed CLI:

```sh
agent-browser install
agent-browser skills get core
agent-browser doctor --offline --quick
```

The browser download stays in the user's cache, outside chezmoi. No MCP server or
cloud browser account is required for local browser automation. The Workers
skill has no required global CLI: use each Workers project's installed Wrangler,
generated types, and compatibility settings. Install related Cloudflare skills
only when the work needs them.

The official `frontend-design` and `ui-ux-pro-max` skills install through APM too.
UI UX Pro Max includes its search scripts and local datasets; Python 3's standard
library is sufficient, so the npm installer is not required. Its upstream
examples use Claude plugin paths. For the shared Codex and DSH installation,
resolve scripts from the installed skill directory instead:

```sh
python3 "$HOME/.agents/skills/ui-ux-pro-max/scripts/search.py" \
  "keyboard focus modal" --domain ux
```

Search and design-system generation work offline. Add `--persist` only when the
task calls for saved design-system files, and provide the project's absolute
path with `--output-dir`.

Vercel's `web-design-guidelines` skill also installs through APM. It needs network
access to retrieve the current Web Interface Guidelines before each review, but
requires no additional CLI or MCP server.

`dickwu/apple-design-skill` installs as the `apple-design` skill. APM places this
repository-root skill in `~/.agents/skills/apple-design-skill/`. Its HIG references
are bundled, so reviews need no extra packages or initial download. Keep reference
updates in APM's lockfile workflow instead of regenerating APM-managed files with
the optional Node.js refresh script.

`Leonxlnx/taste-skill` installs as `design-taste-frontend` under
`~/.agents/skills/taste-skill/`, including its design libraries and inspection
scripts. It requires Node.js 22+ and Chrome, Edge, or Chromium. The existing
Node.js and Chrome satisfy these requirements; no npm dependencies or API keys
are needed. Set `CHROME_PATH` only when the browser is outside the standard
locations. Image searches need network access; local design draws do not.

Reinstall herdr integrations
using herdr on a machine that needs them; their generated files remain local.

On an existing machine, APM's relocated skills will appear in `.agents/skills`.
After verifying those copies, move the old six OpenAI skill directories plus
`typesafe-ai`, `tenbin-astra-diff-review`, `grilling`, and `domain-modeling` from
`.codex/skills` to a backup outside both skill search directories, such as
`.local/state/skill-migration-backup`.
Chezmoi deliberately does not delete the legacy copies. Do not leave both
locations installed: that would create duplicate skill names. Preserve any local
changes in the backup, including the earlier customized `hatch-pet` version.

Review local changes with `chezmoi --source <repo-path>/chezmoi diff`. For ordinary
files, use `chezmoi add <specific-file>` after editing; for partial files, edit
the corresponding `modify_` template instead. Edit `~/.config/zsh/local.zsh`
locally in place and do not run `chezmoi add ~/.config/zsh/local.zsh` (it is
seeded once via `create_local.zsh` so local additions stay untracked). Avoid
recursive `chezmoi add ~`.

Run `pkf run test-chezmoi` to check all migration phases (Phases 3, 4, and 5).
Phase 4 restores fresh
and populated temporary homes, verifies preserved app values and hook state,
tests excluded files even when accidentally imported into source, and checks
that repeated apply is idempotent. Phase 5 verifies that `.gitconfig` is the
only remaining `home.file` entry, that `programs.zsh.dotDir` is pinned to
`config.home.homeDirectory`, that `programs.zsh.initContent` safely sources
`~/.config/zsh/local.zsh` via `lib.mkAfter`, that `create_local.zsh` is
idempotent with empty `chezmoi diff` and preserves local edits across repeated
non-`--force` `chezmoi apply`, and that the extracted conditional source guard
executes cleanly under `zsh -f` with `local.zsh` absent, seeded, and customized.
Manifest and lockfile checks enforce the
complete official OpenAI dependencies, all declared branch refs, and consistent
lockfile commit pins. Tests do not modify the real home directory or need
network/private repository access.
