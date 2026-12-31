---
name: react-best-practices
description: >
  Vercel の React / Next.js 性能ガイド (70 ルール) の日本語索引。ウォーターフォール解消、バンドル削減、
  RSC・Server Actions、クライアントのデータ取得、再レンダー削減、描画性能の規則を、影響の大きい順に引く。
  Triggers: 'React 性能', 'Next.js 最適化', '再レンダー', 'バンドルサイズ', 'ウォーターフォール', 'RSC',
  'React best practices', 'Vercel React'.
  Do NOT use for: 見た目・UX のデザイン判断 (use frontend-design:frontend-design / ui-ux-pro-max)、
  TypeScript の型設計 (use typescript-best-practices)、実ブラウザでの動作確認 (use webapp-testing)。
origin: external
---

# React Best Practices (Vercel)

Vercel Engineering の React / Next.js 性能ガイドを、コードの作成・修正・レビューで引けるようにした索引。
各ルールの理由と Incorrect / Correct のコード例は `references/rules/<ルール名>.md` にある。判断に迷ったらそのファイルを開く。

## 優先順位

1. `~/.claude/rules/react.md` の規約がこのガイドより優先する。特に `useEffect` の直書きは禁止で、許されるのは `useMountEffect` だけ。ルールのコード例の多く (17 ファイル) は `useEffect` を使っている。例をそのまま写さず、`rules/react.md` の代替パターン (インライン計算、データ取得ライブラリ、イベントハンドラ、`useMountEffect`、`key` によるリセット) と `useEffectEvent` に読み替える。依存配列そのものを扱う `rerender-dependencies` と `advanced-effect-event-deps` は、`useMountEffect` の中では当てはまる場面が少ない。
2. そのリポジトリの既存の規約・構成・依存を優先する。ルールの一部は `better-all`、SWR (`useSWRSubscription` を含む)、`lru-cache` を前提にしている。リポジトリが使っていない依存を、ルールのためだけに追加しない。同じ効果を既存の手段 (`Promise.all`、使っているデータ取得ライブラリ) で得られるならそちらを使う。
3. カテゴリは影響の大きい順に並んでいて、上のカテゴリほど効果が大きい。ウォーターフォールとバンドルを直す前に、`js-` の微細な最適化に時間を使わない。
4. 個々のルールの影響度は各ファイルの frontmatter `impact:` にあり、カテゴリの影響度と一致しないことがある (例: `server-dedup-props` は LOW)。
5. 上流は前提のバージョンを書いていないが、新しい React / Next.js にしかない API を使うルールがある。`<Activity>`、`useEffectEvent` (React 19.2 以降。`rules/react.md` による)、`after()`、React DOM の resource hints はバージョンによって使えない。`package.json` のバージョンを確かめてから勧める。
6. `rerender-` と `js-` のルールは計測で効果を確かめられる箇所にだけ使う。`rules/react.md` は React Compiler を既定にしている。Compiler が有効なら、`memo` / `useMemo` / `useCallback` を手で足すルール (`rerender-memo`、`rerender-memo-with-default-value` など) は、Compiler が外せなかった箇所にだけ使う。

7. 次の 3 つのルールのコード例は、性能の説明のために、セキュリティ上まずい書き方を含んでいる。そのまま写さない。
   - `server-after-nonblocking` の例は session cookie の生の値をログに渡している。ログには cookie やトークンの値を入れず、検証済みのユーザー ID などにする。
   - `server-cache-lru` の例はユーザーのデータをリクエストをまたぐキャッシュに 5 分置く。権限の判定に使うデータやユーザーごとの機微なデータは置かない。置くなら、呼び出し側で毎回認可する。
   - `rendering-hydration-no-flicker` は認証状態にも使えると書いているが、`dangerouslySetInnerHTML` の `__html` は静的な文字列に限り、値を埋め込まない。認証状態はこの方法で扱わない。

## レビューでの使い方

指摘にはルール名を添える。例:「`async-parallel` に反する。互いに依存しない 2 つの await が直列になっている」。
1 つのファイルで指摘が多いときは、カテゴリの優先順位の高いものから挙げる。

## 1. ウォーターフォールの解消 (CRITICAL, `async-`)

直列の await は 1 回ごとにネットワーク遅延をまるごと足す。性能問題の最大の原因。

