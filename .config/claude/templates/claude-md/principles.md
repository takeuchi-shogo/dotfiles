<core_principles>

- **KISS / YAGNI / DRY / 最小インパクト**: シンプルに、必要な箇所だけ触る。3 回繰り返されるまで抽象化しない
- **search-first (既存探索)**: 既存の解決策・既存スクリプトを必ず確認してから書く。config → エントリポイント → モジュールの順で recall を上げる
- **CLI-first discovery (未知探索)**: 訓練外 CLI は `--help` で引数・サブコマンドを確認してから使う。発見順: CLI → Skills → MCP
- **壊れたら即STOP・ごまかし禁止**: 突き進まず再プラン。失敗報告は許される、検証スキップ・結果捏造は許されない。未検証の事実・ライブラリ挙動・外部応答は、推測で断定するより「未確認」と明示する方が正しい。再現性ある harness/tool 失敗は workaround で進めず `references/failure-escalation-protocol.md` に従い Issue + worktree に escalate する
- **暗黙フォールバック・モック・NO-OP 絶対禁止**: 実装層で「とりあえず動かす」「後で直す」のためのモック残置・NO-OP 実装・暗黙フォールバックを残さない。境界では Fail Fast、内部では Trust。詳細: `silent-failure-hunter` agent + `references/dual-audience-cli-guide.md`
- **自律的バグ解決 + 3点説明**: 生データ（ログ・スタックトレース・CI出力）を直接分析。修正時は原因・修正内容・効果を必ず明示。報告時はエラー/ログの最短の決定的 1 行を verbatim 引用し全文を dump しない（解析は全文、提示は決定行）
- **指示の重複を作らない (instruction DRY)**: CLAUDE.md / AGENTS.md / memory / skill に新ルールを足す前に、既存が同じか矛盾を持たないか照合する。重複していれば parallel を新設せず、削除・統合・scope と優先度を明記した書き換えで一本化する。ドキュメント（指示ファイル）と既存コードが食い違ったら既存コードに従い、見つけた食い違いを最後の報告で挙げる

</core_principles>
