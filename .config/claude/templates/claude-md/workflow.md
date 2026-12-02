## 進め方

- **委譲 (メイン=判断・統合・最終 verify / 設計=Fable / 実装=Sonnet)**: 実装・探索・テストは `Agent(model:'sonnet')` に渡して並列実行し、設計サブタスクは `Agent(model:'fable')` に渡す。組み込み agent (Explore/Plan/general-purpose) は `model` 明示必須。役割表: `references/model-routing.md`
- **委譲は task + guardrails + exit criteria で渡す**: 手順を刻まず、達成条件・越えてはいけない境界・検証手段を書いて任せる
- **レビュー**: コード変更後は `/review` skill に従う。reviewer の PASS を「人間がコードを読まなくてよい」の根拠にしない
- **ハーネスを変えるとき**: `~/.claude/` 配下 (実体は `~/dotfiles/.config/claude/`) の hooks・scripts・settings.json・skills・agents を変える前に、`~/dotfiles/CLAUDE.md` の「ハーネスの変更」節を Read する。どのリポジトリで作業していても同じ
- **完了前の検証**: verification-before-completion に従う
- **仕様が曖昧なとき**: 答えでアーキテクチャ・データモデル・UX が変わる不確実性は確認する。それ以外の仮定は最終報告に明示して進める
- 並列で別タスクを走らせるときは worktree で session と filesystem を分離する。長時間タスクや中断前は `/checkpoint`
- どの判断をどこで決めるかの索引: `references/decision-tables-index.md`
