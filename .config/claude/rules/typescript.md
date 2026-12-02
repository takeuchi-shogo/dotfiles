---
paths:
  - "**/*.ts"
  - "**/*.tsx"
---
# TypeScript Rules

Effective TypeScript (2nd Ed.)・TypeScript 公式ドキュメントに基づく。
ここにはどのリポジトリでも成り立つ核だけを置く。詳しい判断は skill を使う。

| 知りたいこと | skill |
|---|---|
| 型設計（discriminated union、branded types、narrowing、網羅性チェック、境界での parse） | `typescript-best-practices` |
| React / Next.js の性能 | `react-best-practices` |

型のテクニック、エラーの返し方、レイヤー構成は、リポジトリの既存の規約と linter 設定に合わせ、その場所で使われていないものを持ち込まない。`any` と lint 抑制の禁止、外部入力の境界での parse は、既存のコードがそうなっていなくても守る。

## `any` と lint 抑制

- `any` と `as any` は使わない。`unknown` で受けて型ガードで絞り込む。より精密な代替は `object`, `Record<string, unknown>`, `unknown[]`（ET Item 44）
- lint / 型エラーを inline の `eslint-disable` / `@ts-ignore` / `@ts-expect-error` で黙らせない — 根本を直す。エージェントはエラーを消す最短経路を選ぶので、禁止しないと型が守る範囲が静かに減る
- エージェントが inline で書いてよい唯一の例外は、型テストで型エラーの発生自体を検証する `@ts-expect-error`。設定ファイルでは代替できないので inline のまま残す
- それ以外で恒久的に残す例外は **lint 設定ファイル側に 1 エントリ 1 理由で置く**。理由が消えたらエントリも消す（inline コメントは半年後に「これはまだ必要か」を判断できない）。ただし設定ファイルは `protect-linter-config` の保護対象で **エージェントは編集できない** — 追加は人間が承認し、対象ルール 1 件・対象パス最小に限って手作業で入れる
- この経路でも、エラーを消すために閾値やルールを緩めるのは禁止（ADR-0004「Fix code, not rules」）。設定に置けるのは「意図的な例外」であって、規約の緩和ではない
- `as` は型ナローイングで書けないときだけ使い、型安全なシグネチャの関数の中に閉じ込める（ET Item 45）

## 型は単純に保つ

- 推論に任せ、コンパイラが推論できる型注釈は書かない。公開 API の関数の戻り値だけ明示する（ET Item 18）
- 型パラメータは、引数どうしや引数と戻り値を関係づけるときだけ使う。戻り値にしか現れない `T` は `unknown` を返す形にする（ET Item 51）
- null は型の内側に散らさず、外側に 1 つ置く（`User | null`。各フィールドを `string | null` にしない）（ET Item 33）
- 関数の入力は広い型（`readonly T[]`, `Iterable<T>`）で受け、出力は具体的な型で返す（ET Item 30）
- optional プロパティが増えて組み合わせが読めなくなったら、discriminated union に分ける（ET Item 37）
- 型が実態と食い違うくらいなら、精度を落として正確な型にする。嘘をつく型は `any` より有害（ET Item 40）
- 既存の型から `Pick` / `Omit` / `Partial` / `z.infer` で導けるなら、同じ形を書き直さない
- Branded Types は、取り違えが実際に起こり得る値（複数種類の ID を並べて受け渡す関数など）に限って使う。プリミティブで足りる場所には付けない
- `??` を使う（`||` は `0`, `""`, `false` を除外する）。型のみの import は `import type` にする
- 公開 API の TSDoc には型に書けないことだけを書く（ET Item 31）

## 外部入力とエラー

- 外部入力（API レスポンス、フォーム、環境変数）は境界で 1 回 parse する。リポジトリが schema ライブラリ（Zod など）を使っていればそれを使い、型は schema から導く
- エラーの返し方（`throw` か `Result<T, E>` か）はリポジトリの既存に合わせる。決まりがない小さなコードでは `throw` し、対処できる場所で catch する

