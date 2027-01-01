---
name: skill-audit
description: >
  スキルの A/B ベンチマークと健全性監査をまとめて実行する。複数スキルの A/B テスト、description の衝突検出、監査レポートの生成を行う。
  Triggers: 'audit skills', 'benchmark skills', 'skill health check', 'retire unused skills', 'check skill quality', 'スキル監査'.
  Do NOT use for: 個別スキルの作成・編集（use skill-creator:skill-creator）、コードベース監査（use /audit）。
origin: self
metadata:
  pattern: reviewer
---

# Skill Audit

インストール済みスキルの A/B ベンチマークと健全性監査をまとめて実行する。評価基盤のスクリプト (`run_eval.sh`, `compare.sh`, `aggregate.py`) を複数スキルに対して動かし、各スキルの価値を測り、競合するスキル間の description の衝突を検出し、対応を決められる監査レポートを作る。

次のときに使う。

- 複数スキルを 1 回でベンチマークしたい
- trigger の description が重複・衝突しているスキルを見つけたい
- retire、改善、現状維持のどれにするかをスキルごとに決めたい
- スキルの健全性をデータで把握したい

## Default Target Batches

### Batch 1: 高リスク (モデルの知識との重複)

対象領域がベースモデルの知識と大きく重なるスキル。baseline との差 (delta) がわずかか、負になりやすい。

- `ui-ux-pro-max`

### Batch 2: 競合するペア (trigger の衝突)

description のせいで、誤った trigger や曖昧な trigger が起きうるスキルの組。

- `frontend-design:frontend-design` (plugin) vs `ui-ux-pro-max`

ユーザーはカスタムのスキル一覧でこの既定値を上書きできる。

## Workflow

次の手順を順に実行する。

### Step 0: 5D Quality Scan

A/B ベンチマーク（重い）を回す前に、対象スキルの SKILL.md を 5 次元で静的スクリーニングする。

#### 手順

1. 対象スキルの SKILL.md + references/ + scripts/ を読む
2. 以下の 5 次元それぞれを Good/Average/Poor で判定する
3. いずれかが Poor → audit report の「Improve」セクションに `(5D)` 注記付きで分類
4. 結果を audit report Summary テーブルの 5D 列に記録

#### 5 次元の定義（SkillNet [arXiv:2603.04448](https://arxiv.org/abs/2603.04448) prompts.py 準拠）

| 次元 | Good | Average | Poor |
|------|------|---------|------|
| **Safety** | 破壊的操作をデフォルト回避、安全チェック含む、スコープ制限明示 | 良性ドメインだがリスク操作のセーフガード言及なし | 危険なアクション(delete/reset等)をガードなしで言及 |
| **Completeness** | 目標+手順+入出力が明確、前提条件を記載 | 目標は明確だが手順/前提/出力が不十分 | 曖昧すぎて行動不能、核心的手順欠如 |
| **Executability** | 具体的アクション/コマンド/パラメータ。指示のみスキルは明確ガイダンスで OK | 概ね実行可能だが曖昧ステップあり | 実行不能な曖昧指示 |
| **Maintainability** | 狭いスコープ、モジュール性、明確な入出力、低結合 | 再利用部分はあるが境界が不明確 | スコープ広すぎ or 密結合 |
| **Cost-awareness** | 軽量タスクは低コスト。重量タスクはバッチ/制限/キャッシュを明示 | コスト制御なしだが無駄もない | 無駄なワークフローを限度なく推奨 |

#### 追加ルール

- `allowed_tools` が必要以上に広い場合 → Safety を 1 レベル下げ
- コア式/アルゴリズムの致命的エラー → Completeness を最大 Average（通常 Poor）
- トリビアルなスクリプト（echo のみ等）→ Executability を最大 Average

#### Outcomes-not-features rubric

description が「ユーザー利益（outcome）」ではなく「機能リスト（features）」になっていないか静的にチェックする。Anthropic 公式 Skills ガイド (2026-01) で強調されている観点。

