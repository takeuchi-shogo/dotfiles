# Dotfiles

macOS 向け開発環境の設定ファイル群。
シェル・エディタ・WM の設定に加え、Claude Code / Codex CLI / Cursor の AI エージェント基盤を統合管理する。

参考: [mozumasu/dotfiles](https://github.com/mozumasu/dotfiles)

## セットアップ

nix-darwin が入っていない PC では、次の順に実行する。

```bash
task nix:bootstrap PROFILE=private
cp -n ~/dotfiles/.config/claude/settings.json ~/.claude/settings.json
task setup
```

`~/.claude/settings.json` は symlink ではないので、手でコピーする。`task setup` は、hooks のビルド、プラグインの導入、動作チェックなどを行う。

ふだんは次のコマンドで、CLI、Homebrew、dotfiles の symlink をまとめて反映する。

```bash
task nix:switch PROFILE=private
```

個別の操作には次のコマンドを使う。

| コマンド | 内容 |
|---|---|
| `task brew` | Brewfile に残したフォントのインストール |
| `task restart-wm` | AeroSpace の再起動 |
| `task update` | Homebrew パッケージの更新 |
| `task validate` | 全 dotfiles の検証 (config, agent, README, symlink, 複雑度) |

> symlink は `home-manager` で管理している。Nix のインストールからの手順は [`nix/README.md`](nix/README.md) を参照。

## 構成

### シェル・ターミナル

| ディレクトリ | 説明 | キーバインド |
|---|---|---|
| [.config/zsh/](.config/zsh/) | シェル設定・エイリアス | [README](.config/zsh/README.md) |
| [.config/wezterm/](.config/wezterm/) | WezTerm ターミナル | [README](.config/wezterm/README.md) |
| [.config/ghostty/](.config/ghostty/) | Ghostty ターミナル | |
| [.config/cmux/](.config/cmux/) | cmux (Ghostty ベースの agent 用ターミナル) | |
| [.config/herdr/](.config/herdr/) | herdr (agent 用のターミナルマルチプレクサ) | |
| [.config/starship.toml](.config/starship.toml) | プロンプト (Starship) | |
| [.config/sheldon/](.config/sheldon/) | zsh プラグインマネージャ | |

### エディタ

| ディレクトリ | 説明 | キーバインド |
|---|---|---|
| [.config/nvim/](.config/nvim/) | Neovim (LazyVim) | [README](.config/nvim/README.md) |
| [.config/zed/](.config/zed/) | Zed エディタ | [README](.config/zed/README.md) |

### ウィンドウマネージャ・UI

| ディレクトリ | 説明 | キーバインド |
|---|---|---|
| [.config/aerospace/](.config/aerospace/) | AeroSpace (タイル型 WM) | [README](.config/aerospace/README.md) |
| [.config/raycast/](.config/raycast/) | Raycast のスクリプト | [README](.config/raycast/README.md) |
| [.hammerspoon/](.hammerspoon/) | wake / unlock 時の TODO・日報の催促 | [README](.hammerspoon/README.md) |
| [.config/karabiner/](.config/karabiner/) | キーリマッピング | [README](.config/karabiner/README.md) |
| [.config/sketchybar/](.config/sketchybar/) | ステータスバー | |
| [.config/borders/](.config/borders/) | ウィンドウボーダー | |

### Git・開発ツール

| ディレクトリ | 説明 |
|---|---|
| [.config/git/](.config/git/) | Git 設定 |
| [.config/gh/](.config/gh/) | GitHub CLI |
| [.config/lazygit/](.config/lazygit/) | lazygit TUI |
| [.config/jj/](.config/jj/) | Jujutsu (jj) |
| [.config/mise/](.config/mise/) | 言語ランタイムのバージョン管理 |
| [.config/orca/](.config/orca/) | Orca (agent 用の開発環境)。[README](.config/orca/README.md) |

### AI エージェント

| ディレクトリ | 説明 | symlink 先 |
|---|---|---|
| [.config/claude/](.config/claude/) | Claude Code ハーネス | `~/.claude/`（`settings.json` は対象外） |
| [.codex/](.codex/) | Codex CLI (OpenAI) | `~/.codex/AGENTS.md` |
| [.agents/skills/](.agents/skills/) | Codex などで使う skill | 選んだものを `~/.codex/skills/` と `~/.agents/skills/` |
| [.cursor/](.cursor/) | Cursor エディタ | `~/.cursor/` の rules・skills・agents・commands・hooks |
| [.gemini/](.gemini/) | Gemini CLI の指示 | `~/.gemini/GEMINI.md` |

## AI エージェント基盤

この dotfiles の中核は Claude Code・Codex CLI・Cursor をまとめて管理する基盤。

### 指示ファイル

| 効く範囲 | Claude Code | Codex |
|---|---|---|
| このリポジトリだけ | [CLAUDE.md](CLAUDE.md)（`AGENTS.md` を読み込み、Claude 固有の節を足す） | [AGENTS.md](AGENTS.md)（正本） |
| すべてのプロジェクト | [.config/claude/CLAUDE.md](.config/claude/CLAUDE.md) | [.codex/AGENTS.md](.codex/AGENTS.md) |

下の段の 2 つは [.config/claude/templates/claude-md/](.config/claude/templates/claude-md/) からの生成物。直接編集せず、テンプレートを直して `task build-claude` で作り直す。

### Claude Code

最も重い構成。hooks・スキル・エージェント・ルールで動作を制御する。

```
.config/claude/
├── CLAUDE.md              # グローバル指示 (templates/claude-md/ からの生成物)
├── settings.json          # hooks, permissions, env
├── agents/                # 専門エージェント (code-reviewer, debugger など)
├── skills/                # スキル (review, commit, spec, imozuru など)
├── commands/              # スラッシュコマンド (/epd, /rpi, /pull-request など)
├── scripts/
│   ├── policy/            # ガードレール hooks (golden-check, protect-linter-config, etc.)
│   ├── runtime/           # セッション管理 (checkpoint, output-offload, etc.)
│   ├── lifecycle/         # セッションライフサイクル
│   ├── learner/           # 自己学習 (session-learner, etc.)
│   └── lib/               # 共通ライブラリ
├── references/            # 必要なときに読むリファレンス
├── rules/                 # 共通ルール (common/) と言語別ルール
├── workflows/             # 複数エージェントの実装ワークフロー
└── templates/             # テンプレート
```

主な機能:

- **AutoEvolve**: セッションデータから自動で設定改善を提案
- **マルチモデル連携**: Claude ↔ Codex (gpt-6.3-astra) ↔ Gemini (1M ctx) の自動委譲
- **Progressive Disclosure**: `CLAUDE.md` は薄く保ち、詳細は `rules/` と `references/` に置く
- **EPD ワークフロー**: Spec → Spike → Validate → Implement → Review

> **アーキテクチャ俯瞰図 (HTML)**: [.config/claude/docs/architecture.html](.config/claude/docs/architecture.html)
> — Hooks / Skills / Agents の関係性・カテゴリ・役割・使いどころをビジュアル化（ブラウザで開く）。

```bash
task upgrade-claude       # Claude Code アップグレード + パッチ適用
task patch-claude         # システムプロンプトパッチのみ適用
task restore-claude       # パッチをリストア (vanilla に戻す)
task build-hooks          # claude-hooks Rust バイナリのビルド
```

### Codex CLI

OpenAI Codex CLI の設定。Claude Code からレビューや設計の相談にも使う。

```
.codex/
├── AGENTS.md              # グローバル指示 (Claude と共通のテンプレートからの生成物)
├── config.toml            # 基本設定 (~/.codex/config.toml には自動で反映されない)
├── rules/                 # sandbox 外コマンドの許可ルール
└── skills/                # Codex 専用スキル
```

```bash
task codex-janitor        # Codex janitor ワークフロー実行
```

### Cursor

Cursor エディタの AI 設定。rules・skills・agents・hooks で構成。

```
.cursor/
├── rules/                 # ルール (global, quality-guard, 言語別)
├── skills/                # スキル (review, commit, create-pr, spec など)
├── agents/                # エージェント (verifier, reviewer, security-checker)
├── cli-permissions.json   # Cursor CLI の拒否ルールの正本
├── commands/              # コマンド定義
├── hooks.json             # hooks 設定
└── hooks/                 # hook スクリプト (quality-gate.sh)
```

## ツール

| ディレクトリ | 説明 |
|---|---|
| [tools/claude-hooks/](tools/claude-hooks/) | Claude Code hooks の Rust 実装 |
| [tools/system-prompt-patcher/](tools/system-prompt-patcher/) | Claude Code システムプロンプトパッチャー |
| [tools/codex-janitor/](tools/codex-janitor/) | Codex janitor ワークフローランナー |
| [tools/half-clone/](tools/half-clone/) | Auto-compact 時の情報損失を抑えるバックアップスクリプト |
| [tools/safeclaw/](tools/safeclaw/) | Docker コンテナ内で Claude Code を動かす隔離環境 |
| [tools/nightly-orchestrator/](tools/nightly-orchestrator/) | 夜間バッチの実行管理 |
| [tools/otel-session-analyzer/](tools/otel-session-analyzer/) | Claude Code のセッションログの分析 (`task osa:analyze`) |

## 運用ガイド

この repo は単なる設定置き場ではなく、設定の変更・検証・再開方法まで管理する運用 repo。

| ドキュメント | 内容 |
|---|---|
| [AGENTS.md](AGENTS.md) | このリポジトリで作業するエージェント向けの指示 |
| [PLANS.md](PLANS.md) | 長時間・複数ステップ作業の plan contract |
| [docs/agent-harness-contract.md](docs/agent-harness-contract.md) | Claude / Codex 共通ハーネス contract |
| [docs/playbooks/](docs/playbooks/) | 変更手順の playbook |
| [docs/adr/](docs/adr/) | Architecture Decision Records |

非自明な変更ではまず `PLANS.md` に従って plan を作る。
変更後は[確認表](.config/claude/references/change-surface-matrix.md)で必要な検証を選んで実行する。

## tmux キーバインド

Prefix: `Ctrl+T`

| キー | 動作 |
|---|---|
| `Prefix` → `h/j/k/l` | ペイン移動 |
| `Prefix` → `r` | 設定リロード |
| `Alt+Arrow` | ペインサイズ調整 |
