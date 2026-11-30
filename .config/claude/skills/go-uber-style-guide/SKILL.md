---
name: go-uber-style-guide
description: >
  Uber Go Style Guide に沿って Go コードを書く・リファクタする・レビューするための要約と索引。
  エラー処理、並行処理、nil/slice/map、構造体初期化、命名、import、テーブルテスト、Functional Options などの規則を扱う。
  Triggers: 'Uber スタイル', 'Uber Go', 'uber-go', 'Uber Go Style Guide', 'uber style', 'go.uber.org'.
  Do NOT use for: Google スタイルの判断 (use go-google-style-guide / go-google-style-decisions / go-google-best-practices)、
  アーキテクチャや本番運用の設計 (use go-senior-developer)。
origin: external
---

# Go — Uber Style Guide

Uber Go Style Guide (`references/style.md`) の規則を、Go コードの作成・修正・レビューで使えるようにまとめたもの。
各規則の詳細と Bad/Good のコード例は `references/style.md` の同名セクションにある。迷ったらそこを開く。

## 優先順位

1. そのリポジトリの既存の規約と linter 設定が最優先。ガイドは既存コードと食い違うときに押し付けない。
2. ガイド自身が「Be Consistent」を最上位に置く。適用は package 単位かそれ以上で行い、package の一部だけ別スタイルにしない。
3. 1 つのコードベースに Uber と Google のスタイルを混ぜない。たとえば unexported なグローバルへの `_` prefix は Uber にあり、Google にはない。
4. ガイドの基準は Go の直近 2 マイナーバージョン。それより古い環境ではコード例がそのまま通るとは限らない。

## レビューでの使い方

指摘には根拠の節名を添える。例:「`references/style.md` の Handle Errors Once に反する。log して return している」。
静的に検出できるもの (errcheck、govet、gofmt/goimports) は linter に任せ、人が見るべき判断 (エラーの扱い、goroutine の寿命、公開 API への埋め込み) に時間を使う。

## Guidelines

### 型・インターフェース
- **Pointers to Interfaces**: interface へのポインタはほぼ不要。interface は値で渡す。メソッドで中身を変えたいなら実体側をポインタにする。
- **Verify Interface Compliance**: 契約上 interface を満たす必要がある型は `var _ http.Handler = (*Handler)(nil)` でコンパイル時に確認する。右辺は型のゼロ値 (ポインタ・slice・map は `nil`、struct は空の struct)。
- **Receivers and Interfaces**: 値レシーバのメソッドはポインタからも呼べる。ポインタレシーバのメソッドはポインタかアドレス可能な値からしか呼べない。
- **Zero-value Mutexes are Valid**: `sync.Mutex` / `sync.RWMutex` のゼロ値は有効。mutex へのポインタはほぼ不要。struct のフィールドとして持ち、embed しない (非公開型でも同じ)。embed すると `Lock`/`Unlock` が公開 API に漏れる。
- **Avoid Embedding Types in Public Structs**: 公開 struct に型を embed しない。実装の詳細が漏れ、型の進化を縛る。委譲メソッドを手で書く。
- **Embedding in Structs**: embed するなら field list の先頭に置き、通常のフィールドとは空行で区切る。見た目や手間の省略だけが目的の embed はしない。判断基準は「内側の公開メソッド・フィールドがすべて外側に直接あってよいか」。「一部」「いいえ」ならフィールドにする。

### スライス・マップ・ゼロ値
- **Copy Slices and Maps at Boundaries**: 引数で受けた slice/map を保持するときはコピーする。内部状態の slice/map を返すときもコピーを返す。
- **nil is a valid slice**: 長さ 0 を返すなら `[]int{}` でなく `nil`。空判定は `len(s) == 0`。`var nums []int` は `make` なしでそのまま `append` できる。ただし nil slice と長さ 0 の slice は、シリアライズなどで区別されうる。
- **Initializing Maps**: 空の map や、処理で埋める map は `make(...)`、固定の要素なら literal。サイズが分かるなら `make` にヒントを渡す。
- **Start Enums at One**: `iota` の enum はふつう 1 から始める。ゼロ値が望ましいデフォルトなら 0 始まりでよい。

### 制御・リソース
- **Defer to Clean Up**: file や lock の後始末は `defer`。コストはごく小さく、可読性の利得が上回る。避けるのは実行時間がナノ秒オーダーと示せる場合だけ。
- **Channel Size is One or None**: channel は無バッファか size 1。それ以外はサイズの決め方、高負荷で満杯になったときの writer の詰まりを精査する。
- **Reduce Nesting**: エラーや特殊条件を先に処理し、早期 return / `continue` で入れ子を浅くする。
- **Unnecessary Else**: if の両分岐で同じ変数に代入するなら、デフォルト値の代入 + 単独の if にする。
- **Reduce Scope of Variables**: 変数と定数のスコープは可能な限り狭める。ただし Reduce Nesting と衝突するなら狭めない。定数は複数の関数・ファイルで使うか package の外部契約でない限りグローバルにしない。

