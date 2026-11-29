---
name: webapp-testing
description: >
  agent-browser CLI でローカルの Web アプリを操作・テストするツールキット。
  フロントエンドの動作確認、UI の挙動のデバッグ、ブラウザのスクリーンショット取得、ブラウザログの確認に使える。
  Triggers: 'ブラウザテスト', 'UIテスト', 'webapp test', 'browser test', 'スクリーンショット確認', 'UI動作確認'.
  Use PROACTIVELY: 描画される UI やブラウザ側の挙動に影響する変更 (component/page/CSS/client-side JS) の
  Verify 段階で、テストや diff だけで完了と言わず、実ブラウザで開いて確かめる。
  Do NOT use for: ユニットテスト（use test-engineer agent）、API テスト（use Bash with curl/Hurl）。
origin: self
license: Complete terms in LICENSE.txt
metadata:
  pattern: tool-wrapper
---

# Web Application Testing

ブラウザ自動化にはすべて **agent-browser** CLI を使う。AI エージェント向けに最適化された、アクセシビリティツリーを使うワークフローを提供する。

**Prerequisites**: `agent-browser` は nix の自前 derivation (`nix/pkgs/agent-browser.nix`) で入る。
更新はその derivation の version と hash を差し替えて `task nix:switch`。npm global 版を併存させると PATH 上で二重化する。

**バージョン同梱スキル**: `agent-browser skills list` / `skills get core` で CLI 本体と version-matched な使い方が読める。
同じサイトを繰り返し叩くと分かった時点で `skills get derive-client`（ブラウザ通信を HTTP クライアントに落とす）へ移行する。

## 判断ツリー: アプローチの選び方

```
User task → Is the server already running?
    ├─ Yes → Snapshot-first workflow:
    │        1. agent-browser open <url>
    │        2. agent-browser snapshot -c  (get semantic refs)
    │        3. Interact using @refs
    │        4. agent-browser close
    │
    ├─ No → Start server first, then snapshot-first:
    │        1. Start server in background (npm run dev &, etc.)
    │        2. Wait for port to be ready
    │        3. Follow snapshot-first workflow above
    │
    └─ Static HTML file?
        → agent-browser open file:///path/to/file.html
          Then follow snapshot-first workflow
```

## Core Workflow: Snapshot-First

必ず最初にアクセシビリティツリーを取得する。ツリーから、要素を確実に操作できる semantic ref (`@e1`, `@e2`) が得られる。

```bash
# 1. Open target
agent-browser open http://localhost:3000

# 2. Get page structure
agent-browser snapshot -c
# Output:
#   - heading "Dashboard" [ref=e1] [level=1]
#   - button "Add Item" [ref=e2]
#   - textbox "Search" [ref=e3]
#   - link "Settings" [ref=e4]

# 3. Interact using refs
agent-browser click @e2
agent-browser fill @e3 "test query"
agent-browser press Enter

# 4. Verify result
agent-browser snapshot -c
agent-browser screenshot /tmp/result.png --full

# 5. Cleanup
agent-browser close
```

## Snapshot Variants

```bash
agent-browser snapshot              # full accessibility tree
agent-browser snapshot -i           # interactive elements only (buttons, inputs, links)
agent-browser snapshot -c           # compact (remove empty structural elements)
agent-browser snapshot -d 3         # limit tree depth
agent-browser snapshot -s "#main"   # scope to CSS selector
agent-browser snapshot -i -c        # combine: interactive + compact
```

## Element Discovery

意味に基づいて要素を探すには `find` コマンドを使う。

```bash
agent-browser find role button                    # all buttons
agent-browser find role button --name "Submit"    # button with specific name
agent-browser find text "Sign In"                 # by visible text
agent-browser find label "Email"                  # by associated label
agent-browser find placeholder "Search..."        # by placeholder text
agent-browser find role button click              # find and click in one command
agent-browser find label "Email" fill "user@test.com"  # find and fill
```

## Element Information

```bash
agent-browser get text @e1              # get text content
agent-browser get html @e1              # get inner HTML
agent-browser get attribute @e1 href    # get specific attribute
agent-browser get style @e1 color       # get computed style
agent-browser is visible @e1            # check visibility
agent-browser is enabled @e1            # check if enabled
agent-browser is checked @e1            # check checkbox state
```

## State Change Detection

操作のあとで何が変わったかは diff で検出する。

