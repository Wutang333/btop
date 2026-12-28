import json
import re
from typing import Any
from bs4 import BeautifulSoup, Tag

from app.parsers.enhancement_master_parser import classify_enhancement_effect
from app.parsers.html_table import (
    expand_table,
    find_table_after_heading,
    normalize_level,
    normalize_text,
)

ROLE_MENUS = [
    ("menu_kyoushu", "raid"),
    ("menu_hanyou", "general"),
    ("menu_sien", "support"),
]

ROLE_TABLES = [
    ("table_kyoushu", "raid"),
    ("table_hanyou", "general"),
    ("table_sien", "support"),
]


def _extract_int(text: str) -> int | None:
    norm = normalize_text(text).replace(",", "")
    m = re.search(r"-?\d+", norm)
    return int(m.group(0)) if m else None


def _extract_float(text: str) -> float | None:
    norm = normalize_text(text).replace(",", "")
    m = re.search(r"\d+(?:\.\d+)?", norm)
    return float(m.group(0)) if m else None


def parse_ms_list(top_html: str) -> list[dict[str, str]]:
    soup = BeautifulSoup(top_html, "html.parser")
    seen: set[str] = set()
    items: list[dict[str, str]] = []
    for menu_id, role in ROLE_MENUS:
        menu = soup.find(id=menu_id)
        if menu is None:
            continue
        for a in menu.find_all("a", href=True):
            name = a.get_text(" ", strip=True)
            href = a["href"]
            if not name or "一覧ページ" in name or "#" in href:
                continue
            m = re.search(r"pages/(\d+)\.html", href)
            if not m:
                continue
            page_id = m.group(1)
            if page_id in seen:
                continue
            seen.add(page_id)
            url = f"https:{href}" if href.startswith("//") else href
            items.append(
                {
                    "page_id": page_id,
                    "url": url,
                    "name": name,
                    "role": role,
                }
            )
    return items


def _find_role_and_status_table(soup: BeautifulSoup) -> tuple[str, Tag | None]:
    for tid, role in ROLE_TABLES:
        el = soup.find(id=tid)
        if el is not None:
            tbl = el if el.name == "table" else el.find("table")
            if tbl is not None:
                return role, tbl

    # Fallback: locate status table under 数値情報/機体 heading when #table_* wrapper is omitted
    tbl = find_table_after_heading(
        soup, heading_ids=["id_f2150a0e"], heading_texts=["機体"], tags=("h3", "h2")
    )
    if tbl is not None and "機体HP" in tbl.get_text(" ", strip=True):
        first_cell = ""
        first_row = tbl.find("tr")
        if first_row:
            c0 = first_row.find(["th", "td"])
            if c0:
                first_cell = normalize_text(c0.get_text(" ", strip=True))
        if "強襲" in first_cell:
            return "raid", tbl
        if "汎用" in first_cell:
            return "general", tbl
        if "支援" in first_cell:
            return "support", tbl
        return "unknown", tbl

    return "unknown", None


