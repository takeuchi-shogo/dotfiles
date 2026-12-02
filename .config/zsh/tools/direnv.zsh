# =============================================================================
# direnv - Directory-specific Environment Variables
# =============================================================================

if (( $+commands[direnv] )); then
  _cached_eval direnv -- direnv hook zsh && source $REPLY
fi
