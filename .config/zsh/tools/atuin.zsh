# atuin (history 上位互換)
if command -v atuin &>/dev/null; then
  _cached_eval atuin -- atuin init zsh && source $REPLY
fi