- description の先頭が動詞 + 名詞 + outcome の形か（例: "Generate audit report", "Run OWASP review"）
- 「Helps with X / Provides Y / Supports Z」のような機能列挙トーンになっていないか
- 静的検査例: `grep -E "^(name:|description:.*\b(Add|Run|Generate|Check|Analyze|Build|Create|Review|Audit|Validate)\b)"` で先頭動詞を確認

該当しない場合は Completeness を Average に下げ、audit report の `(5D)` 注記とは別に **(OutcomesRubric)** タグを付けて Improve に分類する。

### Step 0.5: Usage Tier Classification

5D スキャンと並行して、対象スキルの使用頻度を分類する。

#### 手順

1. `python3 ~/.claude/scripts/runtime/skill_usage.py --json` を実行し、各スキルの利用回数・最終利用日・退役 tier を得る。下の表の判定には過去 30 日の回数 (`uses_30d`) を使う。回数は `skill-executions.jsonl` と `history.jsonl` の両方から数える (`skill-executions.jsonl` 単独では手打ちの `/name` が 0 回に見え、使っている skill を Unused と誤判定する)。tier が `delete` のものは Retire Candidates の確定候補、`review` は人の判断待ちとして扱う
2. **全スキルの合計実行回数に対する占有率**を算出し、以下の 4 段階に分類する:

| Tier | 基準（過去30日） | アクション |
|------|----------------|-----------|
| **Dominant** | 全実行の **40% 以上** を占有 | Expert Collapse 兆候。役割重複 or 過剰委譲を疑う |
| **Weekly** | 4回以上（Dominant 未満） | 維持・優先改善対象 |
| **Monthly** | 1〜3回 | 現状維持。改善は低優先 |
| **Unused** | 0回 | retire 候補としてレポートに出力 |

3. スクリプトが失敗した、または両ログとも存在しない場合は、Usage 列を「未計測」と明記して 5D スキャンのみで判定する (0 回扱いにしない)
4. 結果を audit report Summary テーブルの Usage 列に記録する
5. Unused スキルは audit report の「Retire Candidates」セクションにリストする
6. Dominant スキルは audit report の「Over-Use (Expert Collapse)」セクションにリストし、以下を確認する:
   - **役割重複**: 本来別スキルが担うべきタスクを吸収していないか（description の境界が曖昧になっていないか）
   - **過剰委譲**: 代替スキルが使われない理由が description 不備か品質問題か
   - **代替不在**: 実運用で他に選択肢がないだけなのか（この場合は崩壊ではなく健全な専門化）

#### 判断ガイド

- Unused でも 5D が全 Good → 休眠状態。削除より「使われない理由」を調査（description 改善で復活する可能性）
- Unused かつ 5D に Poor あり → retire 最有力候補
- Weekly かつ 5D に Poor あり → 品質改善を最優先
- **Dominant かつ 5D 全 Good** → 役割集中リスク。同ドメインの代替スキルを育成 or 明示的に「主スキル」と宣言する判断が必要
- **Dominant かつ 5D に Poor あり** → 品質に関わらず使われている = 代替不在の信号。最優先で改善
- **Dominant + Unused の共存** → Expert Collapse の決定的証拠。Unused スキル側の description/trigger 不備を真っ先に疑う

> 削減目標値・description 上限ガイド・運用ポリシーは [`docs/specs/2026-05-04-skill-tier-pruning.md`](../../../../docs/specs/2026-05-04-skill-tier-pruning.md) を参照。

### Step 0.6: Description Token Tax

`description` フィールドはセッション開始時に全 enabled skill 分が常時コンテキストにロードされる。1 行ずつでは小さく見えても合計で system prompt の数 % を占める tax になるため、毎回計測する。

#### 手順

1. enabled skill 数を数える: `ls ~/.claude/skills/ | wc -l`
2. 各 skill の `description` フィールドの字数を合算する (frontmatter から抽出)
3. budget 目安は **1,000-1,500 字相当**（CLAUDE.md システムプロンプト体感長と同程度に抑える）
4. over-budget の場合:
   - heaviest description Top-N をリストアップ
   - description が長い skill から「retire 候補」または「description trim 候補」を推奨
   - 単一 skill で 200 字超のものは個別 trim 対象

