from pathlib import Path
import pytest

from app.db.schema import init_db
from app.db.repository import Repository
from app.parsers.ms_parser import parse_ms_list, parse_ms_page

CACHE_DIR = Path(__file__).resolve().parents[2] / "data" / "html_cache"


def test_parse_ms_list_from_top_html():
    html = (CACHE_DIR / "top.html").read_text(encoding="utf-8")
    ms_list = parse_ms_list(html)
    assert len(ms_list) >= 580
    roles = {m["role"] for m in ms_list}
    assert roles == {"raid", "general", "support"}
    # Check no "一覧ページ" links remain
    assert all("一覧ページ" not in m["name"] for m in ms_list)
    by_pid = {m["page_id"]: m for m in ms_list}
    assert by_pid["343"]["name"] == "ザクⅡ"
    assert by_pid["343"]["role"] == "general"
    assert by_pid["351"]["role"] == "raid"
    assert by_pid["385"]["role"] == "support"


@pytest.mark.parametrize(
    "fname,expected_role,min_levels",
    [
        ("ms_k_351.html", "raid", 1),
        ("ms_k_6163.html", "raid", 1),
        ("ms_k_7498.html", "raid", 1),
        ("ms_h_343.html", "general", 5),
        ("ms_h_2581.html", "general", 3),
        ("ms_h_7792.html", "general", 1),
        ("ms_s_385.html", "support", 6),
        ("ms_s_674.html", "support", 5),
        ("ms_s_7536.html", "support", 1),
    ],
)
def test_parse_all_9_sample_ms_pages(fname: str, expected_role: str, min_levels: int):
    html = (CACHE_DIR / fname).read_text(encoding="utf-8")
    page_id = fname.split("_")[-1].replace(".html", "")
    data = parse_ms_page(html, page_id=page_id, url=f"https://example.com/{page_id}.html")

    assert data["role"] == expected_role
    assert len(data["levels"]) >= min_levels
    lv1 = data["levels"][0]
    assert lv1["level"] == 1
    assert lv1["cost"] and lv1["cost"] >= 100
    assert lv1["hp"] and lv1["hp"] >= 5000
    assert lv1["slot_short"] is not None
    assert lv1["slot_mid"] is not None
    assert lv1["slot_long"] is not None
    assert len(data["enhancements"]) >= 1
    assert len(data["weapons"]) >= 1


def test_parse_ms_h_343_details_and_weapons():
    html = (CACHE_DIR / "ms_h_343.html").read_text(encoding="utf-8")
    data = parse_ms_page(html, page_id="343", url="https://w.atwiki.jp/battle-operation2/pages/343.html")
    enh_lv1 = [e for e in data["enhancements"] if e["ms_level"] == 1]
    assert any(e["enhance_name"] == "複合拡張パーツスロット" and e["effect_type"] == "slot_all_add" for e in enh_lv1)
    assert any(e["enhance_name"] == "フレーム補強" and e["effect_type"] == "hp_add" for e in enh_lv1)

    w_names = {w["weapon_name"] for w in data["weapons"]}
    assert "ザク・マシンガン" in w_names
    assert "ヒート・ホーク" in w_names
    mg = next(w for w in data["weapons"] if w["weapon_name"] == "ザク・マシンガン" and w["weapon_level"] == 1)
    assert mg["power"] == 173
    assert mg["rpm"] == 240.0
    assert mg["attack_category"] == "ranged"
    assert mg["damage_attr"] == "ballistic"
    assert mg["raw_notes"]

    hawk = next(w for w in data["weapons"] if w["weapon_name"] == "ヒート・ホーク" and w["weapon_level"] == 1)
    assert hawk["power"] == 1600
    assert hawk["attack_category"] == "melee"
    assert hawk["damage_attr"] == "melee"


def test_parse_ms_h_7792_charge_and_multi_hit_weapons():
    html = (CACHE_DIR / "ms_h_7792.html").read_text(encoding="utf-8")
    data = parse_ms_page(html, page_id="7792", url="https://w.atwiki.jp/battle-operation2/pages/7792.html")
    lv1 = data["levels"][0]
    assert lv1["cost"] == 750
    assert lv1["hp"] == 25000
    assert lv1["ballistic_res"] == 26
    assert lv1["beam_res"] == 40
    assert lv1["melee_res"] == 26
    assert lv1["ranged_mod"] == 38
    assert lv1["melee_mod"] == 37
    assert (lv1["slot_short"], lv1["slot_mid"], lv1["slot_long"]) == (18, 21, 18)

    rifle = next(w for w in data["weapons"] if "M・B・ライフル" in w["weapon_name"] and w["weapon_level"] == 1)
    assert rifle["power"] == 3100
    assert rifle["power_charge"] == 3300
    assert rifle["fire_interval_sec"] == 3.0
    assert rifle["damage_attr"] == "beam"


def test_repo_upsert_ms_persists_all_children(tmp_path: Path):
    conn = init_db(tmp_path / "test.sqlite3")
    repo = Repository(conn)
    html = (CACHE_DIR / "ms_h_7792.html").read_text(encoding="utf-8")
    data = parse_ms_page(html, page_id="7792", url="https://w.atwiki.jp/battle-operation2/pages/7792.html")
    data["name"] = "V2アサルトバスターガンダム"

    ms_id = repo.upsert_ms(data)
    loaded = repo.get_ms_detail(ms_id)
    assert loaded is not None
    assert loaded["name"] == "V2アサルトバスターガンダム"
    assert len(loaded["levels"]) == 1
    assert len(loaded["enhancements"]) >= 1
    assert len(loaded["weapons"]) >= 1


def test_parse_ms_1535_without_role_table_id_fallback():
    html = (CACHE_DIR / "ms_1535.html").read_text(encoding="utf-8")
    data = parse_ms_page(html, page_id="1535", url="https://w.atwiki.jp/battle-operation2/pages/1535.html")
    assert data["role"] == "general"
    assert len(data["levels"]) >= 1
    assert data["levels"][0]["cost"] is not None
    assert data["levels"][0]["hp"] is not None
