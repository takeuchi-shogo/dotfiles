---
name: go-google-style-guide
description: >
  Google Go Style Guide の「Guide」(原則とコアルール) に沿って Go を書く・レビューする。
  clarity > simplicity > concision > maintainability > consistency の優先順位と、
  gofmt・MixedCaps・行長・命名・local consistency の判断基準を扱う入口 skill。
  Triggers: 'Google Go スタイル', 'Go style guide', '読みやすい Go', 'Go のスタイルレビュー', 'least mechanism'.
  Do NOT use for: 具体的な命名・コメント・エラー等の決定事項 (use go-google-style-decisions)、
  実践パターン (use go-google-best-practices)、Uber 規約 (use go-uber-style-guide)、
  設計・本番運用 (use go-senior-developer)。
origin: external
---

# Google Go Style Guide の原則とコアルール

Google の Go スタイルを、読みやすい Go を書く・レビューするための判断基準として使う。
本文は要約で、根拠は `references/guide.md`（原則・コアルール）と `references/index.md`（3 文書の位置づけ）にある。迷ったらそこを開く。

## 3 文書の位置づけ

Google の Go スタイルは 3 文書で構成され、この skill が扱うのは最初の Guide だけ。

| 文書 | 役割 | 対応する skill |
|------|------|----------------|
| Guide | normative かつ canonical。原則とコアルール | この skill |
| Decisions | normative だが non-canonical。個別論点の決定事項 (命名・コメント・エラー等) | go-google-style-decisions |
| Best Practices | non-normative かつ non-canonical。実践パターン | go-google-best-practices |

Normative / Canonical の区分は overview (`references/index.md` の `About` の表) のとおり。Guide は Yes / Yes、Decisions は Yes / No、Best Practices は No / No。
Decisions や Best Practices が Guide と食い違ったら、Guide を優先する。
詳細な個別規則 (具体的な命名規則など) は Decisions が扱う。ただし Guide も命名のコア原則を定めており、詳細だけを Decisions に回している。
個別規則については該当する sibling skill を開く。

## スタイル原則 (優先順位順)

読みやすいコードの属性を、重要な順に並べたもの (guide.md `Style principles`)。
トレードオフが出たら、上位を優先する。

1. Clarity: 目的と理由が読み手に伝わる。書きやすさより読みやすさを取る (`Clarity`)。
   - 何をしているかが不明なら、名前・コメント・空白・関数分割で補う。
   - 理由 (why) は名前で伝わらなければコメントに書く。言語の癖 (ループ変数を捕捉するクロージャなど) や業務ロジックの癖が対象。
   - コードが言っていることの言い換えコメントは、かえって読みにくくする。what ではなく why を書く。
2. Simplicity: 目的を最も単純な方法で達成する (`Simplicity`)。
   - 上から下へ読める。それより前のコードを覚えていなくても読める。不要な抽象化層がない。
   - 複雑さが必要なら意図して足し、理由を文書化し、テストと example で使い方を示す。
   - 目的が単純なのに複雑になったら、実装を見直す合図とする。
   - Least mechanism (`Least mechanism`): 同じことを表す手段が複数あるなら、最も標準的な道具を選ぶ。
     順序は言語の core construct (channel・slice・map・loop・struct)、標準ライブラリ、社内の core library、新規依存の順。
     例: 集合の所属判定は `map[string]bool` で足りることが多い。テストでフラグ値を差し替えるなら `flag.Set` ではなく束縛先の変数を直接上書きする。
3. Concision: signal-to-noise 比が高い (`Concision`)。
   - 繰り返し・余計な構文・不透明な名前・不要な抽象化・空白がノイズになる。
   - 繰り返しは table-driven test のように共通部を括り出す。
   - `if err := doSomething(); err != nil` のような定番の形は読み手がすぐ理解できる。
     これと紛らわしいが違う形 (`err == nil` など) には、違いに気づけるようコメントを付ける。
4. Maintainability: 後から安全に変更できる (`Maintainability`)。
   - コードは書かれる回数よりずっと多く変更される。API は無理なく拡張できる形にする。
   - 仮定を明示し、問題の構造に沿った抽象化を選ぶ。不要な結合や使われない機能を持ち込まない。
   - interface や型で抽象化すると、文脈の情報が読み手から見えなくなる。コストに見合う利益があるか確かめる。
   - 1 文字の違い (`=` と `:=`、見落としやすい `!`) で意味が変わる行は、書き分けるか注意コメントを付ける。
   - 重要なロジックやエッジケースを隠すヘルパーを作らない。
   - 同じ概念の引数名・レシーバー名は揃えて、名前を予測可能にする。
   - 依存 (暗黙・明示とも) は減らす。内部実装や文書化されていない挙動に依存しない。
