import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from typing import Any


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def hash_text(text: str) -> str:
    normalized = " ".join(text.split())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


class Repository:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def _replace_part_effects(self, part_id: int, effects: list[dict[str, Any]]) -> None:
        self.conn.execute("DELETE FROM custom_part_effects WHERE part_id = ?", (part_id,))
        for eff in effects:
            self.conn.execute(
                """
                INSERT INTO custom_part_effects
                  (part_id, effect_type, target_attr, base_value, per_ms_level_value,
                   cap_value, stack_group, condition_tag, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    part_id,
                    eff["effect_type"],
                    eff.get("target_attr"),
                    float(eff["base_value"]),
                    float(eff.get("per_ms_level_value", 0.0)),
                    eff.get("cap_value"),
                    eff.get("stack_group"),
                    eff.get("condition_tag"),
                    eff.get("notes"),
                ),
            )

    def upsert_custom_part(self, part: dict[str, Any], commit: bool = True) -> str:
        """Upsert a custom part while preserving manual overrides and detecting description diffs.

        Returns one of: 'inserted', 'updated', 'unchanged', 'changed'.
        """
        raw_desc = part["raw_description"]
        desc_hash = hash_text(raw_desc)
        now = _now_iso()
        excl_json = json.dumps(part.get("exclusive_groups", []), ensure_ascii=False)

        row = self.conn.execute(
            "SELECT * FROM custom_parts WHERE part_key = ?", (part["part_key"],)
        ).fetchone()

        if row is None:
            cur = self.conn.execute(
                """
                INSERT INTO custom_parts
                  (part_key, name, part_level, category, rarity,
                   slot_short, slot_mid, slot_long,
                   raw_description, description_hash, exclusive_groups_json,
                   no_same_name_multi_lv, required_role, is_conditional,
                   is_owned, review_status, is_manual_override, previous_description, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, 0, NULL, ?)
                """,
                (
                    part["part_key"],
                    part["name"],
                    int(part["part_level"]),
                    part["category"],
                    part.get("rarity"),
                    int(part.get("slot_short", 0)),
                    int(part.get("slot_mid", 0)),
                    int(part.get("slot_long", 0)),
                    raw_desc,
                    desc_hash,
                    excl_json,
                    1 if part.get("no_same_name_multi_lv") else 0,
                    part.get("required_role"),
                    1 if part.get("is_conditional") else 0,
                    part["review_status"],
                    now,
                ),
            )
            part_id = cur.lastrowid
            self._replace_part_effects(part_id, part.get("effects", []))
            if commit:
                self.conn.commit()
            return "inserted"

        part_id = row["id"]
        hash_changed = row["description_hash"] != desc_hash

        if hash_changed:
            # Always keep manual effects intact if overridden; only flag needs_review & record diff
            if row["is_manual_override"]:
                self.conn.execute(
                    """
                    UPDATE custom_parts
                    SET slot_short = ?, slot_mid = ?, slot_long = ?, rarity = ?,
                        previous_description = raw_description,
                        raw_description = ?, description_hash = ?,
                        review_status = 'needs_review', updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        int(part.get("slot_short", 0)),
                        int(part.get("slot_mid", 0)),
                        int(part.get("slot_long", 0)),
                        part.get("rarity"),
                        raw_desc,
                        desc_hash,
                        now,
                        part_id,
                    ),
                )
            else:
                self.conn.execute(
                    """
                    UPDATE custom_parts
                    SET category = ?, rarity = ?,
                        slot_short = ?, slot_mid = ?, slot_long = ?,
                        previous_description = raw_description,
                        raw_description = ?, description_hash = ?,
                        exclusive_groups_json = ?, no_same_name_multi_lv = ?,
                        required_role = ?, is_conditional = ?,
                        review_status = 'needs_review', updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        part["category"],
                        part.get("rarity"),
                        int(part.get("slot_short", 0)),
                        int(part.get("slot_mid", 0)),
                        int(part.get("slot_long", 0)),
                        raw_desc,
                        desc_hash,
                        excl_json,
                        1 if part.get("no_same_name_multi_lv") else 0,
                        part.get("required_role"),
                        1 if part.get("is_conditional") else 0,
                        now,
                        part_id,
                    ),
                )
                self._replace_part_effects(part_id, part.get("effects", []))
            if commit:
                self.conn.commit()
            return "changed"

        if row["is_manual_override"]:
            return "unchanged"

        # Same hash and not manual override: refresh metadata/override-derived effects safely
        self.conn.execute(
            """
            UPDATE custom_parts
            SET category = ?, rarity = ?,
                slot_short = ?, slot_mid = ?, slot_long = ?,
                exclusive_groups_json = ?, no_same_name_multi_lv = ?,
                required_role = ?, is_conditional = ?,
                review_status = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                part["category"],
                part.get("rarity"),
                int(part.get("slot_short", 0)),
                int(part.get("slot_mid", 0)),
                int(part.get("slot_long", 0)),
                excl_json,
                1 if part.get("no_same_name_multi_lv") else 0,
                part.get("required_role"),
                1 if part.get("is_conditional") else 0,
                part["review_status"],
                now,
                part_id,
            ),
        )
        self._replace_part_effects(part_id, part.get("effects", []))
        if commit:
            self.conn.commit()
        return "updated"

    def _hydrate_part(self, row: sqlite3.Row) -> dict[str, Any]:
        d = dict(row)
        d["exclusive_groups"] = json.loads(d.pop("exclusive_groups_json", "[]"))
        effs = self.conn.execute(
            "SELECT * FROM custom_part_effects WHERE part_id = ? ORDER BY id",
            (d["id"],),
        ).fetchall()
        d["effects"] = [dict(e) for e in effs]
        return d

    def get_custom_part_by_key(self, part_key: str) -> dict[str, Any] | None:
        row = self.conn.execute(
            "SELECT * FROM custom_parts WHERE part_key = ?", (part_key,)
        ).fetchone()
        return self._hydrate_part(row) if row else None

    def list_custom_parts(
        self,
        category: str | None = None,
        review_status: str | None = None,
        owned_only: bool = False,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if category:
            clauses.append("category = ?")
            params.append(category)
        if review_status:
            clauses.append("review_status = ?")
            params.append(review_status)
        if owned_only:
            clauses.append("is_owned = 1")
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        rows = self.conn.execute(
            f"SELECT * FROM custom_parts {where} ORDER BY category, name, part_level",
            params,
        ).fetchall()
        return [self._hydrate_part(r) for r in rows]

    def update_part_manual(
        self,
        part_id: int,
        effects: list[dict[str, Any]] | None = None,
        review_status: str | None = None,
        is_owned: bool | None = None,
        is_conditional: bool | None = None,
        exclusive_groups: list[str] | None = None,
        no_same_name_multi_lv: bool | None = None,
        required_role: str | None = None,
    ) -> dict[str, Any] | None:
        row = self.conn.execute("SELECT * FROM custom_parts WHERE id = ?", (part_id,)).fetchone()
        if row is None:
            return None

        updates: list[str] = ["updated_at = ?"]
        params: list[Any] = [_now_iso()]
        touched_manual = False

        if is_owned is not None:
            updates.append("is_owned = ?")
            params.append(1 if is_owned else 0)
        if review_status is not None:
            updates.append("review_status = ?")
            params.append(review_status)
            touched_manual = True
        if is_conditional is not None:
            updates.append("is_conditional = ?")
            params.append(1 if is_conditional else 0)
            touched_manual = True
        if exclusive_groups is not None:
            updates.append("exclusive_groups_json = ?")
            params.append(json.dumps(exclusive_groups, ensure_ascii=False))
            touched_manual = True
        if no_same_name_multi_lv is not None:
            updates.append("no_same_name_multi_lv = ?")
            params.append(1 if no_same_name_multi_lv else 0)
            touched_manual = True
        if required_role is not None:
            updates.append("required_role = ?")
            params.append(required_role or None)
            touched_manual = True
        if effects is not None:
            self._replace_part_effects(part_id, effects)
            touched_manual = True
        if touched_manual:
            updates.append("is_manual_override = 1")

        params.append(part_id)
        self.conn.execute(
            f"UPDATE custom_parts SET {', '.join(updates)} WHERE id = ?",
            params,
        )
        self.conn.commit()
        updated = self.conn.execute("SELECT * FROM custom_parts WHERE id = ?", (part_id,)).fetchone()
        return self._hydrate_part(updated)

    def count_needs_review(self) -> int:
        return int(
            self.conn.execute(
                "SELECT COUNT(*) FROM custom_parts WHERE review_status = 'needs_review'"
            ).fetchone()[0]
        )

    def upsert_extension_skills(self, skills: list[dict[str, Any]]) -> None:
        for s in skills:
            self.conn.execute(
                """
                INSERT INTO extension_skills
                  (name, skill_level, category, raw_effect, effects_json, review_status)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(name, skill_level) DO UPDATE SET
                  category = excluded.category,
                  raw_effect = excluded.raw_effect,
                  effects_json = excluded.effects_json,
                  review_status = excluded.review_status
                """,
                (
                    s["name"],
                    int(s["skill_level"]),
                    s["category"],
                    s["raw_effect"],
                    json.dumps(s.get("effects", []), ensure_ascii=False),
                    s["review_status"],
                ),
            )
        self.conn.commit()

    def list_extension_skills(self) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM extension_skills ORDER BY category, name, skill_level"
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["effects"] = json.loads(d.pop("effects_json", "[]"))
            out.append(d)
        return out

    def upsert_enhancement_master(self, items: list[dict[str, Any]]) -> None:
        for item in items:
            self.conn.execute(
                """
                INSERT INTO enhancement_master
                  (enhance_name, enhance_level, category, raw_effect, effect_type, effect_value)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(enhance_name, enhance_level) DO UPDATE SET
                  category = excluded.category,
                  raw_effect = excluded.raw_effect,
                  effect_type = excluded.effect_type,
                  effect_value = excluded.effect_value
                """,
                (
                    item["enhance_name"],
                    int(item["enhance_level"]),
                    item["category"],
                    item["raw_effect"],
                    item["effect_type"],
                    float(item["effect_value"]),
                ),
            )
        self.conn.commit()

    def upsert_ms(self, ms_data: dict[str, Any]) -> int:
        now = _now_iso()
        self.conn.execute(
            """
            INSERT INTO ms (page_id, url, name, role, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(page_id) DO UPDATE SET
              url = excluded.url,
              name = excluded.name,
              role = excluded.role,
              updated_at = excluded.updated_at
            """,
            (ms_data["page_id"], ms_data["url"], ms_data["name"], ms_data["role"], now),
        )
        ms_id = int(
            self.conn.execute("SELECT id FROM ms WHERE page_id = ?", (ms_data["page_id"],)).fetchone()[0]
        )

        self.conn.execute("DELETE FROM ms_levels WHERE ms_id = ?", (ms_id,))
        for lv in ms_data.get("levels", []):
            self.conn.execute(
                """
                INSERT INTO ms_levels
                  (ms_id, level, cost, hp, ballistic_res, beam_res, melee_res,
                   ranged_mod, melee_mod, speed, high_speed, thruster,
                   slot_short, slot_mid, slot_long)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ms_id,
                    lv["level"],
                    lv.get("cost"),
                    lv.get("hp"),
                    lv.get("ballistic_res"),
                    lv.get("beam_res"),
                    lv.get("melee_res"),
                    lv.get("ranged_mod"),
                    lv.get("melee_mod"),
                    lv.get("speed"),
                    lv.get("high_speed"),
                    lv.get("thruster"),
                    lv.get("slot_short"),
                    lv.get("slot_mid"),
                    lv.get("slot_long"),
                ),
            )

        self.conn.execute("DELETE FROM ms_enhancements WHERE ms_id = ?", (ms_id,))
        for enh in ms_data.get("enhancements", []):
            self.conn.execute(
                """
                INSERT INTO ms_enhancements
                  (ms_id, ms_level, enhance_name, enhance_level, required_value,
                   effect_type, effect_value, raw_effect, order_index)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ms_id,
                    enh["ms_level"],
                    enh["enhance_name"],
                    enh["enhance_level"],
                    enh.get("required_value"),
                    enh["effect_type"],
                    float(enh.get("effect_value", 0)),
                    enh["raw_effect"],
                    int(enh.get("order_index", 0)),
                ),
            )

        # Preserve manually overridden weapons if any
        self.conn.execute("DELETE FROM ms_weapons WHERE ms_id = ? AND is_manual_override = 0", (ms_id,))
        for w in ms_data.get("weapons", []):
            self.conn.execute(
                """
                INSERT INTO ms_weapons
                  (ms_id, slot_type, weapon_name, weapon_level, attack_category, damage_attr,
                   power, power_charge, pellet_count, fire_interval_sec, rpm, reload_or_oh_sec,
                   raw_data_json, raw_notes, is_manual_override)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
                """,
                (
                    ms_id,
                    w["slot_type"],
                    w["weapon_name"],
                    int(w["weapon_level"]),
                    w["attack_category"],
                    w["damage_attr"],
                    w.get("power"),
                    w.get("power_charge"),
                    int(w.get("pellet_count", 1)),
                    w.get("fire_interval_sec"),
                    w.get("rpm"),
                    w.get("reload_or_oh_sec"),
                    w.get("raw_data_json", "{}"),
                    w.get("raw_notes", ""),
                ),
            )

        self.conn.commit()
        return ms_id

    def list_ms(
        self,
        q: str | None = None,
        role: str | None = None,
        cost: int | None = None,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if q:
            clauses.append("m.name LIKE ?")
            params.append(f"%{q}%")
        if role:
            clauses.append("m.role = ?")
            params.append(role)
        if cost is not None:
            clauses.append("EXISTS (SELECT 1 FROM ms_levels l WHERE l.ms_id = m.id AND l.cost = ?)")
            params.append(int(cost))
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        rows = self.conn.execute(
            f"""
            SELECT m.*,
                   MIN(l.cost) AS min_cost,
                   MAX(l.cost) AS max_cost,
                   COUNT(l.id) AS level_count
            FROM ms m
            LEFT JOIN ms_levels l ON l.ms_id = m.id
            {where}
            GROUP BY m.id
            ORDER BY min_cost, m.name
            """,
            params,
        ).fetchall()
        return [dict(r) for r in rows]

    def get_ms_detail(self, ms_id: int) -> dict[str, Any] | None:
        row = self.conn.execute("SELECT * FROM ms WHERE id = ?", (ms_id,)).fetchone()
        if row is None:
            return None
        d = dict(row)
        d["levels"] = [
            dict(r)
            for r in self.conn.execute(
                "SELECT * FROM ms_levels WHERE ms_id = ? ORDER BY level", (ms_id,)
            ).fetchall()
        ]
        d["enhancements"] = [
            dict(r)
            for r in self.conn.execute(
                "SELECT * FROM ms_enhancements WHERE ms_id = ? ORDER BY ms_level, order_index",
                (ms_id,),
            ).fetchall()
        ]
        d["weapons"] = [
            dict(r)
            for r in self.conn.execute(
                "SELECT * FROM ms_weapons WHERE ms_id = ? ORDER BY slot_type, weapon_name, weapon_level",
                (ms_id,),
            ).fetchall()
        ]
        return d

    def create_crawl_run(self, target_type: str) -> int:
        cur = self.conn.execute(
            "INSERT INTO crawl_runs (target_type, started_at, status) VALUES (?, ?, 'running')",
            (target_type, _now_iso()),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def finish_crawl_run(
        self,
        run_id: int,
        status: str,
        processed_count: int = 0,
        inserted_parts: int = 0,
        changed_parts: int = 0,
        error_count: int = 0,
    ) -> None:
        self.conn.execute(
            """
            UPDATE crawl_runs
            SET finished_at = ?, status = ?, processed_count = ?,
                inserted_parts = ?, changed_parts = ?, error_count = ?
            WHERE id = ?
            """,
            (_now_iso(), status, processed_count, inserted_parts, changed_parts, error_count, run_id),
        )
        self.conn.commit()

    def record_crawl_error(self, run_id: int, url: str, error_type: str, message: str) -> None:
        self.conn.execute(
            "INSERT INTO crawl_errors (run_id, url, error_type, message, created_at) VALUES (?, ?, ?, ?, ?)",
            (run_id, url, error_type, message, _now_iso()),
        )
        self.conn.commit()

    def list_crawl_runs(self, limit: int = 20) -> list[dict[str, Any]]:
        runs = [
            dict(r)
            for r in self.conn.execute(
                "SELECT * FROM crawl_runs ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        ]
        for run in runs:
            run["errors"] = [
                dict(e)
                for e in self.conn.execute(
                    "SELECT * FROM crawl_errors WHERE run_id = ? ORDER BY id", (run["id"],)
                ).fetchall()
            ]
        return runs

    def save_build(self, name: str, ms_id: int, ms_level: int, config: dict[str, Any], result: dict[str, Any]) -> int:
        cur = self.conn.execute(
            "INSERT INTO saved_builds (name, ms_id, ms_level, config_json, result_json, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (name, ms_id, ms_level, json.dumps(config, ensure_ascii=False), json.dumps(result, ensure_ascii=False), _now_iso()),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def list_builds(self) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            """
            SELECT b.*, m.name AS ms_name, m.role AS ms_role
            FROM saved_builds b
            JOIN ms m ON m.id = b.ms_id
            ORDER BY b.id DESC
            """
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["config"] = json.loads(d.pop("config_json", "{}"))
            d["result"] = json.loads(d.pop("result_json", "{}"))
            out.append(d)
        return out

    def delete_build(self, build_id: int) -> bool:
        cur = self.conn.execute("DELETE FROM saved_builds WHERE id = ?", (build_id,))
        self.conn.commit()
        return cur.rowcount > 0
