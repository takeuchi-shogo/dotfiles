---
name: go-google-style-decisions
description: >
  Google Go Style の Decisions (命名・コメント・import・エラー・言語機能・テスト失敗メッセージなど個別判断) を
  引くための索引。Go のコード作成・レビュー時に、迷った論点の規則と decisions.md の該当節をすぐ見つける。
  Triggers: 'Go 命名', 'レシーバ名', 'initialism', 'doc comment', 'エラー文字列', 'nil slice',
  'Must 関数', 'テスト失敗メッセージ', 'Google Go decisions'.
  Do NOT use for: 原則・入口 (use go-google-style-guide)、実践パターン (use go-google-best-practices)、
  Uber スタイル (use go-uber-style-guide)、設計・実装の総合支援 (use go-senior-developer)。
origin: external
---

# Go Google Style Decisions

Google Go Style の Decisions 文書を、レビューと実装の引き当て用にまとめた索引。
各規則の根拠と例は `references/decisions.md` の節見出しにある。迷ったら該当節を読む。

## 位置づけと優先順位

- Decisions は規範 (normative) だが正典 (canonical) ではなく、コアの Style Guide に従属する。
  Guide と食い違うときは Guide が優先する (decisions.md 冒頭 Note と "About")。
- 網羅的ではない。ここに無い論点でも、core の Style Guide や Best Practices で決まっている可能性があるので、そちらも確認する。
- 適用順: 対象リポジトリの規約・linter 設定 > 本 skill。
  Uber Style など別の流儀と混ぜない。一つのコードベースでは一つの流儀に揃える。
- 原文は Google 社内向けの記述を含む (`log` の独自 variant、`flag` の社内版、Bazel の BUILD ルール)。
  社外のリポジトリでは、これらの記述をそのまま持ち込まず、原則の部分だけを使う。

## Naming

| 論点 | 規則 | 節 |
|---|---|---|
| アンダースコア | 識別子には使わない。例外は、生成コードだけが import するパッケージ名、`*_test.go` の Test/Benchmark/Example 関数名、OS/cgo と連携する低レベルライブラリ。ファイル名は識別子ではないので可 | Underscores |
| パッケージ名 | 小文字と数字のみ、簡潔、複数語は区切らず連結 (`tabwriter`)。よく使うローカル変数名 (`count`) と衝突する名前を避ける。`util` `common` `helper` `model` など情報のない名前を避ける | Package names |
| レシーバ名 | 短く (1〜2 文字)、型の略称、その型の全メソッドで統一。`this` `self` は使わない。未使用なら名前を省く (`_` にしない) | Receiver names |
| 定数名 | MixedCaps。`MAX_PACKET_SIZE` や `kMaxBufferSize` は不可。値ではなく役割で命名する (`Twelve` は不可) | Constant names |
| initialism | 同じ大文字小文字で揃える (`URL`/`url`、`Url` は不可)。`ID` `DB` も同様。`DDoS` `iOS` `gRPC` のように小文字を含むものは通常の綴りに従い、先頭を変える必要があるときだけ全体を揃える (`IOS` `GRPC`) | Initialisms |
| getter | `Get`/`get` を付けず名詞から始める (`Counts`)。ただし基になる概念が "get" を含むとき (HTTP GET) は例外。重い計算やリモート呼び出しなら `Compute` `Fetch` で時間がかかり、失敗しうると示す | Getters |
| 変数名の長さ | スコープが広く使用回数が少ないほど長く、狭く頻出するほど短く。目安は絶対ではない | Variable names |
| 変数名の中身 | 型を名前に入れない (`numUsers` より `userCount`、`userSlice` より `users`)。同じ値が 2 形態あるときだけ区別する (`limitRaw` と `limit`)。文字を削って縮めない (`Sbx` より `Sandbox`) | Variable names |
| 1 文字変数 | 完全な語が自明で、書くと冗長なときだけ。レシーバ、`r`/`w` (Reader/Writer 等)、ループ添字 `i`、座標 `x` `y` | Single-letter variable names |
| 繰り返し (パッケージ vs シンボル) | 呼び出し側で `pkg.Symbol` と読まれるので、重複を削る (`widget.NewWidget` → `widget.New`)。パッケージが 1 型だけ公開し、その型名がパッケージ名にちなむ場合、コンストラクタは `New` | Repetition / Package vs. exported symbol name |
| 繰り返し (文脈) | パッケージ名・メソッド名・型名から明らかな語を、ローカル名に再掲しない | Repetition / External context vs. local names |

