# コード品質

読む人が上から下に追って理解できるコードを書く。迷ったら、短さや設計の立派さより、初見で読める方を選ぶ。

## 単純に書く

- 依頼を満たす最小のコードを書く。層、interface、設定項目、汎用化は、具体的な利用箇所が 3 つ現れてから足す
- 既存のコードの書き方に合わせる。その場所で使われていないパターンを持ち込まない
- 間接参照より直接の呼び出しを選ぶ。分岐が 2〜3 個なら if / switch のまま書く。dispatch table やポリモーフィズムは、分岐が増え続けて読めなくなってから考える
- 既存のコードに手本がない書き方は、その言語の慣用に従う（Python ならリスト内包表記、Go なら素直な for ループ）
- 詰め込んだ 1 行より、意味のある名前を付けた変数 2 行を選ぶ。名前が何も足さない中間変数は置かない
- 外部から来るデータ（リクエスト、DB の行、ファイル、環境変数、外部 API の応答）は境界で検証し、その内側では型と呼び出し元を信頼する。同じ値への検証や null チェックを重ねない
- 認可の判定と、パス・SQL・HTML・URL に値を渡す直前の安全性は、この「重ねない」の対象外。decode や正規化のあとは、その形で検証し直す（`rules/common/security.md`）
- 値は名前付き定数としてコードに置く（`MAX_RETRIES = 3`）。設定ファイルや環境変数に出すのは、環境ごとに違う値とシークレットだけ

抽象化を足す前に「これを入れなかったら何が困るか」に具体的に答える。答えられなければ入れない。
用途が 1 つしかない Strategy / Factory / Builder / Observer は、関数 1 つで書く。

```python
# NG: 単純な割引計算に Strategy pattern を導入
class DiscountStrategy(ABC): ...
class PercentageDiscount(DiscountStrategy): ...
class FlatDiscount(DiscountStrategy): ...
class DiscountContext: ...

# OK: 関数で十分
def apply_discount(price: float, discount_type: str, value: float) -> float:
    if discount_type == "percentage":
        return price * (1 - value / 100)
    return price - value
```

## 関数とファイル

- 関数の責務を一文で言えなければ分割する。一文で言えるなら、長くても分割しない
- アンハッピーパスを early return で先に追い出し、ネストを浅く保つ
- 分割を考える目安は、関数が 1 画面（50 行前後）に収まらなくなったときと、ファイルが 800 行を大きく超えたとき。行数を満たすためだけに分割しない
- 既定は immutable。mutable の方が読みやすい箇所（BFS のキュー、蓄積するループ）では mutable を使う
- 同じ構造を 3 か所に書いたら共通関数にする。2 か所までは複製のままにする
- すでに大きい関数に処理を足すときは、足す分を新しい関数に切り出す。既存部分の分割は実装せず、別に提案する

```typescript
// NG: 深いネスト
if (user) {
  if (user.isActive) {
    if (user.hasPermission) {
      doWork(user);
    }
  }
}

// OK: early return でフラット化
if (!user) return;
if (!user.isActive) return;
if (!user.hasPermission) return;
doWork(user);
```

LLM は編集を重ねるたびに、大きな関数へロジックを足し、同じ構造をコピーし、分岐を伸ばしやすい（SlopCodeBench, Orlanski et al. 2026）。
詳細: `references/iterative-degradation-awareness.md`

## スコープの規律

1 つの PR / Issue は 1 つの目的に絞る。変更を 1 文で要約できなければ分割する。400 行を超える差分は分割を考える。

タスクに無関係な変更は、影響が小さく見えても混ぜない（Karpathy "Surgical Changes"）:

| 層 | 混ぜない変更の例 |
|----|----------------|
| **コードレベル** | 既存の死んだコードの削除、フォーマット変更、quote スタイルの統一、boolean 形式の変更 |
| **依存レベル** | import の並べ替え、未使用 import の除去、パッケージのバージョン更新 |
| **設計レベル** | 「ついでにインターフェースを改善」「ここの API、ついでに整理」 |

実装中に見つけた改善は別 Issue に切り出す。
例外: 自分の変更が直接生んだ不要コード（import 等）は削除する。

## 関連ルール

- エラーハンドリング: `rules/common/error-handling.md`
- 入力バリデーション: `rules/common/security.md` の「必須のセキュリティチェック」節