def _parse_levels_and_slots(soup: BeautifulSoup) -> tuple[str, list[dict[str, Any]]]:
    role, status_tbl = _find_role_and_status_table(soup)
    if status_tbl is None:
        return role, []

    grid = expand_table(status_tbl)
    if not grid:
        return role, []

    header = grid[0]
    lv_cols: dict[int, int] = {}
    for idx, cell in enumerate(header):
        lv = normalize_level(cell)
        if lv is not None and idx > 0:
            lv_cols[lv] = idx

    row_map: dict[str, list[str]] = {}
    for row in grid[1:]:
        if row:
            key = normalize_text(row[0])
            row_map[key] = row

    def get_val(row_keys: list[str], col_idx: int, allow_shared: bool = False) -> int | None:
        for rk in row_keys:
            row = row_map.get(rk)
            if row is None:
                continue
            if col_idx < len(row):
                v = _extract_int(row[col_idx])
                if v is not None:
                    return v
            # Single-value colspan row (e.g. スピード / 高速移動 / スラスター)
            if allow_shared and len(row) > 1:
                v = _extract_int(row[1])
                if v is not None:
                    return v
        return None

    # Parse slots table
    slot_tbl = find_table_after_heading(
        soup, heading_ids=["id_cf2f60fe"], heading_texts=["パーツスロット"], tags=("h3", "h2")
    )
    slot_data: dict[int, dict[str, int | None]] = {}
    if slot_tbl is not None:
        sgrid = expand_table(slot_tbl)
        if sgrid:
            s_lv_cols = {
                normalize_level(c): i for i, c in enumerate(sgrid[0]) if i > 0 and normalize_level(c) is not None
            }
            s_rows = {normalize_text(r[0]): r for r in sgrid[1:] if r}
            for lv, cidx in s_lv_cols.items():
                slot_data[lv] = {
                    "slot_short": _extract_int(s_rows["近距離"][cidx]) if "近距離" in s_rows and cidx < len(s_rows["近距離"]) else None,
                    "slot_mid": _extract_int(s_rows["中距離"][cidx]) if "中距離" in s_rows and cidx < len(s_rows["中距離"]) else None,
                    "slot_long": _extract_int(s_rows["遠距離"][cidx]) if "遠距離" in s_rows and cidx < len(s_rows["遠距離"]) else None,
                }

    levels: list[dict[str, Any]] = []
    for lv in sorted(lv_cols):
        cidx = lv_cols[lv]
        cost = get_val(["Cost", "コスト"], cidx)
        hp = get_val(["機体HP", "HP"], cidx)
        if cost is None and hp is None:
            continue
        slots = slot_data.get(lv, {})
        levels.append(
            {
                "level": lv,
                "cost": cost,
                "hp": hp,
                "ballistic_res": get_val(["耐実弾補正"], cidx),
                "beam_res": get_val(["耐ビーム補正"], cidx),
                "melee_res": get_val(["耐格闘補正"], cidx),
                "ranged_mod": get_val(["射撃補正"], cidx),
                "melee_mod": get_val(["格闘補正"], cidx),
                "speed": get_val(["スピード"], cidx, allow_shared=True),
                "high_speed": get_val(["高速移動"], cidx, allow_shared=True),
                "thruster": get_val(["スラスター"], cidx, allow_shared=True),
                "slot_short": slots.get("slot_short"),
                "slot_mid": slots.get("slot_mid"),
                "slot_long": slots.get("slot_long"),
            }
        )
    return role, levels


def _parse_enhancements(soup: BeautifulSoup, valid_levels: set[int]) -> list[dict[str, Any]]:
    tbl = find_table_after_heading(
        soup, heading_ids=["id_944729a5"], heading_texts=["強化リスト情報"], tags=("h2", "h3")
    )
    if tbl is None:
        return []
    grid = expand_table(tbl)
    if len(grid) < 3:
        return []

    # Row 1 normally has ['リスト名', 'Lv', 'Lv1', 'Lv2', ..., 'Lv8', '効果']
    lv_row_idx = 1 if len(grid) > 1 and any(normalize_level(c) for c in grid[1][2:]) else 0
    lv_row = grid[lv_row_idx]
    lv_cols: dict[int, int] = {}
    for i, cell in enumerate(lv_row):
        if i < 2:
            continue
        lv = normalize_level(cell)
        if lv is not None:
            lv_cols[lv] = i

    results: list[dict[str, Any]] = []
    order_counter: dict[int, int] = {}
    for row in grid[lv_row_idx + 1 :]:
        if len(row) < 4:
            continue
        name = row[0].strip()
        enh_lvl = normalize_level(row[1])
        if not name or enh_lvl is None:
            continue
        raw_effect = row[-1].strip()
        eff_type, eff_val = classify_enhancement_effect(raw_effect)
        for ms_lv, cidx in sorted(lv_cols.items()):
            if valid_levels and ms_lv not in valid_levels:
                continue
            if cidx >= len(row) - 1:
                continue
            req = row[cidx].strip()
            if not req:
                continue
            idx = order_counter.get(ms_lv, 0)
            order_counter[ms_lv] = idx + 1
            results.append(
                {
                    "ms_level": ms_lv,
                    "enhance_name": name,
                    "enhance_level": enh_lvl,
                    "required_value": req,
                    "effect_type": eff_type,
                    "effect_value": eff_val,
                    "raw_effect": raw_effect,
                    "order_index": idx,
                }
            )
    return results