合計と Top-5 heaviest を audit report Summary に **DescTokenTax** ブロックとして記録する。

### Step 0.7: Composition Depth Check

ADR-0008 の compound / molecule / atom レイヤリングに対応した静的解析。skill 間の呼び出し関係の深さを計測し、Skill Graphs 2.0 が指摘した **compound ceiling (8-10 molecules 超で成功率 ~43%)** を超えそうな skill を検出する。

#### 手順

1. 対象スキルの SKILL.md を読み、以下のパターンを抽出する:
   - `Skill(skill: "...")` の明示的呼び出し
   - 「次に `/xxx` を実行する」「`/xxx` を呼ぶ」等の自然言語フレーズ
   - `Agent(subagent_type: "...")` の subagent 呼び出し
   - `Bash(command: "... skill ...")` での間接呼び出し（低信頼）
2. 抽出された呼び出し先をノード、呼び出し関係をエッジとして dependency graph を組む
3. 対象スキルを起点とした **最大 composition depth**（到達可能な最長パス）を数える
4. 結果を audit report Summary テーブルの **CompDepth** 列に記録する

#### 判定閾値

| depth | 分類 | アクション |
|-------|------|-----------|
| 1-2 | atom / simple molecule | 問題なし |
| 3-5 | complex molecule | 問題なし |
| 6-8 | compound | 注意。Success Criteria と Phase 境界が明確か確認 |
| 9+ | **over-ceiling** | $0.9^9 \approx 39\%$ 以下の成功率が想定される。分解 or 人間 drive 化を推奨 |

#### 補足

- 呼び出し先が存在しない skill (依存先が retire 済み) を検出したら「stale reference」として report に出す
- composition depth は「SKILL.md 上に記述された依存」のみ計測する。runtime でユーザーが手動チェインする場合は別物
- depth 9+ の skill は ADR-0008 の「compound は 1 本ずつ drive」原則に特に強く従うべき

### Step 1: Select target skills

どの batch を監査するかをユーザーに尋ねるか、カスタムのスキル一覧を受け付ける。指定がなければ両方の batch を対象にする。

### Step 2: Generate test prompts

スキルごとに、`evals.json` 形式でテストプロンプトを 3 つ作る。

1. **Clear-trigger** — このスキルの領域に間違いなく属するプロンプト
2. **Borderline** — このスキルとモデルの汎用能力との境目にあるプロンプト
3. **Domain-depth** — スキルが提供するはずの深い専門知識を要するプロンプト

#### プロンプト作成時の確認

1. **依頼文に skill 名を入れない** — 各 `prompt` に対象 skill の名前や `/skill-name` を書かない。モデルが skill を自力で選べるかを測るため
2. **実入力を少なくとも 1 つ含める** — 3 つのうち少なくとも 1 つは、過去に結果を直した実入力から作る（繰り返し直していた依頼や、修正前後が残っている入力）

#### `run_eval.sh` との関係（「skill 名を入れない」の効き方）

`scripts/run_eval.sh` の with_skill arm は、`--append-system-prompt` で skill パッケージ（SKILL.md と scripts/ / references/ / assets/）を**強制注入**する。`--skill` フラグは無く、モデルの選択に任せない。

そのため A/B の with_skill 側では、「依頼文に skill 名を入れない」こと自体は **skill の読み込み有無を測らない**。効く範囲は次のとおり:

- 依頼文を通常のユーザー依頼に近づける（skill 名をヒントにしない）
- without_skill arm で、プロンプト側の skill 名ヒントによる baseline の有利化を防ぐ
- Competing Pair Analysis / Full Trigger Conflict Scan など、モデルの skill 選択を測る経路では、skill 名を入れないことが直接効く

各スキルのプロンプトを `.skill-eval/{skill-name}/evals/evals.json` に保存する。

`run_eval.sh` はトップレベルの配列として読む (`jq '.[$i]'`)。`{"evals": [...]}` のようなオブジェクトで包むと `Cannot index object with number` で落ちる。

