import sqlite3
from pathlib import Path
import pytest

from app.db.schema import init_db
from app.db.repository import Repository


@pytest.fixture
def repo(tmp_path: Path) -> Repository:
    db_path = tmp_path / "test.sqlite3"
    conn = init_db(db_path)
    return Repository(conn)


def test_init_db_creates_expected_tables(repo: Repository):
    tables = {
        row[0]
        for row in repo.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    }
    expected = {
        "ms",
        "ms_levels",
        "ms_enhancements",
        "ms_weapons",
        "custom_parts",
        "custom_part_effects",
        "extension_skills",
        "enhancement_master",
        "crawl_runs",
        "crawl_errors",
        "saved_builds",
    }
    assert expected.issubset(tables)


def test_upsert_custom_part_detects_hash_change_and_protects_manual_override(repo: Repository):
    part_v1 = {
        "part_key": "ranged_prog_lv1",
        "name": "射撃強化プログラム",
        "part_level": 1,
        "category": "attack",
        "rarity": 1,
        "slot_short": 0,
        "slot_mid": 0,
        "slot_long": 1,
        "raw_description": "射撃補正が2増加",
        "exclusive_groups": [],
        "no_same_name_multi_lv": False,
        "required_role": None,
        "is_conditional": False,
        "review_status": "auto_verified",
        "effects": [
            {
                "effect_type": "ranged_mod_add",
                "target_attr": "ranged",
                "base_value": 2,
                "per_ms_level_value": 0,
                "cap_value": None,
                "stack_group": None,
                "condition_tag": None,
                "notes": None,
            }
        ],
    }
    status1 = repo.upsert_custom_part(part_v1)
    assert status1 == "inserted"

    # Simulate user manual override
    part = repo.get_custom_part_by_key("ranged_prog_lv1")
    assert part is not None
    repo.update_part_manual(
        part_id=part["id"],
        effects=[
            {
                "effect_type": "ranged_mod_add",
                "target_attr": "ranged",
                "base_value": 99,
                "per_ms_level_value": 0,
                "cap_value": None,
                "stack_group": None,
                "condition_tag": None,
                "notes": "手動設定",
            }
        ],
        review_status="verified",
        is_owned=False,
    )

    # Re-crawl with same description -> must keep manual override and owned flag
    status2 = repo.upsert_custom_part(part_v1)
    assert status2 == "unchanged"
    part_after = repo.get_custom_part_by_key("ranged_prog_lv1")
    assert part_after["is_manual_override"] == 1
    assert part_after["is_owned"] == 0
    assert part_after["review_status"] == "verified"
    assert part_after["effects"][0]["base_value"] == 99

    # Re-crawl with changed description -> must flag needs_review, save previous_description, KEEP manual effects!
    part_v2 = dict(part_v1, raw_description="射撃補正が4増加")
    status3 = repo.upsert_custom_part(part_v2)
    assert status3 == "changed"
    part_diff = repo.get_custom_part_by_key("ranged_prog_lv1")
    assert part_diff["review_status"] == "needs_review"
    assert part_diff["raw_description"] == "射撃補正が4増加"
    assert part_diff["previous_description"] == "射撃補正が2増加"
    assert part_diff["is_manual_override"] == 1
    assert part_diff["effects"][0]["base_value"] == 99


def test_upsert_custom_part_new_unknown_is_needs_review(repo: Repository):
    unknown_part = {
        "part_key": "future_part_lv1",
        "name": "未知の新型パーツ",
        "part_level": 1,
        "category": "special",
        "rarity": 4,
        "slot_short": 2,
        "slot_mid": 2,
        "slot_long": 2,
        "raw_description": "敵撃破時にランダムな強化を付与",
        "exclusive_groups": [],
        "no_same_name_multi_lv": False,
        "required_role": None,
        "is_conditional": True,
        "review_status": "needs_review",
        "effects": [],
    }
    status = repo.upsert_custom_part(unknown_part)
    assert status == "inserted"
    row = repo.get_custom_part_by_key("future_part_lv1")
    assert row["review_status"] == "needs_review"
    assert repo.count_needs_review() == 1


def test_upsert_extension_skills(repo: Repository):
    skills = [
        {
            "name": "射撃補正拡張",
            "skill_level": 5,
            "category": "攻撃系",
            "raw_effect": "射撃補正が12増加し、射撃補正の上限値が12増加する",
            "effects": [
                {"effect_type": "ranged_mod_add", "base_value": 12},
                {"effect_type": "ranged_cap_add", "base_value": 12},
            ],
            "review_status": "auto_verified",
        }
    ]
    repo.upsert_extension_skills(skills)
    all_skills = repo.list_extension_skills()
    assert len(all_skills) == 1
    assert all_skills[0]["name"] == "射撃補正拡張"
    assert all_skills[0]["skill_level"] == 5