def _build_sub_weapon_attr_map(soup: BeautifulSoup) -> dict[str, str]:
    tbl = find_table_after_heading(soup, heading_ids=["id_0ec5cc0e"], heading_texts=["副兵装"], tags=("h2",))
    if tbl is None:
        return {}
    rows = tbl.find_all("tr")
    if len(rows) < 2:
        return {}
    headers = [normalize_text(c.get_text(" ", strip=True)) for c in rows[0].find_all(["th", "td"])]
    cells = rows[1].find_all(["th", "td"])
    attr_map: dict[str, str] = {}
    for h, c in zip(headers, cells):
        attr = None
        if "実弾" in h:
            attr = "ballistic"
        elif "ビーム" in h:
            attr = "beam"
        elif "格闘" in h:
            attr = "melee"
        if attr is None:
            continue
        for line in c.get_text("\n", strip=True).splitlines():
            wname = normalize_text(line)
            if wname and wname not in ("-", "なし", "無し"):
                attr_map[wname] = attr
    return attr_map


def _guess_weapon_attr(
    name: str,
    header_hint: str,
    notes: str,
    sub_attr_map: dict[str, str],
) -> tuple[str, str]:
    norm_name = normalize_text(name)
    if norm_name in sub_attr_map:
        attr = sub_attr_map[norm_name]
        return ("melee" if attr == "melee" else "ranged"), attr
    if "格闘" in header_hint or any(
        k in norm_name for k in ["サーベル", "ホーク", "アックス", "ブレード", "ナックル", "クロー", "スピア", "ランス", "ハンマー"]
    ):
        if "ビーム" not in header_hint and "射撃" not in header_hint:
            if "クールタイム" in header_hint or "格闘" in header_hint:
                return "melee", "melee"
    if any(k in norm_name for k in ["ビーム", "メガ", "B・", "BR", "ハイパー・メガ", "ヴェスバー", "拡散ビーム"]) or "集束" in notes or "ヒート率" in header_hint:
        return "ranged", "beam"
    if any(k in norm_name for k in ["マシンガン", "バズーカ", "バルカン", "キャノン", "ミサイル", "クラッカー", "グレネード", "ショットガン", "ライフル"]):
        return "ranged", "ballistic"
    return "ranged", "unknown"


def _parse_rate(text: str) -> tuple[float | None, float | None]:
    norm = normalize_text(text)
    rpm = None
    interval = None
    m_rpm = re.search(r"(\d+(?:\.\d+)?)\s*発/分", norm)
    if m_rpm:
        rpm = float(m_rpm.group(1))
    m_sec = re.search(r"(\d+(?:\.\d+)?)\s*秒", norm)
    if m_sec:
        interval = float(m_sec.group(1))
    return interval, rpm


def _parse_pellet_count(notes: str) -> int:
    norm = normalize_text(notes)
    # e.g. 4発同時発射 x4回攻撃
    m_sim = re.search(r"(\d+)発同時発射", norm)
    sim = int(m_sim.group(1)) if m_sim else 1
    m_mul = re.search(r"[x×](\d+)回", norm)
    if m_mul:
        return sim * int(m_mul.group(1))
    if "二発同時" in norm:
        return 2
    if "三発同時" in norm:
        return 3
    m_hit = re.search(r"最大(\d+)HIT", norm, re.IGNORECASE)
    if m_hit:
        return int(m_hit.group(1))
    return sim