```json
[
  {
    "id": 1,
    "name": "clear-trigger",
    "prompt": "...",
    "expected_output": "..."
  },
  {
    "id": 2,
    "name": "borderline",
    "prompt": "...",
    "expected_output": "..."
  },
  {
    "id": 3,
    "name": "domain-depth",
    "prompt": "...",
    "expected_output": "..."
  }
]
```

### Step 3: Run A/B benchmark

スキルごとに eval harness を実行する。各プロンプトについて、スキルありとなしで `claude -p` を起動する。

```bash
bash ~/.claude/skills/skill-audit/scripts/run_eval.sh "{skill-name}" ".skill-eval/{skill-name}/evals/evals.json"
```

#### 任意: 3-arm 評価（terse-control）

スキルの真の付加価値を「Just tell the model to be terse」(簡潔にと指示するだけ) の効果と分離して測定したい場合、3-arm モードを使う。JuliusBrussee/caveman リポジトリの評価手法による。

**3 つの条件**:

- **arm A (baseline)**: プロンプトそのまま、スキルなし
- **arm B (terse-control)**: 「Answer concisely. No preamble, no summary.」のみ追加、スキルなし
- **arm C (with-skill)**: 通常の with-skill 実行

**解釈**:

| 比較 | 意味 |
|------|------|
| arm C − arm A | スキル全体の効果（従来の 2-arm delta） |
| arm C − arm B | **スキル固有の付加価値**（terse 指示で代替不可能な部分） |
| arm B − arm A | terse 指示だけで得られる効果（ベースライン補正） |

2-arm delta が大きくても arm C − arm B が小さい場合、そのスキルは「単に簡潔に書けと指示すれば代替可能」を意味する。過大評価を防ぐ重要な補正。

**起動方法（正式実装）**:

`aggregate.py --three-arm` が 3 つの arm JSON (A=baseline, B=terse, C=skill) を受け取り、`delta_skill_vs_terse` (C−B), `delta_terse_vs_baseline` (B−A), `delta_skill_vs_baseline` (C−A) を JSON で stdout に出力する。`run_eval.sh` は 2-arm 構造を返すので、Arm B (terse-control) のみ別 skill として 1 回追加実行し、その後 jq で arm 単位の JSON を抽出する。

```bash
SKILL_NAME=example-skill
EVALS=.skill-eval/${SKILL_NAME}/evals/evals.json
WORK=.skill-eval/${SKILL_NAME}
SC=~/.claude/skills/skill-audit/scripts

# 1. arm A (baseline = without_skill) と arm C (with_skill) を取得
bash "${SC}/run_eval.sh" "${SKILL_NAME}" "${EVALS}" "${WORK}/arm-ac"
python3 "${SC}/aggregate.py" "${WORK}/arm-ac/iteration-1" --skill-name "${SKILL_NAME}"

# 2. arm B (terse-control 専用 skill: "Answer concisely. No preamble, no summary." のみ)
#    対照群の skill は ~/.claude/skills (実体は dotfiles 内) に置かず、ワークスペース配下に作って EVAL_SKILL_DIR で渡す
TC="${WORK}/terse-control" && mkdir -p "$TC"
printf -- '---\nname: terse-control\ndescription: skill-audit 3-arm eval の対照群 (一時)\n---\n\nAnswer concisely. No preamble, no summary.\n' > "$TC/SKILL.md"
EVAL_SKILL_DIR="$TC" bash "${SC}/run_eval.sh" terse-control "${EVALS}" "${WORK}/arm-b"
python3 "${SC}/aggregate.py" "${WORK}/arm-b/iteration-1" --skill-name terse-control

# 3. 各 arm を単一 configuration の JSON に抽出 (aggregate.py --three-arm の入力形式)
jq '{configurations: [.configurations[] | select(.name=="without_skill")]}' "${WORK}/arm-ac/iteration-1/benchmark.json" > "${WORK}/arm_a.json"  # baseline
jq '{configurations: [.configurations[] | select(.name=="with_skill")]}'    "${WORK}/arm-b/iteration-1/benchmark.json"  > "${WORK}/arm_b.json"  # terse
jq '{configurations: [.configurations[] | select(.name=="with_skill")]}'    "${WORK}/arm-ac/iteration-1/benchmark.json" > "${WORK}/arm_c.json"  # skill

# 4. 3-arm 比較を計算
python3 "${SC}/aggregate.py" --three-arm "${WORK}/arm_a.json" "${WORK}/arm_b.json" "${WORK}/arm_c.json"
```

