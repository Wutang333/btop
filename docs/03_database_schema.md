# 03. データベーススキーマ設計（SQLite）

## 1. ER概要

```mermaid
erDiagram
    ms ||--o{ ms_levels : has
    ms ||--o{ ms_enhancements : has
    ms ||--o{ ms_weapons : has
    custom_parts ||--o{ custom_part_effects : defines
    crawl_runs ||--o{ crawl_errors : records
    ms ||--o{ saved_builds : targets
```

## 2. テーブル定義

### 2.1 `ms`（機体マスター）
| カラム | 型 | 説明 |
| :--- | :--- | :--- |
| `id` | INTEGER PK | 自動採番 |
| `page_id` | TEXT UNIQUE NOT NULL | atwikiのページID（例: `343`） |
| `url` | TEXT NOT NULL | 取得元URL |
| `name` | TEXT NOT NULL | 機体名 |
| `role` | TEXT NOT NULL | `raid`（強襲）/ `general`（汎用）/ `support`（支援） |
| `updated_at` | TEXT NOT NULL | 最終更新日時（ISO8601） |

### 2.2 `ms_levels`（機体LV別ステータス・スロット）
| カラム | 型 | 説明 |
| :--- | :--- | :--- |
| `id` | INTEGER PK | 自動採番 |
| `ms_id` | INTEGER FK -> `ms.id` | |
| `level` | INTEGER NOT NULL | 機体LV（1〜8） |
| `cost` | INTEGER | コスト |
| `hp` | INTEGER | 機体HP |
| `ballistic_res` | INTEGER | 耐実弾補正 |
| `beam_res` | INTEGER | 耐ビーム補正 |
| `melee_res` | INTEGER | 耐格闘補正 |
| `ranged_mod` | INTEGER | 射撃補正 |
| `melee_mod` | INTEGER | 格闘補正 |
| `speed` | INTEGER | スピード |
| `high_speed` | INTEGER | 高速移動 |
| `thruster` | INTEGER | スラスター |
| `slot_short` | INTEGER | 近距離スロット（初期） |
| `slot_mid` | INTEGER | 中距離スロット（初期） |
| `slot_long` | INTEGER | 遠距離スロット（初期） |
| `UNIQUE(ms_id, level)` | | |

### 2.3 `ms_enhancements`（強化リスト情報）
| カラム | 型 | 説明 |
| :--- | :--- | :--- |
| `id` | INTEGER PK | 自動採番 |
| `ms_id` | INTEGER FK -> `ms.id` | |
| `ms_level` | INTEGER NOT NULL | 対象機体LV |
| `enhance_name` | TEXT NOT NULL | 例: `フレーム補強`, `AD-FCS`, `複合拡張パーツスロット` |
| `enhance_level` | INTEGER NOT NULL | 強化項目のLv（1〜5） |
| `required_value` | TEXT | 必要強化値（原文） |
| `effect_type` | TEXT NOT NULL | 構造化種別（`hp_add`, `ranged_mod_add`, `slot_all_add`, `other` 等） |
| `effect_value` | REAL NOT NULL DEFAULT 0 | 効果量 |
| `raw_effect` | TEXT NOT NULL | 原文 |
| `order_index` | INTEGER NOT NULL | 強化順 |

### 2.4 `ms_weapons`（兵装データ）
| カラム | 型 | 説明 |
| :--- | :--- | :--- |
| `id` | INTEGER PK | 自動採番 |
| `ms_id` | INTEGER FK -> `ms.id` | |
| `slot_type` | TEXT NOT NULL | `main`（主兵装）/ `sub`（副兵装） |
| `weapon_name` | TEXT NOT NULL | 武器名 |
| `weapon_level` | INTEGER NOT NULL | 武器LV |
| `attack_category` | TEXT NOT NULL | `ranged`（射撃）/ `melee`（格闘）/ `other` |
| `damage_attr` | TEXT NOT NULL | `ballistic` / `beam` / `melee` / `unknown` |
| `power` | INTEGER | 通常威力（ノンチャ／基本） |
| `power_charge` | INTEGER | フルチャージ威力（該当する場合） |
| `pellet_count` | INTEGER NOT NULL DEFAULT 1 | 同時発射・多段HIT数 |
| `fire_interval_sec` | REAL | 発射間隔（秒） |
| `rpm` | REAL | 連射速度（発/分） |
| `reload_or_oh_sec` | REAL | リロードまたはOH復帰時間（秒） |
| `raw_data_json` | TEXT NOT NULL | 原文行JSON（検証・再解析用） |
| `raw_notes` | TEXT | 備考原文 |
| `is_manual_override` | INTEGER NOT NULL DEFAULT 0 | 手動補正保護フラグ |

