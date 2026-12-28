import re
from typing import Any
from bs4 import BeautifulSoup

from app.overrides.custom_parts_overrides import CUSTOM_PARTS_OVERRIDES
from app.parsers.html_table import (
    expand_table,
    normalize_level,
    normalize_text,
    parse_rarity,
)

CATEGORY_MAP = {
    "攻撃系": "attack",
    "防御系": "defense",
    "移動系": "mobility",
    "補助系": "assist",
    "特殊系": "special",
}

SIMPLE_RULE_PATTERNS: list[tuple[str, str, str]] = [
    (r"^射撃補正が(\d+)増加$", "ranged_mod_add", "ranged"),
    (r"^格闘補正が(\d+)増加$", "melee_mod_add", "melee"),
    (r"^機体HPが(\d+)増加$", "hp_add", "all"),
    (r"^耐実弾補正が(\d+)増加$", "ballistic_res_add", "ballistic"),
    (r"^耐ビーム補正が(\d+)増加$", "beam_res_add", "beam"),
    (r"^耐格闘補正が(\d+)増加$", "melee_res_add", "melee"),
    (r"^スラスターが(\d+)増加$", "thruster_add", "all"),
]


def _make_part_key(name: str, level: int) -> str:
    return f"{normalize_text(name)}_lv{level}"


def _to_int(text: str) -> int:
    norm = normalize_text(text)
    m = re.search(r"-?\d+", norm)
    return int(m.group(0)) if m else 0


def _try_simple_rule(raw_desc: str) -> dict[str, Any] | None:
    norm = normalize_text(raw_desc).rstrip("。")
    for pat, eff_type, attr in SIMPLE_RULE_PATTERNS:
        m = re.fullmatch(pat, norm)
        if m:
            return {
                "effects": [
                    {
                        "effect_type": eff_type,
                        "target_attr": attr,
                        "base_value": float(m.group(1)),
                        "per_ms_level_value": 0.0,
                        "cap_value": None,
                        "stack_group": None,
                        "condition_tag": None,
                        "notes": None,
                    }
                ],
                "exclusive_groups": [],
                "no_same_name_multi_lv": False,
                "required_role": None,
                "is_conditional": False,
                "review_status": "auto_verified",
            }
    return None


def parse_custom_parts(html: str, apply_overrides: bool = True) -> list[dict[str, Any]]:
    soup = BeautifulSoup(html, "html.parser")
    body = soup.find(id="wikibody") or soup
    results: list[dict[str, Any]] = []

    for heading in body.find_all(["h3", "h2"]):
        title = heading.get_text(strip=True)
        cat_en = CATEGORY_MAP.get(title)
        if not cat_en:
            continue
        table = heading.find_next("table")
        if table is None:
            continue
        grid = expand_table(table)
        # Skip 2 header rows (or rows where LV is not parseable)
        for row in grid:
            if len(row) < 7:
                continue
            name = row[0].strip()
            lvl = normalize_level(row[1])
            if not name or lvl is None or name == "名称":
                continue
            rarity = parse_rarity(row[2])
            slot_short = _to_int(row[3])
            slot_mid = _to_int(row[4])
            slot_long = _to_int(row[5])
            raw_desc = row[6].strip()

            spec: dict[str, Any] | None = None
            if apply_overrides:
                spec = CUSTOM_PARTS_OVERRIDES.get((name, lvl))
            if spec is None:
                spec = _try_simple_rule(raw_desc)
            if spec is None:
                spec = {
                    "effects": [],
                    "exclusive_groups": [],
                    "no_same_name_multi_lv": False,
                    "required_role": None,
                    "is_conditional": False,
                    "review_status": "needs_review",
                }

            results.append(
                {
                    "part_key": _make_part_key(name, lvl),
                    "name": name,
                    "part_level": lvl,
                    "category": cat_en,
                    "rarity": rarity,
                    "slot_short": slot_short,
                    "slot_mid": slot_mid,
                    "slot_long": slot_long,
                    "raw_description": raw_desc,
                    "exclusive_groups": list(spec.get("exclusive_groups", [])),
                    "no_same_name_multi_lv": bool(spec.get("no_same_name_multi_lv", False)),
                    "required_role": spec.get("required_role"),
                    "is_conditional": bool(spec.get("is_conditional", False)),
                    "review_status": spec["review_status"],
                    "effects": list(spec.get("effects", [])),
                }
            )
    return results