```bash
# Save baseline
agent-browser snapshot -c > /tmp/before.txt

# Perform action
agent-browser click @e2

# Compare
agent-browser diff snapshot --baseline /tmp/before.txt
```

## Authentication Persistence

```bash
# Login once, save state
agent-browser open http://localhost:3000/login
agent-browser fill @e1 "admin@example.com"
agent-browser fill @e2 "password"
agent-browser click @e3
agent-browser state save /tmp/auth-state.json

# Reuse in later sessions
agent-browser state load /tmp/auth-state.json
agent-browser open http://localhost:3000/dashboard
```

### 普段の Arc のログイン状態を使う

ユーザーが「Arc で確認して」と言ったら、headless でなく Arc に CDP で接続する。
Arc は `--executable-path` で起動させても DevTools ポートを開かないため、この経路しかない。

```bash
# Claude が実行する。Arc の再起動を伴うので settings.json の ask で毎回ユーザー承認が入る
arc-debug            # Arc を --remote-debugging-port=9222 付きで再起動

# Claude 側: 自分で開いたタブだけを操作し、終わったらそのタブだけ閉じる
# --pin-tab が無いと、bound tab を閉じた後の操作がユーザーの別タブへフォールバックする。
# 付けておけば tab_gone で止まる (v0.38.1 で実測)。open は既存タブを遷移させるので使わず tab new で開く
# t<N> の id は既存のユーザータブにも振られるので、閉じるときは自分で付けたラベルで指す
agent-browser --session arc --cdp 9222 --pin-tab tab new --label claude-verify http://localhost:3000
agent-browser --session arc snapshot -i
agent-browser --session arc tab close claude-verify

# 確認が終わったら必ずポートを閉じる。問題が見つかって中断する場合も閉じてから報告する
arc-debug off
```

`arc-debug` が「既に待ち受けている」と返したら、ユーザーが自分で開けたポートなので `off` はしない。
自分で開けたときだけ閉じる。

Arc 操作は常に `--session arc` を付ける。settings.json の ask ルール (`*--cdp*` / `*--session arc*` ほか) が
この形の呼び出しを毎回確認に回すので、別名 session を使うと確認が抜ける。
`close` は使わない (CDP 接続時の挙動は未検証で、Arc 本体を閉じる可能性を排除できていない)。ポートが開いている間はローカルの任意のプロセスが
ログイン済み Arc を操作できるので、開けっぱなしで終わらせない。

## Debugging

```bash
agent-browser console              # view console log messages
agent-browser console --clear      # view and clear
agent-browser errors               # view page errors
agent-browser errors --clear       # view and clear
agent-browser eval "document.title"  # run arbitrary JS
```

## Session Isolation

並列でテストするときは名前付き session を使う。

```bash
agent-browser --session test1 open http://localhost:3000
agent-browser --session test2 open http://localhost:3001
agent-browser --session test1 snapshot -c
agent-browser --session test2 snapshot -c
agent-browser --session test1 close
agent-browser --session test2 close
```

## Gotchas

- **Don't**: snapshot の `@ref` が使えるなら CSS セレクタを使わない。ref のほうが確実
- **Don't**: `snapshot` を飛ばして要素の位置を推測しない。必ず先に観察する
- **Do**: 操作できる要素だけが必要なら `snapshot -i` を使う (速く、ノイズが少ない)
- **Do**: 終わったらブラウザを閉じ (`agent-browser close`)、リソースを解放する
- **snapshot が空**: ページのロード完了前に snapshot を取ると空になる。`agent-browser wait` でロード完了を待つこと
- **@ref の寿命**: ページ遷移やDOMの大きな変更で @ref は無効化される。操作前に必ず再 snapshot
- **ポート競合**: `npm run dev` が既にバックグラウンドで走っている場合、2重起動でポート競合する。`lsof -i :3000` で確認
- **file:// プロトコル制限**: file:// URL では CORS やいくつかの Web API が動作しない。localStorage 等のテストは http:// で
- **タイムアウト**: agent-browser のデフォルトタイムアウトは短い。SPA の初期ロードが遅い場合は明示的に wait を入れる

## Advanced: Network Analysis

```bash
# ネットワークリクエストの監視
agent-browser network requests --filter "api/"

# HAR ファイルでトレース保存
agent-browser network har /tmp/trace.har
```

## Advanced: Mobile Simulation

```bash
# iOS シミュレータでテスト
agent-browser open http://localhost:3000 -p ios
agent-browser snapshot -i -c
```
