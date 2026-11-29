# Codex CLI 委譲ルール

Codex CLI は設計判断、深い推論、複雑なデバッグを担当する。以下の場面で Codex への委譲を検討せよ。

## 上位ルール: codex:rescue は使わない

**`Skill(codex:rescue)` および `Agent(codex:codex-rescue)` は両方失敗事例あり、使用禁止**。Permission Storm (15-30 prompts/call) + Silent Stall (Considering citation strategy reasoning loop) + 6-hop chain (観察不能) + orphan job 蓄積 (retention 機構なし) のため。

正規パス (優先順):

1. **対話ラリー / セカンドオピニオン / ブラッシュアップ系**: cmux Worker — `scripts/runtime/launch-worker.sh --model codex --task "..."`
2. **単発投げ・読み取り専用**: `codex exec --skip-git-repo-check -m gpt-5.6-terra --sandbox read-only --config model_reasoning_effort="xhigh" "..." </dev/null 2>/dev/null`
3. **Spec/Plan 批評・コードレビュー**: 専用 subagent (`codex-plan-reviewer` / `codex-reviewer`) — これらは codex CLI を内部で直接 spawn する設計で codex:rescue 経路と異なる
4. **セキュリティ深掘り**: `codex exec --skip-git-repo-check -m gpt-5.6-terra --sandbox read-only --config model_reasoning_effort="xhigh" "..." </dev/null`

> **Bash ツールから `codex exec` を呼ぶときは必ず `</dev/null` を付ける**: codex-cli 0.172.0 の `codex exec` は、プロンプトを引数で渡しても stdin がパイプなら stdin を読んで `<stdin>` ブロックとして足す。Bash ツールの stdin は閉じないソケットなので、EOF を待って API を一度も呼ばずに止まる（CPU 0%、`~/.codex/logs_2.sqlite` に記録なし）。実測 (2026-11-27): stdin を引き継ぐと 40 秒で timeout、`</dev/null` 付きは 4 秒で応答。下の例もすべてこの前提で読む。

> **cmux 不在環境 (CI / SSH 単独) の fallback**: `launch-worker.sh` は cmux が無いと exit 1 する。CI/SSH 環境では正規パス 1 を使わず、正規パス 2 (`codex exec` 直接呼び出し) に切り替える。具体例:
> ```bash
> codex exec --skip-git-repo-check -m gpt-5.6-terra --sandbox read-only \
>   --config model_reasoning_effort="xhigh" "<prompt>" </dev/null 2>/dev/null
> ```
> docs/policy script の推奨メッセージが launch-worker.sh のみを示している場合は読み手が判断する責任。
> **codex-reviewer subagent と codex:codex-rescue subagent の差**: codex-reviewer は codex CLI を内部で短時間 spawn する確定的 wrapper (input/output ともに structured)、codex:codex-rescue は `--background` で codex を長時間 detach し reasoning loop で stall するインタラクティブ経路。両者は「subagent → codex」という共通点はあるが、ライフサイクル管理と observability が決定的に異なる。前者は安全、後者は廃止。
> **launch-worker.sh の sandbox**: codex case は default sandbox (read-only ではない)。read-only 保証が必要なら正規パス 2 を使う。

詳細は memory `feedback_codex_casual_use.md` を参照。

## 委譲すべきケース

- **Spec/Plan Gate（批評）**: Spec/Plan 作成後、実装前に Codex で批評する → `codex-plan-reviewer` エージェント。Spec の抜け漏れ・Plan の妥当性・潜在リスクを統合的にレビュー。M規模以上で必須
- **セキュリティ深掘り調査**: 潜在的脆弱性の根本原因分析、攻撃ベクトル評価、セキュリティアーキテクチャレビュー → `codex exec --sandbox read-only --config model_reasoning_effort="xhigh"`。`security-reviewer` エージェントの表面チェックを Codex の深い推論で補完する
- **設計判断**: アーキテクチャ選定、モジュール構造、API設計、技術選定
- **トレードオフ分析**: 「AとBどちらが良いか」という比較・評価
- **複雑なデバッグ**: 通常の debugger エージェントで原因特定が困難な場合 → cmux Worker で Codex に深掘り依頼 (上記正規パス 1)
- **コードレビュー（セカンドオピニオン）**: S規模以上の変更で `codex-reviewer` エージェントを並列起動
- **Debate（マルチモデル議論）**: cmux Worker hub-and-spoke（`launch-worker.sh` ×N、`references/cmux-ecosystem.md`）で Gemini と並列に独立した視点を提供
- **リファクタリング計画**: 大規模な構造変更の計画策定