生成された Protocol Buffer API と、OS とやり取りする標準ライブラリの interface は命名規則の適用除外。
人が書くコードにはより高い基準を課す (各節の Note)。

## Commentary

- 行長: コメントに固定の行長はない。80 か 100 列で折るのが一般的だが、厳密な上限ではない。
  長い URL などを無理に折らない。ファイル内で揃える (Comment line length)。
- doc comment: トップレベルの公開名には必須。自明でない非公開の型・関数にも付ける。
  対象名で始まる完全な文にする。冠詞 (a, an, the) が前に付いてよい (Doc comments)。
  非公開コードの doc comment も同じ形式にすると、後で公開するときに楽になる (Best Practice)。
- コメントの文: 完全な文なら大文字で始めて句読点で終える。断片 (struct フィールド末尾のコメントなど) は
  この要件は当てはまらない。doc comment は常に完全な文 (Comment sentences)。
- Example: 可能なら実行可能な example を用意する。テストファイルに置き、本体のソースには置かない。
  用意できなければ、コメント内にコード例を書く (Examples)。
- 名前付き戻り値: 型や関数名で十分に分かるなら付けない。同じ型の戻り値が 2 つ以上あるとき、
  または呼び出し側が取るべき動作を示したいとき (`cancel`) は有用。
  関数内の変数宣言を省くためだけに付けない。値を書かない naked return は小さい関数に限る。
  defer のクロージャで値を変える必要があるときは付けてよい (Named result parameters)。
- パッケージコメント: package 句の直上に空行なしで置く。パッケージごとに 1 つ、複数ファイルなら 1 ファイルだけ。
  長いなら `doc.go` に分けてよい (Package comments)。

## Imports

- リネームは原則しない。リネームが必要なのは、名前が衝突するときと、生成された protobuf パッケージ (アンダースコアを除き `pb` 接尾辞を付ける)。
  情報のない名前 (`util` `v1`) はリネームしてよいが控えめにし、可能ならパッケージ自体の改名を優先する。衝突時はよりローカルな、プロジェクト固有の側をリネームする (Import renaming)。
- グループ分け: 標準ライブラリ、その他、Protocol Buffer、副作用 import の順 (Import grouping)。
- 空 import (`import _`): main パッケージとそれを要するテストだけ。ライブラリでは避ける。
  例外は nogo の検査回避と `//go:embed` 用の `embed` (Import "blank")。
- dot import (`import .`): 使わない (Import "dot")。

## Errors

- 戻り値: `error` は最後の戻り値。エラー時の他の戻り値は明示的に文書化されない限り未規定として扱う。
  公開関数は具象エラー型ではなく `error` 型で返す。nil ポインタが interface に包まれて非 nil になる事故を避けるため (Returning errors)。
- エラー文字列: 他の文脈の中に埋め込まれて表示されるので、小文字で始め (公開名・固有名詞・頭字語を除く)、末尾に句読点を付けない。
  ログやテスト失敗など表示する完全なメッセージは別で、通常は大文字で始める (Error strings)。
- 処理: `_` で捨てない。その場で処理するか、呼び出し側に返す。例外的に `log.Fatal`、やむを得ないなら `panic`。
  捨てるなら理由をコメントで添える (Handle errors)。
- in-band エラー (-1、空文字、null で失敗を表す) は避け、追加の戻り値 (`error` か `ok bool`) で示す (In-band errors)。
- error flow: エラーを先に処理して return し、通常系を else に入れず、インデントしない (Indent error flow)。
  変数を数行以上使うなら、if の初期化子を使わず外に宣言する。

## Language

