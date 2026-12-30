# Symlink Management

> SOP template: `.config/claude/agents/document-factory.md` の SOP / Runbook 型 (Purpose / Scope / Prerequisites / Step-by-step / Decision Points / Common Mistakes / Quality Check) に準拠。`Read First`=Prerequisites / `Typical Scope`=Scope / `Standard Steps`=Step-by-step / `Watchouts`=Common Mistakes / `Minimum Validation`=Quality Check の対応関係。

## Purpose

home 側へ公開する managed symlink を変更するときの playbook。symlink の追加・個別公開先 (`~/.claude/` / `~/.codex/` / project-local skill) の運用を一元化する。

## Read First

- `AGENTS.md`
- `Taskfile.yml`
- `nix/home/default.nix`
- `.bin/validate_symlinks.sh`

## Typical Scope

- 新しい managed file / directory の追加
- `~/.claude/` と `~/.codex/` への個別公開
- project-local skill の公開対象更新

## Standard Steps

1. directory 単位で張るか、file 単位で張るかを決める（実行時に生成されるファイルが同居する directory は file 単位）
2. アプリが自分で書き換えるファイルは対象にしない
3. `nix/home/default.nix` と `.bin/validate_symlinks.sh` をセットで更新する
4. home 側へ不要 artifact を漏らさないか確認する

## Minimum Validation

- `task nix:switch PROFILE=<private|work>`（sudo が要る）
- `task validate-symlinks`

## Watchouts

- `.agents/skills/` は generic に home へ出さず、`~/.codex/skills/` と `~/.agents/skills/` へ個別公開する
- cache、test artifact、temporary file を home に展開しない
- 既存の非 symlink ファイルは上書きせず warning 扱いにする
