from pathlib import Path
import sqlite3

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS ms (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    page_id TEXT UNIQUE NOT NULL,
    url TEXT NOT NULL,
    name TEXT NOT NULL,
    role TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ms_levels (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ms_id INTEGER NOT NULL REFERENCES ms(id) ON DELETE CASCADE,
    level INTEGER NOT NULL,
    cost INTEGER,
    hp INTEGER,
    ballistic_res INTEGER,
    beam_res INTEGER,
    melee_res INTEGER,
    ranged_mod INTEGER,
    melee_mod INTEGER,
    speed INTEGER,
    high_speed INTEGER,
    thruster INTEGER,
    slot_short INTEGER,
    slot_mid INTEGER,
    slot_long INTEGER,
    UNIQUE(ms_id, level)
);

CREATE TABLE IF NOT EXISTS ms_enhancements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ms_id INTEGER NOT NULL REFERENCES ms(id) ON DELETE CASCADE,
    ms_level INTEGER NOT NULL,
    enhance_name TEXT NOT NULL,
    enhance_level INTEGER NOT NULL,
    required_value TEXT,
    effect_type TEXT NOT NULL,
    effect_value REAL NOT NULL DEFAULT 0,
    raw_effect TEXT NOT NULL,
    order_index INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS ms_weapons (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ms_id INTEGER NOT NULL REFERENCES ms(id) ON DELETE CASCADE,
    slot_type TEXT NOT NULL,
    weapon_name TEXT NOT NULL,
    weapon_level INTEGER NOT NULL,
    attack_category TEXT NOT NULL,
    damage_attr TEXT NOT NULL,
    power INTEGER,
    power_charge INTEGER,
    pellet_count INTEGER NOT NULL DEFAULT 1,
    fire_interval_sec REAL,
    rpm REAL,
    reload_or_oh_sec REAL,
    raw_data_json TEXT NOT NULL,
    raw_notes TEXT,
    is_manual_override INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS custom_parts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    part_key TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    part_level INTEGER NOT NULL,
    category TEXT NOT NULL,
    rarity INTEGER,
    slot_short INTEGER NOT NULL DEFAULT 0,
    slot_mid INTEGER NOT NULL DEFAULT 0,
    slot_long INTEGER NOT NULL DEFAULT 0,
    raw_description TEXT NOT NULL,
    description_hash TEXT NOT NULL,
    exclusive_groups_json TEXT NOT NULL DEFAULT '[]',
    no_same_name_multi_lv INTEGER NOT NULL DEFAULT 0,
    required_role TEXT,
    is_conditional INTEGER NOT NULL DEFAULT 0,
    is_owned INTEGER NOT NULL DEFAULT 1,
    review_status TEXT NOT NULL,
    is_manual_override INTEGER NOT NULL DEFAULT 0,
    previous_description TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS custom_part_effects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    part_id INTEGER NOT NULL REFERENCES custom_parts(id) ON DELETE CASCADE,
    effect_type TEXT NOT NULL,
    target_attr TEXT,
    base_value REAL NOT NULL,
    per_ms_level_value REAL NOT NULL DEFAULT 0,
    cap_value REAL,
    stack_group TEXT,
    condition_tag TEXT,
    notes TEXT
);

CREATE TABLE IF NOT EXISTS extension_skills (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    skill_level INTEGER NOT NULL,
    category TEXT NOT NULL,
    raw_effect TEXT NOT NULL,
    effects_json TEXT NOT NULL,
    review_status TEXT NOT NULL,
    UNIQUE(name, skill_level)
);

CREATE TABLE IF NOT EXISTS enhancement_master (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    enhance_name TEXT NOT NULL,
    enhance_level INTEGER NOT NULL,
    category TEXT NOT NULL,
    raw_effect TEXT NOT NULL,
    effect_type TEXT NOT NULL,
    effect_value REAL NOT NULL DEFAULT 0,
    UNIQUE(enhance_name, enhance_level)
);

CREATE TABLE IF NOT EXISTS crawl_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    target_type TEXT NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    status TEXT NOT NULL,
    processed_count INTEGER NOT NULL DEFAULT 0,
    inserted_parts INTEGER NOT NULL DEFAULT 0,
    changed_parts INTEGER NOT NULL DEFAULT 0,
    error_count INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS crawl_errors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL REFERENCES crawl_runs(id) ON DELETE CASCADE,
    url TEXT NOT NULL,
    error_type TEXT NOT NULL,
    message TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS saved_builds (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    ms_id INTEGER NOT NULL REFERENCES ms(id) ON DELETE CASCADE,
    ms_level INTEGER NOT NULL,
    config_json TEXT NOT NULL,
    result_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def init_db(db_path: str | Path) -> sqlite3.Connection:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA synchronous = NORMAL;")
    conn.executescript(SCHEMA_SQL)
    conn.commit()
    return conn
