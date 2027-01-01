# このリポジトリを Cursor で使う

このリポジトリは Cursor で開くと、`.cursor/rules/global.mdc` が `alwaysApply: true` で自動適用される。Karpathy 4 原則を含む Core Principles は `global.mdc` に統合済みのため、追加インストールは不要。

## このリポジトリでの使い方

- リポジトリのルートを Cursor で開く
- `.cursor/rules/global.mdc` が alwaysApply として効いていることを Cursor Settings → Rules で確認する
- 言語別ルール (`go.mdc`, `python.mdc`, `typescript.mdc` 等) は対応するファイルに応じて自動適用される

## Karpathy 4 原則の所在

Karpathy が X で指摘した LLM failure モードに対抗する 4 原則 (Think Before Coding / Simplicity First / Surgical Changes / Goal-Driven Execution) は以下に配置されている:

- **Cursor**: `.cursor/rules/global.mdc` の「Karpathy 4 原則」セクション
- **Claude Code / Codex**: 共通テンプレート `.config/claude/templates/claude-md/shared.md`。ここから `~/.claude/CLAUDE.md` と `~/.codex/AGENTS.md` を生成する

4 原則の本体更新は `shared.md` と `.cursor/rules/global.mdc` の両方を同期すること。

## 別のプロジェクトで同じガイドラインを使う

- **Cursor 推奨**: `.cursor/rules/global.mdc` を対象プロジェクトの `.cursor/rules/` にコピーまたは merge する
- **他ツール**: `shared.md` をコピー (または既存 instruction に merge)

## Claude Code vs Cursor

- **Claude Code**: `CLAUDE.md` (プロジェクト) + `~/.claude/CLAUDE.md` (グローバル) + `.config/claude/` 以下の skills / rules / agents で構成される
- **Cursor**: `.cursor/rules/*.mdc` のみ読む。`.claude-plugin/` や `CLAUDE.md` はデフォルトでは読まれない

## 変更する人向け

Karpathy 4 原則を修正するときは以下を同期する:

1. `.config/claude/templates/claude-md/shared.md`（変更後に `task build-claude`）
2. `.cursor/rules/global.mdc` の「Karpathy 4 原則」セクション
