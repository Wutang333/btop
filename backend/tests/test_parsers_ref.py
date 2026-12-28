from pathlib import Path
from bs4 import BeautifulSoup

from app.parsers.html_table import expand_table, normalize_level
from app.parsers.custom_parts_parser import parse_custom_parts
from app.parsers.extension_skills_parser import parse_extension_skills
from app.parsers.enhancement_master_parser import parse_enhancement_master

CACHE_DIR = Path(__file__).resolve().parents[2] / "data" / "html_cache"


def test_expand_table_handles_rowspan_and_colspan():
    html = """
    <table>
      <tr><th rowspan="2">名称</th><th colspan="2">スロット</th></tr>
      <tr><th>近</th><th>遠</th></tr>
      <tr><td rowspan="2">テスト</td><td>1</td><td>2</td></tr>
      <tr><td>3</td><td>4</td></tr>
    </table>
    """
    soup = BeautifulSoup(html, "html.parser")
    grid = expand_table(soup.find("table"))
    assert grid == [
        ["名称", "スロット", "スロット"],
        ["名称", "近", "遠"],
        ["テスト", "1", "2"],
        ["テスト", "3", "4"],
    ]


def test_normalize_level_variants():
    assert normalize_level("LV1") == 1
    assert normalize_level("Lv2") == 2
    assert normalize_level("ＬＶ５") == 5


def test_parse_custom_parts_from_cache_with_overrides():
    html = (CACHE_DIR / "custom_parts.html").read_text(encoding="utf-8")
    parts = parse_custom_parts(html, apply_overrides=True)
    # 5 categories ~ 166 parts
    assert len(parts) >= 160

    by_key = {(p["name"], p["part_level"]): p for p in parts}

    # Check standard part
    r5 = by_key[("射撃強化プログラム", 5)]
    assert (r5["slot_short"], r5["slot_mid"], r5["slot_long"]) == (0, 6, 10)
    assert r5["review_status"] in ("auto_verified", "verified")
    assert any(e["effect_type"] == "ranged_mod_add" and e["base_value"] == 13 for e in r5["effects"])

    # Check overturn ranged lv1
    ot1 = by_key[("オーバーチューン［射撃］", 1)]
    ot_eff = [e for e in ot1["effects"] if e["effect_type"] == "dmg_mult_pct"]
    assert len(ot_eff) == 1
    assert ot_eff[0]["target_attr"] == "ranged"
    assert ot_eff[0]["base_value"] == 1
    assert ot_eff[0]["per_ms_level_value"] == 3
    assert ot_eff[0]["cap_value"] == 10
    assert ot_eff[0]["stack_group"] == "ot_ranged_dmg"

    # Check complex conditional part is flagged conditional
    shock_bal = by_key[("衝撃分散装甲［耐実弾］", 1)]
    assert shock_bal["is_conditional"] is True

    # Check multi exclusive groups (コネクティングシステム［汎用Ⅰ型］)
    conn_h1 = by_key[("コネクティングシステム［汎用Ⅰ型］", 1)]
    assert "connecting" in conn_h1["exclusive_groups"]
    assert "speed_up" in conn_h1["exclusive_groups"]
    assert conn_h1["required_role"] == "general"

    # Check initial override dictionary leaves zero unexpected needs_review
    needs = [p["name"] for p in parts if p["review_status"] == "needs_review"]
    assert needs == [], f"Unexpected needs_review parts: {needs}"


def test_parse_custom_parts_rule_based_handles_new_simple_and_unknown():
    sample_html = """
    <div id="wikibody">
      <h3>攻撃系</h3>
      <table>
        <tr><th rowspan="2">名称</th><th rowspan="2">LV</th><th rowspan="2">レア度</th><th colspan="3">消費スロット</th><th rowspan="2">説明</th></tr>
        <tr><th>近</th><th>中</th><th>遠</th></tr>
        <tr><td>新型射撃パーツ</td><td>LV1</td><td>☆☆</td><td>0</td><td>1</td><td>2</td><td>射撃補正が6増加</td></tr>
        <tr><td>謎の未来パーツ</td><td>LV1</td><td>☆☆☆</td><td>3</td><td>3</td><td>3</td><td>撃破するたびに特殊ゲージを回復する。</td></tr>
      </table>
    </div>
    """
    parts = parse_custom_parts(sample_html, apply_overrides=False)
    assert len(parts) == 2
    p_simple, p_unknown = parts
    assert p_simple["review_status"] == "auto_verified"
    assert p_simple["effects"][0]["effect_type"] == "ranged_mod_add"
    assert p_simple["effects"][0]["base_value"] == 6
    assert p_unknown["review_status"] == "needs_review"
    assert p_unknown["effects"] == []


def test_parse_extension_skills_from_cache():
    html = (CACHE_DIR / "ext_skill.html").read_text(encoding="utf-8")
    skills = parse_extension_skills(html)
    assert len(skills) == 60  # 12 skills * 5 levels

    by_key = {(s["name"], s["skill_level"]): s for s in skills}
    bal4 = by_key[("耐実弾補正拡張", 4)]
    assert any(e["effect_type"] == "ballistic_res_add" and e["base_value"] == 8 for e in bal4["effects"])
    assert any(e["effect_type"] == "ballistic_res_cap_add" and e["base_value"] == 6 for e in bal4["effects"])

    cp_hp5 = by_key[("カスタムパーツ拡張［HP］", 5)]
    per_cat = [e for e in cp_hp5["effects"] if e["effect_type"] == "per_part_cat_hp_add"]
    assert len(per_cat) == 1
    assert per_cat[0]["base_value"] == 400
    assert set(per_cat[0]["target_categories"]) == {"attack", "defense", "special"}

    needs = [f"{s['name']} LV{s['skill_level']}" for s in skills if s["review_status"] == "needs_review"]
    assert needs == [], f"Unexpected needs_review ext skills: {needs}"


def test_parse_enhancement_master_from_cache():
    html = (CACHE_DIR / "enhance_detail.html").read_text(encoding="utf-8")
    items = parse_enhancement_master(html)
    assert len(items) >= 45
    by_key = {(i["enhance_name"], i["enhance_level"]): i for i in items}
    assert by_key[("フレーム補強", 4)]["effect_type"] == "hp_add"
    assert by_key[("フレーム補強", 4)]["effect_value"] == 700
    assert by_key[("AD-FCS", 4)]["effect_type"] == "ranged_mod_add"
    assert by_key[("AD-FCS", 4)]["effect_value"] == 5
    assert by_key[("複合拡張パーツスロット", 2)]["effect_type"] == "slot_all_add"
    assert by_key[("複合拡張パーツスロット", 2)]["effect_value"] == 2
