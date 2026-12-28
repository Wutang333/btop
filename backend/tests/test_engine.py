import time
from pathlib import Path
import pytest

from app.engine.calculator import (
    calc_damage,
    calc_ehp,
    calc_weighted_ehp,
    calc_weapon_dps,
    evaluate_build,
    floor_2dp,
)
from app.engine.solver import OptimizeRequest, optimize_parts
from app.parsers.custom_parts_parser import parse_custom_parts
from app.parsers.extension_skills_parser import parse_extension_skills
from app.parsers.ms_parser import parse_ms_page

CACHE_DIR = Path(__file__).resolve().parents[2] / "data" / "html_cache"


def test_floor_2dp_truncates_third_decimal():
    assert floor_2dp(1.239) == 1.23
    assert floor_2dp(1.0 + 0.056) == 1.05
    assert floor_2dp(0.5) == 0.5


def test_calc_damage_matches_atwiki_rounding_and_caps():
    # Wp=1000, Att=1.50 (mod=50), ETCa=1.10 -> 1.65 -> 1650
    # Enemy def=0 -> 1.00 -> 1650
    assert calc_damage(1000, atk_mod=50, etc_a_pct=10, enemy_res=0) == 1650

    # Attack mod capped at 100 by default, ETCa NOT capped!
    # Wp=1000, mod=120 -> capped 100 (Att=2.00), ETCa=+10% (1.10) -> 2.20 -> 2200
    assert calc_damage(1000, atk_mod=120, etc_a_pct=10, enemy_res=0) == 2200

    # With cap bonus +20: mod=120 -> Att=2.20 -> 2200
    assert calc_damage(1000, atk_mod=120, atk_cap_bonus=20, etc_a_pct=0, enemy_res=0) == 2200

    # Defense capped at 50 by default
    # Wp=1000, mod=0, enemy_res=70 -> capped 50 (Def=0.50) -> 500
    assert calc_damage(1000, atk_mod=0, etc_a_pct=0, enemy_res=70) == 500
    # With enemy_res_cap_bonus=20: Def=0.30 -> 300
    assert calc_damage(1000, atk_mod=0, etc_a_pct=0, enemy_res=70, enemy_res_cap_bonus=20) == 300


def test_calc_damage_stepwise_floor():
    # Wp=173, mod=25 (Att=1.25), etc_a=7 (1.07) -> Att*ETCa = 1.3375 -> 1.33 -> floor(173*1.33)=floor(230.09)=230
    # enemy_res=15 (Def=0.85) -> floor(230*0.85)=floor(195.5)=195
    assert calc_damage(173, atk_mod=25, etc_a_pct=7, enemy_res=15) == 195


def test_ehp_and_weighted_ehp():
    assert calc_ehp(20000, res=50, reduce_pct=0) == pytest.approx(40000.0)
    assert calc_ehp(20000, res=0, reduce_pct=10) == pytest.approx(20000 / 0.9)
    # 50% ballistic (res 50 -> D=0.5), 50% beam (res 0 -> D=1.0) -> avg D=0.75
    w_ehp = calc_weighted_ehp(
        hp=15000,
        res_bal=50,
        res_beam=0,
        res_melee=0,
        red_bal=0,
        red_beam=0,
        red_melee=0,
        weights=(0.5, 0.5, 0.0),
    )
    assert w_ehp == pytest.approx(20000.0)


def test_calc_weapon_dps():
    w_rpm = {"power": 173, "pellet_count": 1, "rpm": 240.0, "fire_interval_sec": None}
    dps_rpm = calc_weapon_dps(w_rpm, dmg_per_hit=173)
    assert dps_rpm == pytest.approx(692.0)

    w_sec = {"power": 1600, "pellet_count": 2, "rpm": None, "fire_interval_sec": 3.5}
    dps_sec = calc_weapon_dps(w_sec, dmg_per_hit=1600)
    assert dps_sec == pytest.approx(3200 / 3.5)