## 委譲方法

- **Spec/Plan 批評**: `codex-plan-reviewer` エージェント（read-only、CREATE 後 → Implement 前で起動）
- **セキュリティ分析**: `codex exec --skip-git-repo-check -m gpt-5.6-terra --sandbox read-only --config model_reasoning_effort="xhigh" "..." </dev/null`
- **分析・レビュー (対話ラリー)**: cmux Worker — `scripts/runtime/launch-worker.sh --model codex --task "..."`
- **コードレビュー**: `codex-reviewer` エージェント（read-only、他レビューアーと並列起動）
- **手動レビュー**: `/codex:review` または `/codex:adversarial-review` スキル（公式プラグイン）
- **直接呼び出し**: `codex exec --skip-git-repo-check -m gpt-5.6-terra --sandbox read-only "..." </dev/null 2>/dev/null`
- **レビュー/セキュリティは必ず xhigh**: `--config model_reasoning_effort="xhigh"` を明示する。`-p <profile>` は使わない（後述）

## Codex 深掘り分析の使い分け

| タイミング | エージェント | reasoning_effort | 目的 |
|---|---|---|---|
| Spec/Plan 作成後（M/L 規模） | `codex-plan-reviewer` | xhigh | Spec 批評 + Plan 批評 + リスク分析の統合レビュー |
| コード完成後（S 規模以上） | `codex-reviewer` | xhigh | 7項目検査（6項目 + Plan 整合性）|
| セキュリティ調査 | `codex exec --sandbox read-only --config model_reasoning_effort="xhigh"` | xhigh | 脆弱性の深掘り分析・攻撃ベクトル評価 |
| エラー発生時 | cmux Worker (`launch-worker.sh --model codex`) | high | 根本原因の深い分析。1-hop で観察可能 |

## 編集指示のベストプラクティス

Codex (GPT系) は `apply_patch` 形式に最適化されているが、`str_replace` の正確な再現は苦手な傾向がある（"The Harness Problem" ベンチマーク: patch failure rate が高い）。委譲時は以下を意識する:

- **行番号ベースの指示を優先**: 「L42-L55 を以下に置換」のように行範囲で指定する
- **古いコンテンツの正確な再現を求めない**: 変更箇所の特定にはファイルパス + 関数名 + 行番号を使う
- **大きな変更はファイル全体の書き換えを許容**: 400行以下のファイルでは全書き換えの方が精度が高い場合がある
- **空白・インデントの厳密な一致に依存しない**: コンテキストの意味的な一致で指示する

## トークン予算による実装委譲

実装の既定の委譲先は Sonnet subagent (グローバル CLAUDE.md「モデル役割の徹底」)。以下は、それに加えて Codex にトークンを分散したい場合の選択肢。

| 状況 | アクション |
|------|----------|
| セッション後半で大きな実装が残っている | `codex exec` で実装を委譲し、Claude はレビュー・統合に集中 |
| 並列セッションが 3+ 同時稼働中 | 新規の実装タスクを Codex に委譲してよい |
| Plan は完成、実装が機械的 | 下の「委譲方法」の形で Plan ファイルを `codex exec` に渡して実装を委譲 |
| **新規実装が100行超の見込み** | Codex への委譲を検討する（Claude の3-4倍のトークン消費を回避） |
| **テストコード生成が主タスク** | Codex が得意領域（Terminal-Bench 77.3%）。テスト生成は委譲優先 |

**コスト根拠**: 同一タスクで Claude は Codex の3〜4倍のトークンを消費する（Figmaプラグイン: 4.2倍、API統合: 3.6倍）。Rate Limit 制では実装オフロードの効果が特に大きい。

