{ config, lib, ... }:
{
  home.sessionVariables = {
    FZF_TMUX = "1";
    FZF_TMUX_OPTS = "-p 50%";
    CARAPACE_BRIDGES = "zsh";
  };

  home.sessionPath = [
    "$HOME/bin"
    "/etc/profiles/per-user/yutarotakagi/bin"
    "$HOME/.local/bin"
    "$HOME/.cargo/bin"
    "$HOME/.moon/bin"
  ];

  home.file = {
    # Git stays Home Manager-owned; see docs/user-config-ownership.md.
    ".gitconfig".source = ../../home-manager/git/.gitconfig;
  };

  programs.zsh = {
    enable = true;
    # Pin zsh startup files to $HOME so bumping home.stateVersion >= 26.05
    # does not move .zshrc/.zshenv/.zprofile into ~/.config/zsh.
    dotDir = config.home.homeDirectory;
    # Autosuggestions and syntax-highlighting are managed by sheldon above.
    autosuggestion.enable = false;
    syntaxHighlighting.enable = false;
    enableCompletion = true;

    history = {
      size = 10000;
      save = 10000;
      ignoreDups = true;
      ignoreSpace = true;
      extended = true;
      share = true;
    };

    initContent = lib.mkMerge [
      ''
        ulimit -n 8192 2>/dev/null

        export PATH="$HOME/bin:$PATH"
        export EDITOR=nvim
        export VISUAL=nvim

        # Optional local credentials for jotworthy. Keep this file outside the
        # dotfiles repository, for example at ~/.config/jotworthy/env, with:
        #   export JEV_API_KEY='...'
        if [ -f "$HOME/.config/jotworthy/env" ]; then
          source "$HOME/.config/jotworthy/env"
        fi

        # Homebrew setup (macOS)
        if [ -f /opt/homebrew/bin/brew ]; then
          eval "$(/opt/homebrew/bin/brew shellenv)"
        fi

        # Load chezmoi-managed custom zsh functions via fpath
        fpath=($HOME/.config/zsh/functions $fpath)
        autoload -Uz ccnew y oprun

        # Completion styling
        zstyle ':completion:*' menu select
        zstyle ':completion:*' format $'\e[2;37mCompleting %d\e[m'
        export ZSH_AUTOSUGGEST_HIGHLIGHT_STYLE='fg=#7aa2f7'

        # Useful zsh options
        setopt auto_pushd
        setopt auto_cd

        # direnv setup
        eval "$(direnv hook zsh)"

        # ghq setup
        ghq() {
          if [ $# -eq 0 ]; then
            local repo_path
            repo_path=$(command ghq list | fzf --height 40% --reverse)
            if [[ -n "$repo_path" ]]; then
              cd "$(command ghq root)/$repo_path"
            fi
          else
            command ghq "$@"
          fi
        }

        ghq-fzf_change_directory() {
          local src=$(command ghq list | fzf --preview "eza -l -g -a --icons $(command ghq root)/{} | tail -n+4 | awk '{print \$6\"/\"\$8\" \"\$9 \" \" \$10}'")
          if [ -n "$src" ]; then
            BUFFER="cd $(command ghq root)/$src"
            zle accept-line
          fi
          zle -R -c
        }
        zle -N ghq-fzf_change_directory
        bindkey '^f' ghq-fzf_change_directory
      ''
      (lib.mkAfter ''
        # Source chezmoi-managed user shell fragment after Nix-managed integrations.
        # Nix owns .zshrc wiring; chezmoi owns user fragments under ~/.config/zsh/.
        if [ -f "$HOME/.config/zsh/local.zsh" ] && [ -r "$HOME/.config/zsh/local.zsh" ]; then
          source "$HOME/.config/zsh/local.zsh"
        fi
      '')
    ];
  };
}