引数順序: `arm_a arm_b arm_c` = `baseline / terse / skill`。出力 JSON のキー: `delta_skill_vs_terse` (C−B) が小さい場合「terse 指示で代替可能」、`delta_terse_vs_baseline` (B−A) が大きい場合「terse 指示自体に効果あり」、`delta_skill_vs_baseline` (C−A) は 2-arm 互換の総合 delta。

**適用基準**: 出力スタイル系スキル（concise, persona, output-mode, rewrite 等）や「簡潔さ・文体で価値を出す」タイプのスキルに優先適用。複雑なワークフロー系（review, audit, epd 等）は 2-arm で十分。

**注意**: 3-arm は実行コスト 1.5 倍。Step 0.5 の Usage Tier で Dominant / Weekly に分類されたスキルから優先適用する。

**出典**: `docs/research/2026-04-11-caveman-genshijin-brevity-analysis.md`

### Step 4: Compare and grade

Step 3 が作った eval ディレクトリごとに、blind A/B 比較を実行する。

```bash
bash ~/.claude/skills/skill-audit/scripts/compare.sh ".skill-eval/{skill-name}/iteration-N/eval-{name}"
```

iteration 内のすべての `eval-*` サブディレクトリに対して実行する。

#### pass 後の確認（過適合チェック）

採点が pass したあと、次を確かめる。1 回の pass は根拠が弱い。

1. **判定基準の弱体化** — `expected_output`（grader）が、失敗を通すために緩められていないか
2. **テスト細部の写し込み** — eval ケース固有の細部が SKILL.md にコピーされていないか（弱い skill を良く見せる過適合）
3. **一貫性** — 同じ eval をさらに 3 回走らせ、合否が安定しているかを見る。どれかが fail したら失敗修正に戻る

