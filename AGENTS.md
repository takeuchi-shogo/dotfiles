# Dotfiles エージェントガイド

このリポジトリで作業するすべての agent 向けの正本。Codex は直接読み、Claude Code は `CLAUDE.md` の `@AGENTS.md` で読む。Claude だけに関わることは `CLAUDE.md` に書く。どのリポジトリでも成り立つ原則は、下の「実体と生成物」にあるグローバル設定側に置き、ここでは繰り返さない。

## 実体と生成物

- macOS 用 dotfiles。`~/.config`、`~/.claude`、`~/.codex` などに symlink される設定の実体を管理する。リンクは home-manager (`nix/home/default.nix`) が張る。
- `~/.claude/` の実体は `.config/claude/`、`~/.codex/AGENTS.md` の実体は `.codex/AGENTS.md`。`~/.claude/settings.json` と `~/.codex/config.toml` はアプリが書き換えるので symlink ではなく、リポジトリ側の変更は自動では反映されない。
- `.config/claude/CLAUDE.md` と `.codex/AGENTS.md` は生成物。`.config/claude/templates/claude-md/` を編集し、`task build-claude` で作り直す。両方に効かせる原則は `shared.md` か `principles.md` に書き、詳細版の `.config/claude/rules/common/{overconfidence-prevention,code-quality}.md` と `.cursor/rules/global.mdc` も一緒に直す。
- 知識ベース: `docs/wiki/` は、このリポジトリの harness と設定の運用知識に限る。一般の IT 技術知識は `$LLM_WIKI_DIR`（索引は `index.md`）に置く。パスはマシンごとに違い、`.config/zsh/local.zsh` で定義する。`echo "$LLM_WIKI_DIR"` で確かめ、空なら無いものとして扱い、推測で探さない。取り込みは `/absorb` 経由で行う。流れは llm-wiki → dotfiles の一方向で、llm-wiki 側を dotfiles に依存させない。

## 進め方

- 非自明な変更では `PLANS.md` に従う。harness の変更、複数ディレクトリの変更、30 分以上の作業では plan が必須。一時的な plan は `tmp/plans/`、長時間タスクや handoff 用は `docs/plans/` に置く。
- 依存、script、utility、抽象化を足す前に、既存の設定・script・skill・MCP を探す。設定を変える前に、対応する README と script を読む。
- 変更後は、変更範囲に最も近い validation を実行してから完了を宣言する。何を実行するかは `.config/claude/references/change-surface-matrix.md` で決める。
- ソース変更では `task validate-cccc`（複雑度の検査。対象は diff で触った関数だけ）を通す。`cccc` が未導入なら skip される。
- gate / loop / reviewer の PASS を「人間がコードを読まなくてよい」の根拠にしない。理由: `.config/claude/references/why-humans-read-code.md`

## ハーネスの変更

hooks、scripts、settings.json、skills、agents、`.codex/`、`.agents/skills/` を変えるとき:

- 併せて見るファイルと最低検証: `.config/claude/references/change-surface-matrix.md`
- 共通 contract: `docs/agent-harness-contract.md`。Claude 固有の hook / gate は `.config/claude/`、Codex 固有の config / rule / skill は `.codex/` と `.agents/skills/` の harness として扱い、互いに持ち込まない。
- hooks / skills / agents の削除は 30 日評価後: `.config/claude/references/harness-stability.md`
- `git commit --no-verify` / `-n` と、lint config (`.eslintrc*`, `biome.json`, `.prettierrc*` 等) の変更は禁止。
- 協調の仕方や設計は、モデル選択より品質への影響が大きい（Scaffolding > Model）。協調プロトコル選択が品質差異の 44%、モデル選択は約 14%。
- ハーネスは過渡的技術として作る（Build to Delete）。「何が改善されればこれは不要か」を設計時に問い、削除コストを小さくする。
- 失敗したら頑張り方を変えるのではなく、足りない能力を特定し、読めて強制できる形（hook、test、docs）で残す。2 回説明したことは書き下ろす。review や gate は提案ではなく pass / block で判定する。診断に使えない信号は出さない。

## よく使うコマンド

- `task validate`（主要 validation 一括）/ `task validate-configs` / `task validate-readmes` / `task validate-symlinks` / `task validate-cccc`
- `task build-claude`（グローバル指示の生成）/ `task nix:switch PROFILE=<private|work>`（symlink とシステム設定の反映。sudo が要る）
- `task install` / `task brew` / `task restart-wm` / `task update`

## 参照先

- 全体構成: `README.md`、`Taskfile.yml`。MCP 定義: `.mcp.json`
- どの判断をどの表で決めるか: `.config/claude/references/decision-tables-index.md`
- 作業手順: `docs/playbooks/`（Claude / Codex の設定変更、symlink、worktree、hook / skill / agent の追加、古い doc の降格）
- 主要 CLI の使い方: `.config/claude/references/agents-md-cli-tools.md`
- ツール別: `.config/<tool>/README.md`（wezterm、aerospace、karabiner、zsh など）
