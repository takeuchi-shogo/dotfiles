---
paths:
  - "**/*.go"
  - "**/go.mod"
---

# Go Rules

Go Code Review Comments・Effective Go・Learn Go with Tests に基づく。
ここには Google と Uber のどちらのスタイルを採るリポジトリでも成り立つ核だけを置く。詳しい判断は skill を使う。

| 知りたいこと | skill |
|---|---|
| 読みやすさの原則、Google スタイル 3 文書の入口 | `go-google-style-guide` |
| 命名・コメント・import・エラー文字列などの個別の決定 | `go-google-style-decisions` |
| エラーのラップ、テストヘルパー、グローバル状態などの実践パターン | `go-google-best-practices` |
| Uber Go Style Guide を採るリポジトリの規約 | `go-uber-style-guide` |
| 構成・並行処理・graceful shutdown・観測性などの設計と本番運用 | `go-senior-developer` |

リポジトリの既存の規約と linter 設定が最優先。Google と Uber のスタイルを 1 つのコードベースで混ぜない。

## エラーハンドリング

- `if err != nil` を全てのエラー戻り値に対してチェックする — `_` への代入禁止
- コンテキスト付きでラップする: `fmt.Errorf("create user %q: %w", name, err)`。"failed to" のような、どの層でも付く語は積み重なるので書かない
- ラップされうるエラーの判定は `errors.Is()` / `errors.As()` を使う。ラップされない sentinel との比較なら `==` でもよい
- センチネルエラーはパッケージレベルの `var ErrNotFound = errors.New(...)` で定義する
- エラーメッセージは小文字で始め、句読点を付けない（ログ中で他のメッセージと結合されるため）

## Nil とゼロ値

- `var s []T`（nil slice）を「データなし」に使う — JSON では `null` にマーシャルされる
- 空の JSON 配列 `[]` が必要な場合のみ `make([]T, 0)` を使う
- map への書き込み前に nil チェックする: `if m == nil { m = make(...) }`

## 命名

- MixedCaps のみ。パッケージ名は短い小文字の単語にし、`util`, `common`, `misc` は避ける
- レシーバ名は型名の 1-2 文字の略語にし、同じ型の全メソッドで揃える。`me`, `this`, `self` は使わない
- getter に `Get` を付けない（`Owner()`）
- 単一メソッドの interface は `-er` サフィックスにする（`Reader`, `Writer`, `Formatter`）
- 単位は名前でなく型で表す（`timeout time.Duration`）。型で区別できない ID は Newtype にする（`type UserID int64`）
- 関数名は呼び出し側で読んだとき何が起きるか分かる名前にする（`handleError` より `logAndReturnError`）。二重否定を生む名前（`isNotDisabled`）は避ける
- 詳細（initialism、変数名の長さ、繰り返しの削り方）は `go-google-style-decisions` を見る

### レシーバ型（Value vs Pointer）の選択

- pointer レシーバ: レシーバを変更する、`sync.Mutex` などコピーできないフィールドを含む、大きな struct
- value レシーバ: map・func・chan、reslice しない slice、`time.Time` のような小さな値型
- 迷ったら pointer レシーバを使う。同じ型で pointer と value を混ぜない

## Import

- 標準ライブラリを第 1 グループ、外部パッケージを第 2 グループに分け、空行で区切る。`goimports` で整える
- リネームは `go-google-style-decisions` か `go-uber-style-guide`、`import _`（副作用のみ）と `import .` の扱いは `go-google-style-decisions` を見る

## context.Context

- 第1引数として渡す: `func Foo(ctx context.Context, ...)`
- コールチェーン全体で伝播する — 途中で `context.Background()` を使わない（例外は background task へ detach する所有権境界のみ。値が要るなら `context.WithoutCancel` + 自前の `WithTimeout`）
- 外部呼び出しにはタイムアウトを設定: `ctx, cancel := context.WithTimeout(ctx, 5*time.Second)`
- キャンセル可能なコンテキスト作成後は `defer cancel()` する
- struct のフィールドに context を保存しない（引数として渡す）

## 並行処理

- 全ての goroutine に明確な終了パスを持たせる — goroutine リークを防ぐ
- 並行操作でのエラー伝播には `errgroup` を使う
- 通信にはチャネル、状態保護にはミューテックスを使う
- `mu.Lock()` の直後に `defer mu.Unlock()` する
- 同期関数を非同期関数より優先する — 呼び出し側が必要なら goroutine で呼べばよい
- 裸の `go func()` を撒かない — 所有者と同時実行上限を持つ経路に通す
- shutdown は `server.Shutdown()` → background pool の drain の順。drain には時間上限を置く（context を無視するタスクは止められない）

## 関数設計

- アンハッピーパスを先にガード節で追い出し、ハッピーパスをフラットに保つ。正常パスを `else` に書かない
- Command-Query Separation: Query（値を返す）は副作用を持たない。Command（状態を変える）の戻り値は error のみ（Go 慣用の `(value, error)` は例外）
- named result、naked return、値渡しとポインタ渡しの判断は `go-google-style-decisions` を見る

## セキュリティ

鍵やトークンの生成には `math/rand` を使わず `crypto/rand` を使う（Go 1.24+ なら `rand.Text()`）。

## テスト

- table-driven tests を `t.Run()` で構造化する
- テストケース名は説明的に: `{name: "ユーザーが見つからない場合にエラーを返す"}`
- テストヘルパーには `t.Helper()` を呼ぶ
- 安全な場合は `t.Parallel()` で並列実行する
- テスト失敗メッセージには入力・実際の値・期待値を全て含める: `t.Errorf("Foo(%q) = %d; want %d", tt.in, got, tt.want)`
- `func ExampleFoo()` でドキュメントと実行可能テストを兼ねる
- パフォーマンスが重要な箇所には `func BenchmarkFoo(b *testing.B)` を書く

## モダン Go（1.21+）

- `slices.Contains`, `slices.SortFunc`, `maps.Clone`, `maps.Keys` 等の標準ライブラリを手書きループより優先する
- Go 1.22+ ではループ変数がイテレーションごとにスコープされる（goroutine 内での変数キャプチャ問題が解消）
- `log/slog` で構造化ログを検討する（`log.Printf` の代替）
- Go 1.23+ の range-over-func でカスタムイテレータを定義できる
