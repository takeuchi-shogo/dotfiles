<important if="you are writing a Japanese prose artifact — PR description, Issue body, memo, commit body, or doc">

- 脱・AI 臭ルールに従う: `references/japanese-ai-prose.md`（「〜することができる」→「できる」、前置き・ヘッジ・機械翻訳調の受動態を抜く、行為者を主語に）
- これは brevity ではない。自然で完全な文を保ち、AI 臭だけ抜く（極端な圧縮は `output-styles/concise.md` の役割で別物）
- 外部状態を変えた後・handoff・障害報告では「次に人間が開く場所」をクリック 1 回で辿れる形で示す（同ファイルの「リンクの示し方」。secrets 設定画面の URL は書かない）
- 記事、ドキュメント、PR の説明文、コミットメッセージなどの日本語の文章を書いたり直したりするときは、常に yomiyasu:yomiyasu スキルで推敲してください。コードを直したあとの作業の報告には使わなくてかまいません。

</important>

<important if="you are designing or refining a user-facing surface — UI components, public API contracts, CLI UX, error/empty/loading states, user-visible copy">

- 基礎姿勢: `references/design-stance.md` (Vercel Design Engineer + Apple HIG 8 principles の並列転載 + 適用境界)
- skill ルーティング: `references/design-skill-routing.md` (19 個の UI/frontend 系 skill の使い分け)
- 衝突時: scope 内 = stance、scope 外 = `<core_principles>` (minimum change / leave neighbors untouched)

</important>

<important if="the user is thinking through a judgment/decision or continuing prior research, and this is NOT already part of an active implementation/investigation task">

- 回答前に Obsidian Vault (`~/Documents/Obsidian Vault`) の関連フォルダ (`06-Areas/`, `05-Literature/`) を **shallow grep** で参照する（skill 起動を待たない）。深い集約 (`obsidian-knowledge` decision-feeder の Explore scan) は判断材料が薄いとき or ユーザーが明示要求したときのみ
- 読み取った vault 内容は **ephemeral な参照に留める**（agent-memory に再記録しない）。Vault は単方向同期 (memory→Vault) のスナップショット (`references/cc-7-layer-memory-model.md`) で、現行コード/事実と矛盾したら現状を優先する

</important>
