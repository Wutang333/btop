"""Manually audited custom parts definitions for initial data quality.

Key: (part_name, part_level)
Only exact matches against audited wiki entries are applied; any new part or
changed description falls back to rule-based extraction / needs_review.
"""

from typing import Any


def _eff(
    effect_type: str,
    base_value: float,
    target_attr: str | None = None,
    per_ms_level_value: float = 0.0,
    cap_value: float | None = None,
    stack_group: str | None = None,
    condition_tag: str | None = None,
    notes: str | None = None,
) -> dict[str, Any]:
    return {
        "effect_type": effect_type,
        "target_attr": target_attr,
        "base_value": base_value,
        "per_ms_level_value": per_ms_level_value,
        "cap_value": cap_value,
        "stack_group": stack_group,
        "condition_tag": condition_tag,
        "notes": notes,
    }


def _spec(
    effects: list[dict[str, Any]],
    *,
    exclusive_groups: list[str] | None = None,
    no_same_name_multi_lv: bool = False,
    required_role: str | None = None,
    is_conditional: bool = False,
) -> dict[str, Any]:
    return {
        "effects": effects,
        "exclusive_groups": exclusive_groups or [],
        "no_same_name_multi_lv": no_same_name_multi_lv,
        "required_role": required_role,
        "is_conditional": is_conditional,
        "review_status": "verified",
    }


