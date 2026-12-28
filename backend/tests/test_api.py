from pathlib import Path
import pytest
from fastapi import HTTPException

from app.api.main import (
    BuildSavePayload,
    EnemyResModel,
    EvaluatePayload,
    OptimizePayload,
    PartPatchPayload,
    create_app,
)
from app.crawler.client import AtwikiClient
from app.crawler.service import sync_ms, sync_references
from app.db.repository import Repository
from app.db.schema import init_db

CACHE_DIR = Path(__file__).resolve().parents[2] / "data" / "html_cache"


def _get_endpoint(app, path: str, method: str):
    for route in app.routes:
        if getattr(route, "path", None) == path and method in getattr(route, "methods", set()):
            return route.endpoint
    raise KeyError(f"Route not found: {method} {path}")


@pytest.fixture(scope="module")
def app(tmp_path_factory: pytest.TempPathFactory):
    tmp_path = tmp_path_factory.mktemp("api")
    db_path = tmp_path / "api_test.sqlite3"
    conn = init_db(db_path)
    repo = Repository(conn)
    at_client = AtwikiClient(cache_dir=CACHE_DIR, delay_sec=0.0)
    sync_references(repo, at_client, force_refresh=False)
    sync_ms(repo, at_client, page_ids=["343", "7792", "385"], force_refresh=False)
    conn.close()
    return create_app(db_path=db_path, cache_dir=CACHE_DIR)


def test_health_and_lists(app):
    data = _get_endpoint(app, "/api/health", "GET")()
    assert data["counts"]["ms"] == 3
    assert data["counts"]["custom_parts"] >= 160
    assert data["counts"]["extension_skills"] == 60
    assert data["counts"]["needs_review"] == 0

    ms_res = _get_endpoint(app, "/api/ms", "GET")(q=None, role="general", cost=None)
    assert len(ms_res) == 2

    parts_res = _get_endpoint(app, "/api/parts", "GET")(
        category="attack", review_status=None, owned_only=False
    )
    assert len(parts_res) >= 25

    skills_res = _get_endpoint(app, "/api/extension-skills", "GET")()
    assert len(skills_res) == 60


def test_ms_detail_and_optimize_includes_weapon_damages(app):
    ms_list = _get_endpoint(app, "/api/ms", "GET")(q="V2", role=None, cost=None)
    assert len(ms_list) == 1
    ms_id = ms_list[0]["id"]

    detail = _get_endpoint(app, "/api/ms/{ms_id}", "GET")(ms_id=ms_id)
    assert detail["name"] == "V2アサルトバスターガンダム"
    assert len(detail["levels"]) == 1
    assert len(detail["weapons"]) >= 1

    payload = OptimizePayload(
        ms_id=ms_id,
        ms_level=1,
        objective="ranged_effective",
        attack_attr_filter="all",
        use_max_enhancement=True,
        owned_only=True,
        enemy_res=EnemyResModel(ballistic=0, beam=0, melee=0),
        timeout_sec=1.5,
    )
    body = _get_endpoint(app, "/api/optimize", "POST")(payload)
    assert body["part_count"] <= 8
    assert body["after"]["effective_ranged_mult"] >= body["before"]["effective_ranged_mult"]
    assert len(body["weapons"]) >= 1
    first_w = body["weapons"][0]
    assert "power" in first_w
    assert "damage_after" in first_w
    assert "raw_notes" in first_w


def test_part_manual_patch_and_builds_crud(app):
    parts = _get_endpoint(app, "/api/parts", "GET")(
        category=None, review_status=None, owned_only=False
    )
    pid = parts[0]["id"]

    updated = _get_endpoint(app, "/api/parts/{part_id}", "PATCH")(
        part_id=pid, payload=PartPatchPayload(is_owned=False)
    )
    assert updated["is_owned"] == 0

    ms_id = _get_endpoint(app, "/api/ms", "GET")(q=None, role=None, cost=None)[0]["id"]
    bid = _get_endpoint(app, "/api/builds", "POST")(
        BuildSavePayload(
            name="テスト構成",
            ms_id=ms_id,
            ms_level=1,
            config={"objective": "hp_max"},
            result={"part_count": 3},
        )
    )["id"]

    builds = _get_endpoint(app, "/api/builds", "GET")()
    assert any(b["id"] == bid and b["name"] == "テスト構成" for b in builds)

    del_res = _get_endpoint(app, "/api/builds/{build_id}", "DELETE")(build_id=bid)
    assert del_res["deleted"] is True
    assert all(b["id"] != bid for b in _get_endpoint(app, "/api/builds", "GET")())


def test_optimize_invalid_fixed_part_returns_400(app):
    ms_list = _get_endpoint(app, "/api/ms", "GET")(q="ザクⅡ", role=None, cost=None)
    ms_id = ms_list[0]["id"]
    parts = _get_endpoint(app, "/api/parts", "GET")(
        category=None, review_status=None, owned_only=False
    )
    nine_ids = [p["id"] for p in parts[:9]]
    with pytest.raises(HTTPException) as exc:
        _get_endpoint(app, "/api/optimize", "POST")(
            OptimizePayload(
                ms_id=ms_id,
                ms_level=1,
                objective="hp_max",
                fixed_part_ids=nine_ids,
            )
        )
    assert exc.value.status_code == 400


def test_evaluate_endpoint_and_optimize_excluded_parts(app):
    ms_list = _get_endpoint(app, "/api/ms", "GET")(q="V2", role=None, cost=None)
    ms_id = ms_list[0]["id"]

    # First optimize normally
    opt1 = _get_endpoint(app, "/api/optimize", "POST")(
        OptimizePayload(
            ms_id=ms_id,
            ms_level=1,
            objective="ranged_effective",
            use_max_enhancement=True,
            owned_only=True,
            timeout_sec=1.5,
        )
    )
    assert len(opt1["selected_parts"]) >= 1
    first_part = opt1["selected_parts"][0]

    # Re-optimize with that part excluded
    opt2 = _get_endpoint(app, "/api/optimize", "POST")(
        OptimizePayload(
            ms_id=ms_id,
            ms_level=1,
            objective="ranged_effective",
            use_max_enhancement=True,
            owned_only=True,
            excluded_part_ids=[first_part["id"]],
            timeout_sec=1.5,
        )
    )
    assert all(p["id"] != first_part["id"] for p in opt2["selected_parts"])

    # Manually remove the first part from opt1 and re-evaluate without solver
    remaining_ids = [p["id"] for p in opt1["selected_parts"][1:]]
    eval_res = _get_endpoint(app, "/api/evaluate", "POST")(
        EvaluatePayload(
            ms_id=ms_id,
            ms_level=1,
            part_ids=remaining_ids,
            fixed_part_ids=[],
            use_max_enhancement=True,
            enemy_res=EnemyResModel(ballistic=0, beam=0, melee=0),
        )
    )
    assert eval_res["part_count"] == len(remaining_ids)
    assert [p["id"] for p in eval_res["selected_parts"]] == remaining_ids
    assert len(eval_res["weapons"]) >= 1
    assert eval_res["slots_remaining"]["short"] >= 0
    assert eval_res["slots_remaining"]["mid"] >= 0
    assert eval_res["slots_remaining"]["long"] >= 0
