---
paths:
  - "**/*.ts"
  - "**/*.tsx"
  - "**/*.js"
  - "**/*.jsx"
  - "**/*.go"
  - "**/*.py"
  - "**/*.rs"
  - "**/*.rb"
  - "**/*.sh"
  - "**/*.sql"
  - "**/*.mts"
  - "**/*.cts"
  - "**/*.mjs"
  - "**/*.cjs"
  - "**/*.lua"
  - "**/*.zsh"
  - "**/*.nix"
  - "**/*.c"
  - "**/*.h"
  - "**/*rc"
  - "**/settings.json"
  - "**/*.yml"
  - "**/*.yaml"
---

# エラーハンドリング

## 原則

1. **エラーを明示的に扱う**: 黙って握り潰さない
2. **Fail fast**: エラーを早く検出し、すぐ報告する
3. **構造化ログ**: サーバー側のエラーは構造化した形式で記録する
4. **ユーザーに分かりやすいメッセージ**: ユーザーには一般的なメッセージ、開発者には詳細なログを出す
5. **可能なら回復する**: 完全な失敗より、機能を縮小して動き続けることを選ぶ

## パターン

### やること
- 文字列ではなく、型付きのエラーを返す
- エラーのコンテキスト (どの操作が、どの入力で失敗したか) をログに残す
- React では error boundary (ErrorBoundary コンポーネント) を使う
- システム境界で入力を検証する
- `try/catch` は、そのエラーに意味のある対処ができるときだけ使う

### やらないこと
- エラーを catch して無視する (`catch (e) {}`)
- エラーメッセージに機密データを出力する
- スタックトレースをユーザーに見せる
- `catch` を制御フローとして使う
- 意図的で、その旨を文書化している場合を除き、`|| true` でエラーを握り潰さない

### Few-shot の例

```typescript
// NG: 握り潰し
try { await saveUser(data); } catch (e) {}

// OK: ログ + rethrow（userId のみ — data 全体はログしない）
try { await saveUser(data); } catch (e) {
  logger.error("saveUser failed", { userId: data.id, error: e });
  throw e;
}
```

```typescript
// NG: 曖昧メッセージ
throw new Error("Error occurred");

// OK: 入力値 + 操作 + 原因を含む
throw new Error(`Failed to update user ${userId}: email validation failed - ${detail}`);
```

## 言語別

### TypeScript
```typescript
// Use Result pattern or throw typed errors
type Result<T, E = Error> = { ok: true; value: T } | { ok: false; error: E };
```

### Go
```go
// Always check error returns
if err != nil {
    return fmt.Errorf("operation failed: %w", err)
}
```
