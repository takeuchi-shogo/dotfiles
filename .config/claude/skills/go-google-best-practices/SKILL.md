---
name: go-google-best-practices
description: >
  Google Go Style の Best Practices 文書の要約と索引。関数名・テストダブル名・shadowing・util パッケージ、
  エラー構造・%w の位置・ログ、ドキュメント、変数宣言、オプション引数、テストヘルパー、グローバル状態、interface 設計の実践パターンを引く。
  Triggers: 'Go ベストプラクティス', 'テストヘルパー', 'エラーラップ', 'グローバル状態', 'option struct', 'Google Go best practices'.
  Do NOT use for: 原則の判断 (use go-google-style-guide)、命名・コメント等の個別決定 (use go-google-style-decisions)、
  Uber 流の規約 (use go-uber-style-guide)、シニア視点の総合レビュー (use go-senior-developer)。
origin: external
---

# Go Google Best Practices

Google の Go Style 文書群のうち、Best Practices の実践パターンを素早く引くための索引。
本文は `references/best-practices.md` にある。迷ったら該当節の見出しを開いて原文で確かめる。

## 位置づけと優先順位

- この文書は normative でも canonical でもなく、Guide を補助する文書である (本文冒頭 `About` の Note)。
  Guide と Decisions に反する使い方をしない。
- 「よくある状況での指針」であり、あらゆる場面に当てはまるとは限らない。選択肢とその判断材料が併記されている。
- 優先順位はリポジトリ既存の規約と linter、次に Guide / Decisions、その次にこの文書とする。
  Uber スタイルとは混ぜない (どちらかに揃える)。
- レビューで指摘するときは、節名 (例: `Placement of %w in errors`) を引用して根拠にする。

## Naming

- `Function and method names` / `Avoid repetition`: 関数名にパッケージ名・レシーバ型・引数名・戻り値の型名を繰り返さない。
  `yamlconfig.Parse` であって `ParseYAMLConfig` ではない。区別が必要なときだけ `WriteTextTo` / `WriteBinaryTo` のように足す。
- `Naming conventions`: 値を返す関数は名詞的に (`Get` を付けない)、動作する関数は動詞的に。
  型違いの同一機能は末尾に型名 (`ParseInt64`)。主に使う関数は型名を省ける。
- `Test double and helper packages`: テストダブルを別パッケージに置くなら、元パッケージ名に `test` を足した名前 (`creditcardtest`) が安全な選択肢。
  - ダブルが 1 種類なら `Stub` のように短く。`StubService` や `StubCreditCardService` よりよい。
  - 振る舞いが複数なら振る舞いで命名 (`AlwaysCharges` / `AlwaysDeclines`)。
  - 対象型が複数なら型を含める (`StubService` / `StubStoredValue`)。
  - Bazel を使うなら `go_library` を `testonly` にする。
- `Local variables in tests`: テスト内でテストダブルを入れる変数は本番型と区別できる名前にする (`spyCC`。`cc` だけにしない)。
- `Shadowing`: `:=` が新しい変数を作る場面 (新しいスコープ) と、既存変数を上書きする場面 (stomping) を区別する。
  `if` ブロック内の `ctx, cancel := ...` は新しい変数を作るので、ブロックの外の `ctx` が更新されないバグになる。代入したいなら `var cancel func()` を宣言して `=` を使う。
  標準パッケージと同名の変数は、ごく小さなスコープを除いて避ける (`url` で `net/url` が使えなくなる)。
- `Util packages`: `util` / `helper` / `common` のような中身を表さない名前は避ける。呼び出し側の見え方 (`spannertest.NewDatabaseFromFile`) で名前を決める。

## Package size / Imports

- `Package size`: 利用者が両方 import しないと使えない型は同じパッケージにまとめる。概念が別なら小さく分ける。
  ファイルは数千行にも極小にもしない。「1 型 1 ファイル」の慣習はない。