- 構造体リテラル: 他パッケージの型はフィールド名を必ず書く。同一パッケージ内は任意だが、フィールドが多ければ書く (Field names)。
- 波括弧: 閉じ括弧は開き括弧と同じインデントの行に置く (Matching braces)。
  slice / array literal で括弧を詰める (cuddle) のは、インデントが揃い、内側の値もリテラルか proto builder (変数などではない) のときだけ (Cuddled braces)。
- slice/map リテラルでは繰り返される型名を省く。`gofmt -s` で機械的に直せる (Repeated type names)。
- ゼロ値のフィールドは、明瞭さが失われなければ省く。テストでゼロ値が意味を持つ場合は明記する (Zero-value fields)。
- nil slice: 空 slice のローカル変数は `var t []string` で宣言する (`[]string{}` より優先)。
  nil と空を API 上で区別させない。空の判定は `len(s) == 0` (Nil slices)。
- インデントの混乱: 折り返しがブロック内のコードとインデントが揃う位置に来ないようにする (Indentation confusion)。
  - 関数シグネチャは 1 行に収める。呼び出しも長さだけを理由に折らない。引数へのインライン注釈より option struct を使う (Function formatting)。
  - `if` は折らない。短絡評価が要らなければ、長い条件の各項を変数に切り出せる。`for` も無理に折らない。`switch` の `case` は原則 1 行に。ただし過度に長い場合は case 群を複数行にして空行で区切る (Conditionals and loops)。
  - 変数と定数の比較は、変数を左に置く。Yoda style は使わない (同上)。
