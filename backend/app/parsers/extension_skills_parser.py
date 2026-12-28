import re
from typing import Any
from bs4 import BeautifulSoup

from app.parsers.html_table import (
    expand_table,
    find_table_after_heading,
    normalize_level,
    normalize_text,
)

CATEGORY_JP_TO_EN = {
    "攻撃": "attack",
    "防御": "defense",
    "移動": "mobility",
    "補助": "assist",
    "特殊": "special",
}


def _parse_skill_effects(raw_effect: str) -> list[dict[str, Any]]:
    norm = normalize_text(raw_effect)
    effects: list[dict[str, Any]] = []

    # Category-count scaling skills: 「攻撃」「防御」「特殊」タイプのカスタムパーツを1つ装備するごとに...
    m_per = re.search(r"((?:「[^」]+」)+)タイプのカスタムパーツを1つ装備するごとに(.+)", norm)
    if m_per:
        cats_raw = re.findall(r"「([^」]+)」", m_per.group(1))
        target_cats = [CATEGORY_JP_TO_EN[c] for c in cats_raw if c in CATEGORY_JP_TO_EN]
        tail = m_per.group(2)
        for pat, etype in [
            (r"機体HPが(\d+)(?:増加|上昇)", "per_part_cat_hp_add"),
            (r"シールドHPが(\d+)(?:増加|上昇)", "per_part_cat_shield_hp_add"),
            (r"格闘補正が(\d+)(?:増加|上昇)", "per_part_cat_melee_mod_add"),
            (r"射撃補正が(\d+)(?:増加|上昇)", "per_part_cat_ranged_mod_add"),
            (r"耐実弾補正が(\d+)(?:増加|上昇)", "per_part_cat_ballistic_res_add"),
            (r"耐ビーム補正が(\d+)(?:増加|上昇)", "per_part_cat_beam_res_add"),
            (r"耐格闘補正が(\d+)(?:増加|上昇)", "per_part_cat_melee_res_add"),
            (r"スラスターが(\d+)(?:増加|上昇)", "per_part_cat_thruster_add"),
            (r"高速移動が(\d+)(?:増加|上昇)", "per_part_cat_high_speed_add"),
            (r"リロードおよびオーバーヒート時間を(\d+)%短縮", "per_part_cat_reload_oh_reduce_pct"),
        ]:
            m = re.search(pat, tail)
            if m:
                effects.append(
                    {
                        "effect_type": etype,
                        "base_value": float(m.group(1)),
                        "target_categories": target_cats,
                    }
                )
        return effects

    # Direct stat & cap skills (including MS戦複合拡張)
    direct_patterns: list[tuple[str, list[str]]] = [
        (r"射撃補正が(\d+)増加し、射撃補正の上限値が(\d+)増加", ["ranged_mod_add", "ranged_cap_add"]),
        (r"格闘補正が(\d+)増加し、格闘補正の上限値が(\d+)増加", ["melee_mod_add", "melee_cap_add"]),
        (r"耐実弾補正が(\d+)増加し、耐実弾補正の上限値が(\d+)増加", ["ballistic_res_add", "ballistic_res_cap_add"]),
        (r"耐ビーム補正が(\d+)増加し、耐ビーム補正の上限値が(\d+)増加", ["beam_res_add", "beam_res_cap_add"]),
        (r"耐格闘補正が(\d+)増加し、耐格闘補正の上限値が(\d+)増加", ["melee_res_add", "melee_res_cap_add"]),
        (r"スラスターが(\d+)増加し、スラスターの上限値が(\d+)増加", ["thruster_add", "thruster_cap_add"]),
        (r"高速移動速?が(\d+)増加し、高速移動の上限値が(\d+)増加", ["high_speed_add", "high_speed_cap_add"]),
        (r"格闘補正と上限値が(\d+)", ["melee_mod_add", "melee_cap_add"]),
        (r"射撃補正と上限値が(\d+)", ["ranged_mod_add", "ranged_cap_add"]),
        (r"耐実弾補正と上限値が(\d+)", ["ballistic_res_add", "ballistic_res_cap_add"]),
        (r"耐ビーム補正と上限値が(\d+)", ["beam_res_add", "beam_res_cap_add"]),
        (r"耐格闘補正と上限値が(\d+)", ["melee_res_add", "melee_res_cap_add"]),
    ]
    for pat, etypes in direct_patterns:
        m = re.search(pat, norm)
        if m:
            if len(etypes) == 2 and m.lastindex == 2:
                effects.append({"effect_type": etypes[0], "base_value": float(m.group(1))})
                effects.append({"effect_type": etypes[1], "base_value": float(m.group(2))})
            elif len(etypes) == 2 and m.lastindex == 1:
                val = float(m.group(1))
                effects.append({"effect_type": etypes[0], "base_value": val})
                effects.append({"effect_type": etypes[1], "base_value": val})

    return effects


def parse_extension_skills(html: str) -> list[dict[str, Any]]:
    soup = BeautifulSoup(html, "html.parser")
    table = find_table_after_heading(
        soup,
        heading_ids=["id_1ebed81d"],
        heading_texts=["拡張スキル"],
        tags=("h3", "h2"),
    )
    if table is None:
        return []

    grid = expand_table(table)
    skills: list[dict[str, Any]] = []
    current_category = "その他"
    for row in grid[1:]:
        if not row:
            continue
        if len(set(row)) == 1:
            current_category = row[0]
            continue
        if len(row) < 3:
            continue
        name = row[0].strip()
        lvl = normalize_level(row[1])
        if not name or lvl is None:
            continue
        raw_effect = row[2].strip()
        effects = _parse_skill_effects(raw_effect)
        skills.append(
            {
                "name": name,
                "skill_level": lvl,
                "category": current_category,
                "raw_effect": raw_effect,
                "effects": effects,
                "review_status": "auto_verified" if effects else "needs_review",
            }
        )
    return skills