### 2.5 `custom_parts`（カスタムパーツ本体）
| カラム | 型 | 説明 |
| :--- | :--- | :--- |
| `id` | INTEGER PK | 自動採番 |
| `part_key` | TEXT UNIQUE NOT NULL | 一意キー（正規化名称 + `_lv` + LV） |
| `name` | TEXT NOT NULL | パーツ名称（LV除く） |
| `part_level` | INTEGER NOT NULL | パーツLV（1〜5） |
| `category` | TEXT NOT NULL | `attack` / `defense` / `mobility` / `assist` / `special` |
| `rarity` | INTEGER | レア度（1〜5） |
| `slot_short` | INTEGER NOT NULL DEFAULT 0 | 消費近距離スロット |
| `slot_mid` | INTEGER NOT NULL DEFAULT 0 | 消費中距離スロット |
| `slot_long` | INTEGER NOT NULL DEFAULT 0 | 消費遠距離スロット |
| `raw_description` | TEXT NOT NULL | wiki説明文原文 |
| `description_hash` | TEXT NOT NULL | SHA-256（変更検知用） |
| `exclusive_groups_json` | TEXT NOT NULL DEFAULT '[]' | 複数排他グループJSON配列（例: `["connecting", "speed_up"]`） |
| `no_same_name_multi_lv` | INTEGER NOT NULL DEFAULT 0 | 同名他LVとの重複装備不可フラグ（OT系はLV違い併用可のため `0`） |
| `required_role` | TEXT | 装備可能兵科制限（`raid`/`general`/`support`/`NULL`） |
| `is_conditional` | INTEGER NOT NULL DEFAULT 0 | 条件付きパーツフラグ（デフォルト最適化除外） |
| `is_owned` | INTEGER NOT NULL DEFAULT 1 | 所持フラグ（ユーザー管理） |
| `review_status` | TEXT NOT NULL | `auto_verified` / `verified` / `needs_review` / `ignored` |
| `is_manual_override` | INTEGER NOT NULL DEFAULT 0 | 手動確定保護フラグ |
| `previous_description` | TEXT | 変更検知時の直前説明文（差分確認用） |
| `updated_at` | TEXT NOT NULL | 最終更新日時 |

### 2.6 `custom_part_effects`（カスタムパーツ効果明細・1対多）
複合効果パーツ（例：「HP増加＋耐ビーム増加」「射撃補正＋上限アップ」「機体LV連動のオーバーチューン」）を柔軟に表現するため、効果は別テーブルに正規化する。

| カラム | 型 | 説明 |
| :--- | :--- | :--- |
| `id` | INTEGER PK | 自動採番 |
| `part_id` | INTEGER FK -> `custom_parts.id` | CASCADE DELETE |
| `effect_type` | TEXT NOT NULL | 下表参照 |
| `target_attr` | TEXT | `all` / `ranged` / `melee` / `ballistic` / `beam` 等 |
| `base_value` | REAL NOT NULL | 基礎値（固定値またはLV1時%） |
| `per_ms_level_value` | REAL NOT NULL DEFAULT 0 | 機体LVが1上がるごとの加算値 |
| `cap_value` | REAL | 同一効果種別での最大上昇値（例: OT射撃は `10`） |
| `stack_group` | TEXT | 最大値キャップを共有するグループ名（例: `ot_ranged_dmg`） |
| `condition_tag` | TEXT | 例: `hp_below_50`, `crouch`, `transform`（`NULL`は常時） |
| `notes` | TEXT | 補足 |

主な `effect_type` 一覧：
- ステータス加算: `hp_add`, `hp_pct`, `ranged_mod_add`, `melee_mod_add`, `ballistic_res_add`, `beam_res_add`, `melee_res_add`, `thruster_add`, `speed_add`
- 上限加算: `ranged_cap_add`, `melee_cap_add`, `ballistic_res_cap_add`, `beam_res_cap_add`, `melee_res_cap_add`
- 与ダメ乗算（`ETCa`）: `dmg_mult_pct`（射撃/格闘/実弾/ビーム指定可、上限100の影響外）
- 被ダメ軽減（`ETCb`）: `dmg_taken_reduce_pct`
- スロット変更: `slot_short_add`, `slot_mid_add`, `slot_long_add`

### 2.7 `extension_skills`（拡張スキル）
| カラム | 型 | 説明 |
| :--- | :--- | :--- |
| `id` | INTEGER PK | 自動採番 |
| `name` | TEXT NOT NULL | スキル名 |
| `skill_level` | INTEGER NOT NULL | LV（1〜5） |
| `category` | TEXT NOT NULL | 攻撃系 / 防御系 / 移動系 / 特殊系 等 |
| `raw_effect` | TEXT NOT NULL | 効果原文 |
| `effects_json` | TEXT NOT NULL | 構造化効果リストJSON（加算・上限・スロット増等） |
| `review_status` | TEXT NOT NULL | `auto_verified` / `verified` / `needs_review` |
| `UNIQUE(name, skill_level)` | | |

### 2.8 `enhancement_master`（強化詳細マスター: `pages/1365.html`）
`enhance_name`, `enhance_level`, `category`, `raw_effect`, `effect_type`, `effect_value` を保持し、MS個別ページの強化テキスト正規化時に参照する。

### 2.9 `crawl_runs` / `crawl_errors`
クロール履歴（開始・終了・対象種別・取得件数・新規/変更パーツ件数・ステータス）と個別エラー（対象URL・エラー種別・メッセージ）。

### 2.10 `saved_builds`（比較用スナップショット）
保存名、対象MS・LV・強化設定・拡張スキル・固定パーツ・目的関数・採用パーツIDリスト・評価スコアJSON。
