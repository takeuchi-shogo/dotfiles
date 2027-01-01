---
status: active
last_reviewed: 2026-12-30
---

# Change Surface Matrix

このリポジトリのファイルを変更する際に、併せて確認すべきファイルと最低限の検証コマンド。Claude と Codex の両方がこの表を使う。

| 変更対象 | 併せて見る | 最低検証 |
|----------|-----------|---------|
| `.config/claude/` の `settings.json`, `scripts/`, `skills/` | `PLANS.md`, `.config/claude/references/workflow-guide.md`, `docs/agent-harness-contract.md` | `task validate-configs`, `task validate-symlinks`。ソース変更があれば `task validate-cccc` |
| `.config/claude/commands/` | 対応する skill / script / workflow guide | 関連 skill / script の構文確認 |
| `.config/claude/` の `agents/`, `references/` | `.config/claude/references/workflow-guide.md` の Agent Routing Table、関連スキル定義 | 参照整合性の目視確認（エージェント名・ファイルパスの一致） |
| `AGENTS.md`, `CLAUDE.md` | `CLAUDE.md` は `@AGENTS.md` を読み込む。`.github/workflows/agent-triage.yml` の sparse-checkout | 対象の CLI を 1 回起動し、内容が読み込まれることを確かめる |
| `.config/claude/templates/claude-md/` | 生成先の `.config/claude/CLAUDE.md` と `.codex/AGENTS.md`、`CURSOR.md` の同期手順 | `task build-claude`, `task build-claude-check` |
| `.codex/`, `.agents/skills/` | `PLANS.md`, `docs/agent-harness-contract.md`, `docs/guides/codex-long-horizon-workflow.md`。`platforms` に `codex` を含む skill は `~/.codex/skills/` と `~/.agents/skills/` の両方へ公開される | `task validate-configs`, `task validate-symlinks` |
| `cccc.toml`, `.config/claude/scripts/policy/cccc-complexity-gate.py` | `docs/agent-harness-contract.md`, `.config/claude/references/hook-failure-policy.md` | `task validate-cccc`（`cccc` が未導入なら skip される） |
| `.cursor/cli-permissions.json`（Cursor CLI の global deny の SSOT） | `scripts/lib/merge_cursor_cli_deny.py`, `nix/home/default.nix`, `.cursorignore` | `task validate-configs`。反映は `python3 scripts/lib/merge_cursor_cli_deny.py` か `task nix:switch PROFILE=<private\|work>` |
| `.config/orca/settings.json`（Orca の設定の SSOT） | `scripts/lib/merge_orca_settings.py`, `nix/home/default.nix` | `task validate-configs`。反映は `python3 scripts/lib/merge_orca_settings.py` か `task nix:switch PROFILE=<private\|work>` |
| `nix/home/default.nix`, `.bin/validate_symlinks.sh` | 2 つをセットで更新する。`docs/playbooks/symlink-management.md` | `task nix:switch PROFILE=<private\|work>`, `task validate-symlinks` |
| `Taskfile.yml`, `.bin/validate_*.sh` | `AGENTS.md`, tool 別 README | 変更した task / validator を直接実行 |
| `README.md`, `docs/`, tool 別 `README.md` | 対応する実ファイルと task | `task validate-readmes` |

## agent に設定を書かせたときの 3 点確認

`task validate-configs` は構文と参照整合を見るだけで、**その設定が実際に効いているか**は見ない。
agent に config を書かせた変更では、以下の 3 点が揃って初めて完了とする。

1. **diff** — 何がどう変わったかを提示する
2. **形式互換** — 現在インストールされている CLI のバージョンがその書式を受け付けるか確認する
3. **有効性** — 書いた設定が実際にランタイムに載っているかを、CLI を 1 回動かして確認する

3 が抜けると「書いたが読まれていない設定」が静かに残る。
実例: `.codex/agents/*.toml` の 12 個は 5 ヶ月間 `~/.codex/` へ配備されず、
配備しても現行 CLI には選択手段が無かった (`references/codex-delegation-guide.md` の「名前付き custom agent は作らない」を参照)。
1 と 2 だけは当時も満たしていた。
