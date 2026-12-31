---
name: typescript-best-practices
description: >
  不正な状態を型で書けなくする TypeScript の型設計の規則集 (pstack 由来)。discriminated union、branded types、
  constructive modeling、最も単純な全域型、narrowing の優先順、網羅性チェック、境界での parse、object args を扱う。
  .ts / .tsx の型設計・関数シグネチャ・レビューで使う。
  Triggers: '型設計', 'illegal states', 'branded type', 'discriminated union', 'as キャスト', '型ガード',
  'NonEmpty', 'TypeScript best practices', 'pstack typescript'.
  Do NOT use for: tsconfig・lint・レイヤー構成 (rules/typescript.md が扱う)、strict 化や TS のバージョン更新の手順
  (microsoft の typescript plugin)、React の性能 (use react-best-practices)。
origin: external
---

# TypeScript Best Practices (pstack)

コンパイラに、ありえない状態、意味の違うプリミティブの取り違え、扱い漏れの variant を拒ませる。
規則のコード例 (Don't / Do) は `references/patterns.md` にある。Real tests と Structured telemetry には例がない。

## 既存ルールとの関係

`~/.claude/rules/typescript.md` の規則がこの skill より優先する。`any` 禁止、inline の lint 抑制の禁止、tsconfig、エラーの返し方とレイヤー構成、新規プロジェクトの既定スタックはそちらに従う。
食い違う点は rules に従う。rules は branded types を取り違えが実際に起こり得る値に限り、エラーの返し方 (`throw` か `Result`) とレイヤー構成をリポジトリの既存に合わせる。`references/patterns.md` の parse の例は例外を投げるが、レイヤー構成を採るリポジトリでは throw は ACL 境界 (adapter / infra) に限り、domain と usecase は `Result` を返す。
リポジトリに既存の規約があればそれに合わせる。discriminant の名前 (`kind` / `type` / `tag` など) もリポジトリの既存に揃え、1 つに決める。

## 原則

### 型で不正な状態を表せなくする
- 意味の違うプリミティブには別の型を与える。同じ `string` でも、引数の意味が違えば brand を付ける。検証は生成時の 1 回だけ。
- 外部のデータは parse するまで型がない。JSON、RPC の payload、CLI 引数、設定、環境変数、DB の行は、境界の parse 関数で型付きのモデルに変える。
- schema ファイルが形を決めているなら、型はそこから導出する。同じ形を手で書き直さない。

### 境界に検証を集める
- 検証、型の narrowing、エラー処理は、データがシステムの境界 (CLI 引数、設定ファイル、外部 API、ネットワーク) を越える場所で行う。内側では型を信頼し、同じ入力への検証や null チェックを重ねない。decode や正規化のあとも前提が成り立っているかの確認は、`~/.claude/rules/common/security.md` に従って別に行う。
- 生データは境界でドメインの型に parse し、通信やフレームワークの型を公開面に出さない。
- 業務ロジックはフレームワークに依存しない純粋関数に置き、それを呼ぶ外側は薄くする。
- 判断の問いは 2 つ。「このデータはいま境界を越えているか」。越えていなければ、その検証は余分。「これは外側から呼ぶだけの純粋関数にできるか」。できるなら切り出す。

## 規則

### 型の形を決める
- Discriminated unions: variant はリテラルの discriminant で区別する。真偽値と optional フィールドの寄せ集めで状態を表さない。矛盾した組み合わせが書けてしまう。
- Branded types: `string & { readonly __brand: "AgentId" }` の形で brand を付ける。独自の書き方を作らない。brand は検証する型ガード (`input is AgentId`) から得る。`as` で付けない。
- Constructive modeling: 不正な値を組み立てられない形を選ぶ。空でない配列は `[T, ...T[]]`、偶数個は `[T, T][]`、期間は `end` ではなく `start` と `duration`。実行時のチェックで補ったり、表現できない refinement type を望んだりしない。
- Simplest total type: 配列に対するすべての操作が全域 (どの入力でも値を返す) なら `T[]` のままにする。`!`、キャスト、「起きないはず」の throw が要る箇所に限って `NonEmpty<T>` に強める。戻り値を `T | undefined` に弱めるのも全域にする手段の 1 つ。
- Schema-derived types: 新しい interface を書く前に、`Pick` / `Omit` / `Parameters` / `ReturnType` / `Awaited` / `typeof` で既存の型から導けないかを見る。`.proto`、OpenAPI、GraphQL、migration が形を持っているなら、生成された型から導く。

### 外部データを扱う
- `unknown` over `any`: 外部のデータは `unknown` で受ける。
- Schemas before guards: プロパティを 1 つずつ調べる型ガードを手書きする前に、リポジトリが使っている runtime schema ライブラリを探し、型は `z.infer` などで schema から導く。schema、重複した interface、ガードの 3 つを別々に保守しない。ガード 1 つのために schema ライブラリを新しく入れない。
- Boundary validation: データが入ってくる場所で、名前の付いたドメインの型に parse する。`Record<string, unknown>` のような曖昧な型はその parse より内側に持ち込まない。wire format は未知のフィールドを無視して parse し、古いクライアントを壊さない。永続化した JSON にはバージョンを付け、parse を try/catch で囲む。

### 型を絞る
- No `as` casts: `as` を書くたびに、実行時に落ちうる箇所が 1 つ増える。検証を通した後にだけ使う。既存の `as` を外すときは、推論できない理由を特定する。discriminant がないなら足す。元の型が広すぎるなら狭める。境界で型がないなら、形を持つ schema で parse する。どうしても型で書けないときだけ branded type か `satisfies` を使う。
- Narrowing hierarchy: discriminant による switch / if、`in` 演算子、`typeof` / `instanceof`、自前の型ガード、`as` の順に選ぶ。前のものほどよい。
- Type guards: ガードは型の述語で主張したとおりに検証する。主張どおりに検証しないガードは `as` より悪い。名前が安全そうに見えるぶん、バグに気づきにくい。名前は `isX` か `hasX` にする。
- Exhaustiveness: switch の default で `const _exhaustive: never = x;` と書き、variant を足したときにコンパイルエラーにする。値を返す switch ではそれを return し、文の switch では `void _exhaustive;` にする。
- `satisfies` over `as`: 型に合うことを確かめつつ、リテラル型を広げない。

### 関数・テスト・ログ
- Object args: 位置引数でなくオブジェクトで渡し、引数の順番に依存しない形にする。位置引数だと、同じ型の 2 つを入れ替えてもコンパイルが通ってしまう。毎フレームの描画、tokenizer、parser などのホットパスでは、割り当てのコストがあるので使わない。
- Real tests: 実際に動かせるものはモックしない。フレームワークの本物のテスト基盤を、リークや破棄のチェック付きで使う。UI は動いているビルドで確かめる。モックするのはローカルで動かせないものだけ。テスト一般の方針は `~/.claude/rules/common/testing.md` に従う。
- Structured telemetry: ID から原因を追えるだけの文脈を持たせ、構造化ロガーで出す。出荷するコードに `console.log` を残さない。

## 出典とライセンス

- 元の skill: pstack (Lauren Tan) の `typescript-best-practices` と、それが前提にする principle skill の `principle-type-system-discipline` と `principle-boundary-discipline`。取得元は https://github.com/cursor/plugins/tree/main/harness/pstack/claude-code/skills (commit `eb55343ae3a4756eb49fee9367d1e870992414b4`, 2026-12-01 取得)。
- ライセンス: MIT (Copyright (c) 2026 Lauren Tan)。リポジトリのルートに LICENSE はないが、`harness/pstack/claude-code/LICENSE` にある。全文は `references/LICENSE`。
- `references/patterns.md` は上流の同名ファイルの複製。文中の「type-system-discipline / boundary-discipline principle skill」は、この SKILL.md の「原則」の節にあたる。
- この SKILL.md は上記の 3 つの skill を読んで 1 本にまとめた日本語の文章で、逐語訳ではない。