def _parse_weapons(soup: BeautifulSoup) -> list[dict[str, Any]]:
    body = soup.find(id="wikibody") or soup
    sub_attr_map = _build_sub_weapon_attr_map(soup)
    weapons: list[dict[str, Any]] = []

    sub_heading = soup.find(id="id_0ec5cc0e")
    sub_heading_pos = 0
    all_els = list(body.descendants)
    el_pos = {id(el): i for i, el in enumerate(all_els)}
    if sub_heading is not None:
        sub_heading_pos = el_pos.get(id(sub_heading), 0)

    for tbl in body.find_all("table"):
        # Skip status/skill/enhancement tables
        tbl_text = tbl.get_text(" ", strip=True)
        if "威力" not in tbl_text or "スキル" in tbl_text[:40]:
            continue
        if "強化リスト" in tbl_text[:40]:
            continue
        grid = expand_table(tbl)
        if len(grid) < 2:
            continue
        hdr0 = [normalize_text(c) for c in grid[0]]
        if not any("威力" in c for c in hdr0):
            continue

        # Detect 2-row header (e.g. ノン / フル)
        data_start = 1
        col_labels = list(hdr0)
        if len(grid) >= 3 and any(c in ("ノン", "フル") for c in [normalize_text(x) for x in grid[1]]):
            hdr1 = [normalize_text(c) for c in grid[1]]
            col_labels = [
                f"{a}_{b}" if a != b and b in ("ノン", "フル") else a
                for a, b in zip(hdr0, hdr1)
            ]
            data_start = 2

        prev_h3 = tbl.find_previous(["h3", "h4"])
        prev_h3_text = prev_h3.get_text(" ", strip=True) if prev_h3 else ""
        is_sub = el_pos.get(id(tbl), 0) > sub_heading_pos and "武器名" not in hdr0
        slot_type = "sub" if is_sub else "main"

        def find_col(pred) -> int | None:
            for idx, lbl in enumerate(col_labels):
                if pred(lbl):
                    return idx
            return None

        col_name = find_col(lambda s: "武器名" in s)
        col_lv = find_col(lambda s: s == "LV" or s == "Lv")
        col_power_non = find_col(lambda s: "威力" in s and "フル" not in s)
        col_power_full = find_col(lambda s: "威力" in s and "フル" in s)
        col_interval = find_col(lambda s: "発射" in s or "間隔" in s or "クールタイム" in s)
        col_reload = find_col(lambda s: "リロード" in s or "OH復帰" in s)
        col_notes = find_col(lambda s: "備考" in s)

        if col_lv is None or col_power_non is None:
            continue

        header_join = " ".join(col_labels)
        for row in grid[data_start:]:
            if len(row) <= max(col_lv, col_power_non):
                continue
            wlv = normalize_level(row[col_lv])
            if wlv is None:
                continue
            wname = row[col_name].strip() if col_name is not None and col_name < len(row) else prev_h3_text
            if not wname:
                continue
            power = _extract_int(row[col_power_non])
            power_charge = _extract_int(row[col_power_full]) if col_power_full is not None and col_power_full < len(row) else None
            interval_sec, rpm = _parse_rate(row[col_interval]) if col_interval is not None and col_interval < len(row) else (None, None)
            reload_sec = _extract_float(row[col_reload]) if col_reload is not None and col_reload < len(row) else None
            notes = row[col_notes].strip() if col_notes is not None and col_notes < len(row) else ""
            # Use the LV1/row notes for best-effort pellet & attr
            pellet = _parse_pellet_count(notes)
            atk_cat, dmg_attr = _guess_weapon_attr(wname, f"{prev_h3_text} {header_join}", notes, sub_attr_map)

            weapons.append(
                {
                    "slot_type": slot_type,
                    "weapon_name": wname,
                    "weapon_level": wlv,
                    "attack_category": atk_cat,
                    "damage_attr": dmg_attr,
                    "power": power,
                    "power_charge": power_charge,
                    "pellet_count": pellet,
                    "fire_interval_sec": interval_sec,
                    "rpm": rpm,
                    "reload_or_oh_sec": reload_sec,
                    "raw_data_json": json.dumps(dict(zip(col_labels, row)), ensure_ascii=False),
                    "raw_notes": notes,
                }
            )
    return weapons


def parse_ms_page(html: str, page_id: str, url: str, name: str | None = None) -> dict[str, Any]:
    soup = BeautifulSoup(html, "html.parser")
    role, levels = _parse_levels_and_slots(soup)
    valid_lvs = {lv["level"] for lv in levels}
    enhancements = _parse_enhancements(soup, valid_lvs)
    weapons = _parse_weapons(soup)

    if not name:
        title_el = soup.find("title")
        if title_el:
            t = title_el.get_text(" ", strip=True)
            name = t.split(" - ")[0].strip()
        else:
            name = f"MS_{page_id}"

    return {
        "page_id": page_id,
        "url": url,
        "name": name,
        "role": role,
        "levels": levels,
        "enhancements": enhancements,
        "weapons": weapons,
    }
