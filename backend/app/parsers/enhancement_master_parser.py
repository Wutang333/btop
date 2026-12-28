import re
from typing import Any
from bs4 import BeautifulSoup

from app.parsers.html_table import expand_table, normalize_level, normalize_text

ENHANCE_PATTERNS: list[tuple[str, str]] = [
    (r"スラスターが(\d+)増加", "thruster_add"),
    (r"スラスターオーバーヒート時の回復時間が(\d+)%短縮", "thruster_oh_reduce_pct"),
    (r"射撃補正が(\d+)増加", "ranged_mod_add"),
    (r"格闘補正が(\d+)増加", "melee_mod_add"),
    (r"耐実弾補正が(\d+)増加", "ballistic_res_add"),
    (r"耐ビーム補正が(\d+)増加", "beam_res_add"),
    (r"耐格闘補正が(\d+)増加", "melee_res_add"),
    (r"機体HPが(\d+)増加", "hp_add"),
    (r"シールドHPが(\d+)増加", "shield_hp_add"),
    (r"近・中・遠.*パーツスロットが(\d+)スロ(?:ット)?ずつ増加", "slot_all_add"),
    (r"汎用機へ与えるダメージを(\d+)%増加", "vs_general_dmg_pct"),
    (r"支援機へ与えるダメージを(\d+)%増加", "vs_support_dmg_pct"),
    (r"強襲機へ与えるダメージを(\d+)%増加", "vs_raid_dmg_pct"),
    (r"汎用機から受けるダメージを(\d+)%軽減", "from_general_reduce_pct"),
    (r"支援機から受けるダメージを(\d+)%軽減", "from_support_reduce_pct"),
    (r"強襲機から受けるダメージを(\d+)%軽減", "from_raid_reduce_pct"),
    (r"支援砲撃で受けるダメージを(\d+)%軽減", "support_artillery_reduce_pct"),
]


def classify_enhancement_effect(raw_effect: str) -> tuple[str, float]:
    norm = normalize_text(raw_effect)
    for pattern, eff_type in ENHANCE_PATTERNS:
        m = re.search(pattern, norm)
        if m:
            return eff_type, float(m.group(1))
    return "other", 0.0


def parse_enhancement_master(html: str) -> list[dict[str, Any]]:
    soup = BeautifulSoup(html, "html.parser")
    body = soup.find(id="wikibody") or soup
    table = body.find("table")
    if table is None:
        return []

    grid = expand_table(table)
    items: list[dict[str, Any]] = []
    current_category = "その他"
    for row in grid[1:]:
        if not row:
            continue
        # Category divider row (all cells equal due to colspan expansion)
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
        eff_type, eff_val = classify_enhancement_effect(raw_effect)
        items.append(
            {
                "enhance_name": name,
                "enhance_level": lvl,
                "category": current_category,
                "raw_effect": raw_effect,
                "effect_type": eff_type,
                "effect_value": eff_val,
            }
        )
    return items
