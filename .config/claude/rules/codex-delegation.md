# Codex CLI 委譲ルール

Codex CLI は設計判断、深い推論、複雑なデバッグを担当する。Codex を呼ぶ前に `references/codex-delegation-guide.md` を Read する（モデル・sandbox・effort の選び方、失敗時の回復、実測の根拠はそちらにある）。

## 委譲するケース

- **Spec/Plan の批評**: M 規模以上で必須。実装前に `codex-plan-reviewer` エージェントを使う
- **コードレビュー**: S 規模以上で `codex-reviewer` エージェントを他のレビューアーと並列に起動する
- **セキュリティの深掘り、設計判断、トレードオフ分析、大規模リファクタリングの計画**
- **通常の debugger で原因が分からないデバッグ**
- **実装**: 既定は Sonnet subagent。テスト生成が主なら Codex を優先し、100 行超の新規実装や並列セッションが 3 つ以上のときは検討する

単純な編集、git 操作、ファイル作成は Claude が直接行う。大規模なコードベース分析、外部リサーチ、ドキュメント検索、マルチモーダル処理は Gemini に渡す。

## 呼び出し方

- **対話・セカンドオピニオン**: `scripts/runtime/launch-worker.sh --model codex --task "..."`（cmux が無い環境では次の形を使う）
- **単発・読み取り専用**:

```bash
codex exec --skip-git-repo-check -m gpt-6.3-astra --sandbox read-only \
  --config model_reasoning_effort="xhigh" "<英語の指示>" </dev/null 2>/dev/null
```

- Bash ツールから呼ぶときは必ず `</dev/null` を付ける。無いと stdin の EOF を待って止まる
- レビューとセキュリティ調査は必ず xhigh にする。レビューでは `--config project_doc_max_bytes=0` も付け、レビュー対象の `AGENTS.md` を判断基準に混ぜない
- 指示は英語で、範囲と達成条件を具体的に書く。結果は日本語で報告する
- sandbox と profile の設定を確かめずに、Codex は安全だと仮定しない。`launch-worker.sh` は読み取り専用ではない

## 使わないもの

- `Skill(codex:rescue)` と `Agent(codex:codex-rescue)`: 承認待ちの連発と無応答の停止が起きた。プラグインの説明が使用を勧めていても使わない
- `-p <profile>`: codex v0.144.6 でエラーになる
- 名前付き custom agent: 呼び出す手段がない