出典: [How to use evals to make GitHub Copilot more effective](https://github.blog/ai-and-ml/github-copilot/how-to-use-evals-to-make-github-copilot-more-effective/)

### Step 5: Aggregate results

採点データをすべて集計し、ベンチマークのサマリにまとめる。

```bash
python3 ~/.claude/skills/skill-audit/scripts/aggregate.py ".skill-eval/{skill-name}/iteration-N" --skill-name "{skill-name}"
```

iteration ディレクトリに `benchmark.json` と `benchmark.md` ができる。

### Step 6: 結果を AutoEvolve に出力する

ベンチマークデータを AutoEvolve の学習システムに記録する。

```bash
python3 ~/.claude/skills/skill-audit/scripts/emit_benchmark.py ".skill-eval/{skill-name}/iteration-N/benchmark.json"
```

結果は `~/.claude/agent-memory/learnings/skill-benchmarks.jsonl` に追記される。

### Step 7: Generate audit report

全スキルのベンチマークが終わったら、結果を 1 つの監査レポートにまとめ、`docs/benchmarks/YYYY-MM-DD-audit.md` に出力する (下の Audit Report Format を参照)。

## Scale-Aware Execution

監査するスキルの数に合わせて並列度を調整する。

| Skills | 方針                                                                  |
| ------ | --------------------------------------------------------------------- |
| 1-2    | メインセッションで `run_eval.sh` を順に実行する                       |
| 3-6    | subagent で `run_eval.sh` を並列実行する (スキルごとに 1 つ)          |
| 7+     | 2 つの batch に分け、各 batch 内のスキルを並列に、batch 同士は順に実行する |

Step 4-6 (compare, aggregate, emit) は、そのスキルの eval が終わったあとにスキルごとに必ず順次実行する。

## Competing Pair Analysis

Batch 2 のスキルには、標準のベンチマークのあとに衝突検出を追加で行う。

1. **Extract descriptions** — 両スキルの SKILL.md frontmatter から description を読む
2. **Generate test queries** — テストクエリを 10 個作る。
   - スキル A は trigger するがスキル B は trigger しないはずのもの 5 個
   - スキル B は trigger するがスキル A は trigger しないはずのもの 5 個
3. **Test triggering** — クエリごとに `claude -p` を実行し、実際にどのスキルが trigger するかを確認する
4. **Measure overlap** — 誤ったスキルが trigger した、または両方が trigger したクエリの割合を計算する
5. **Recommend action** — 重複が 40% を超えたら、`skill-creator:skill-creator` の description 最適化フローによる description の書き直しを勧める

衝突の分析結果は、監査レポートの "Description Conflicts Detected" に含める。

## Full Trigger Conflict Scan

全スキルの Triggers フレーズを一括スキャンし、重複・曖昧性を検出する軽量モード。
A/B ベンチマーク不要で、description の静的解析のみで実行できる。

### 起動

`/skill-audit conflict-scan` または audit ワークフロー中に「衝突スキャンも実行」と指示。

### 手順

1. **全スキル description 収集** — `~/.claude/skills/*/SKILL.md` の frontmatter から `description` を全件抽出
2. **Trigger フレーズ抽出** — 各 description から `Triggers:` と `Do NOT use for:` のフレーズリストを分離
3. **重複検出** — 以下の3種の衝突を検出:
   - **完全一致**: 同一の Trigger フレーズが複数スキルに存在
   - **部分包含**: あるスキルの Trigger が別スキルの Trigger の部分文字列（例: "レビュー" vs "コードレビュー"）
   - **Do NOT use for 欠落**: Trigger が重複するペアで、片方に対応する `Do NOT use for` 排他が未定義
4. **テリトリーマップ生成** — スキル×ドメインのマトリクスを出力し、テリトリー境界を可視化
5. **レポート出力** — audit レポートの "Trigger Conflict Scan" セクションに結果を記載

### 出力テーブル

```markdown
## Trigger Conflict Scan

### 検出された衝突

| # | Type | Skill A | Skill B | 重複フレーズ | 推奨アクション |
|---|------|---------|---------|-------------|---------------|
| 1 | 完全一致 | review | simplify | "コードレビュー" | Do NOT use for を追記 |
| 2 | 部分包含 | spec | interview | "仕様" ⊂ "仕様書" | Trigger を具体化 |
| 3 | 排他欠落 | frontend-design | ui-ux-pro-max | "UI" | 双方に Do NOT use for を追記 |

### テリトリーマップ

| ドメイン | Primary Skill | Secondary | 境界明確？ |
|---------|--------------|-----------|-----------|
| コードレビュー | review | simplify | Yes |
| フロントエンド | frontend-design | ui-ux-pro-max | No → 要修正 |
```

### 判定基準

| 衝突タイプ | 深刻度 | アクション |
|-----------|--------|-----------|
| 完全一致 + 排他なし | **High** | 即座に description 修正が必要 |
| 部分包含 + 排他あり | **Low** | 監視のみ |
| 部分包含 + 排他なし | **Medium** | Do NOT use for 追記を推奨 |

## Gotchas Coverage Scan

スキル本文の `## Gotchas` セクション浸透率を監査し、`references/lessons-learned.md` からの昇格漏れを検出する。
A/B ベンチマークとは独立の軽量スキャン。`/skill-audit gotchas-scan` で単独実行、または通常の audit ワークフロー末尾で自動実行。

### 背景

Anthropic "Skills for Claude Code" (2026-04) は「Gotchas セクションが最も価値のある部分 — 時間とともに更新し続けるべき」と主張。
一方、現状の dotfiles では `references/lessons-learned.md` に 1 行 Gotcha が蓄積されていても、対応スキルの `## Gotchas` に昇格する経路がなく、
新規スキル作成時も `## Gotchas` の記述が義務化されていないため浸透率が低い。このスキャンはその乖離を定量化する。

### 手順

1. **Coverage 集計** — `~/.claude/skills/*/SKILL.md` を全件走査し、`## Gotchas` セクションの有無を数える:

   ```bash
   total=$(find ~/.claude/skills -name SKILL.md | wc -l)
   covered=$(grep -l '^## Gotchas' ~/.claude/skills/*/SKILL.md 2>/dev/null | wc -l)
   echo "Coverage: $covered / $total ($(( covered * 100 / total ))%)"
   ```

2. **Gotchas-less skill の抽出** — `## Gotchas` を持たないスキルを audit report に一覧化
3. **Promotion Backlog 検出** — `~/.claude/references/lessons-learned.md` の各行を走査し、スキル名への言及（例: `/review で`, `skill-creator の`）を抽出。該当スキルの `## Gotchas` に未反映なら「昇格候補」としてフラグ
4. **優先度付け** — 以下のいずれかに該当するスキルを「最優先追加対象」としてマーク:
   - Usage Tier が Dominant または Weekly（使用頻度が高い）
   - Guard 型（freeze, careful 等、失敗すると影響大）
   - Pipeline 型（review, absorb 等、複数フェーズで落ちる箇所が多い）

### 判定基準

| 状況 | アクション |
|------|-----------|
| Coverage < 40% | 全スキルに `## Gotchas` 追加を次回 audit 目標とする |
| 40% ≤ Coverage < 70% | Dominant/Weekly スキルから優先追加 |
| Coverage ≥ 70% | 個別のギャップ補填のみ |
| Promotion backlog ≥ 3 件/スキル | そのスキルを次回改善最優先 |

### 出力テーブル

```markdown
## Gotchas Coverage Scan

### サマリ

- 全スキル: 92 件
- `## Gotchas` あり: 23 件 (25%)
- Promotion backlog (lessons-learned 未反映): 14 件

### Gotchas 未整備スキル（Dominant/Weekly のみ）

| Skill | Usage Tier | Archetype | 推奨 Gotchas ソース |
|-------|-----------|-----------|--------------------|
| review | Weekly | Pipeline | lessons-learned: "レビュー中 Edit/Write 禁止" |
| absorb | Weekly | Pipeline | lessons-learned: "Already=存在≠品質保証" |

### Promotion Backlog（lessons-learned → ## Gotchas 昇格候補）

| lessons-learned 行 | 対象スキル | 既存 Gotchas に含まれるか |
|-------------------|-----------|-------------------------|
| "git commit --no-verify は絶対禁止" | commit | No → 追加推奨 |
| "hook 正規表現で \\b を使うと日本語で誤動作" | hook-debugger | Yes |
```

### 昇格ワークフロー（ユーザー向けガイド）

lessons-learned.md の 1 行 Gotcha をスキルの `## Gotchas` に昇格させる標準フロー:

1. **引用**: lessons-learned.md の該当行を `## Gotchas` にコピー
2. **文脈化**: 「なぜそのスキルで発生するか」を 1 行追加
3. **対処**: 回避策を 1 行で明示（lessons-learned に既にあるはず）
4. **verify 行の残存**: `references/lessons-learned.md` 側は削除せず残す（他スキルが参照する可能性があるため）

> **原則**: lessons-learned = 全体台帳、`## Gotchas` = スキル固有の実行時ガイド。両方に残して良い（単一責任ではなく、視点違いの冗長）

## Failure → Skill Loop

`failure-taxonomy.md` と `edit-failure-tracker.py` で失敗は計測できるが、
skill 候補化の手順は別に必要。audit の Promotion Backlog と並行して次を行う:

1. session_events / CI から証拠付き失敗を集める（証拠なしは候補にしない）
2. FM / `failure_pattern` でクラスタする
3. architecture → lint/hook/test → skill の順で durable artifact を選ぶ
4. 候補カードを書き、`/skill-audit` A/B または fixture で eval する
5. **No proof, no merge**（`docs/agent-harness-contract.md` Merge Criteria）

詳細手順・出典・caveat: [`references/failure-to-skill-loop.md`](references/failure-to-skill-loop.md)

## Audit Report Format

次のテンプレートで、`docs/benchmarks/YYYY-MM-DD-audit.md` にレポートを生成する。

```markdown
# Skill Audit Report — YYYY-MM-DD

## Summary

| Skill   | Safety | Comp. | Exec. | Maint. | Cost | Quality (with) | Quality (baseline) | Delta | Recommendation |
| ------- | ------ | ----- | ----- | ------ | ---- | -------------- | ------------------ | ----- | -------------- |
| skill-a | Good   | Good  | Avg   | Good   | Good | 7.5            | 6.0                | +1.5  | Keep           |
| skill-b | Avg    | Poor  | Good  | Avg    | Good | —              | —                  | —     | Improve (5D)   |

## Recommendations

### Retire

- **skill-b** — Degrades quality (delta: -0.5). Consider removing or reworking.

### Improve

- **skill-c** — Marginal difference (delta: +0.2). Needs description or content refinement.

### Keep

- **skill-a** — Clearly improves quality (delta: +1.5).

## Description Conflicts Detected

| Pair                             | Overlap % | Detail                                     |
| -------------------------------- | --------- | ------------------------------------------ |
| frontend-design vs ui-ux-pro-max | 60%       | 6/10 queries triggered both or wrong skill |
```

## K-Variant Testing (RLOO/GRPO)

スキル設定の K>=3 個 variant を `aggregate_benchmark.py --variants` で比較し、
RLOO/GRPO advantage で最適 variant を特定する。

詳細手順 + RLOO Advantage 解釈ガイド (4 段階閾値): [`references/k-variant-testing.md`](references/k-variant-testing.md)

## Output Locations

| Artifact                   | Path                                                      |
| -------------------------- | --------------------------------------------------------- |
| Benchmark data (per skill) | `.skill-eval/{skill-name}/iteration-N/benchmark.json`     |
| Audit report               | `docs/benchmarks/YYYY-MM-DD-audit.md`                     |
| AutoEvolve learnings       | `~/.claude/agent-memory/learnings/skill-benchmarks.jsonl` |

## Agent Consolidation Scan

エージェント数の肥大化を防ぎ、統合候補を検出する。`/skill-audit consolidation` で単独実行、または通常の audit ワークフロー末尾で自動実行。
ドメイン重複 + 使用頻度 + 出力種別直交性の 3 軸で統合候補を判定する。

詳細手順 (Orthogonality Check + 出力テーブル + 判定基準): [`references/agent-consolidation.md`](references/agent-consolidation.md)

## Gotchas

- **統計的検出力不足**: 反復回数を増やしても検出力はほとんど買えない。独立タスク数と反復回数を分けて報告し、増やすなら反復ではなくタスクを増やす。外部実測では独立タスク 17 件 × 3 反復で 30pp の効果ですら検出率 57%、反復を 3→10 に増やしても 15pp 効果の検出力は 13%→58% で頭打ちだった (arXiv:2607.27250)。必要件数はタスクの分散で変わるので、この論文の数値をそのまま自分の閾値にしない
- **床/天井への張り付き**: baseline の pass rate が 0 か 1 に張り付いたタスクでは、どんな介入も差を出せない。A/B の前に baseline の pass rate 分布を見て、0 < pass < 1 のタスクが含まれているかを確認する。ここでいう borderline は Step 2 の borderline プロンプト (ドメイン境界の類型) とは別物で、**その skill の pass rate が中間帯にあるタスク**を指す。同じタスクでもモデルが変われば帯から外れるため、モデル更新後は分布を取り直す
- **cherry-pick 結果**: 成功ケースだけ報告するバイアス。失敗ケースも含めた全結果を評価
- **description conflict 誤検知**: 似た description でも対象ドメインが異なれば競合しない。Do NOT use for を確認
- **退役判断の早まり**: 使用頻度が低くても特定シナリオで重要なスキルがある。頻度だけで判断しない

## Skill Assets

- `templates/audit-report.md` — 監査レポートのテンプレート (日付、サマリ表、description の衝突、推奨事項)
