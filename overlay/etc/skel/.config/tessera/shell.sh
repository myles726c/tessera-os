# Tessera OS shell extras. Edit freely; this copy is yours.
case ":$PATH:" in *":$HOME/.local/bin:"*) ;; *) PATH="$HOME/.local/bin:$PATH" ;; esac
[ -d "$HOME/.cargo/bin" ] && PATH="$HOME/.cargo/bin:$PATH"
alias ls='eza --group-directories-first' ll='eza -l --git' la='eza -la --git'
alias bat=batcat fd=fdfind
[ -r /usr/share/doc/fzf/examples/key-bindings.bash ] && . /usr/share/doc/fzf/examples/key-bindings.bash
eval "$(zoxide init bash)"
eval "$(direnv hook bash)"
eval "$(starship init bash)"