- コピー: `sync.Mutex` など、コピーしてはいけない値を含む型は、ポインタで受け渡す。`T` のメソッドがポインタ型 `*T` に付くなら、`T` の値をコピーしない (Copying)。
- panic: 通常のエラー処理に使わない。`main` と初期化コードで終了させたいなら `log.Exit` を検討する (Don't panic)。ただしこの `log.Exit` は Google 内部の `log` パッケージ (glog 系) のもので、標準の `log` にはない。社外のコードではプロジェクトの方針に沿って `os.Exit` か `log.Fatal` を使う。
- Must 関数: 失敗時にプログラムを止める初期化用ヘルパーは `MustXYZ` (非公開なら `mustXYZ`) と命名し、起動時やパッケージ初期化で使う。
  ユーザー入力や通常のエラー処理で済む場面では使わない。テストでは `t.Helper()` を呼び `t.Fatal` で止める (Must functions)。
- goroutine: 終了する時期、または終了するかどうかを明確にする。リークを避けるため `context` や `sync.WaitGroup` で寿命を関数内に収める (Goroutine lifetimes)。
  同期関数を優先する (Synchronous functions)。
- interface: 実際に必要になるまで作らない。消費側が定義し、使うメソッドだけを含める。ただし interface 自体が製品 (共通プロトコル) の場合は提供側が export してよい。
  引数は interface、戻り値は具象型が基本 (Interfaces)。
- generics: 要件に必要なときだけ使う。1 つの型でしか使わないなら、まず generics なしで書く (Generics)。
- 値渡し: バイト数を節約する目的でポインタを渡さない。`*string` や `*io.Reader` は不要。
  大きな構造体や protobuf message は例外 (Pass values)。
- レシーバ型: 速さや単純さより正しさを優先する。変更が必要、コピー不可のフィールドを含む、などはポインタ。
  reslice しない slice、map・func・chan、変更しない組み込み型、小さな値型の struct は値にする。迷ったらポインタ。
  原則として、型のメソッドはすべてポインタか、すべて値かに揃える (Receiver type)。
- `switch` 末尾に `break` を書かない (ラベル付きは別)。`for` 内の `switch` の `break` はループを抜けない (`switch` and `break`)。
- 型エイリアス (`type T1 = T2`) は主に移行用で、不要なら使わない (Type aliases)。
- 人が読む出力で文字列を引用するなら `%q` を使う (Use %q)。新しいコードでは `interface{}` より `any` (Use any)。

## Common libraries

- Flag: フラグ名は snake_case、変数は camelCase。フラグ定義は `package main` または同等のエントリポイントに限る (Flags)。
- Context: `context.Context` は常に第 1 引数 (HTTP ハンドラ、ストリーミング RPC、テストなど例外あり)。
  原則 struct のメンバにしない (外部 interface へのシグネチャ適合が必須な、ごく稀な例外を除く)。独自の Context 型は作らない (Contexts / Custom contexts)。
- `crypto/rand`: 鍵の生成に `math/rand` を使わない (crypto/rand)。

## Useful test failures

テストはソースを読まなくても失敗の原因が分かるメッセージを出す (Useful test failures)。

- 書式は `YourFunc(%v) = %v, want %v`。通常は関数名と (短い) 入力を含め、got を want より前に置く。入力が大きい・不透明な場合はケースの説明を出す
  (Identify the function / Identify the input / Got before want)。
- assertion library を作らない。比較は `cmp` などの標準的な手段で行い、`t.Errorf` を自分で書く (Assertion libraries)。
- 構造体は、無関係なフィールドがテスト意図を曖昧にしない限り、フィールド単位でなく全体を比較する。差分は `cmp.Diff` で出し、実際の引数順に一致する凡例を示す (`cmp.Diff(want, got)` なら `(-want +got)`、`(got, want)` なら `(-got +want)`)。
  `reflect.DeepEqual` は使わない (Full structure comparisons / Equality comparison and diffs / Print diffs)。
- 他者が所有するパッケージの出力 (JSON 文字列など) のうち、出力の安定性が保証されない整形・シリアライズ結果は、文字列一致で比べず意味的に比較する (Compare stable results)。
- 失敗しても進められるときは `t.Error`、後続が無意味なときだけ `t.Fatal` (Keep going)。
- エラーの種類を文字列比較で確かめない。`errors.Is` や `cmpopts.EquateErrors` を使う (Test error semantics)。

## Test structure

- subtest は他のケースに依存させない。名前は関数識別子のように短く、スラッシュや空白を避ける (Subtests / Subtest names)。
- table-driven test: 表の添字で失敗した行を示さない。ケースの説明を失敗メッセージに出し、`t.Run` を使う場合も常に入力を特定する (Table-driven tests / Identifying the row)。
- `*testing.T` を取るヘルパーは `t.Helper()` を呼ぶ。`context` があればその後ろ、他の引数の前に置く (Test helpers)。
- テストは同一パッケージ (`foo_test.go`、`package foo`) に置ける。置けない・置くべきでないとき (循環依存、所属先のない統合テスト) は `_test` 接尾辞のパッケージ (Test package)。
- テストの枠組みは標準の `testing` パッケージのみ (Use package `testing`)。

## Non-decisions (合意がなく、どちらでもよい)

- `var i int` と `i := 0`、`&File{}` と `new(File)`、`map[string]bool{}` と `make(...)`。
- `cmp.Diff` の got/want 順序 (局所的に統一し、凡例を書く)。
- 整形不要な文字列の `errors.New` と `fmt.Errorf`。

著者の好みに任せ、必須の指摘にしない (Non-decisions)。

## レビューでの使い方

- 指摘には decisions.md の節名を添える (例: 「Decisions / Receiver names」)。根拠を原文で辿れるようにする。
- 命名・整形のように機械で検査できるものは linter や formatter に任せ、skill の指摘にしない。
- 既存コードの規約と食い違う場合は、既存に合わせて、食い違いを報告に書く。

## 出典・ライセンス

- 原典: Google Style Guides, Go Style Decisions
  (https://github.com/google/styleguide `go/decisions.md`、commit `8bdadbb0732b387aaa26f553dd9033484d1a2071`、2026-11-19 時点)。
  公開版: https://google.github.io/styleguide/go/decisions
- `references/decisions.md` は上記の複製で、CC BY 3.0 で配布されている。ライセンス全文は `references/LICENSE`。
- 本ファイルは decisions.md を読んだ上での独立した日本語の要約で、翻訳ではない。
  構成は https://github.com/metalagman/agent-skills/tree/master/go-google-style-decisions を参照した。
