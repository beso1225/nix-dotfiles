# Local interactive zsh customizations.
#
# Ownership boundary:
# - Nix (nix/home/shell.nix) owns ~/.zshrc and core shell wiring via programs.zsh.
# - chezmoi seeds this file once (create_local.zsh) and preserves local edits on
#   subsequent `chezmoi apply` runs.
#
# Put machine-local aliases, exports, or overrides here.
# Keep secrets out of this file; use ~/.config/op-env with `oprun` or an
# untracked env file such as ~/.config/jotworthy/env instead.