### 委譲方法

```bash
# Plan ファイルを渡して実装を委譲
codex exec --skip-git-repo-check -m gpt-5.6-terra \
  "Read tmp/plans/{plan}.md and implement all tasks. Follow the acceptance criteria exactly." </dev/null
```

Claude はプラン策定・レビュー・統合の上流/下流を担当し、Codex は中間の実装を担当する分業モデル。

## タスク性質別の委譲ガイダンス

> context-and-impact のタスク分類器の知見を応用。タスクの性質に応じて最適なモデルにルーティングする。

| タスク性質 | 推奨先 | 理由 |
|-----------|--------|------|
| fix / debug / root-cause | Codex | 深い推論が必要。reasoning effort: high〜xhigh |
| large-scope の読解・分析 | Gemini | 広いコンテキストが必要。1M ウィンドウ活用（実装は Sonnet、構造判断は Fable: CLAUDE.md） |
| review / security | Codex + Claude | 多角的検証。異種シグナルの組み合わせ |
| docs / config / small-edit | Claude 直接 | 委譲のオーバーヘッドが利益を上回る |

**既存ルーティングとの関係**: `claude-hooks` (Rust, `user-prompt`) のキーワードベースルーティングと競合しない。user-prompt routing は特定エージェントへの振り分け、このガイダンスはモデル選択の指針。両方を組み合わせて使う。

## Codex 実装失敗時のフォールバック

Codex に実装を委譲した場合、以下のルールで回復する:

| 失敗回数 | アクション |
|----------|-----------|
| 1回目 | エラー内容を補足情報として付与し、Codex に再実行を指示 |
| 2回目 | Claude が直接実装にフォールバック。Codex の出力を参考情報として活用 |

**根拠**: 記事調査により、Codex は実行ごとに結果が変わりうるため、1回の再試行は有効。ただし2回連続失敗は構造的な問題を示唆するため、Claude の会話型軌道修正能力で回復する方が効率的。

## Codex の Instruction Fragment 設計哲学

> 出典: wquguru/harness-books Book 2 Ch2 — Codex のソースコード分析に基づく

Codex は instruction を「自然語テキストの連結」ではなく「型・境界・ラップ規則を持つ構造化フラグメント」として扱う。

| 概念 | Codex の実装 | Claude Code との違い |
|------|-------------|---------------------|
| **Fragment** | `fragment.rs` で instruction に型・開始/終了境界・ラップ規則を定義 | CC は条件注入による動的な組み立て |
| **AGENTS.md** | スコープと優先度の継承関係を明示。`child_agents_md` で階層的 | CC の `CLAUDE.md` は「現場の掲示板」的 |
| **User Instructions** | `user_instructions.rs` で一覧と境界マーカー付きメッセージにシリアライズ | CC は system prompt に自然語として注入 |
| **ExecPolicy** | `execpolicy/src/lib.rs` で宣言的ツール実行ポリシー | CC は `bashPermissions.ts` で現場判定 |

### Codex に委譲する際の含意

- Codex は **明確な境界を持つ指示** に最適化されている。曖昧な自然語指示より、構造化された要件が精度を上げる
- `AGENTS.md` の階層的規則システムは、Codex がプロジェクト固有の制約を理解する主要な入口
- instruction が「識別可能な第一級オブジェクト」であるため、プロンプトに何が入っているかをデバッグしやすい

### レビューでは AGENTS.md 注入を切る

上の「主要な入口」は**委譲**の話であり、**レビュー**には当てはまらない。dotfiles ではレビュー対象がしばしば `AGENTS.md` / `CLAUDE.md` / `.config/claude/**` 自身なので、素の `codex exec` はレビュー対象ブランチが持つ指示を自分の判断基準として読み込む。`code-reviewer.md` の Blind-first 設計が読み込み経路で骨抜きになる。

そのためレビュー系 (`codex-reviewer` / `codex-plan-reviewer` / `security-reviewer`) は `--config project_doc_max_bytes=0` を付けて起動する。委譲系には付けない。

実測 (codex v0.144.6, 2026-07-31):

