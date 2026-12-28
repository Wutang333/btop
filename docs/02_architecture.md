# 02. システムアーキテクチャ設計

## 1. 全体構成

```mermaid
flowchart LR
    ATWIKI["atwiki (battle-operation2)"] -->|HTTP 間隔制御| CRAWLER["Crawler / HTML Cache"]
    CRAWLER --> PARSERS["HTML Parsers (BeautifulSoup4)"]
    OVERRIDES["Manual Override Dict"] --> PARSERS
    PARSERS -->|upsert / hash差分検知| DB[("SQLite (data/btop.sqlite3)")]
    DB --> API["FastAPI Backend"]
    DB --> ENGINE["Damage Calc & Branch-and-Bound Solver"]
    ENGINE --> API
    API -->|REST JSON| UI["React + TypeScript + Vite UI"]
```

## 2. コンポーネント責務

| レイヤー | パス | 責務 |
| :--- | :--- | :--- |
| DB層 | `backend/app/db/` | スキーマ初期化、トランザクション、CRUD、手動オーバーライド保護付きupsert |
| クローラー | `backend/app/crawler/` | レート制限付きHTTP取得、ローカルHTMLキャッシュ、ジョブ履歴・エラー収集 |
| パーサー | `backend/app/parsers/` | MS一覧・MS詳細・強化リスト・兵装・カスタムパーツ・拡張スキル・強化詳細の構造化 |
| 初期精査辞書 | `backend/app/overrides/` | 開発時に原文精査した約166パーツの効果・排他・フラグ定義（初期品質担保） |
| 計算・最適化 | `backend/app/engine/` | atwiki準拠のダメージ/DPS/EHP計算、制約充足＋分枝限定法ソルバー |
| API層 | `backend/app/api/` | FastAPIエンドポイント、バリデーション（Pydantic）、バックグラウンドクロール起動 |
| フロントエンド | `frontend/` | MS検索・条件設定・最適化結果・兵装DPS・要確認パーツ管理・所持管理・比較画面 |

## 3. 新規／変更パーツ更新フロー（Human-in-the-Loop）

```mermaid
flowchart TD
    FETCH["カスタムパーツページ取得"] --> PARSE["表展開 (rowspan解除) & ルールベース抽出"]
    PARSE --> EXIST{"DBに既存レコード?"}
    EXIST -->|いいえ| RULE{"既知の単純定型パターン?"}
    RULE -->|はい| AUTO["auto_verified で登録"]
    RULE -->|いいえ| REVIEW["needs_review で登録 (最適化デフォルト除外)"]
    EXIST -->|はい| HASH{"description_hash 変化?"}
    HASH -->|いいえ| KEEP["既存設定を維持"]
    HASH -->|はい| DIFF["原文更新 + review_status=needs_review (手動設定は保持)"]
    REVIEW --> NOTIFY["UI上部バッジ通知"]
    DIFF --> NOTIFY
    NOTIFY --> USER["ユーザーが原文確認・修正・確定 (is_manual_override=1)"]
```

## 4. パーサーの堅牢化方針

- **位置依存禁止**: `#wikibody > div:nth-child(85)` のようなセレクターは使用しない。固有 `id` → 見出しテキスト一致 → 直後兄弟走査の優先順位でテーブルを特定する。
- **`rowspan` / `colspan` 展開**: カスタムパーツ表・拡張スキル表・強化リスト表は結合セルが多用されているため、共通のHTMLテーブルグリッド展開ユーティリティを経由してパースする。
- **表記正規化**:
  - `LV2` / `Lv2` / `ＬＶ２` → 整数 `2`
  - 全角英数・スペース・単位（`秒`, `発/分`, `m`, `%`）の正規化
  - 解析不能な兵装データも原文（`raw_notes` 等）を必ずDBに保持し、サイレント欠損を防ぐ。
- **パーサー隔離**: 1機のMSページのパースエラーで全クロールが停止しないよう、MS単位で例外捕捉し `crawl_errors` テーブルに記録する。

## 5. 初回クロール・検証戦略

1. **開発・TDDフェーズ（Phase 1〜3）**:
   - キャッシュ済みの参照4ページ＋サンプルMS 9機をテストfixtureとしてオフラインで検証。
2. **結合検証（Phase 4〜5序盤）**:
   - サンプルMS 9機でAPI〜UIまでエンドツーエンド疎通。
3. **本クロール（Phase 5終盤）**:
   - 全約609機を間隔 0.8秒で順次取得（所要時間目安: 約8〜12分、途中中断・再開はキャッシュ利用で高速）。
   - エラー・欠損機体リストを確認し、表記ゆれがあればパーサーを補強する。
