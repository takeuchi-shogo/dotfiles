# Raycast

dotfiles で管理しているのは `scripts/`（Script Commands）だけ。`~/.config/raycast/scripts` がこのディレクトリを指す。ホットキー、Snippets、Quicklinks は Raycast 内部の DB に保存されるので、下の表を見て GUI で設定する。

Settings > Advanced > Export で作る `.rayconfig` は、拡張機能の API トークンを含むことがあるのでコミットしない。

## Script Commands

| Raycast で打つ | 動作 |
|------|------|
| `Open Repo in Zed` | repo を名前の一部で探して Zed で開く。探す場所は `~/dev-app`、`~/Developer`、`~/dotfiles` |
| `Open PR of Repo` | repo の今のブランチの PR をブラウザで開く。PR が無ければ PR 一覧を開く |
| `AeroSpace Keys` | AeroSpace のキー一覧を表示する |
| `Zed Keys` | Zed のキー一覧を表示する |
| `Neovim Keys` | Neovim のキー一覧を表示する |
| `AeroSpace ...` | 設定の再読み込み、再起動、レイアウトのリセットなど |

repo 名は basename の完全一致を優先する。完全一致が無く、部分一致が複数あるときは候補を表示して何も開かない。

## Hyper ホットキー

Hyper は Caps Lock（Karabiner で変換）。AeroSpace が `Hyper+F/T/R/H/J/K/L`、`Hyper+矢印`、`Hyper+Tab` を使うので、Raycast にはそれ以外の文字を割り当てる。

| キー | Raycast のコマンド | 用途 |
|------|------|------|
| `Hyper+M` | My Schedule | 次の会議を開いて参加する |
| `Hyper+V` | Clipboard History | クリップボード履歴 |
| `Hyper+S` | Search Snippets | 定型文 |
| `Hyper+Q` | Search Quicklinks | よく開く URL・検索 |
| `Hyper+O` | Open Repo in Zed | repo を開く |
| `Hyper+P` | Open PR of Repo | PR を開く |
| `Hyper+A` | Quick AI | AI にすぐ質問する |
| `Hyper+G` | Switch Windows | 開いているウィンドウを名前で探して移る |

割り当て方: Raycast の Settings > Extensions で該当コマンドを選び、Hotkey 欄をクリックして `Caps Lock+キー` を押す。

## アイコンキー（NuPhy Air75 V3 Raycast Edition）

アイコンキーには、NuPhyIO で上の表と同じ Hyper ショートカットを割り当てる。内蔵キーボードでも同じ操作を使える。

| キーキャップ | 送るキー |
|------|------|
| Clipboard History | `Hyper+V` |
| Quick AI | `Hyper+A` |
| 空いているアイコン 1 つ | `Hyper+G` |

- Caps Lock の位置にある Hyper キーは、`Caps Lock` を送る設定のままにする。Raycast の Hyper Key 設定もオフにする。Hyper への変換は Karabiner が担当する。
- アイコンキーに `Hyper+H/F/B/D/U` は割り当てない。左 Ctrl を含めて送られると、Karabiner の Ctrl ルールが別のキーに変えることがある。

## Hyper+M で会議に入る

1. macOS の システム設定 > インターネットアカウント に、会議の入るカレンダー（Google など）を追加する
2. Raycast の Settings > Extensions > Calendar で My Schedule を有効にし、Raycast にカレンダーへのアクセスを許可する
3. My Schedule の Hotkey に `Hyper+M` を割り当てる
4. `Hyper+M` を押すと今日の予定が並ぶ。会議を選び、アクション一覧（`Cmd+K`）から参加のアクションを選ぶ

会議の URL（Google Meet、Zoom など）が予定の本文や場所に入っていないと、参加のアクションは出ない。