CUSTOM_PARTS_OVERRIDES: dict[tuple[str, int], dict[str, Any]] = {
    # ==================== 攻撃系 ====================
    ("射撃強化プログラム", 1): _spec([_eff("ranged_mod_add", 2, "ranged")]),
    ("射撃強化プログラム", 2): _spec([_eff("ranged_mod_add", 5, "ranged")]),
    ("射撃強化プログラム", 3): _spec([_eff("ranged_mod_add", 7, "ranged")]),
    ("射撃強化プログラム", 4): _spec([_eff("ranged_mod_add", 10, "ranged")]),
    ("射撃強化プログラム", 5): _spec([_eff("ranged_mod_add", 13, "ranged")]),
    ("格闘強化プログラム", 1): _spec([_eff("melee_mod_add", 2, "melee")]),
    ("格闘強化プログラム", 2): _spec([_eff("melee_mod_add", 5, "melee")]),
    ("格闘強化プログラム", 3): _spec([_eff("melee_mod_add", 7, "melee")]),
    ("格闘強化プログラム", 4): _spec([_eff("melee_mod_add", 10, "melee")]),
    ("格闘強化プログラム", 5): _spec([_eff("melee_mod_add", 13, "melee")]),
    # オーバーチューン（LV違い併用可、同一効果上限cap_valueあり）
    ("オーバーチューン［射撃］", 1): _spec([
        _eff("dmg_mult_pct", 1, "ranged", per_ms_level_value=3, cap_value=10, stack_group="ot_ranged_dmg"),
    ]),
    ("オーバーチューン［射撃］", 2): _spec([
        _eff("dmg_mult_pct", 4, "ranged", per_ms_level_value=2, cap_value=10, stack_group="ot_ranged_dmg"),
    ]),
    ("オーバーチューン［射撃］", 3): _spec([
        _eff("dmg_mult_pct", 3, "ranged", per_ms_level_value=3, cap_value=12, stack_group="ot_ranged_dmg"),
    ]),
    ("オーバーチューン［格闘］", 1): _spec([
        _eff("dmg_mult_pct", 3, "melee", per_ms_level_value=3, cap_value=12, stack_group="ot_melee_dmg"),
    ]),
    ("オーバーチューン［格闘］", 2): _spec([
        _eff("dmg_mult_pct", 6, "melee", per_ms_level_value=2, cap_value=12, stack_group="ot_melee_dmg"),
    ]),
    ("オーバーチューン［格闘］", 3): _spec([
        _eff("dmg_mult_pct", 3, "melee", per_ms_level_value=4, cap_value=15, stack_group="ot_melee_dmg"),
    ]),
    ("射撃特化プログラム", 1): _spec([
        _eff("dmg_mult_pct", 5, "ranged"),
        _eff("dmg_mult_pct", -3, "melee"),
        _eff("hp_add", -1000, "all"),
    ]),
    ("格闘特化プログラム", 1): _spec([
        _eff("dmg_mult_pct", 5, "melee"),
        _eff("dmg_mult_pct", -3, "ranged"),
        _eff("hp_add", -500, "all"),
    ]),
    ("イレギュラーDBL", 1): _spec([], exclusive_groups=["irregular_dbl"]),
    ("試験型イレギュラーDBL", 1): _spec([], exclusive_groups=["irregular_dbl"]),
    ("特殊燃焼剤", 1): _spec([]),
    ("火器管制最適化システム", 1): _spec(
        [
            _eff("ranged_mod_add", 2, "ranged"),
            _eff("dmg_mult_pct", 5, "beam", notes="ビーム射撃兵装のみ"),
        ],
        exclusive_groups=["asl_up", "beam_focus_reduce"],
    ),
    ("レベルリンクシステム［格闘］", 1): _spec(
        [_eff("melee_mod_add", 8, "melee", per_ms_level_value=2, notes="主兵装LV一致前提(LV1:+8, LV2:+10, LV3:+12, LV4:+14, LV5:+16)")],
        exclusive_groups=["level_link"],
    ),
    ("レベルリンクシステム［射撃］", 1): _spec(
        [_eff("ranged_mod_add", 8, "ranged", per_ms_level_value=2, notes="主兵装LV一致前提(LV1:+8, LV2:+10, LV3:+12, LV4:+14, LV5:+16)")],
        exclusive_groups=["level_link"],
    ),
    ("カテゴリ特攻プログラム［強襲］", 1): _spec(
        [
            _eff("ranged_mod_add", 7, "ranged"),
            _eff("melee_mod_add", 7, "melee"),
        ],
        required_role="raid",
    ),
    ("コネクティングシステム［支援Ⅰ型］", 1): _spec(
        [
            _eff("dmg_mult_pct", 5, "beam", notes="ビーム射撃兵装のみ"),
            _eff("oh_reduce_pct", 10, "beam"),
        ],
        exclusive_groups=["connecting"],
    ),
    ("コネクティングシステム［支援Ⅱ型］", 1): _spec(
        [
            _eff("dmg_mult_pct", 7, "ballistic", notes="実弾射撃兵装のみ"),
            _eff("reload_reduce_pct", 10, "all"),
        ],
        exclusive_groups=["connecting", "reload_reduce"],
    ),
    ("CP内蔵特殊構造材", 1): _spec(
        [
            _eff("dmg_mult_pct", 5, "all"),
            _eff("high_speed_add", 10, "all"),
        ],
        exclusive_groups=["high_speed_up"],
    ),
    ("弾薬強化キット", 1): _spec(
        [
            _eff("dmg_mult_pct", 10, "ballistic", notes="実弾属性の機体HP与ダメ+10%"),
            _eff("reload_reduce_pct", 15, "all"),
        ],
        exclusive_groups=["reload_reduce"],
    ),

    # ==================== 防御系 ====================
    ("強化フレーム", 1): _spec([_eff("hp_add", 200, "all")]),
    ("強化フレーム", 2): _spec([_eff("hp_add", 500, "all")]),
    ("強化フレーム", 3): _spec([_eff("hp_add", 700, "all")]),
    ("強化フレーム", 4): _spec([_eff("hp_add", 1000, "all")]),
    ("強化フレーム", 5): _spec([_eff("hp_add", 1200, "all")]),
    ("新型フレーム", 1): _spec([_eff("hp_add", 800, "all")]),
    ("新型フレーム", 2): _spec([_eff("hp_add", 1000, "all")]),
    ("新型フレーム", 3): _spec([_eff("hp_add", 1200, "all")]),
    ("新型フレーム", 4): _spec([_eff("hp_add", 2400, "all")]),
    ("シールド補強材", 1): _spec([]),
    ("シールド補強材", 2): _spec([]),
    ("シールド補強材", 3): _spec([]),
    ("シールド補強材", 4): _spec([]),
    ("シールド補強材", 5): _spec([]),
    ("コネクティングシステム［汎用Ⅱ型］", 1): _spec(
        [_eff("hp_add", 2000, "all")],
        exclusive_groups=["connecting"],
    ),
    ("耐実弾装甲", 1): _spec([_eff("ballistic_res_add", 3, "ballistic")]),
    ("耐実弾装甲", 2): _spec([_eff("ballistic_res_add", 6, "ballistic")]),
    ("耐実弾装甲", 3): _spec([_eff("ballistic_res_add", 10, "ballistic")]),
    ("耐実弾装甲", 4): _spec([_eff("ballistic_res_add", 15, "ballistic")]),
    ("耐実弾装甲", 5): _spec([_eff("ballistic_res_add", 20, "ballistic")]),
    ("耐ビーム装甲", 1): _spec([_eff("beam_res_add", 3, "beam")]),
    ("耐ビーム装甲", 2): _spec([_eff("beam_res_add", 6, "beam")]),
    ("耐ビーム装甲", 3): _spec([_eff("beam_res_add", 10, "beam")]),
    ("耐ビーム装甲", 4): _spec([_eff("beam_res_add", 15, "beam")]),
    ("耐ビーム装甲", 5): _spec([_eff("beam_res_add", 20, "beam")]),
    ("耐格闘装甲", 1): _spec([_eff("melee_res_add", 3, "melee")]),
    ("耐格闘装甲", 2): _spec([_eff("melee_res_add", 6, "melee")]),
    ("耐格闘装甲", 3): _spec([_eff("melee_res_add", 10, "melee")]),
    ("耐格闘装甲", 4): _spec([_eff("melee_res_add", 15, "melee")]),
    ("耐格闘装甲", 5): _spec([_eff("melee_res_add", 20, "melee")]),
    ("新型耐実弾装甲", 1): _spec(
        [
            _eff("ballistic_res_add", 12, "ballistic"),
            _eff("ballistic_res_cap_add", 20, "ballistic"),
        ],
        exclusive_groups=["novel_armor"],
    ),
    ("新型耐ビーム装甲", 1): _spec(
        [
            _eff("beam_res_add", 12, "beam"),
            _eff("beam_res_cap_add", 20, "beam"),
        ],
        exclusive_groups=["novel_armor"],
    ),
    ("新型耐格闘装甲", 1): _spec(
        [
            _eff("melee_res_add", 12, "melee"),
            _eff("melee_res_cap_add", 20, "melee"),
        ],
        exclusive_groups=["novel_armor"],
    ),
    ("オーバーチューン［フレーム］", 1): _spec([
        _eff("hp_add", 300, "all", per_ms_level_value=900, cap_value=3000, stack_group="ot_frame_hp"),
    ]),
    ("オーバーチューン［実弾装甲］", 1): _spec([
        _eff("dmg_taken_reduce_pct", 3, "ballistic", per_ms_level_value=4, cap_value=15, stack_group="ot_ballistic_def"),
    ]),
    ("オーバーチューン［ビーム装甲］", 1): _spec([
        _eff("dmg_taken_reduce_pct", 3, "beam", per_ms_level_value=4, cap_value=15, stack_group="ot_beam_def"),
    ]),
    ("オーバーチューン［格闘装甲］", 1): _spec([
        _eff("dmg_taken_reduce_pct", 3, "melee", per_ms_level_value=4, cap_value=15, stack_group="ot_melee_def"),
    ]),
    ("ヘビーアーマー", 1): _spec([
        _eff("ballistic_res_add", 1, "ballistic", per_ms_level_value=3, cap_value=10, stack_group="heavy_armor_bal"),
        _eff("beam_res_add", 1, "beam", per_ms_level_value=3, cap_value=10, stack_group="heavy_armor_beam"),
        _eff("melee_res_add", 1, "melee", per_ms_level_value=3, cap_value=10, stack_group="heavy_armor_melee"),
    ]),
    ("複合装甲材［Type-A］", 1): _spec(
        [
            _eff("ballistic_res_add", 4, "ballistic", notes="強化3段+3, 6段+3"),
            _eff("beam_res_add", 4, "beam", notes="強化3段+3, 6段+3"),
            _eff("ballistic_res_add", 3, "ballistic", condition_tag="enhance_stage_3"),
            _eff("beam_res_add", 3, "beam", condition_tag="enhance_stage_3"),
            _eff("ballistic_res_add", 3, "ballistic", condition_tag="enhance_stage_6"),
            _eff("beam_res_add", 3, "beam", condition_tag="enhance_stage_6"),
        ],
        exclusive_groups=["composite_armor"],
    ),
    ("複合装甲材［Type-B］", 1): _spec(
        [
            _eff("melee_res_add", 4, "melee", notes="強化3段+3, 6段+3"),
            _eff("beam_res_add", 4, "beam", notes="強化3段+3, 6段+3"),
            _eff("melee_res_add", 3, "melee", condition_tag="enhance_stage_3"),
            _eff("beam_res_add", 3, "beam", condition_tag="enhance_stage_3"),
            _eff("melee_res_add", 3, "melee", condition_tag="enhance_stage_6"),
            _eff("beam_res_add", 3, "beam", condition_tag="enhance_stage_6"),
        ],
        exclusive_groups=["composite_armor"],
    ),
    ("複合装甲材［Type-C］", 1): _spec(
        [
            _eff("ballistic_res_add", 4, "ballistic", notes="強化3段+3, 6段+3"),
            _eff("melee_res_add", 4, "melee", notes="強化3段+3, 6段+3"),
            _eff("ballistic_res_add", 3, "ballistic", condition_tag="enhance_stage_3"),
            _eff("melee_res_add", 3, "melee", condition_tag="enhance_stage_3"),
            _eff("ballistic_res_add", 3, "ballistic", condition_tag="enhance_stage_6"),
            _eff("melee_res_add", 3, "melee", condition_tag="enhance_stage_6"),
        ],
        exclusive_groups=["composite_armor"],
    ),
    ("サイコ・パッケージ", 1): _spec([
        _eff("hp_add", 1200, "all"),
        _eff("dmg_taken_reduce_pct", 10, "psycommu", condition_tag="psycommu_incoming", notes="サイコミュ兵装被弾のみ"),
    ]),
    ("新型緩衝材", 1): _spec([
        _eff("dmg_taken_reduce_pct", 3, "all"),
    ]),
    ("特殊強化フレーム［Type-A］", 1): _spec(
        [
            _eff("hp_pct", 5, "all"),
            _eff("ballistic_res_add", 9, "ballistic"),
            _eff("beam_res_add", 9, "beam"),
        ],
        exclusive_groups=["special_frame"],
    ),
    ("特殊強化フレーム［Type-B］", 1): _spec(
        [
            _eff("hp_pct", 5, "all"),
            _eff("melee_res_add", 18, "melee"),
        ],
        exclusive_groups=["special_frame"],
    ),
    ("特殊強化フレーム［Type-C］", 1): _spec(
        [
            _eff("hp_pct", 8, "all"),
            _eff("ballistic_res_add", 9, "ballistic"),
            _eff("melee_res_add", 9, "melee"),
        ],
        exclusive_groups=["special_frame"],
    ),
    ("特殊強化フレーム［Type-D］", 1): _spec(
        [
            _eff("hp_pct", 5, "all"),
            _eff("beam_res_add", 9, "beam"),
            _eff("melee_res_add", 9, "melee"),
        ],
        exclusive_groups=["special_frame"],
    ),
    ("爆風軽減装甲", 1): _spec([
        _eff("ballistic_res_add", 7, "ballistic"),
        _eff("dmg_taken_reduce_pct", 15, "ballistic", condition_tag="blast_incoming", notes="爆風ダメージ軽減"),
    ]),
    ("レベルリンクシステム［装甲］", 1): _spec(
        [
            _eff("ballistic_res_add", 4, "ballistic", per_ms_level_value=1, notes="主兵装LV一致前提(LV1:+4, LV2:+5, LV3:+6, LV4:+7, LV5:+8)"),
            _eff("beam_res_add", 4, "beam", per_ms_level_value=1, notes="主兵装LV一致前提(LV1:+4, LV2:+5, LV3:+6, LV4:+7, LV5:+8)"),
            _eff("melee_res_add", 4, "melee", per_ms_level_value=1, notes="主兵装LV一致前提(LV1:+4, LV2:+5, LV3:+6, LV4:+7, LV5:+8)"),
        ],
        exclusive_groups=["level_link"],
    ),
    ("特殊強化装置［Type-γ］", 1): _spec(
        [
            _eff("ballistic_res_pct", 14, "ballistic"),
            _eff("beam_res_pct", 14, "beam"),
            _eff("melee_res_pct", 14, "melee"),
            _eff("hp_add", 1200, "all"),
        ],
        exclusive_groups=["special_enhancer"],
    ),
    ("教育型コンピューター［特防］", 1): _spec(
        [_eff("dmg_taken_reduce_pct", 10, "all")],
        exclusive_groups=["edu_computer"],
    ),
    ("貫通軽減装甲", 1): _spec([
        _eff("ballistic_res_add", 5, "ballistic"),
        _eff("beam_res_add", 5, "beam"),
        _eff("dmg_taken_reduce_pct", 20, "ranged", condition_tag="piercing_incoming", notes="貫通兵装被弾のみ"),
    ]),
    ("衝撃分散装甲［耐実弾］", 1): _spec(
        [_eff("dmg_taken_reduce_pct", 10, "ballistic", condition_tag="shock_split_bal", notes="単発3%未満20%/以上10%")],
        is_conditional=True,
    ),
    ("衝撃分散装甲［耐ビーム］", 1): _spec(
        [_eff("dmg_taken_reduce_pct", 10, "beam", condition_tag="shock_split_beam", notes="単発8%未満10%/以上25%")],
        is_conditional=True,
    ),

    # ==================== 移動系 ====================
    ("高性能走行制御機構", 1): _spec([_eff("speed_add", 5, "all")], exclusive_groups=["speed_up"]),
    ("噴射制御装置", 1): _spec([_eff("thruster_add", 5, "all")]),
    ("噴射制御装置", 2): _spec([_eff("thruster_add", 7, "all")]),
    ("噴射制御装置", 3): _spec([_eff("thruster_add", 10, "all")]),
    ("噴射制御装置", 4): _spec([_eff("thruster_add", 12, "all")]),
    ("噴射制御装置", 5): _spec([_eff("thruster_add", 15, "all")]),
    ("大出力追加ブースター", 1): _spec([_eff("high_speed_add", 5, "all"), _eff("thruster_add", 10, "all")], exclusive_groups=["high_speed_up"]),
    ("オーバーチューン［機動］", 1): _spec([
        _eff("high_speed_add", 1, "all", per_ms_level_value=3, cap_value=10, stack_group="ot_mobility"),
    ], exclusive_groups=["high_speed_up"]),
    ("オーバーチューン［機動］", 2): _spec([
        _eff("high_speed_add", 2, "all", per_ms_level_value=1, cap_value=5, stack_group="ot_mobility"),
    ], exclusive_groups=["high_speed_up"]),
    ("オーバーチューン［スラスター］", 1): _spec([
        _eff("thruster_add", 3, "all", per_ms_level_value=4, cap_value=15, stack_group="ot_thruster"),
    ]),
    ("運動性能強化機構", 1): _spec([_eff("speed_add", 10, "all")], exclusive_groups=["speed_up", "turn_up"]),
    ("燃焼効率補助装置", 1): _spec([]),
    ("コンポジットモーター", 1): _spec([_eff("speed_add", 7, "all")], exclusive_groups=["speed_up", "turn_up"]),
    ("高純度推進材", 1): _spec([_eff("thruster_add", 15, "all"), _eff("thruster_cap_add", 10, "all")]),
    ("コネクティングシステム［汎用Ⅰ型］", 1): _spec(
        [_eff("speed_add", 7, "all"), _eff("thruster_add", 7, "all")],
        exclusive_groups=["connecting", "speed_up"],
        required_role="general",
    ),
    ("謎の電子回路", 1): _spec(
        [
            _eff("speed_add", 3, "all", condition_tag="before_4min"),
            _eff("high_speed_add", 3, "all", condition_tag="before_4min"),
            _eff("ranged_mod_add", 5, "ranged", condition_tag="after_4min"),
            _eff("melee_mod_add", 5, "melee", condition_tag="after_4min"),
        ],
        is_conditional=True,
    ),

    # ==================== 補助系 ====================
    ("冷却システム", 1): _spec([_eff("thruster_add", 3, "all")]),
    ("冷却システム", 2): _spec([_eff("thruster_add", 5, "all")]),
    ("冷却システム", 3): _spec([_eff("thruster_add", 7, "all")]),
    ("冷却システム", 4): _spec([_eff("thruster_add", 10, "all")]),
    ("冷却システム", 5): _spec([_eff("thruster_add", 13, "all")]),
    ("強制冷却システム", 1): _spec([]),
    ("強制冷却システム", 2): _spec([]),
    ("強制冷却システム", 3): _spec([]),
    ("強制冷却システム", 4): _spec([]),
    ("強制冷却システム", 5): _spec([]),
    ("クイックローダー", 1): _spec([_eff("reload_reduce_pct", 3, "all")], exclusive_groups=["reload_reduce"]),
    ("クイックローダー", 2): _spec([_eff("reload_reduce_pct", 6, "all")], exclusive_groups=["reload_reduce"]),
    ("クイックローダー", 3): _spec([_eff("reload_reduce_pct", 10, "all")], exclusive_groups=["reload_reduce"]),
    ("クイックローダー", 4): _spec([_eff("reload_reduce_pct", 15, "all")], exclusive_groups=["reload_reduce"]),
    ("補助ジェネレーター", 1): _spec([_eff("oh_reduce_pct", 3, "beam")]),
    ("補助ジェネレーター", 2): _spec([_eff("oh_reduce_pct", 6, "beam")]),
    ("補助ジェネレーター", 3): _spec([_eff("oh_reduce_pct", 10, "beam")]),
    ("補助ジェネレーター", 4): _spec([_eff("oh_reduce_pct", 15, "beam")]),
    ("補助ジェネレーター", 5): _spec([_eff("oh_reduce_pct", 20, "beam")]),
    ("高精度集束リング", 1): _spec([], exclusive_groups=["beam_focus_reduce"]),
    ("高精度集束リング", 2): _spec([], exclusive_groups=["beam_focus_reduce"]),
    ("高精度集束リング", 3): _spec([], exclusive_groups=["beam_focus_reduce"]),
    ("AD-DCS", 1): _spec([], no_same_name_multi_lv=True),
    ("AD-DCS", 2): _spec([], no_same_name_multi_lv=True),
    ("フィールドモーター", 1): _spec([], exclusive_groups=["turn_up"]),
    ("フィールドモーター", 2): _spec([], exclusive_groups=["turn_up"]),
    ("フィールドモーター", 3): _spec([], exclusive_groups=["turn_up"]),
    ("AD-ASL", 1): _spec([], exclusive_groups=["asl_up"]),
    ("AD-ASL", 2): _spec([], exclusive_groups=["asl_up"]),
    ("電子防護システム", 1): _spec([], is_conditional=True),
    ("大容量補給パック", 1): _spec(
        [
            _eff("reload_reduce_pct", 15, "all"),
            _eff("oh_reduce_pct", 15, "beam"),
        ],
        exclusive_groups=["reload_reduce"],
    ),
    ("緊急修復モジュール", 1): _spec([_eff("hp_add", 2500, "all")]),

    # ==================== 特殊系 ====================
    ("脚部特殊装甲", 1): _spec([], no_same_name_multi_lv=True),
    ("脚部特殊装甲", 2): _spec([], no_same_name_multi_lv=True),
    ("脚部特殊装甲", 3): _spec([], no_same_name_multi_lv=True),
    ("脚部特殊装甲", 4): _spec([], no_same_name_multi_lv=True),
    ("頭部特殊装甲", 1): _spec([], no_same_name_multi_lv=True),
    ("頭部特殊装甲", 2): _spec([], no_same_name_multi_lv=True),
    ("頭部特殊装甲", 3): _spec([], no_same_name_multi_lv=True),
    ("背部特殊装甲", 1): _spec([], no_same_name_multi_lv=True),
    ("背部特殊装甲", 2): _spec([], no_same_name_multi_lv=True),
    ("背部特殊装甲", 3): _spec([], no_same_name_multi_lv=True),
    ("データベースリンク", 1): _spec([]),
    ("データベースリンク", 2): _spec([]),
    ("スペースドフレーム", 1): _spec([_eff("hp_add", 200, "all"), _eff("thruster_add", 3, "all")]),
    ("スペースドフレーム", 2): _spec([_eff("hp_add", 400, "all"), _eff("thruster_add", 5, "all")]),
    ("スペースドフレーム", 3): _spec([_eff("hp_add", 600, "all"), _eff("thruster_add", 7, "all")]),
    ("スペースドフレーム", 4): _spec([_eff("hp_add", 1000, "all"), _eff("thruster_add", 8, "all")]),
    ("スペースドアーマー", 1): _spec([
        _eff("thruster_add", 4, "all"),
        _eff("ballistic_res_add", 4, "ballistic"),
        _eff("beam_res_add", 4, "beam"),
        _eff("melee_res_add", 4, "melee"),
    ]),
    ("サイコフレーム", 1): _spec([_eff("dmg_taken_reduce_pct", 3, "all")]),
    ("教育型コンピューター", 1): _spec([
        _eff("dmg_mult_pct", 3, "all", notes="4分経過後はさらに上昇(基本値のみ計算)"),
        _eff("dmg_taken_reduce_pct", 3, "all", notes="4分経過後はさらに上昇(基本値のみ計算)"),
    ]),
    ("教育型コンピューター［特射］", 1): _spec(
        [
            _eff("dmg_mult_pct", 4, "ranged", notes="4分経過後はさらに上昇"),
            _eff("dmg_taken_reduce_pct", 4, "ranged", notes="4分経過後はさらに上昇"),
        ],
        exclusive_groups=["edu_computer"],
    ),
    ("教育型コンピューター［特格］", 1): _spec(
        [
            _eff("dmg_mult_pct", 5, "melee", notes="4分経過後はさらに上昇"),
            _eff("dmg_taken_reduce_pct", 7, "melee", notes="4分経過後はさらに上昇"),
        ],
        exclusive_groups=["edu_computer"],
    ),
    ("複合フレーム［Type-A］", 1): _spec(
        [
            _eff("hp_add", 200, "all"),
            _eff("ranged_mod_add", 2, "ranged"),
            _eff("hp_add", 300, "all", condition_tag="enhance_stage_3"),
            _eff("ranged_mod_add", 3, "ranged", condition_tag="enhance_stage_3"),
            _eff("hp_add", 500, "all", condition_tag="enhance_stage_6"),
            _eff("ranged_mod_add", 5, "ranged", condition_tag="enhance_stage_6"),
        ],
        exclusive_groups=["composite_frame"],
    ),
    ("複合フレーム［Type-B］", 1): _spec(
        [
            _eff("hp_add", 200, "all"),
            _eff("melee_mod_add", 2, "melee"),
            _eff("hp_add", 300, "all", condition_tag="enhance_stage_3"),
            _eff("melee_mod_add", 3, "melee", condition_tag="enhance_stage_3"),
            _eff("hp_add", 500, "all", condition_tag="enhance_stage_6"),
            _eff("melee_mod_add", 5, "melee", condition_tag="enhance_stage_6"),
        ],
        exclusive_groups=["composite_frame"],
    ),
    ("水中戦適正化装置", 1): _spec([]),
    ("射撃攻防プログラム", 1): _spec([
        _eff("ranged_mod_add", 5, "ranged"),
        _eff("dmg_taken_reduce_pct", 5, "ranged"),
    ]),
    ("格闘攻防プログラム", 1): _spec([
        _eff("melee_mod_add", 5, "melee"),
        _eff("dmg_taken_reduce_pct", 10, "melee"),
    ]),
    ("総合強化プログラム［格闘］", 1): _spec([
        _eff("melee_mod_add", 1, "melee", per_ms_level_value=1, cap_value=5, stack_group="total_prog_melee_mod"),
        _eff("melee_res_add", 1, "melee", per_ms_level_value=1, cap_value=5, stack_group="total_prog_melee_res"),
        _eff("high_speed_add", 1, "all", per_ms_level_value=1, cap_value=5, stack_group="total_prog_melee_hs"),
        _eff("thruster_add", 1, "all", per_ms_level_value=1, cap_value=5, stack_group="total_prog_melee_thr"),
    ], exclusive_groups=["high_speed_up"]),
    ("総合強化プログラム［射撃］", 1): _spec([
        _eff("hp_add", 100, "all", per_ms_level_value=100, cap_value=500, stack_group="total_prog_ranged_hp"),
        _eff("ballistic_res_add", 1, "ballistic", per_ms_level_value=1, cap_value=5, stack_group="total_prog_ranged_bal"),
        _eff("beam_res_add", 1, "beam", per_ms_level_value=1, cap_value=5, stack_group="total_prog_ranged_beam"),
        _eff("ranged_mod_add", 1, "ranged", per_ms_level_value=1, cap_value=5, stack_group="total_prog_ranged_mod"),
    ]),
    ("特殊強化装置［Type-α］", 1): _spec(
        [
            _eff("melee_mod_pct", 20, "melee"),
            _eff("hp_add", 1000, "all"),
        ],
        exclusive_groups=["special_enhancer"],
    ),
    ("特殊強化装置［Type-β］", 1): _spec(
        [
            _eff("ranged_mod_pct", 20, "ranged"),
            _eff("hp_add", 1000, "all"),
        ],
        exclusive_groups=["special_enhancer"],
    ),
    ("カテゴリ特攻プログラム［汎用］", 1): _spec(
        [_eff("hp_add", 2000, "all")],
        required_role="general",
    ),
    ("カテゴリ特攻プログラム［支援］", 1): _spec(
        [_eff("dmg_taken_reduce_pct", 10, "all", condition_tag="cat_support_spec", notes="wiki値未記載のため仮10%・条件付き")],
        required_role="support",
        is_conditional=True,
    ),
    ("コネクティングシステム［強襲Ⅰ型］", 1): _spec(
        [
            _eff("melee_mod_add", 10, "melee"),
            _eff("melee_res_add", 10, "melee"),
        ],
        exclusive_groups=["connecting"],
    ),
    ("コネクティングシステム［強襲Ⅱ型］", 1): _spec(
        [
            _eff("ranged_mod_add", 5, "ranged"),
            _eff("ballistic_res_add", 5, "ballistic"),
            _eff("beam_res_add", 5, "beam"),
        ],
        exclusive_groups=["connecting"],
    ),
    ("ハロ（V）", 1): _spec(
        [
            _eff("hp_add", 500, "all"),
            _eff("ballistic_res_add", 3, "ballistic"),
            _eff("beam_res_add", 3, "beam"),
            _eff("melee_res_add", 3, "melee"),
            _eff("ranged_mod_add", 3, "ranged"),
            _eff("melee_mod_add", 3, "melee"),
            _eff("high_speed_add", 3, "all"),
            _eff("thruster_add", 3, "all"),
            _eff("speed_add", 3, "all"),
        ],
        exclusive_groups=["speed_up", "high_speed_up"],
    ),
}
