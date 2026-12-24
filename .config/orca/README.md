# Orca

ターミナルの見た目を WezTerm に寄せる設定。Orca 1.4 系は設定を SQLite（`profile-state.db`）に保存するため、PC ごとに画面から取り込む。

## 別の PC に反映する

1. Hack Nerd Font をインストールしておく
2. Orca の設定（`Cmd+,`）→「外観」→「ターミナル」で「Kitty からインポート」を押す
3. 「設定ファイルを選択」を押し、`Cmd+Shift+G` で `~/dotfiles/.config/orca/terminal-style.conf` を指定して適用する
4. 「外観」→「インターフェース」の「ライトテーマ」と「ダークテーマ」を「ターミナルに合わせる」にする
5. 「外観」→「ウィンドウとサイドバー」の「サイドバーの外観」を「色合い」にし、濃さを 0.05 にする
6. 「外観」→「ターミナル」→「詳細設定」の「非アクティブなペインの不透明度」を 0.5 にする
7. Orca を再起動する（背景の透過とぼかしは再起動後に反映される）

Orca の画面で変えた値は `terminal-style.conf` に自動では戻らない。

## settings.json

`mergeOrcaSettings`（home-manager）が `orca-data.json` に書き込む設定。SQLite に移行した Orca はこの JSON を更新しておらず、書き込んでも反映されない見込み（未検証）。