def test_evaluate_overtune_scaling_and_cap():
    cp_html = (CACHE_DIR / "custom_parts.html").read_text(encoding="utf-8")
    parts = parse_custom_parts(cp_html, apply_overrides=True)
    by_key = {(p["name"], p["part_level"]): p for p in parts}

    ms_level = {"level": 4, "cost": 700, "hp": 20000, "ballistic_res": 20, "beam_res": 20, "melee_res": 20,
                "ranged_mod": 40, "melee_mod": 20, "speed": 130, "high_speed": 210, "thruster": 70,
                "slot_short": 15, "slot_mid": 15, "slot_long": 15}

    # OT ranged LV1 (1 + 3*3 = 10%, cap 10%) + LV2 (4 + 2*3 = 10%, cap 10%) -> capped at 10%
    stats = evaluate_build(
        ms_role="general",
        ms_level_data=ms_level,
        enhancements=[],
        ext_skill=None,
        equipped_parts=[by_key[("オーバーチューン［射撃］", 1)], by_key[("オーバーチューン［射撃］", 2)]],
    )
    assert stats["dmg_mult_ranged_pct"] == pytest.approx(10.0)

    # OT ranged LV1 + LV3 (3 + 3*3 = 12%, cap 12%) -> capped at 12%
    stats2 = evaluate_build(
        ms_role="general",
        ms_level_data=ms_level,
        enhancements=[],
        ext_skill=None,
        equipped_parts=[by_key[("オーバーチューン［射撃］", 1)], by_key[("オーバーチューン［射撃］", 3)]],
    )
    assert stats2["dmg_mult_ranged_pct"] == pytest.approx(12.0)


def test_solver_constraints_and_fixed_parts():
    cp_html = (CACHE_DIR / "custom_parts.html").read_text(encoding="utf-8")
    ext_html = (CACHE_DIR / "ext_skill.html").read_text(encoding="utf-8")
    ms_html = (CACHE_DIR / "ms_h_343.html").read_text(encoding="utf-8")

    parts = parse_custom_parts(cp_html, apply_overrides=True)
    for i, p in enumerate(parts, 1):
        p["id"] = i
        p["is_owned"] = 1
    by_name_lv = {(p["name"], p["part_level"]): p for p in parts}

    skills = parse_extension_skills(ext_html)
    ext_hp5 = next(s for s in skills if s["name"] == "カスタムパーツ拡張［HP］" and s["skill_level"] == 5)
    ms_data = parse_ms_page(ms_html, page_id="343", url="https://example.com/343")
    lv5 = next(l for l in ms_data["levels"] if l["level"] == 5)
    enh_lv5 = [e for e in ms_data["enhancements"] if e["ms_level"] == 5]

    # Fix 強化フレーム LV1 and optimize HP max with カスタムパーツ拡張［HP］LV5
    fixed = by_name_lv[("強化フレーム", 1)]
    req = OptimizeRequest(
        ms_role=ms_data["role"],
        ms_level_data=lv5,
        enhancements=enh_lv5,
        ext_skill=ext_hp5,
        objective="hp_max",
        fixed_part_ids=[fixed["id"]],
        owned_only=True,
        enabled_conditional_part_ids=[],
        timeout_sec=3.0,
    )
    t0 = time.monotonic()
    res = optimize_parts(parts, req)
    elapsed = time.monotonic() - t0

    assert elapsed < 3.5
    selected_ids = [p["id"] for p in res["selected_parts"]]
    assert fixed["id"] in selected_ids
    assert len(res["selected_parts"]) <= 8
    assert res["slots_remaining"]["short"] >= 0
    assert res["slots_remaining"]["mid"] >= 0
    assert res["slots_remaining"]["long"] >= 0
    assert res["after"]["hp"] > res["before"]["hp"]