- `async-parallel`: 互いに依存しない非同期処理は `Promise.all()` で並列にする。
- `async-dependencies`: 一部だけ依存関係がある処理は、各タスクを開始できる最も早い時点で始める (ガイドは `better-all` を使う)。
- `async-defer-await`: await は値を実際に使う分岐の中へ移す。使わない分岐で待たない。
- `async-cheap-condition-before-await`: フラグやリモート値を await する前に、安い同期条件を先に判定する。
- `async-api-routes`: API ルートでは promise を早く開始し、await は遅くする。
- `async-suspense-boundaries`: Suspense の境界を置き、遅いデータを待たずに残りをストリーミングする。

## 2. バンドルサイズの削減 (CRITICAL, `bundle-`)

初期バンドルを減らすと Time to Interactive と LCP が改善する。

- `bundle-barrel-imports`: barrel ファイル (`index.ts` の再 export) を経由せず、実体のモジュールから直接 import する。
- `bundle-analyzable-paths`: import やファイルシステムのパスは静的に解析できる形にし、バンドルやトレースが広がるのを防ぐ。
- `bundle-dynamic-imports`: 重いコンポーネントは `next/dynamic` で動的に読み込む。
- `bundle-defer-third-party`: 分析・ログ系のサードパーティはハイドレーションの後に読み込む。
- `bundle-conditional`: 機能が有効になったときだけモジュールを読み込む。
- `bundle-preload`: hover / focus などユーザーの意図が見えた時点で先読みする。

## 3. サーバー側の性能 (HIGH, `server-`)

- `server-auth-actions`: Server Actions は API ルートと同じく、関数の中で認証・認可を確かめる。性能ではなくセキュリティの規則だが、このカテゴリに入っている。
- `server-cache-react`: リクエスト内の重複呼び出しは `React.cache()` でまとめる。
- `server-cache-lru`: `React.cache()` はリクエストをまたがない。複数リクエストで共有するデータは LRU キャッシュに置く。
- `server-dedup-props`: RSC の props で同じデータを二重にシリアライズしない。
- `server-hoist-static-io`: フォントやロゴなど静的な I/O はモジュールのトップレベルに出す。
- `server-no-shared-module-state`: リクエストごとのデータをモジュールレベルの可変状態に置かない。RSC / SSR では別のリクエストに漏れる。
- `server-serialization`: Client Component に渡すデータを必要な分だけに絞る。
- `server-parallel-fetching`: コンポーネントの構成を変えて、データ取得を並列にする。
- `server-parallel-nested-fetching`: 項目ごとのネストした取得は項目単位でつないだうえで `Promise.all` に入れる。
- `server-after-nonblocking`: レスポンスを返した後でよい処理 (ログ、分析) は `after()` で行う。

## 4. クライアント側のデータ取得 (MEDIUM-HIGH, `client-`)

- `client-swr-dedup`: SWR でリクエストの重複排除・キャッシュ・再検証を行う。
- `client-event-listeners`: グローバルなイベントリスナーはコンポーネントのインスタンスごとに登録せず、`useSWRSubscription()` で共有する。
- `client-passive-event-listeners`: `preventDefault()` を呼ばない touch / wheel のリスナーに `{ passive: true }` を付け、スクロールの遅れをなくす。独自のスワイプやズームなど `preventDefault()` が要るリスナーには付けない。
- `client-localstorage-schema`: localStorage のデータにはバージョンを付け、最小限にする。トークンや個人情報は保存しない。

## 5. 再レンダーの削減 (MEDIUM, `rerender-`)

- `rerender-defer-reads`: コールバックの中でしか使わない状態を購読しない。
- `rerender-memo`: 重い処理はメモ化したコンポーネントに切り出す。
- `rerender-memo-with-default-value`: メモ化したコンポーネントの非プリミティブなデフォルト引数は、定数として外に出す。
- `rerender-dependencies`: effect の依存配列にはプリミティブを入れ、範囲を狭める。
- `rerender-derived-state`: 連続的に変わる値ではなく、そこから導いた真偽値を購読する (幅ではなく `isMobile`)。
- `rerender-derived-state-no-effect`: 導出できる状態は effect で同期せず、レンダー中に計算する。
- `rerender-functional-setstate`: 関数形式の setState を使い、コールバックを安定させる。
- `rerender-lazy-state-init`: 初期値の計算が重いなら `useState` に関数を渡す。
- `rerender-simple-expression-in-memo`: 結果がプリミティブになる単純な式を `useMemo` で包まない。
- `rerender-split-combined-hooks`: 依存が独立した計算は、別々のフックに分ける。
- `rerender-move-effect-to-event`: ユーザー操作に応じた処理は effect ではなくイベントハンドラに書く。
- `rerender-transitions`: 急がない更新は `startTransition` で行う。
- `rerender-use-deferred-value`: 重い派生レンダーは `useDeferredValue` で遅らせ、入力の応答性を保つ。
- `rerender-use-ref-transient-values`: 頻繁に変わるが描画に使わない値は `useRef` に置く。
- `rerender-no-inline-components`: コンポーネントの中でコンポーネントを定義しない。毎回別の型になり、再マウントされる。

