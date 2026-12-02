# _cached_eval <name> [dep-file...] -- <cmd...>
# `eval "$(cmd)"` の出力を ~/.cache/zsh/eval/<name>.zsh にキャッシュし、そのパスを REPLY に入れる。
# 使い方: `_cached_eval atuin -- atuin init zsh && source $REPLY`
# source は必ず呼び出し側 (トップレベル) で行う。関数内で source すると、生成スクリプトや
# sheldon 経由のプラグインが持つ素の typeset/local が関数ローカルになって消える。
# Why: Defender の exec 検査で、cold 時は外部コマンド 1 本ごとに 0.1-0.7s かかる。
# 次のどれかで作り直す: バイナリの実体パスが変わった (nix store は mtime が 1970 固定なので
# パスで見る) / バイナリか dep-file がキャッシュより新しい / キャッシュが無い。
# 出力に実行時の値 (PATH など) を焼き込むコマンド (mise activate 等) には使わないこと。
_cached_eval() {
  local name=$1; shift
  local -a deps
  while (( $# )) && [[ $1 != -- ]]; do deps+=($1); shift; done
  shift
  local cache=${XDG_CACHE_HOME:-$HOME/.cache}/zsh/eval/$name.zsh
  REPLY=
  if (( ! $+commands[$1] )); then
    print -u2 "[_cached_eval] '$1' not found in PATH; $name not loaded"
    return 1
  fi
  local bin=${commands[$1]:A} header first= dep stale=0
  header="# _cached_eval bin=$bin"
  [[ -s $cache ]] && IFS= read -r first < $cache
  [[ $first == "$header" && $cache -nt $bin ]] || stale=1
  for dep in $deps; do
    [[ $dep -nt $cache ]] && stale=1
  done
  if (( ! stale )); then
    REPLY=$cache
    return 0
  fi

  # 同時に起動したシェル同士で書きかけを共有しないよう、tmp は PID ごとに分ける
  local tmp=$cache.$$.tmp
  {
    [[ -d ${cache:h} ]] || mkdir -m 700 -p ${cache:h} || return 1
    print -r -- $header >| $tmp || return 1
    if ! "$@" >> $tmp || (( ${#$(<$tmp)} <= ${#header} )); then
      # 失敗・空出力をキャッシュすると、その機能が次の無効化まで黙って欠ける
      print -u2 "[_cached_eval] '$*' failed or printed nothing; $name not loaded"
      return 1
    fi
    mv -f $tmp $cache || return 1
    REPLY=$cache
  } always {
    rm -f $tmp
  }
}