def test_solver_excludes_needs_review_and_respects_role_and_exclusive():
    # Minimal synthetic set
    parts = [
        {"id": 1, "part_key": "p1", "name": "通常射撃", "part_level": 1, "category": "attack",
         "slot_short": 0, "slot_mid": 0, "slot_long": 2, "exclusive_groups": [],
         "no_same_name_multi_lv": False, "required_role": None, "is_conditional": False,
         "is_owned": 1, "review_status": "verified",
         "effects": [{"effect_type": "ranged_mod_add", "target_attr": "ranged", "base_value": 5}]},
        {"id": 2, "part_key": "p2", "name": "未確認壊れパーツ", "part_level": 1, "category": "attack",
         "slot_short": 0, "slot_mid": 0, "slot_long": 1, "exclusive_groups": [],
         "no_same_name_multi_lv": False, "required_role": None, "is_conditional": False,
         "is_owned": 1, "review_status": "needs_review",
         "effects": [{"effect_type": "ranged_mod_add", "target_attr": "ranged", "base_value": 50}]},
        {"id": 3, "part_key": "p3", "name": "強襲専用射撃", "part_level": 1, "category": "attack",
         "slot_short": 0, "slot_mid": 0, "slot_long": 1, "exclusive_groups": [],
         "no_same_name_multi_lv": False, "required_role": "raid", "is_conditional": False,
         "is_owned": 1, "review_status": "verified",
         "effects": [{"effect_type": "ranged_mod_add", "target_attr": "ranged", "base_value": 20}]},
        {"id": 4, "part_key": "p4", "name": "条件付き射撃", "part_level": 1, "category": "attack",
         "slot_short": 0, "slot_mid": 0, "slot_long": 1, "exclusive_groups": [],
         "no_same_name_multi_lv": False, "required_role": None, "is_conditional": True,
         "is_owned": 1, "review_status": "verified",
         "effects": [{"effect_type": "ranged_mod_add", "target_attr": "ranged", "base_value": 15}]},
        {"id": 5, "part_key": "p5", "name": "排他A", "part_level": 1, "category": "attack",
         "slot_short": 0, "slot_mid": 0, "slot_long": 2, "exclusive_groups": ["grp_x"],
         "no_same_name_multi_lv": False, "required_role": None, "is_conditional": False,
         "is_owned": 1, "review_status": "verified",
         "effects": [{"effect_type": "ranged_mod_add", "target_attr": "ranged", "base_value": 8}]},
        {"id": 6, "part_key": "p6", "name": "排他B", "part_level": 1, "category": "attack",
         "slot_short": 0, "slot_mid": 0, "slot_long": 2, "exclusive_groups": ["grp_x"],
         "no_same_name_multi_lv": False, "required_role": None, "is_conditional": False,
         "is_owned": 1, "review_status": "verified",
         "effects": [{"effect_type": "ranged_mod_add", "target_attr": "ranged", "base_value": 7}]},
    ]
    ms_lv = {"level": 1, "cost": 300, "hp": 12000, "ballistic_res": 10, "beam_res": 10, "melee_res": 10,
             "ranged_mod": 10, "melee_mod": 10, "speed": 120, "high_speed": 180, "thruster": 50,
             "slot_short": 5, "slot_mid": 5, "slot_long": 4}
    req = OptimizeRequest(
        ms_role="general",
        ms_level_data=ms_lv,
        enhancements=[],
        ext_skill=None,
        objective="ranged_effective",
    )
    res = optimize_parts(parts, req)
    ids = {p["id"] for p in res["selected_parts"]}
    # Only id=1 (+5) and id=5 (+8) should be chosen (id=6 conflicts with grp_x, 2/3/4 excluded)
    assert ids == {1, 5}
    assert res["after"]["ranged_mod"] == 23


