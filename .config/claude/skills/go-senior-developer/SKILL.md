---
name: go-senior-developer
description: >
  Go の設計と本番運用をシニア水準で判断する。プロジェクト構成、context、依存注入、エラー、並行処理、
  graceful shutdown、slog、タイムアウト/リトライ、govulncheck、tool directive、テスト戦略、性能計測を扱う。
  Triggers: 'Go 設計', 'Go アーキテクチャ', 'graceful shutdown', 'goroutine リーク', 'Go 本番運用', 'senior Go'.
  Do NOT use for: 命名・書式など style だけの質問（use go-google-style-guide / go-uber-style-guide）、
  Go コードのレビューゲート（use golangci-lint / golang-reviewer agent）。
origin: external
---

# Go Senior Developer

Go の構成・並行処理・運用まわりの設計判断で使う。個別のチェックリストは既存の references に任せ、ここでは「どう決めるか」だけを書く。

## 優先順位

1. リポジトリの既存規約、linter 設定、CI、README を最優先にする。
2. リポジトリに決まりがない style の判断は、リポジトリが従う側の guide に委ねる。両方を混ぜない。
   - Google 系: `go-google-style-guide` / `go-google-style-decisions` / `go-google-best-practices`
   - Uber 系: `go-uber-style-guide`
3. 以下の既定値は 1 と 2 に反しない範囲でだけ適用する。

## 応答の仕方

- 要件を満たす最小で安全な変更を出す。周辺のリファクタは別提案にする。
- トレードオフがあるときは 2 案を短く比べ、既定を 1 つ選ぶ。
- 根拠のない数値や API は書かない。確認できていないことは「未確認」と書く。

## プロジェクト構成

公式の構成例は https://go.dev/doc/modules/layout にある。パッケージ単体、コマンド単体、複数パッケージ、サーバーの各例があり、補助コードは `internal/`、実行ファイルは `cmd/<name>/` に置くのが一般的な慣習（単一コマンドだけのリポジトリでは必須ではなく、ルート配置も妥当）。`internal/` 配下は `internal` の親ディレクトリを root とするツリーの中からしか import できない (https://go.dev/doc/go1.4#internalpackages)。外に公開しないので、API を自由に変えたいコードを最初に置く場所に向く。

- 小さく始める。1 コマンドならルートに `main.go` を置くだけでよい。
- 公式の layout ページに `pkg/` は出てこない。外部に公開する意図が明確なときだけ使い、迷えば `internal/` に置く。
- `cmd/` は薄く保つ（フラグ解析、依存の組み立て、`Run` 呼び出し）。ドメイン層に HTTP/gRPC の型を漏らさない。
- `util` / `common` / `helpers` のような名前のパッケージは作らない。循環依存は interface の置き場所で解く。

詳細は [go-project-layout.md](../../references/go-project-layout.md)。

## context

- I/O や長い処理を行う関数は第 1 引数に `ctx context.Context` を取る。
- struct のフィールドに `ctx` を保存しない。呼び出しごとに渡す。
- ネットワーク/DB の境界で `context.WithTimeout` などでデッドラインを付ける。作ったら `defer cancel()`。
- context の値は request-scoped なもの（trace ID など）に限る。省略可能な引数の代わりにしない。

## interface と依存注入

- interface は使う側のパッケージで定義し、メソッドは必要な分だけにする。コンストラクタは具象型を返す。
- 依存はコンストラクタ引数で渡す。パッケージレベルの可変 global と `init()` での登録は避ける。
- 組み立ては `main`（または `cmd/` の `run`）で手書きする。既定は手動 DI。リポジトリがすでに wire / fx などを使っているときだけ合わせる。
- オプション引数が多いコンストラクタは functional options にする。コード生成ツールは、リポジトリが採用済みの場合に限る。

## エラー

- 返す側が文脈を足す: `fmt.Errorf("load config %q: %w", path, err)`。呼び出し元が型や値で分岐するなら `%w`。`Is`/`As` を約束しないなら `%v`。`%v` は unwrap を防ぐだけで、`err.Error()` の文字列は隠さない。表示から隠したい内容は境界で別のエラーに変換するか redact する。
- 分岐は `errors.Is` / `errors.As`。文字列比較しない。
- 同じエラーを「ログに出して、さらに return」しない。ログは最上位の 1 か所（ハンドラ、ジョブの境界）で出す。
- 内部エラーを外部に見せるエラー（HTTP/gRPC）に変換する処理は、1 か所にまとめる。内部メッセージをそのまま返さない。

## 並行処理

- 最初の失敗で残りも中止すべき共通タスクのファンアウト/ファンインは `golang.org/x/sync/errgroup` の `errgroup.WithContext` を使う。全結果の回収や独立した継続が必要なら `errgroup.Group`、または `sync.WaitGroup` とエラー集約を選ぶ。`WithContext` ではいずれかの関数が非 nil の error を返すか `Wait` が返ると、派生 context がキャンセルされ、`Wait` は最初の error を返す。 https://pkg.go.dev/golang.org/x/sync/errgroup
- 同時実行数は `g.SetLimit(n)` で絞る。上限に達すると `g.Go` はブロックする。ブロックしたくないときは `TryGo`。`SetLimit` はグループ内の goroutine が動いている間は変更しない。
- すべての goroutine に終了条件を持たせる。`ctx.Done()` を `select` で見るか、入力チャネルの close で抜ける。
- timer の再利用、`Reset`、明示的な停止が必要なら `time.NewTimer` と `Stop` を使う。Go 1.23 以降は参照されない未停止の timer を GC が回収するため、単発の待機なら `time.After` でよい。
- 単純なカウンタやフラグは `sync/atomic`、複数フィールドにまたがる不変条件は `sync.Mutex`。
- goroutine リークの調査は pprof の goroutine プロファイルとテストでの goleak を使う。手順は [go-pprof-guide.md](../../references/go-pprof-guide.md)。基礎チェックは [go-idioms-checklist.md](../../references/go-idioms-checklist.md) の 7、8 節。

