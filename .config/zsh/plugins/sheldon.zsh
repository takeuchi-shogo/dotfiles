# Sheldon (Plugin Manager)
# zeno は既定で起動ごとに `deno cache` を叩く。zeno 更新後は手動で deno cache すること。
export ZENO_DISABLE_EXECUTE_CACHE_COMMAND=1
_cached_eval sheldon ${SHELDON_CONFIG_DIR:-$HOME/.config/sheldon}/plugins.toml ${SHELDON_DATA_DIR:-$HOME/.local/share/sheldon}/plugins.lock -- sheldon source && source $REPLY