def test_solver_fixed_part_violation_raises():
    parts = [
        {"id": 1, "part_key": "p1", "name": "重いパーツ", "part_level": 1, "category": "attack",
         "slot_short": 10, "slot_mid": 0, "slot_long": 0, "exclusive_groups": [],
         "no_same_name_multi_lv": False, "required_role": None, "is_conditional": False,
         "is_owned": 1, "review_status": "verified", "effects": []},
    ]
    ms_lv = {"level": 1, "cost": 300, "hp": 12000, "ballistic_res": 10, "beam_res": 10, "melee_res": 10,
             "ranged_mod": 10, "melee_mod": 10, "speed": 120, "high_speed": 180, "thruster": 50,
             "slot_short": 2, "slot_mid": 2, "slot_long": 2}
    req = OptimizeRequest(
        ms_role="general",
        ms_level_data=ms_lv,
        enhancements=[],
        ext_skill=None,
        objective="hp_max",
        fixed_part_ids=[1],
    )
    with pytest.raises(ValueError):
        optimize_parts(parts, req)


def test_solver_beam_vs_ballistic_filter():
    cp_html = (CACHE_DIR / "custom_parts.html").read_text(encoding="utf-8")
    parts = parse_custom_parts(cp_html, apply_overrides=True)
    for i, p in enumerate(parts, 1):
        p["id"] = i
        p["is_owned"] = 1

    ms_lv = {"level": 1, "cost": 650, "hp": 20000, "ballistic_res": 20, "beam_res": 20, "melee_res": 20,
             "ranged_mod": 40, "melee_mod": 20, "speed": 130, "high_speed": 210, "thruster": 70,
             "slot_short": 10, "slot_mid": 15, "slot_long": 18}

    res_bal = optimize_parts(
        parts,
        OptimizeRequest(
            ms_role="support", ms_level_data=ms_lv, enhancements=[], ext_skill=None,
            objective="ranged_effective", attack_attr_filter="ballistic", timeout_sec=2.0,
        ),
    )
    res_beam = optimize_parts(
        parts,
        OptimizeRequest(
            ms_role="support", ms_level_data=ms_lv, enhancements=[], ext_skill=None,
            objective="ranged_effective", attack_attr_filter="beam", timeout_sec=2.0,
        ),
    )
    assert res_bal["after"]["dmg_mult_ballistic_pct"] >= 10.0
    assert res_beam["after"]["dmg_mult_beam_pct"] >= 5.0