## 6. 描画の性能 (MEDIUM, `rendering-`)

- `rendering-animate-svg-wrapper`: SVG 要素そのものではなく、包む div をアニメーションさせる。
- `rendering-content-visibility`: 長いリストには CSS の `content-visibility` を使う。
- `rendering-hoist-jsx`: 静的な JSX はコンポーネントの外に出す。
- `rendering-svg-precision`: SVG の座標の精度を落とす。
- `rendering-hydration-no-flicker`: クライアントだけにあるデータ (テーマなど) は、インラインスクリプトでハイドレーション前に反映し、ちらつきを防ぐ。
- `rendering-hydration-suppress-warning`: 不一致が想定どおりの箇所 (時刻など) に限り、警告を抑制する。
- `rendering-activity`: 表示・非表示の切り替えに `<Activity>` を使い、状態を保つ。
- `rendering-conditional-render`: 条件が `0` や `NaN` になりうるなら `&&` ではなく三項演算子を使う。`0` が描画されてしまう。
- `rendering-usetransition-loading`: ローディング状態を手で管理せず `useTransition` を使う。
- `rendering-resource-hints`: React DOM の resource hints (`preload`、`preconnect` など) で先読みする。
- `rendering-script-defer-async`: script タグには `defer` か `async` を付ける。

## 7. JavaScript の性能 (LOW-MEDIUM, `js-`)

ホットパスで計測して効く箇所にだけ使う。

- `js-batch-dom-css`: レイアウトスラッシングを避ける。CSS の変更はクラスか `cssText` でまとめる。
- `js-index-maps`: 繰り返し引く配列からは `Map` を作る。
- `js-cache-property-access`: ループ内のプロパティアクセスを変数に置く。
- `js-cache-function-results`: 同じ引数での関数の結果をモジュールレベルの `Map` にキャッシュする。
- `js-cache-storage`: localStorage / sessionStorage / `document.cookie` の読み出しをメモリにキャッシュする。
- `js-combine-iterations`: 何段もの filter / map を 1 回のループにまとめる。
- `js-length-check-first`: ソートや深い比較の前に、配列の長さを比べる。
- `js-early-exit`: 関数は早期 return で抜ける。
- `js-hoist-regexp`: 正規表現の生成をループの外に出す。
- `js-min-max-loop`: 最小・最大はソートせずにループで求める。
- `js-set-map-lookups`: 存在確認には `Set` / `Map` を使う。
- `js-tosorted-immutable`: 元の配列を変えない `toSorted()` を使う。
- `js-flatmap-filter`: map と filter を `flatMap` の 1 回にまとめる。
- `js-request-idle-callback`: 急がない処理は `requestIdleCallback` でブラウザの空き時間に回す。

## 8. 発展的なパターン (LOW, `advanced-`)

- `advanced-effect-event-deps`: `useEffectEvent` が返した関数を effect の依存配列に入れない。
- `advanced-event-handler-refs`: effect が購読し直すべきでないハンドラは ref に入れる。
- `advanced-init-once`: アプリ全体の初期化はマウントごとではなくアプリの読み込みで 1 回だけ行う。
- `advanced-use-latest`: 最新値を参照するコールバックは `useEffectEvent` で安定させ、依存配列に入れずに済ませる。

## 出典とライセンス

- 元のガイド: vercel-labs/agent-skills の `skills/react-best-practices` https://github.com/vercel-labs/agent-skills/tree/main/skills/react-best-practices (commit `5a37a6329fbad3666c3207392a6a7c0110e92efb`, 2026-12-01 取得)。上流の SKILL.md の frontmatter に `license: MIT`、author は Vercel とある。リポジトリに LICENSE ファイルはなく、ルートの `package.json` にも `license` はない。複製すべき著作権表示が上流にないため、LICENSE は同梱していない。
- `references/rules/` は上流 `rules/` の複製。執筆者向けの `_template.md` と `_sections.md` は除いた。全ルールをつないだ生成物 `AGENTS.md` は `rules/` と同じ内容なので同梱していない。
- この SKILL.md は上流のルールを読んで書いた日本語の索引で、上流の SKILL.md の翻訳ではない。
