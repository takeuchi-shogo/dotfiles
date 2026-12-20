# Zed キーバインド

vim モードで使う。検索系は Neovim (LazyVim) と同じ Space リーダーにしてある。Raycast で `Zed Keys` と打つと、この README を表示できる。

## 探す

| キー | 動作 | Cursor / VS Code で近いもの |
|------|------|------|
| `Space Space` / `Space f f` | ファイル名で探す | `Cmd+P` |
| `Space f r` | 最近開いたプロジェクト | `Ctrl+R` |
| `Space /` | プロジェクト全体を文字列検索（結果をタブで開く） | `Cmd+Shift+F` |
| `Space s g` | 文字列検索をピッカーで開き、候補を見ながら飛ぶ | ― |
| `Space s s` | 今のファイルのシンボル（関数・型） | `Cmd+Shift+O` |
| `Space s S` | プロジェクト全体のシンボル | `Cmd+T` |
| `Space s d` | プロジェクト全体のエラー・警告 | `Cmd+Shift+M` |
| `Space ,` | 開いているタブを切り替える | `Ctrl+Tab` |
| `Space e` | ファイルツリーにフォーカス | `Cmd+Shift+E` |

`Cmd+P`、`Cmd+Shift+F`、`Cmd+T` など Cursor と同じキーも、そのまま動く。

## 自然言語で探す

`Space a` で Agent パネルを開き、「認証の処理はどこ？」のように聞く。Agent はプロジェクト内を検索して該当箇所を返す。使うエージェント（Claude、Codex など）はパネル上部で切り替える。

## 定義へ飛ぶ・戻る

Zed の vim モードに最初から入っている。

| キー | 動作 |
|------|------|
| `g d` | 定義へ飛ぶ |
| `g D` | 宣言へ飛ぶ |
| `g y` | 型の定義へ飛ぶ |
| `g I` | 実装へ飛ぶ |
| `g r` / `g A` | 参照の一覧を開く（`g r` は LazyVim に合わせて追加） |
| `g h` | エラーや型の説明を表示する |
| `g .` | コードアクション |
| `] d` / `[ d` | 次 / 前のエラーへ |
| `Ctrl+O` | 飛ぶ前の場所へ戻る |