def test_solver_exclude_demerit_parts_and_excluded_ids():
    parts = [
        {"id": 1, "part_key": "p1", "name": "通常射撃", "part_level": 1, "category": "attack",
         "slot_short": 0, "slot_mid": 0, "slot_long": 2, "exclusive_groups": [],
         "no_same_name_multi_lv": False, "required_role": None, "is_conditional": False,
         "is_owned": 1, "review_status": "verified",
         "effects": [{"effect_type": "ranged_mod_add", "target_attr": "ranged", "base_value": 5}]},
        {"id": 2, "part_key": "p2", "name": "射撃特化プログラム", "part_level": 1, "category": "attack",
         "slot_short": 0, "slot_mid": 0, "slot_long": 0, "exclusive_groups": [],
         "no_same_name_multi_lv": False, "required_role": None, "is_conditional": False,
         "is_owned": 1, "review_status": "verified",
         "effects": [
             {"effect_type": "dmg_mult_pct", "target_attr": "ranged", "base_value": 5},
             {"effect_type": "dmg_mult_pct", "target_attr": "melee", "base_value": -3},
             {"effect_type": "hp_add", "target_attr": "all", "base_value": -1000},
         ]},
    ]
    ms_lv = {"level": 1, "cost": 300, "hp": 12000, "ballistic_res": 10, "beam_res": 10, "melee_res": 10,
             "ranged_mod": 10, "melee_mod": 10, "speed": 120, "high_speed": 180, "thruster": 50,
             "slot_short": 5, "slot_mid": 5, "slot_long": 4}

    # Default: demerit part included
    res_inc = optimize_parts(
        parts,
        OptimizeRequest(ms_role="general", ms_level_data=ms_lv, enhancements=[], ext_skill=None, objective="ranged_effective"),
    )
    assert {p["id"] for p in res_inc["selected_parts"]} == {1, 2}

    # exclude_demerit_parts=True -> id=2 excluded
    res_exc = optimize_parts(
        parts,
        OptimizeRequest(
            ms_role="general", ms_level_data=ms_lv, enhancements=[], ext_skill=None,
            objective="ranged_effective", exclude_demerit_parts=True,
        ),
    )
    assert {p["id"] for p in res_exc["selected_parts"]} == {1}

    # excluded_part_ids=[1] -> id=1 excluded
    res_id_exc = optimize_parts(
        parts,
        OptimizeRequest(
            ms_role="general", ms_level_data=ms_lv, enhancements=[], ext_skill=None,
            objective="ranged_effective", excluded_part_ids=[1],
        ),
    )
    assert {p["id"] for p in res_id_exc["selected_parts"]} == {2}

    # Fixed part takes precedence even when exclude_demerit_parts=True
    res_fix = optimize_parts(
        parts,
        OptimizeRequest(
            ms_role="general", ms_level_data=ms_lv, enhancements=[], ext_skill=None,
            objective="ranged_effective", exclude_demerit_parts=True, fixed_part_ids=[2],
        ),
    )
    assert {p["id"] for p in res_fix["selected_parts"]} == {1, 2}


def test_composite_frame_and_armor_scale_with_enhancement_stage():
    cp_html = (CACHE_DIR / "custom_parts.html").read_text(encoding="utf-8")
    parts = parse_custom_parts(cp_html, apply_overrides=True)
    by_key = {(p["name"], p["part_level"]): p for p in parts}
    comp_frame_a = by_key[("複合フレーム［Type-A］", 1)]
    comp_armor_a = by_key[("複合装甲材［Type-A］", 1)]

    ms_lv = {
        "level": 1, "cost": 600, "hp": 20000,
        "ballistic_res": 20, "beam_res": 20, "melee_res": 20,
        "ranged_mod": 30, "melee_mod": 20,
        "speed": 130, "high_speed": 210, "thruster": 70,
        "slot_short": 15, "slot_mid": 15, "slot_long": 15,
    }
    dummy_enh = [{"effect_type": "other", "effect_value": 0.0} for _ in range(6)]

    # 0 enhancements -> stage 0: +200 HP, +2 ranged
    s0 = evaluate_build("general", ms_lv, [], None, [comp_frame_a])
    assert s0["enhance_stage"] == 0
    assert s0["hp"] == 20200
    assert s0["ranged_mod"] == 32

    # 3 enhancements -> stage 3: +500 HP, +5 ranged
    s3 = evaluate_build("general", ms_lv, dummy_enh[:3], None, [comp_frame_a])
    assert s3["enhance_stage"] == 3
    assert s3["hp"] == 20500
    assert s3["ranged_mod"] == 35

    # 6 enhancements (full) -> stage 6: +1000 HP, +10 ranged
    s6 = evaluate_build("general", ms_lv, dummy_enh, None, [comp_frame_a])
    assert s6["enhance_stage"] == 6
    assert s6["hp"] == 21000
    assert s6["ranged_mod"] == 40

    # Composite armor Type-A at full (6) -> +10 ballistic, +10 beam
    sa6 = evaluate_build("general", ms_lv, dummy_enh, None, [comp_armor_a])
    assert sa6["enhance_stage"] == 6
    assert sa6["ballistic_res"] == 30
    assert sa6["beam_res"] == 30


