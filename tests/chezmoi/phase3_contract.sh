#!/usr/bin/env bash
set -euo pipefail

repo_root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
source_root="$repo_root/chezmoi"
bootstrap_doc="$repo_root/docs/chezmoi-migration-plan.md"

test -f "$source_root/.chezmoi.toml.tmpl"
test -f "$source_root/.chezmoiignore"
test -f "$bootstrap_doc"

rg -q 'git clone <repo-url> <repo-path>' "$bootstrap_doc"
rg -q 'nix profile install nixpkgs#chezmoi' "$bootstrap_doc"
rg -q 'nix run nix-darwin -- switch --flake <repo-path>#TY' "$bootstrap_doc"

if sed -n '/^### Baseline flow$/,/^### Flake path options$/p' "$bootstrap_doc" \
  | rg -q 'ghq'; then
  echo "fresh-machine bootstrap must not depend on ghq" >&2
  exit 1
fi

expected_sources=(
  "$source_root/dot_config/nvim/init.lua"
  "$source_root/dot_config/nvim/lua/core/filetypes.lua"
  "$source_root/dot_config/zsh/functions/ccnew"
  "$source_root/dot_config/zsh/functions/y"
  "$source_root/dot_config/zsh-abbr/user-abbreviations"
)

for source in "${expected_sources[@]}"; do
  test -f "$source"
done

test ! -e "$repo_root/home-manager/nvim"
test ! -e "$repo_root/home-manager/zsh/functions"

if sed -n '/^  home\.file = {/,/^  };/p' "$repo_root/nix/home/shell.nix" \
  | rg -n '\.config/(nvim|zsh/functions|zsh-abbr)'; then
  echo "migrated target paths must not be owned by Home Manager" >&2
  exit 1
fi

tmp_home=$(mktemp -d "${TMPDIR:-/tmp}/nix-dotfiles-chezmoi.XXXXXX")
trap 'rm -rf "$tmp_home"' EXIT
config_path="$tmp_home/chezmoi.toml"
touch "$config_path"

chezmoi \
  --config "$config_path" \
  --source "$source_root" \
  --destination "$tmp_home" \
  init --guess-repo-url=false

chezmoi \
  --config "$config_path" \
  --source "$source_root" \
  --destination "$tmp_home" \
  --persistent-state "$tmp_home/chezmoistate.boltdb" \
  --force \
  apply

expected_targets=(
  "$tmp_home/.config/nvim/init.lua"
  "$tmp_home/.config/zsh/functions/ccnew"
  "$tmp_home/.config/zsh/functions/y"
  "$tmp_home/.config/zsh-abbr/user-abbreviations"
)

for target in "${expected_targets[@]}"; do
  test -f "$target"
done

# Chezmoi omits empty regular source files unless they use the empty_ attribute.
# Normalize that omission before comparing the untemplated Neovim tree.
nvim_expected="$tmp_home/nvim-expected"
cp -R "$source_root/dot_config/nvim" "$nvim_expected"
find "$nvim_expected" -type f -empty -delete
diff -r -q "$nvim_expected" "$tmp_home/.config/nvim"
cmp \
  "$source_root/dot_config/zsh/functions/ccnew" \
  "$tmp_home/.config/zsh/functions/ccnew"
cmp \
  "$source_root/dot_config/zsh/functions/y" \
  "$tmp_home/.config/zsh/functions/y"
cmp \
  "$source_root/dot_config/zsh-abbr/user-abbreviations" \
  "$tmp_home/.config/zsh-abbr/user-abbreviations"

test ! -e "$tmp_home/flake.nix"
test ! -e "$tmp_home/nix"

rg -q 'fpath=\(\$HOME/\.config/zsh/functions \$fpath\)' \
  "$repo_root/nix/home/shell.nix"
rg -q 'autoload -Uz ccnew y oprun$' "$repo_root/nix/home/shell.nix"

echo "chezmoi phase 3 ownership contract: ok"

test -f "$tmp_home/.config/op-env/openrouter.env.example"
test ! -e "$tmp_home/.config/op-env/openrouter.env"
printf '%s\n' 'OPENROUTER_API_KEY=op://ExampleVault/ExampleItem/credential' \
  > "$tmp_home/.config/op-env/openrouter.env"
mock_bin="$tmp_home/mock bin"
mkdir "$mock_bin"
cat > "$mock_bin/op" <<'EOF'
#!/bin/sh
[ "$#" -eq 7 ] &&
  [ "$1" = run ] &&
  [ "$2" = "--env-file=$HOME/.config/op-env/openrouter.env" ] &&
  [ "$3" = -- ] &&
  [ "$4" = example-command ] &&
  [ "$5" = 'two words' ] &&
  [ "$6" = '' ] &&
  [ "$7" = '--flag=*' ] || exit 99
exit "${MOCK_OP_STATUS:-0}"
EOF
chmod +x "$mock_bin/op"

env -i HOME="$tmp_home" PATH="$mock_bin" "$(command -v zsh)" -f <<'EOF'
setopt errexit
fpath=("$HOME/.config/zsh/functions" $fpath)
autoload -Uz oprun

expect_error() {
  local expected_status=$1 expected_message=$2 status_code=0
  shift 2
  "$@" >"$HOME/stdout" 2>"$HOME/stderr" || status_code=$?
  local error_message="$(<"$HOME/stderr")"
  if [[ $status_code != $expected_status || $error_message != *"$expected_message"* || -s "$HOME/stdout" ]]; then
    print -u2 -- "Expected exit $expected_status and stderr containing '$expected_message'. Got exit $status_code: $error_message"
    return 1
  fi
}

expected_args=(openrouter example-command 'two words' '' '--flag=*')
oprun "${expected_args[@]}"
MOCK_OP_STATUS=37 expect_error 37 '' oprun "${expected_args[@]}"
expect_error 2 'Usage:' oprun
expect_error 2 'Usage:' oprun openrouter
expect_error 2 'Usage:' oprun openrouter ''
for profile in '' ../openrouter .openrouter -openrouter 'open/router' 'open router'; do
  expect_error 2 'invalid profile' oprun "$profile" example-command
done
expect_error 1 'profile file not found' oprun missing example-command
PATH="$HOME/empty-bin" expect_error 127 '1Password CLI' oprun "${expected_args[@]}"
EOF

echo "oprun contract: ok"