### エラー
- **Error Types**: 呼び出し側がマッチするか × メッセージが静的か動的かで選ぶ。マッチ不要・静的 → `errors.New`、不要・動的 → `fmt.Errorf`、必要・静的 → top-level `var` + `errors.New`、必要・動的 → カスタム error 型。export した error 変数や型は package の公開 API になる。
- **Error Wrapping**: 付け足す文脈がなければそのまま返す。文脈を足すなら `fmt.Errorf`。呼び出し側が原因にアクセスしてよければ `%w` (多くの場合のデフォルトだが、呼び出し側が依存し始める点に注意し、既知の変数・型なら契約として文書化しテストする)。隠したいなら `%v`。文脈は簡潔にし、"failed to" のような自明な語は積み上がるので避ける。
- **Error Naming**: error 値のグローバル変数は export なら `Err`、非 export なら `err` の prefix。カスタム error 型は `Error` の suffix。これは `_` prefix の規則より優先する。
- **Handle Errors Once**: 1 つのエラーは原則 1 回だけ処理する。log して return はしない (上位でも処理されてログがうるさくなる)。処理の仕方には、wrap して返す、log して縮退する、契約上の特定エラーにマッチして縮退する、ドメイン固有の明確なエラーを返す、などがある。
- **Handle Type Assertion Failures**: 型アサーションは単一戻り値形式だと panic する。常に `v, ok := x.(T)` を使う。
- **Don't Panic**: 本番コードは panic を避け、error を返して呼び出し側に任せる。panic が許されるのは回復不能なときとプログラム初期化時のみ。テストでも panic でなく `t.Fatal` / `t.FailNow`。