- `Protocol Buffer Messages and Stubs`: 生成された proto の import に別名を付けるなら、生成 rule に応じて `pb` (`go_proto_library`) / `grpc` (`go_grpc_library`) の接尾辞を使う。
  短すぎる名前 (`xpb`, `pb`) は新規コードで避け、略さず説明的に付ける。既存の短い名前は直さなくてよいが手本にしない。
- `Import ordering`: 並び順は Decisions の `Import grouping` を見る。

## Error handling

- `Error structure`: 呼び出し側が区別したいなら、エラーに構造を持たせる (sentinel 値、型、フィールド)。
  エラー文字列の一致や正規表現で判別しない。未ラップの sentinel は `==` で足りる。ラップされうる契約なら `errors.Is` で比較する。
- `Adding information to errors`: 下位エラーが既に持つ情報 (`os.Open` のパス) を重ねない。
  情報を足さない注釈 (`failed: %v`) は付けず、そのまま返す。
  「failed to」「unable to」のような stop word を避け、失敗した動作を書く (`load certificate: %v`)。
  1 関数で複数の動作をするなら、どれが失敗したか分かるように書き分ける。
- `%v` と `%w` の選択 (同節): 単なる注釈、ログ、RPC・IPC・ストレージなどシステム境界での新しいエラーの生成は `%v`。
  呼び出し側に `errors.Is` / `errors.As` させたいなら `%w`。アプリ内部の private helper では検査可能性を保つ用途が主で、公開 API では文書化・テストして契約にする場合に使う。
  境界では、内部エラーを利用者が判定する契約 (文書化・テスト済み) でなければ、生のエラーを `%w` で流さず、多くの場合は標準化されたエラー空間 (gRPC の status code など) へ変換するほうがよい。境界・利用者・公開契約に応じて判断する。
- `Placement of %w in errors`: 原則は末尾 (`"...: %w"`)。エラー文字列の並びがチェーンの新旧順と一致する。
  例外は `Sentinel error placement` で、失敗の大分類を表す sentinel は先頭 (`"%w: invalid header"`) に置き、種別を最初に見せる。
- `Logging errors`: エラーを返すなら、通常は自分ではログに出さず呼び出し側に任せる (ログの重複を避ける)。
  PII に注意する。`log.Error` は flush を伴い高コストなので、対処可能なものに絞る。
  `Custom verbosity levels`: 高コストな引数は `if log.V(2) { ... }` で囲む。`log.V(2).Infof("%v", sql.Explain())` は無効でも `Explain` を評価する。
- `Program initialization`: 起動時の設定・フラグのエラーは `main` まで返し、直し方を示して `log.Exit` する。`log.Fatal` は原則使わない。
- `Program checks and panics` / `When to panic`: ライブラリは通常、プログラムを止めずに error を返す。不変条件の違反で内部状態が回復不能になったときに限り、Google のコードベースでは `log.Fatal` が最も確実とされる (panic は defer が絡み不確実)。
  panic の recover でクラッシュを避けようとしない。パッケージ内部の実装詳細として panic と recover を対にする場合は、
  panic をパッケージ境界の外に出さず、自前の型だけ recover して error に変換する。

## Documentation

- `Conventions`: 全パラメータを列挙しない。間違えやすい・自明でないものだけ、理由とともに書く。
- `Contexts`: キャンセルで中断し `ctx.Err()` を返すのは自明なので書かない。違う挙動のときだけ書く。
- `Concurrency`: 利用者は、読み取りは安全で、変更は安全でないと想定する。想定と違う場合 (LRU の `Lookup` が内部を更新する等)、
  API が同期を提供する場合、利用者実装の interface に並行性の要件がある場合に書く。
- `Cleanup`: 呼び出し側が行う後始末 (`Stop`、`resp.Body.Close`) を書く。
- `Errors`: 重要な sentinel やエラー型を書く。ポインタかどうかも明記する (`*PathError`)。
  パッケージ全体に共通する規則はパッケージコメントに書く。
