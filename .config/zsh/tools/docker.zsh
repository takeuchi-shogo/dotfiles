# Docker CLI completions
if [[ -d "$HOME/.docker/completions" ]]; then
  fpath=($HOME/.docker/completions $fpath)
  # compinit は fpath のファイル数が .zcompdump と食い違うと全件作り直す (cold で数秒)。
  # fpath が起動経路で変わらないよう正規化する:
  # - brew shellenv (.zprofile) はログインシェルでだけ site-functions を足す
  # - brew shellenv が FPATH を export するため、子シェルは sheldon の dir 入りの fpath を
  #   継承する。sheldon はこの後で足し直すので、ここでは外す
  typeset -U fpath
  fpath=(${fpath:#${SHELDON_DATA_DIR:-$HOME/.local/share/sheldon}/*})
  # brew shellenv と同じく先頭に置き、login/non-login で補完の優先順位も揃える
  fpath=(/opt/homebrew/share/zsh/site-functions(N) $fpath)
  autoload -Uz compinit
  compinit
fi