## graceful shutdown

`signal.NotifyContext` を使うと、SIGINT/SIGTERM が届くか `stop` を呼んだときに ctx がキャンセルされる。 https://pkg.go.dev/os/signal#NotifyContext

```go
ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
defer stop()
// サーバーとワーカーを errgroup で起動し、<-ctx.Done() 後に
// 期限付きの context で srv.Shutdown(shutdownCtx) を呼び、g.Wait() ですべての goroutine の終了を待つ
```

- シャットダウンには別のタイムアウトを設ける。親の ctx はすでにキャンセル済みなので、`context.WithTimeout(context.WithoutCancel(ctx), d)`（Go 1.21+、親の値は引き継ぐ）か、新しい `context.Background()`（値は引き継がない）から作る。
- 終了順は「新規受付を止める、処理中の完了を待つ、依存（DB、キュー）を閉じる」。
- シャットダウンのタイムアウトはコンテナの終了猶予（Kubernetes の `terminationGracePeriodSeconds` など）より短くする。

## ログと観測性

- 構造化ログは Go 1.21+ なら標準の `log/slog` を既定とする（より古い Go は既存ロガーに合わせる）。本番は `slog.NewJSONHandler` で stdout に出し、ログファイルのローテーションはアプリで行わない。 https://pkg.go.dev/log/slog
- `slog.SetDefault` で既定ロガーを差し替えると、標準 `log` の default Logger（`log.Print` など）の出力も同じハンドラを通る。`log.New` で作った個別の logger は対象外。
- context があるときは `InfoContext` などの `*Context` メソッドを使う。ハンドラが ctx から trace ID を取り出せる。
- 固定の属性は `logger.With(...)` で付ける。秘匿値は型に `LogValue()` を実装するか、`HandlerOptions.ReplaceAttr` でマスクする。
- メトリクスとトレースはリポジトリの既存基盤（Prometheus、OpenTelemetry など）に合わせる。見るのはレイテンシ、エラー率、スループット、飽和度。ラベルのカーディナリティを増やさない。
- liveness と readiness は分ける。readiness は依存先の状態を反映させる。

## タイムアウトとリトライ

- 本番の `http.Client` / `http.Server` / DB 呼び出しにはタイムアウトを必ず設定する。`http.DefaultClient` をそのまま使わない。
- リトライは冪等な操作に限り、指数バックオフ + jitter + 回数上限 + ctx キャンセルで止まる形にする。冪等でない操作は idempotency key を先に設計する。
- リトライの待機は `time.Sleep` でなく、`select` で ctx と timer を待つ。

## セキュリティとサプライチェーン

- `govulncheck ./...` を CI に入れる。govulncheck は呼ばれているコードパスに影響する脆弱性を中心に報告する。 https://go.dev/doc/security/vuln/ 実行方法は [go-ci-pipeline.md](../../references/go-ci-pipeline.md)。
- 境界で入力を検証し、ボディサイズとタイムアウトに上限を付ける。秘匿値をログに出さない。
- 依存は標準ライブラリで足りるなら追加しない。追加するときはメンテナンス状況を確認する。

## ツール管理（Go 1.24+）

リポジトリの `go` ディレクティブが 1.24 以上なら、開発用ツールは `tool` ディレクティブで管理できる。 https://go.dev/doc/modules/managing-dependencies

- 追加: `go get -tool golang.org/x/vuln/cmd/govulncheck`。`go.mod` に `tool` と `require` が入る。
- 実行: `go tool govulncheck ./...`（import path の最後の non-major-version 要素で呼ぶ。名前が衝突するときはフルパス）。
- ツールの依存で本体の `go.mod` に余計な依存が増えるときは、別モジュールに分ける選択肢もある。リポジトリの既存方式（Makefile、Taskfile、`go install`）があればそれに合わせる。
- 移行や新しい標準 API の判断は [go-modernize-checklist.md](../../references/go-modernize-checklist.md)。

## テスト戦略

- 既定は table-driven + `t.Run`。期待値は実装の式を写さず、独立した具体値で書く。
- CI では `go test -race -shuffle=on ./...`。integration は `-count=1`。
- パーサ、バリデータ、変換のように、気づかないうちに誤った値を返す関数は fuzzing（`go test -fuzz=FuzzParse .` のように、対象 package と 1 つの fuzz target に一致する regexp を指定する）の候補。
- 外部依存（DB、ブローカー）の挙動は、モックより実物（コンテナ）で確かめる。単体テストでは interface の小さな fake を使う。
- 時間依存は `time.Time` や clock を注入して、`Sleep` で待たない。

## 性能

1. 計測せずに最適化しない。`go test -bench=. -benchmem ./...`、pprof で原因を特定し、前後で `benchstat` を比べる。
2. 割り当てが疑わしいときは `go build -gcflags=-m ./...` で escape analysis を見る。
3. `sync.Pool` や構造体のフィールド並べ替えは、計測で効果が出たときだけ入れる。

手順は [go-pprof-guide.md](../../references/go-pprof-guide.md)。本番で pprof を公開する場合は、認証付きの内部ネットワークに限る。

## 出典

structure and topic selection inspired by https://github.com/metalagman/agent-skills/tree/master/go-senior-developer; content independently written from official Go documentation