5. Consistency: 広い codebase、チーム/パッケージ、同一ファイル内で似たコードと同じ見た目・挙動にする (`Consistency`)。
   - 上位 4 原則を覆さない。ほかの原則で優劣がつかないときだけ、consistency で決める。
   - 最も直接に重要なのはパッケージ内の一貫性。ただし文書化されたスタイル原則やグローバルな一貫性は上書きできない。

## コアルール

Go コード全般に期待される最低限の規則 (guide.md `Core guidelines`)。

- Formatting: 全ソースは `gofmt` の出力に従う。生成コードも原則整形する (`Formatting`)。
- MixedCaps: 複数語の名前は `MixedCaps` / `mixedCaps`。アンダースコアは使わない (`MixedCaps`)。
  - 定数は export なら `MaxLength`、unexport なら `maxLength`。`MAX_LENGTH` や `max_length` にしない。
  - ローカル変数は unexported 扱いで頭文字を決める。
  - 例外は生成された Protocol Buffer の API と、OS 向け標準ライブラリ interface (`syscall` の定数など)。人間が書くコードはより高い基準で見る。
- Line length: 固定の上限はない (`Line length`)。長いと感じたら、折るより先にリファクタを考える。
  それ以上短くするのが現実的でなければ、長いまま残してよい。次の 2 箇所では折らない。
  - インデントが変わる前 (関数宣言や条件式の直前)
  - 長い文字列 (URL など) を収めるための分割
- Naming: 使う側から見て繰り返しに感じない、文脈を踏まえる、すでに明らかな概念を繰り返さない (`Naming`)。
  具体的な規則は Decisions の naming 節が扱う。
- Local consistency: Guide に規定がない論点は、書き手が好きに選んでよい。
  ただし近傍のコード (同一ファイル・パッケージ、場合によってはチームやプロジェクトのディレクトリ) が一貫した立場を取っていれば、それに合わせる (`Local consistency`)。
  - 有効な例: エラー出力に `%s` と `%v` のどちらを使うか、mutex の代わりに buffered channel を使うか。
  - 無効な例: 行長の制限、assertion ベースのテストライブラリの使用。
  - 変更が既存の逸脱を悪化させる、逸脱が見える API を増やす、逸脱を含むファイルを増やす、実際のバグを持ち込む場合は、local consistency を理由にできない。
    既存側の整理、事前のリファクタ、悪化させない代替案のどれかを取る。

## 優先順位 (リポジトリの規約との関係)

- このスキルの運用ルール (guide.md の規定ではない): 対象リポジトリの明示的な規約・linter 設定が先。Google スタイルはそれに反しない範囲で適用する。
- 既存コードへの追従は、Guide に規定がない論点で近傍のコードが一貫した立場を取っている場合に限る (行長制限など、local style で覆せない論点もある)。
- このスキルの運用ルール (guide.md の規定ではない): 競合する規則を混在させず、対象リポジトリが採用する規約に従う。Uber 規約を採用するリポジトリなら go-uber-style-guide に従う。
- Guide に規定がない論点は local consistency に従う。Guide に書いてあることを local consistency で覆さない。

## レビューでの使い方

違反を指摘するときは、guide.md の節名を添える。例: 「`Line length`: 関数宣言の前で折っている。折らずに残すか、引数をまとめる」。
複数の原則が衝突するときは、上の優先順位を根拠として示す。
Guide の外にある論点 (エラー処理の作法、doc comment の書式、interface の置き場所など) は、
Guide にない以上ここでは断定せず、go-google-style-decisions か go-google-best-practices を開く。

## 出典・ライセンス

- 原典: Google Go Style Guide「Guide」 https://google.github.io/styleguide/go/guide
  (upstream: https://github.com/google/styleguide, commit `8bdadbb0732b387aaa26f553dd9033484d1a2071`, 2026-11-19 時点の固定版: https://github.com/google/styleguide/blob/8bdadbb0732b387aaa26f553dd9033484d1a2071/go/guide.md )
- ライセンス: CC-BY 3.0 (`references/LICENSE`)。`references/guide.md` と `references/index.md` は原文の収録。
- この SKILL.md は原文を独立に要約した日本語で、翻訳ではない。
- 構成は https://github.com/metalagman/agent-skills/tree/master/go-google-style-guide を参考にした。文面と規則の選定は原文にもとづき、独自に書いた。
