---
status: reference
last_reviewed: 2026-05-24
source_url: https://google.github.io/eng-practices/review/developer/small-cls.html
source_repo: https://github.com/google/eng-practices/blob/master/review/developer/small-cls.md
---

# PR Splitting Patterns

Google eng-practices `small-cls.md` ([Web](https://google.github.io/eng-practices/review/developer/small-cls.html) / [Repo](https://github.com/google/eng-practices/blob/master/review/developer/small-cls.md)) 由来の 5 つの CL 分割パターン。
300 行を超える CL は本ドキュメントを参照して分割する。

## 1. Five Patterns

| Pattern | 説明 | 使い所 |
|---------|------|--------|
| **stacking** | 依存 CL を直列に積み、先行 CL が merge されるまで次を作成 | 段階的な API 拡張、依存順がある refactoring |
| **by-files** | 1 CL = 1 ファイルグループ | refactoring file A + feature file B が分離可能なとき |
| **horizontal** | 1 CL = 1 layer (DB schema のみ、API のみ、UI のみ)。共有 stub / interface で layer 間を切り離す | DB migration を先行させたい、layer ごとに reviewer が異なる |
| **vertical** | 全 layer (DB/API/UI) を貫いて 1 機能を実装する full-stack な slice | 機能フラグ付きの段階的リリース、独立した機能の並列実装 |
| **grid** | 機能 × layer の格子を 1 セルずつ CL 化 | 大規模機能 (例: 認証システム全面刷新) |

### 具体例

**stacking**:
- CL-1: `pkg/user/repository.go` に `FindByEmail()` 追加 (依存なし)
- CL-2: CL-1 マージ後、`pkg/auth/service.go` で `FindByEmail()` を利用した SSO ハンドラ追加
- CL-3: CL-2 マージ後、`api/handlers/login.go` で SSO エンドポイント有効化

**by-files**:
- CL-A: `pkg/billing/calculator.go` の純粋な refactoring (関数抽出のみ、振る舞い不変)
- CL-B: `pkg/billing/discount.go` に新規割引ロジック追加 (CL-A と独立)

**horizontal**:
- CL-1: DB schema のみ (`db/migrations/001_add_tags.sql`)
- CL-2: API layer のみ (`pkg/tags/service.go` + handler)
- CL-3: UI layer のみ (`web/components/TagInput.tsx`)

**vertical**:
- 1 CL で `db/migrations/001_add_tags.sql` + `pkg/tags/service.go` + `web/components/TagInput.tsx` を一括追加 (機能フラグ off で merge)

**grid**:
- 認証システム刷新の場合: (Login × DB) → (Login × API) → (Login × UI) → (Signup × DB) → … と 1 セルずつ

## 2. 適用基準

| 状況 | 推奨 pattern |
|------|------------|
| 300 行以上の diff | splitting 検討必須 |
| refactoring + feature 混在 | **by-files** または separate CL 強制 (`agents/code-reviewer.md` Section E refactor-mixing-block) |
| 複数の独立 subsystem 変更 | **vertical** または **grid** |
| 依存関係が直列 | **stacking** |
| 機能フラグで段階的有効化したい | **vertical** |

### horizontal vs vertical の選択基準

**horizontal（layer 軸で分割）を選ぶとき**:
- layer ごとに reviewer が異なる（DB は DBA、UI は フロントエンド等）
- 特定 layer（DB migration 等）を先行デプロイする必要がある
- 共有 proto/stub/interface でlayer 間を抽象化して独立して進めたい
- 1 つの layer（DB schema 等）が後続 CL の前提になる

**vertical（feature 軸で分割）を選ぶとき**:
- 機能が互いに独立しており、並列で実装できる（multiplication と division を別々に）
- 一部の機能を先にリリースしたい
- 機能単位でロールバック可能にしたい

**grid（両軸）を選ぶとき**:
- 機能も layer も両方多い大規模実装（認証システム全面刷新等）
- horizontal と vertical 両方の理由が同時に成立するとき

## 3. Anti-Patterns

- **「後でまとめて PR」**: no-cleanup-later 原則違反 (`references/review-checklists/cross-cutting.md` CC-4 + `agents/code-reviewer.md` Section A)
- **refactoring と bugfix の混在**: review cost 増大、bugfix の意図が refactoring に埋もれる
- **Large CL exception 乱用**: emergency 定義外への適用は禁止 (`references/emergency-definition.md`)
- **「依存があるから 1 CL でやる」**: stacking pattern で分割可能なケースが大半

## 4. 未完成の変更を trunk に入れる

PR を小さく切ると、機能が完成する前の部品を master に入れる場面が出てくる。そのとき PR を開いたまま積み上げたり 1 本にまとめたりせず、「merge 済みだが、まだ効いていない」状態で入れる。Trunk Based Development の Feature flags と Branch by Abstraction を dotfiles に当てはめると、次の 2 つになる。

| 手法 | dotfiles での形 | 有効にする PR |
|------|----------------|--------------|
| **dark launch** | hook script を置くが `settings.json` の `hooks` に登録しない。script を置くが Taskfile から呼ばない | 登録・呼び出しの数行だけを足す PR |
| **branch by abstraction** | 呼び出し側が見る入口 (`settings.json` の hook コマンド、Taskfile の task 名) を変えずに、裏の実装を新旧で差し替える。例: Python hook を `tools/claude-hooks` (Rust) へ移した移行 | 入口の向き先を新実装へ切り替える PR。旧実装の削除は次の PR に分ける |

守ること:

- **置くのは完成して単体で検証済みのコードに限る**。動かない骨組みや NO-OP を「あとで中身を入れる」つもりで入れない (グローバル CLAUDE.md の NO-OP 禁止)
- **有効にする PR を最初の PR の本文に予告する**。未登録のまま忘れられた script は、`tool-scope-enforcer.py` のように配線されないまま削除されることになる (`docs/decommission-log.md`)。30 日以上有効にならなければ `references/harness-stability.md` の評価対象にする
- **新旧を同時に動かす期間を作らない**。切り替え PR で旧実装の登録を外す。Rust 移行では stagnation 検出が Python と Rust で二重に走り、PR #74 で一本化した

## 5. Large CL Exception

300 行を超える CL は原則禁止だが、`references/emergency-definition.md` で定義される emergency に該当する場合のみ Large CL が許容される。

emergency 該当時の必須記載事項:
- emergency 種別 (本番障害 / リリースブロッカー / harness 破損)
- 影響範囲
- follow-up CL 計画

## 6. 参照

- `skills/github-pr/SKILL.md` — PR ライフサイクル全体
- `skills/github-pr/self-review.md` — セルフレビュー時の threshold チェック
- `references/emergency-definition.md` — Large CL exception の判定基準
- `agents/code-reviewer.md` — Section E: Refactor-Mixing Block
