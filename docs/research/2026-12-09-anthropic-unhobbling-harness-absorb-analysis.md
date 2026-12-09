---
source: "https://claude.dev/blog/unhobbling-agent-harnesses/"
date: 2026-12-09
status: analyzed
family: harness-engineering
---

<!--
family 判定: harness / scaffold / harness-audit が記事本文に複数回。harness-engineering 閾値
(harness, hook, scaffold, agent platform, harness everything のうち 3+) を満たす候補。
採否はとあさん決定。本レポートは情報収集BOT が master 30dd5f08 で照合した候補行のみ。
隣接: 2026-09-24-opus55-prompting-guide / 2026-07-25-anthropic-context-engineering-claude5 /
2026-07-31-boris-cherny-yc-ablation。
-->

## Source Summary

**主張**: Claude が能力を上げるにつれ、昨日のベストプラクティス（検証儀式・中間レビュー・固定手順・狭いツール・委任の義務化・強調語・過小な資源上限）が今日の hobbling になる。ハーネスは構造を足すだけでなく、もう効かない構造を外して Claude の邪魔をしないことが重要。

**手法**:
- Verification rituals（「もう一度確認せよ」系）を削り、完成物への明確な完了条件チェックに寄せる
- Redundant review steps / 中間品質レビューを避け、最終完了チェックに集約する
- Reasoning scaffolds（思考タグ・think ツール強制）を外す。Opus 5.5 では推論再現指示が refusal になりうる
- Fixed process guidance を削り、goal / why / completion criteria を渡して手順は Claude に任せる
- Narrow tools より一般ツール（shell / SQL）。必須でない委任義務と固定 sub-agent 役割を避ける
- Resource signals: 実時間・トークン上限を見せる。undersized budget と「時間の感覚なし」を避ける
- Effort は `effort` パラメータで制御。IMPORTANT / MUST / CRITICAL の booster は二次信号
- 残すルールには「いつ適用し、なぜか」を書く
- `/doctor prompt-audit`（Claude Code）と `/claude-api {prompt,harness}-audit` で監査し、変更前後で eval する

**根拠**: Anthropic（Lance Martin, 2026-12-08）。support-desk toy benchmark 上のコスト増（verification ritual ~23% / 毎 tool-call reviewer ~89% / 委任義務 ~55% / booster ~11%）と、監査コマンド適用でコスト約 23% 減の illustrative 結果。FLT formalization など社内事例。

**前提条件**: frontier Claude（特に Opus 5.5 / Fable 5 系）向け。製品層・Managed Agents / Claude Code の guidance。個人 harness への移植は eval 前後比較が前提。採否はとあさんが決める。

## Gap Analysis

情報収集BOT が記事を読み、dotfiles master `30dd5f08` で照合して見つけた候補行のみ。Integration Decisions / Plan / 実装は未着手。

| # | 手法 | 判定 | 詳細 |
|---|------|------|------|
| 1 | 冗長なレビュー工程・委任の義務化 | 候補（計測→残す/外す） | `.config/claude/rules/codex-delegation.md` 31 行目「Spec/Plan Gate … M規模以上で必須」。記事は中間の品質レビュー工程と委任の義務化を避けるよう推奨。コスト対効果を測って残すか外すかを決める候補 |
| 2 | 強調語・effort | Already 候補 | 同ファイル 48 行目「レビュー/セキュリティは必ず xhigh」。記事は強調語（IMPORTANT 等）ではなく effort で制御せよと言う。ここは `model_reasoning_effort="xhigh"` の指定なので記事の推奨に合う Already 候補 |
| 3 | 時間の感覚（経過時間シグナル） | 保留の再評価候補 | `docs/research/2026-09-24-opus55-prompting-guide-absorb-analysis.md` Gap #7「経過時間シグナル」は「保留」（速さと引き換えに検証が減りうる注記）。今回の記事は Opus 5.5 が経過時間の表示によく反応し、時間予算があるとサブエージェントを並列に保って早く終えると述べる → 保留の再評価候補 |
| 4 | 条件付きルール（いつ適用・なぜ） | Already 候補 | `.config/claude/CLAUDE.md`（約 68–69 行）は `<important if="...">` で適用条件を書いている。記事の「残すルールにはいつ適用し、なぜかを書く」に合う Already 候補 |
| 5 | `/doctor prompt-audit` 実走 | 未実行（ローカル要） | 記事推奨の `/doctor prompt-audit` を dotfiles の CLAUDE.md と Skill に対して実行するのは、とあさんのローカル Claude Code が要る。情報収集BOT は実行していない |

## Triage（とあさん決定待ち）

- #1 必須ゲート（Spec/Plan / レビュー委任）を計測対象にするか、現状維持か
- #2 Already として閉じるか、周辺の booster 文言を別途棚卸しするか
- #3 opus55 #7 の保留を再オープンして経過時間シグナルを試すか
- #4 Already として閉じるか、条件タグの解釈実態（毎セッション全文ロードか）を再確認するか
- #5 ローカルで `/doctor prompt-audit` を走らせ、結果を本台帳に追記するか

## Follow-up（今回は実装しない）

- ready ブランチへの反映とマージは開発リードのみ
- 監査結果・採否が決まったら本レポートの `status` を更新し、必要なら `_index.md` の要約行を書き換える