| 起動 | 結果 |
|---|---|
| `--skip-git-repo-check --sandbox read-only` のみ | cwd の `AGENTS.md` の指示に**ツール呼び出しゼロで従った** = prompt に注入されている |
| `+ --ignore-user-config --ignore-rules` | 変わらず従う。この 2 つは project doc を止めない |
| `+ --config project_doc_max_bytes=0` | 注入が消え、必要なら `rg` で自分で探しに行く挙動に変わる |

**残存リスク**: `--sandbox read-only` のままなので、Codex は自分の判断で `AGENTS.md` を読みにいける。注入されなくなるだけで、読めなくなるわけではない。完全に断つには空ディレクトリを作業根 (`-C`) にして diff を prompt に埋め込む必要があるが、それはファイル横断のコンテキストを失う取引になるため採らない。

### 名前付き custom agent は作らない

codex-cli 0.144.6 の `spawn_agent` が取るのは `task_name` / `message` / `fork_turns` の 3 つだけで、`agent_type` が無い (`references/agent-config-standard.md`)。`.codex/agents/*.toml` に定義しても選ぶ手段がないため、「Sol をオーケストレータ、Luna Max を worker に」系の手順はこの機体では成立しない。過去に 12 個定義して 5 ヶ月間 1 度も動かず、PR #208 で撤去した。モデルを使い分けるなら `codex exec -m <model>` を使う。

**撤退条件**: 次のコマンドの出力に `agent_type` が現れたら、この判断は無効になる。

```bash
codex exec --skip-git-repo-check --sandbox read-only -c model_reasoning_effort=low \
  "List the parameter names of your spawn_agent tool, one per line. Nothing else." </dev/null
```

### `-p <profile>` は使わない

codex v0.144.6 では `[profiles.*]` テーブルと `--profile` の併用が**エラーになる**。profile は `$CODEX_HOME/<name>.config.toml` の別ファイル方式に移行した。

```
Error loading config.toml: --profile `security` cannot be used while
~/.codex/config.toml contains legacy `profile = "security"` or
[profiles.security] config; move those settings into
~/.codex/security.config.toml and remove the legacy profile selector/table.
```

そのため `-p security` は使わず、`--sandbox read-only --config model_reasoning_effort="xhigh"` を毎回明示する。別ファイルへ移す選択肢は採らない: 置き場所が `$CODEX_HOME` (= `~/.codex/`、dotfiles が管理していない実体ファイル) になり、dotfiles 側から再現できないため。

さらに公式 config reference は、**project-local な `.codex/config.toml` に置いた `notify` / `profile` / `profiles` / `model_providers` / `otel` を Codex が無視する**と明記している。リポジトリ内の `.codex/config.toml` にある `[profiles.*]` は、その意味でも起動時の設定源にならない。

---

## 委譲しないケース

- 単純なコード編集、git操作、ファイル作成
- 大規模コードベース分析（→ Gemini）
- 外部リサーチ、ドキュメント検索（→ Gemini）
- マルチモーダル処理（→ Gemini）

## 性格傾向バイアス

Codex (GPT系) は指示に忠実で、失敗データに対しても比較的ニュートラル。ただし「精度を上げろ」等の曖昧な指示には教科書的な定番施策のみ提案する傾向がある。**具体的な仮説や方向性を含む指示**を与えることで提案の質が上がる。

## Safety Claim を過信しない

外部記事には「Codex は deny by default で安全」という一般化された主張が多いが、当 dotfiles は `codex-best-practice/README.md` の `trusted` profile (workspace-write + on-request approval) で運用している。**profile 設計を確認せず Codex の安全性を仮定しない**。実際に有効な safety boundary は (1) profile 設定 (`development` / `trusted` / `security`) と (2) lefthook pre-commit / commit-msg、(3) `protect-linter-config` 等の hook 群で構成される。

## Expertise Map

ドメイン別の expertise score は `references/model-expertise-map.md` を参照。cmux Worker hub-and-spoke の重み付けに使用。

## 言語プロトコル

Codex への指示は英語。結果はユーザーの言語（日本語）で報告。