- `Preview` / `Godoc formatting`: pkgsite で表示を確認する。段落は空行、コードは 2 スペース字下げ。コード例は Example 関数にするほうが適切なことが多い。
- `Signal boosting`: `err == nil` のように見落としやすい条件は、コメント (`// if NO error`) で目立たせる。

## Variable declarations

- `Initialization`: 非ゼロ値の初期化は `var i = 42` ではなく `i := 42`。
- `Declaring variables with zero values`: 後で使う空の値は `var coords Point` のようにゼロ値宣言。
  `sync.Mutex` のようにコピーしてはならないフィールドを含む値を共有・返却するときはポインタで受け渡し、メソッドはポインタレシーバ (ローカル変数なら値でも可)。protobuf は `new(pb.Bar)` / `&pb.Bar{}`。
  map は書き込み前に初期化が必要 (読み取りはゼロ値で可)。
- `Composite literals`: 要素が分かっているときはリテラル。ゼロ値へのポインタは `new` でもリテラルでもよい。
- `Size hints`: 事前確保は計測と組み合わせたときに意味がある。最終サイズが分かっているなら事前確保してよいが、読みやすさの要件ではなく、小さなケースでは見合わないこともある。迷ったらゼロ値かリテラルにする。
- `Channel direction`: 可能な限り `<-chan` / `chan<-` で方向を指定する。

## Function argument lists

- `Function argument lists`: 引数を増やしすぎない。設定が多いなら関数を分割するか、option struct か variadic options を使う。
  主に exported API の話で、非公開には過剰なことがある。
- `Option structure`: 最後の引数に struct を渡す。呼び出しが自己説明的でフィールドを省ける。`context.Context` は含めない。
  すべての呼び出し元が何かを指定する、多くの呼び出し元が多数指定する、複数関数で共有する場合に向く。
- `Variadic options`: `func(*options)` を返す関数群。ほとんどの呼び出し元が指定しない、数が多い、失敗しうる、独自拡張させたい場合に向く。
  追加コードが多いので、利点が上回るときだけ使う。
  ブール設定は `FailFast(enable bool)` のように引数を取る (`EnableFailFast()` にしない)。競合する非累積 option は最後に渡したものが勝つ。累積 option は順序どおり加算・結合する。

## Complex command-line interfaces

- `Complex command-line interfaces`: サブコマンド付き CLI は、他に事情がなければ `subcommands` が最も単純。
  cobra は `cmd.Context()` を使い、独自の `context.Background` を作らない。
  ライブラリとしても使えるコードは、CLI と分離して CLI をクライアントの 1 つにする。

## Tests

- `Leave testing to the Test function`: セットアップ・後始末の test helper と、正しさを検査して失敗させる assertion helper を区別する。
  assertion helper は Go では慣用的でない。共通の検査は Test 内にインライン化する、table-driven にする、
  または `testing.T` を取らず `error` を返す関数にして、失敗の判断と文面は Test 側に置く。`cmp.Option` の提供も有効。
- `Designing extensible validation APIs`: 利用者が自分の実装を検証できる受け入れテスト用 API (例: `fstest.TestFS`) の作り方。
  パッケージは慣例どおり `test` を足した名前にする。
- `Use real transports`: HTTP/RPC の結合テストでは本物のクライアントをテスト用サーバに繋ぐ。クライアントを手で模倣しない。
- `t.Error vs. t.Fatal`: 原則は続行する。続行できないセットアップ失敗には `t.Fatal`。
  table の 1 件だけ失敗する場合、`t.Run` を使わないなら `t.Error` + `continue`、サブテスト内なら `t.Fatal`。
- `Error handling in test helpers`: セットアップ・後始末 helper は、前提条件が失敗して続行不能なとき `t.Fatalf` を優先し、何が起きたかを文面に含める。`t.Error` / `t.Fatal` 系で失敗を報告する helper は `t.Helper()` を呼ぶ (失敗しうる処理がなければ不要)。後始末は必要に応じて `t.Cleanup` を使える。
- `Don't call t.Fatal from separate goroutines`: `t.Fatal` / `FailNow` はテスト関数の goroutine でだけ呼ぶ。
  別 goroutine では `t.Error` して return する。`t.Parallel` を付けても安全にならない。