## レイヤー構成（採っているリポジトリだけ）

domain / usecase / adapter / infra のレイヤーと `Result<T, E>` は、リポジトリが既に採っているときに従う。スクリプト、小さなツール、採っていないリポジトリには持ち込まない。

採っているリポジトリでは、外部パッケージ・I/O・動的 import を adapter / infra に閉じ込め、domain / usecase は `Result<T, E>` を返す。境界は `eslint-plugin-boundaries` で強制する（`Static-checkable rules は mechanism に寄せる`）。下の表は、その設定とレビューで使う基準。

| レイヤー | throw | class | 動的 import | 外部 SDK 直接呼び出し |
|---------|-------|-------|-------------|----------------------|
| domain | × | × | × | × |
| usecase | × | × | × | × |
| adapter | △ (再 throw のみ) | △ | △ | ◯ |
| infra | ◯ (ACL 境界) | ◯ | ◯ | ◯ |

## tsconfig

TypeScript 6.0 で `strict` / `module: esnext` / `target: es2025` / `moduleResolution: bundler` / `esModuleInterop` がデフォルトになった。**6.0 未満のプロジェクトでは `strict: true` を明示すること** (5.x では依然 off)。6.0 以降で明示が要るのは以下:

```jsonc
// TS 6.0 以降を前提。6.0 未満では "strict": true も足すこと
{
  "compilerOptions": {
    "noUncheckedIndexedAccess": true,    // インデックスアクセスに undefined を含める
    "exactOptionalPropertyTypes": true,   // optional と undefined を区別
    "verbatimModuleSyntax": true,         // import type の強制
    "isolatedModules": true,             // バンドラー互換性
    "noUnusedLocals": true,
    "noUnusedParameters": true
  }
}
```

6.0 の移行で踏みやすいのは `types` の空配列デフォルト・`rootDir` が tsconfig ディレクトリ基準になったこと・side-effect import の厳格化 (`noUncheckedSideEffectImports`)。`ignoreDeprecations` での抑止は 7.0 で効かないので、警告は潰して上げる。機械的な変換は `npx @andrewbranch/ts5to6` → `tsc --noEmit`。

## TypeScript 7.0 (Go native) の採用判断

2026-07-08 GA。`typescript` パッケージの `tsc` 実体が Go 移植版に差し替わり、型チェックが 8〜12x 速くなる (VS Code のコードベースで 125.7s → 10.6s)。`tsgo` の名前は nightly チャンネル専用になった。

- **上げてよい**: 型チェックとビルドが `tsc` + bundler で完結するアプリ / ライブラリ
- **待つ**: 7.0 は public compiler API を持たない。Vue / Svelte / Astro / MDX / Angular テンプレートなど compiler API に依存するツールチェーンは 7.1 以降を待つ
- 6.0 で deprecation を実際に解消してあれば 7.0 はそのまま通る (抑止しただけだと通らない)

## 新規プロジェクトの既定スタック

既存プロジェクトではそのプロジェクトのスタックに従う。新規で指定がないときだけ以下を使う。

| カテゴリ | 既定 | 理由 |
|---------|------|------|
| runtime | Node.js LTS | Bun ネイティブのプロジェクトでなければ LTS |
| パッケージマネージャ | pnpm | workspace で有利 |
| test runner | vitest | bun test は coverage が experimental で threshold を強制できず、CI で「カバレッジが落ちた」を機械判定できない。Bun ネイティブの greenfield なら bun test を検討してよい |
| linter | eslint | Biome は plugin の自由度が低く、ad-hoc rule を書けない |

`@types/*` と TypeScript 本体は `devDependencies` に置く（ET Item 65）。型のリグレッションを防ぎたい公開型には `expectTypeOf`（vitest）で型テストを書く（ET Item 55）。
