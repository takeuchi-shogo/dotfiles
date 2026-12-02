# zoxide (cd 上位互換)
if command -v zoxide &>/dev/null; then
  _cached_eval zoxide -- zoxide init zsh && source $REPLY
fi
