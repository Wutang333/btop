# GEMINI.md — バトオペ2 カスタムパーツ最適化システム

本ファイルは `d:\Develop\btop` プロジェクト固有の運用指針・開発規約を定義します。
グローバルルール（日本語応答・事前説明と確認・TDD-First・Gitコミット日本語化・PowerShell `;` 連結）に加えて、以下を厳守します。

## 1. プロジェクト概要

PS5版『機動戦士ガンダム バトルオペレーション2』の機体・兵装・強化リスト・拡張スキル・カスタムパーツ情報を atwiki (`https://w.atwiki.jp/battle-operation2/`) から取得し、指定条件下で最適なカスタムパーツ構成を自動／半自動で選定するローカルWebシステム。

## 2. 技術スタック

- **Backend / Crawler / Optimizer**: Python 3.12, FastAPI, SQLite, BeautifulSoup4, pytest
- **Frontend**: React, TypeScript, Vite
- **HTMLキャッシュ**: `data/html_cache/`（Git管理外）
- **ローカルDB**: `data/btop.sqlite3`（Git管理外）

## 3. ディレクトリ構成（予定）

```text
btop/
├─ GEMINI.md                 # 本ファイル
├─ docs/                     # 設計書・仕様書一式（常に最新を維持）
│  ├─ 01_requirements.md
│  ├─ 02_architecture.md
│  ├─ 03_database_schema.md
│  ├─ 04_calculation_and_solver.md
│  ├─ 05_api_and_ui.md
│  └─ 06_development_plan.md
├─ backend/
│  ├─ app/
│  │  ├─ db/                 # スキーマ・マイグレーション・リポジトリ
│  │  ├─ crawler/            # 取得・キャッシュ・レート制限・差分検知
│  │  ├─ parsers/            # HTMLパーサー（パーツ・拡張スキル・強化・MS・兵装）
│  │  ├─ overrides/          # 手動精査済みパーツ効果辞書（初期品質担保）
│  │  ├─ engine/             # ダメージ/DPS/EHP計算・最適化ソルバー
│  │  └─ api/                # FastAPI ルーター・スキーマ
│  └─ tests/                 # pytest（fixture HTML を用いた決定論的テスト）
├─ frontend/                 # React + TypeScript + Vite
└─ data/                     # SQLite DB・HTMLキャッシュ（.gitignore対象）
```

## 4. 重要設計原則（必ず守る）

1. **DOM取得は位置依存セレクター禁止**
   - `nth-child(85)` のような絶対位置指定は使わない。固有 `id` または見出しテキスト（`パーツスロット`, `強化リスト情報`, `拡張スキル` 等）を起点に兄弟・後続要素を走査し、フォールバックを持つ。
2. **Human-in-the-Loop（新規／変更パーツの安全管理）**
   - 稼働後の新規カスタムパーツ・説明文変更を AI 等で本番DBへ無検証に自動確定させない。
   - `raw_description` と `description_hash` を保持し、未知表現・条件文・排他文言を含むものは `needs_review`（デフォルト最適化除外）で登録しUI通知する。
   - `is_manual_override = 1` のレコードは次回クロール時に上書きせず、説明文のハッシュ変化時のみ差分通知（`needs_review` フラグ付与）を行う。
3. **クロール礼儀と再現性**
   - atwikiへのアクセスはリクエスト間隔（0.5〜1.0秒以上）を空け、ローカルHTMLキャッシュを併用する。
   - 単体テストではネットワークアクセスを行わず、保存済みfixture HTMLを使う。
4. **TDD-First & 厳密計算**
   - ダメージ計算・丸め処理（小数第3位以下切り捨て、乗算ごとの整数切り捨て）・上限処理（攻撃100／防御50、上限拡張対応）・ソルバー制約は必ずテストファーストで実装する。
5. **ドキュメント同期**
   - スキーマ変更、最適化ロジック・計算式変更、API仕様変更、フェーズ完了などの**意味のある節目**で `docs/` の該当ファイルを更新する（1行修正ごとの過剰更新は不要だが、実装と乖離したまま放置しない）。

## 5. コマンド規約（Windows / PowerShell）

- PowerShellでのコマンド連結には `&&` ではなく `;` を使用する。
- Pythonテスト実行（予定）: `pytest backend/tests`
- Gitコミットメッセージは常に日本語で記述する。