def test_level_link_system_assumes_main_weapon_level_match():
    cp_html = (CACHE_DIR / "custom_parts.html").read_text(encoding="utf-8")
    parts = parse_custom_parts(cp_html, apply_overrides=True)
    by_key = {(p["name"], p["part_level"]): p for p in parts}
    ll_r = by_key[("レベルリンクシステム［射撃］", 1)]
    ll_m = by_key[("レベルリンクシステム［格闘］", 1)]
    ll_a = by_key[("レベルリンクシステム［装甲］", 1)]

    for lv, exp_atk, exp_def in [(1, 8, 4), (3, 12, 6), (5, 16, 8)]:
        ms_lv = {
            "level": lv, "cost": 600, "hp": 20000,
            "ballistic_res": 20, "beam_res": 20, "melee_res": 20,
            "ranged_mod": 30, "melee_mod": 20,
            "speed": 130, "high_speed": 210, "thruster": 70,
            "slot_short": 15, "slot_mid": 15, "slot_long": 15,
        }
        sr = evaluate_build("general", ms_lv, [], None, [ll_r])
        assert sr["ranged_mod"] == 30 + exp_atk
        sm = evaluate_build("general", ms_lv, [], None, [ll_m])
        assert sm["melee_mod"] == 20 + exp_atk
        sa = evaluate_build("general", ms_lv, [], None, [ll_a])
        assert sa["ballistic_res"] == 20 + exp_def
        assert sa["beam_res"] == 20 + exp_def
        assert sa["melee_res"] == 20 + exp_def


def test_solver_priority_stages_fill_remaining_slots():
    parts = [
        {"id": 1, "part_key": "r1", "name": "射撃パーツ", "part_level": 1, "category": "attack",
         "slot_short": 0, "slot_mid": 0, "slot_long": 2, "exclusive_groups": [],
         "no_same_name_multi_lv": False, "required_role": None, "is_conditional": False,
         "is_owned": 1, "review_status": "verified",
         "effects": [{"effect_type": "ranged_mod_add", "target_attr": "ranged", "base_value": 5}]},
        {"id": 2, "part_key": "d1", "name": "HPパーツ", "part_level": 1, "category": "defense",
         "slot_short": 2, "slot_mid": 0, "slot_long": 0, "exclusive_groups": [],
         "no_same_name_multi_lv": False, "required_role": None, "is_conditional": False,
         "is_owned": 1, "review_status": "verified",
         "effects": [{"effect_type": "hp_add", "target_attr": "all", "base_value": 1000}]},
        {"id": 3, "part_key": "q1", "name": "クイックローダー", "part_level": 1, "category": "assist",
         "slot_short": 0, "slot_mid": 2, "slot_long": 0, "exclusive_groups": ["reload_reduce"],
         "no_same_name_multi_lv": False, "required_role": None, "is_conditional": False,
         "is_owned": 1, "review_status": "verified",
         "effects": [{"effect_type": "reload_reduce_pct", "target_attr": "all", "base_value": 6}]},
    ]
    ms_lv = {
        "level": 1, "cost": 400, "hp": 15000,
        "ballistic_res": 10, "beam_res": 10, "melee_res": 10,
        "ranged_mod": 20, "melee_mod": 10,
        "speed": 125, "high_speed": 190, "thruster": 60,
        "slot_short": 2, "slot_mid": 2, "slot_long": 2,
    }
    req = OptimizeRequest(
        ms_role="general",
        ms_level_data=ms_lv,
        enhancements=[],
        ext_skill=None,
        objective="ranged_effective",
        secondary_objective="weighted_ehp",
        tertiary_objective="reload_reduce",
    )
    res = optimize_parts(parts, req)
    by_id = {p["id"]: p for p in res["selected_parts"]}
    assert set(by_id.keys()) == {1, 2, 3}
    assert by_id[1]["pick_stage"] == 1
    assert by_id[2]["pick_stage"] == 2
    assert by_id[3]["pick_stage"] == 3
    assert res["after"]["reload_reduce_pct"] == 6.0