- `Use field names in struct literals`: table-driven のケースはフィールド名を付ける (長い、同型が隣接、ゼロ値を省く場合)。
- `Keep setup code scoped to specific tests`: 重いセットアップは `init` や package 変数に置かず、必要なテストから明示的に呼ぶ。
  `When to use a custom TestMain entrypoint`: 全テストが後始末を要する共通のセットアップを必要とする場合だけ使う。最初の選択肢にしない。
  `Amortizing common test setup`: 高コスト、一部のテストのみ、後始末不要なら `sync.Once`。

## String concatenation

- `String concatenation`: 少数なら `+`、書式があるなら `fmt.Sprintf`、`io.Writer` に出すなら `fmt.Fprintf`、
  少しずつ組み立てるなら `strings.Builder`、複数行の定数はバッククォート。

## Global state

- `Global state`: ライブラリはグローバル状態に頼る API を強いない。インスタンスを作らせ、依存は引数やフィールドで明示的に渡す。
- `Major forms of package state APIs`: トップレベル変数 (exported かを問わない)、グローバルな service locator、コールバックの registry、
  シングルトンのクライアントが問題の典型。
- `Litmus tests`: 独立した機能が状態で干渉する、テスト間で干渉する、テスト用に差し替えたくなる、順序要件がある場合は危険。
  論理的に定数、観測できる挙動がステートレス (キャッシュ)、外部に漏れない、予測可能性が不要な場合は安全でありうる。
- `Providing a default instance`: 利便のためのグローバル API は、分離したインスタンスも作れること、
  薄いプロキシであること、バイナリ側で使いライブラリでは使わないこと (ライブラリが依存の引き渡しへ移行するリファクタ中の場合は例外)、不変条件の文書化とリセット手段があることを満たす。

## Interfaces

- `Avoid unnecessary interfaces`: 必要が生じる前に interface を作らない。生成済みの RPC interface を再ラップしない。
  テスト専用のダブルを、それを使う API 側から export しない。ダブルが要るなら専用パッケージ (`spannertest` 型) に分ける。
  作ってよいのは複数実装、パッケージ循環の解消、巨大な API の一部だけを使う場合。
- `Interface ownership and visibility`: 不要な interface を export しない。interface は原則、使う側 (consumer) が必要なメソッドだけで定義する。
  プロトコル自体が成果物 (`io.Writer`)、重複の抑制、循環の解消では提供側が持ってよい。
- `Designing effective interfaces`: 小さく保つ。複雑さに見合う文書を付ける。引数は interface、戻り値は具体型 (accept interfaces, return concrete types)。
  戻り値を interface にするのは、公開する API を絞る (`error`)、実行時に実装が変わる、循環依存を避ける場合。理由なく隠さない。

## 使い方の目安

1. 書く前後に、該当する節の見出しを `references/best-practices.md` で開き、原文の例と条件を確かめる。
2. 指摘するときは節名を引用する。ルールの適用条件 (例: option struct を選ぶ場面) も一緒に確認する。
3. Google 固有の前提 (Bazel、`log.Fatal`、内部 `log` パッケージ、Stubby) は、自分の環境に当てはまるか検査してから持ち込む。

## 出典とライセンス

- 出典: Google Go Style Best Practices
  (https://google.github.io/styleguide/go/best-practices、
  https://github.com/google/styleguide の `go/best-practices.md`、commit 8bdadbb0732b387aaa26f553dd9033484d1a2071、2026-11-19 取得)。
- ライセンス: CC-BY 3.0。全文は `references/LICENSE`。
- この SKILL.md は原文の独立した日本語要約であり、翻訳ではない。原文の複製は `references/best-practices.md` のみ。
- 構成は https://github.com/metalagman/agent-skills/tree/master/go-google-best-practices を参考にした (翻訳・転載ではない)。