### 並行処理
- **Don't fire-and-forget goroutines**: goroutine を leak させない。すべての goroutine は、止まる時点が予測できるか、止めるよう通知できる手段を持ち、終了を待てること。leak 検出は `go.uber.org/goleak`。
- **Wait for goroutines to exit**: 複数なら `sync.WaitGroup`、1 つなら終了時に close する `chan struct{}`。
- **No goroutines in `init()`**: `init()` で goroutine を起こさない。背景 goroutine が要る package は、寿命を管理するオブジェクトを公開し、`Close` / `Stop` / `Shutdown` などで停止の通知と終了待ちを提供する。
- **Use go.uber.org/atomic**: ガイドは `sync/atomic` の生の型でなく `go.uber.org/atomic` を使うよう勧める (型安全、`atomic.Bool` がある)。
  - 補足: Go 1.19 以降の `sync/atomic` には型付き値 (`atomic.Bool`, `atomic.Int64` など) があり、ガイドの動機の一部は標準でも満たせる。リポジトリが標準の型付き atomic を使っているなら、既存に合わせる (出典: https://pkg.go.dev/sync/atomic)。

### プログラム構造
- **Avoid Mutable Globals**: グローバル変数 (関数ポインタを含む) を書き換えず、依存性注入にする。
- **Avoid `init()`**: できるだけ避ける。使うなら決定的で、他の `init()` の順序や副作用に依存せず、環境状態の参照・操作や I/O をしない。許容例は、単一の代入で書けない式、`database/sql` の dialect のような pluggable hook、決定的な事前計算。
- **Exit in Main**: `os.Exit` / `log.Fatal*` は `main()` でのみ呼ぶ。他の関数は error を返す。
- **Exit Once**: 可能なら終了 (`os.Exit` / `log.Fatal`) は `main()` で 1 回以下にし、本体を `run()` のような別関数に出して error を返させる。名前・シグネチャは自由 (終了コードを返してもよい)。
- **Avoid Using Built-In Names**: `error`, `string`, `len` など predeclared identifier を名前に使わない。シャドーイングで追いにくいバグになる。
- **Use field tags in marshaled structs**: JSON / YAML などにマーシャルする struct のフィールドにはタグを付ける。シリアライズ形式は他システムとの契約で、リネームによる破壊を防ぐ。
- **Use `"time"` to handle time**: 時刻は `time.Time`、期間は `time.Duration`。外部システムとのやりとりでも可能な限り使う。使えないなら `int`/`float64` でフィールド名に単位を含める。`time.Time` が使えないなら RFC 3339 の `string`。「同じ時刻で翌日」は `AddDate`、「24 時間後の瞬間」は `Add`。

## Performance

ホットパスにだけ適用する。
- **Prefer strconv over fmt**: プリミティブと文字列の変換は `strconv` のほうが速い。
- **Avoid repeated string-to-byte conversions**: 固定文字列から `[]byte` を何度も作らず、1 回変換して使い回す。
- **Prefer Specifying Container Capacity**: `make()` で slice/map の容量を指定する。slice の capacity は確保量そのもの、map は近似のヒント。

## Style

- **Avoid overly long lines**: 行長は 99 文字を目安のソフトリミットにする。超えてもよい。
- **Group Similar Declarations**: 関連する宣言だけを `const (...)` / `var (...)` / `type (...)` でまとめる。無関係なものはまとめない。関数内で隣り合う変数宣言は無関係でもまとめる。
- **Import Group Ordering**: 標準ライブラリとそれ以外の 2 グループ (goimports のデフォルト)。
- **Import Aliasing**: package 名が import パスの最後の要素と違うときは alias が必須。それ以外は import の衝突時のみ。
- **Package Names**: 英字は小文字とし、大文字・アンダースコアは含めない、短く、複数形にしない、`common` / `util` / `shared` / `lib` にしない。ほとんどの呼び出し側で named import が要らない名前にする。
- **Function Names**: MixedCaps。テスト関数は `TestMyFunction_WhatIsBeingTested` のようにアンダースコアで区切ってよい。
- **Function Grouping and Ordering**: 関数はおおよそ呼び出し順に並べ、レシーバごとにまとめる。型定義の直後に `NewXYZ()` を置いてよい、plain なユーティリティ関数はファイルの末尾。
- **Top-level Variable Declarations**: top-level は `var` を使い、式と型が一致するなら型は書かない。
- **Prefix Unexported Globals with _**: 非公開の top-level `var` / `const` は `_` を付ける。例外: 非公開の error 値は `err` prefix (Error Naming 参照)。
- **Local Variable Declarations**: 値を明示的に設定するなら `:=`。デフォルト値のほうが明快なとき (空 slice の宣言など) は `var`。
- **Avoid Naked Parameters**: 呼び出し側で意味が自明でない引数には `/* name */` のコメントを付ける。裸の `bool` はカスタム型に置き換えるとさらによい。
- **Use Raw String Literals to Avoid Escaping**: 手でエスケープするより raw string literal (バッククォート)。
- **Initializing Structs**
  - Use Field Names: フィールド名を指定して初期化する (`go vet` が検査)。例外は、フィールドが 3 つ以下のテーブルテスト。
  - Omit Zero Value Fields: ゼロ値のフィールドは、文脈上の意味がなければ省く。
  - Use `var` for Zero Value Structs: 全フィールドを省くなら `var user User`。
  - Initializing Struct References: `new(T)` でなく `&T{}`。
- **Format Strings outside Printf**: `Printf` 系の外で宣言するフォーマット文字列は `const` にする (`go vet` が検査できる)。
- **Naming Printf-style Functions**: `Printf` 系の関数は `go vet` が検査できる定義済みの名前にする。独自名なら末尾を `f` にする (`Wrapf`)。そのうえで `go vet -printfuncs=wrapf,statusf` のように検査対象へ渡す (または linter 側で設定する)。

## Patterns

- **Test Tables**: 入出力だけが変わる繰り返しのテストは、テーブルテストにする。subtest はケースごとの報告が明瞭になる場面で使う。slice は `tests`、各ケースは `tt`、入力と期待値は `give` / `want` の prefix。
- **Avoid Unnecessary Complexity in Table Tests**: テーブルの `for` 内に条件分岐や複雑なロジックが要るなら、テーブルを分けるか別の `Test...` 関数にする。`shouldErr` のような単一の分岐が短い本体に収まるならよい。
- **Parallel Tests**: `t.Parallel()` など loop 変数を捕捉する処理では、ループのスコープ内で `tt := tt` のように明示的に束縛する。
  - 補足: Go 1.22 以降は loop 変数が反復ごとに別になる (出典: https://go.dev/blog/loopvar-preview)。ガイドの規則としては明示的な束縛を残すが、`go.mod` の go バージョンが 1.22 以上なら冗長と判断してよい。
- **Functional Options**: 将来拡張しうる公開 API やコンストラクタ (特に引数が 3 つ以上) の任意引数に使う。Uber の推奨実装は、非公開メソッドを持つ `Option` interface と非公開の `options` struct (必須ではない。クロージャ方式も実装の 1 つだが、interface 方式はテストでの比較や `fmt.Stringer` の実装がしやすい)。ガイドの例では、必須の `addr` は位置引数のまま受けている。

## Linting

最低限の linter は `errcheck`、`goimports`、`revive`、`govet`、`staticcheck` (golint は非推奨で後継が revive)。ガイドは特定の linter セットよりも、コードベース全体で一貫して lint をかけることを重視する。ランナーは golangci-lint を推奨している。
詳細は `references/style.md` の Linting。

リポジトリに golangci-lint の設定がなく、ユーザーが新規作成を求めたときに限り、次の最小構成を出発点にできる。ガイド付属の `.golangci.yml` は v1 形式で golint を有効にしているため、上の 5 つを golangci-lint v2 形式に書き直した。設定が既にあれば、それを優先して上書きしない。

```yaml
version: "2"
linters:
  default: none
  enable:
    - errcheck
    - govet
    - revive
    - staticcheck
formatters:
  enable:
    - goimports
```

## 出典とライセンス

- 元のガイド: Uber Go Style Guide https://github.com/uber-go/guide (commit `1d60a91aa5e87d443002e23c21903c49489dbde5`, 2026-04-15)。Apache License 2.0。ライセンス全文は `references/LICENSE`。`references/style.md` はその複製。
- この SKILL.md は上記ガイドを読んで書いた独立の日本語の要約で、翻訳ではない。
- 構成の参考: https://github.com/metalagman/agent-skills/tree/master/go-uber-style-guide (文面は引用していない)。
