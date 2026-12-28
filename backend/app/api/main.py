from pathlib import Path
import threading
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.crawler.client import AtwikiClient
from app.crawler.service import sync_ms, sync_references
from app.db.repository import Repository
from app.db.schema import init_db
from app.engine.calculator import calc_damage, calc_weapon_dps, evaluate_build
from app.engine.solver import OptimizeRequest, optimize_parts

ROOT_DIR = Path(__file__).resolve().parents[3]
DEFAULT_DB_PATH = ROOT_DIR / "data" / "btop.sqlite3"
DEFAULT_CACHE_DIR = ROOT_DIR / "data" / "html_cache"


class EnemyResModel(BaseModel):
    ballistic: float = 0.0
    beam: float = 0.0
    melee: float = 0.0


class OptimizePayload(BaseModel):
    ms_id: int
    ms_level: int
    objective: str = "ranged_effective"
    secondary_objective: str | None = None
    tertiary_objective: str | None = None
    attack_attr_filter: str = "all"
    ehp_weights: tuple[float, float, float] = (0.4, 0.4, 0.2)
    use_max_enhancement: bool = True
    selected_enhancement_ids: list[int] | None = None
    enhance_stage_override: int | None = None
    extension_skill_id: int | None = None
    fixed_part_ids: list[int] = Field(default_factory=list)
    excluded_part_ids: list[int] = Field(default_factory=list)
    exclude_demerit_parts: bool = False
    owned_only: bool = True
    enabled_conditional_part_ids: list[int] = Field(default_factory=list)
    enemy_res: EnemyResModel = Field(default_factory=EnemyResModel)
    timeout_sec: float = 3.0


class EvaluatePayload(BaseModel):
    ms_id: int
    ms_level: int
    part_ids: list[int] = Field(default_factory=list)
    fixed_part_ids: list[int] = Field(default_factory=list)
    ehp_weights: tuple[float, float, float] = (0.4, 0.4, 0.2)
    use_max_enhancement: bool = True
    selected_enhancement_ids: list[int] | None = None
    enhance_stage_override: int | None = None
    extension_skill_id: int | None = None
    enemy_res: EnemyResModel = Field(default_factory=EnemyResModel)


class PartPatchPayload(BaseModel):
    is_owned: bool | None = None
    review_status: str | None = None
    is_conditional: bool | None = None
    exclusive_groups: list[str] | None = None
    no_same_name_multi_lv: bool | None = None
    required_role: str | None = None
    effects: list[dict[str, Any]] | None = None


class BuildSavePayload(BaseModel):
    name: str
    ms_id: int
    ms_level: int
    config: dict[str, Any]
    result: dict[str, Any]


class CrawlMsPayload(BaseModel):
    page_ids: list[str] | None = None
    force_refresh: bool = False
    limit: int | None = None


class CrawlRefsPayload(BaseModel):
    force_refresh: bool = False


def _compute_weapons_report(
    weapons: list[dict[str, Any]],
    ms_level: int,
    before_stats: dict[str, Any],
    after_stats: dict[str, Any],
    enemy_res: EnemyResModel,
) -> list[dict[str, Any]]:
    # Pick matching level weapon if available, else LV1 fallback
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for w in weapons:
        grouped.setdefault((w["slot_type"], w["weapon_name"]), []).append(w)

    report: list[dict[str, Any]] = []
    for (slot_type, wname), wlist in grouped.items():
        wlist.sort(key=lambda x: x["weapon_level"])
        chosen = next((x for x in wlist if x["weapon_level"] == ms_level), wlist[0])
        if chosen["weapon_level"] > ms_level:
            chosen = wlist[0]

        power = chosen.get("power") or 0
        power_charge = chosen.get("power_charge")
        atk_cat = chosen.get("attack_category") or "ranged"
        dmg_attr = chosen.get("damage_attr") or "unknown"

        if atk_cat == "melee":
            b_mod, b_cap_b = before_stats["melee_mod"], before_stats["melee_cap"] - 100
            a_mod, a_cap_b = after_stats["melee_mod"], after_stats["melee_cap"] - 100
            b_etc, a_etc = before_stats["dmg_mult_melee_pct"], after_stats["dmg_mult_melee_pct"]
            e_res = enemy_res.melee
        elif dmg_attr == "ballistic":
            b_mod, b_cap_b = before_stats["ranged_mod"], before_stats["ranged_cap"] - 100
            a_mod, a_cap_b = after_stats["ranged_mod"], after_stats["ranged_cap"] - 100
            b_etc, a_etc = before_stats["dmg_mult_ballistic_pct"], after_stats["dmg_mult_ballistic_pct"]
            e_res = enemy_res.ballistic
        elif dmg_attr == "beam":
            b_mod, b_cap_b = before_stats["ranged_mod"], before_stats["ranged_cap"] - 100
            a_mod, a_cap_b = after_stats["ranged_mod"], after_stats["ranged_cap"] - 100
            b_etc, a_etc = before_stats["dmg_mult_beam_pct"], after_stats["dmg_mult_beam_pct"]
            e_res = enemy_res.beam
        else:
            b_mod, b_cap_b = before_stats["ranged_mod"], before_stats["ranged_cap"] - 100
            a_mod, a_cap_b = after_stats["ranged_mod"], after_stats["ranged_cap"] - 100
            b_etc, a_etc = before_stats["dmg_mult_ranged_pct"], after_stats["dmg_mult_ranged_pct"]
            e_res = 0.0

        dmg_b = calc_damage(power, b_mod, b_etc, e_res, atk_cap_bonus=b_cap_b) if power > 0 else 0
        dmg_a = calc_damage(power, a_mod, a_etc, e_res, atk_cap_bonus=a_cap_b) if power > 0 else 0
        dmg_ch_a = (
            calc_damage(power_charge, a_mod, a_etc, e_res, atk_cap_bonus=a_cap_b)
            if power_charge and power_charge > 0
            else None
        )
        dps_b = calc_weapon_dps(chosen, dmg_b) if power > 0 else None
        dps_a = calc_weapon_dps(chosen, dmg_a) if power > 0 else None

        report.append(
            {
                "id": chosen["id"],
                "slot_type": slot_type,
                "weapon_name": wname,
                "weapon_level": chosen["weapon_level"],
                "attack_category": atk_cat,
                "damage_attr": dmg_attr,
                "power": power,
                "power_charge": power_charge,
                "pellet_count": chosen.get("pellet_count", 1),
                "fire_interval_sec": chosen.get("fire_interval_sec"),
                "rpm": chosen.get("rpm"),
                "reload_or_oh_sec": chosen.get("reload_or_oh_sec"),
                "damage_before": dmg_b,
                "damage_after": dmg_a,
                "damage_charge_after": dmg_ch_a,
                "dps_before": round(dps_b, 1) if dps_b is not None else None,
                "dps_after": round(dps_a, 1) if dps_a is not None else None,
                "raw_notes": chosen.get("raw_notes") or "",
            }
        )
    return report


def create_app(
    db_path: str | Path = DEFAULT_DB_PATH,
    cache_dir: str | Path = DEFAULT_CACHE_DIR,
) -> FastAPI:
    conn = init_db(db_path)
    repo = Repository(conn)
    app = FastAPI(title="バトオペ2 カスタムパーツ最適化API", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    crawl_lock = threading.Lock()

    @app.get("/api/health")
    def health():
        return {
            "status": "ok",
            "counts": {
                "ms": repo.conn.execute("SELECT COUNT(*) FROM ms").fetchone()[0],
                "custom_parts": repo.conn.execute("SELECT COUNT(*) FROM custom_parts").fetchone()[0],
                "extension_skills": repo.conn.execute("SELECT COUNT(*) FROM extension_skills").fetchone()[0],
                "needs_review": repo.count_needs_review(),
            },
        }

    @app.get("/api/ms")
    def get_ms_list(
        q: str | None = Query(default=None),
        role: str | None = Query(default=None),
        cost: int | None = Query(default=None),
    ):
        return repo.list_ms(q=q, role=role, cost=cost)

    @app.get("/api/ms/{ms_id}")
    def get_ms(ms_id: int):
        detail = repo.get_ms_detail(ms_id)
        if detail is None:
            raise HTTPException(status_code=404, detail="MS not found")
        return detail

    @app.get("/api/extension-skills")
    def get_extension_skills():
        return repo.list_extension_skills()

    @app.get("/api/parts")
    def get_parts(
        category: str | None = Query(default=None),
        review_status: str | None = Query(default=None),
        owned_only: bool = Query(default=False),
    ):
        return repo.list_custom_parts(
            category=category, review_status=review_status, owned_only=owned_only
        )

    @app.patch("/api/parts/{part_id}")
    def patch_part(part_id: int, payload: PartPatchPayload):
        updated = repo.update_part_manual(
            part_id=part_id,
            effects=payload.effects,
            review_status=payload.review_status,
            is_owned=payload.is_owned,
            is_conditional=payload.is_conditional,
            exclusive_groups=payload.exclusive_groups,
            no_same_name_multi_lv=payload.no_same_name_multi_lv,
            required_role=payload.required_role,
        )
        if updated is None:
            raise HTTPException(status_code=404, detail="Part not found")
        return updated

    @app.post("/api/optimize")
    def run_optimize(payload: OptimizePayload):
        ms_detail = repo.get_ms_detail(payload.ms_id)
        if ms_detail is None:
            raise HTTPException(status_code=404, detail="MS not found")
        ms_lv = next((l for l in ms_detail["levels"] if l["level"] == payload.ms_level), None)
        if ms_lv is None:
            raise HTTPException(status_code=400, detail=f"MS LV{payload.ms_level} not found")

        all_enh_for_lv = [e for e in ms_detail["enhancements"] if e["ms_level"] == payload.ms_level]
        if payload.selected_enhancement_ids is not None:
            sel_ids = set(payload.selected_enhancement_ids)
            enhs = [e for e in all_enh_for_lv if e["id"] in sel_ids]
        elif payload.use_max_enhancement:
            enhs = all_enh_for_lv
        else:
            enhs = []

        ext_skill = None
        if payload.extension_skill_id is not None:
            skills = repo.list_extension_skills()
            ext_skill = next((s for s in skills if s["id"] == payload.extension_skill_id), None)

        all_parts = repo.list_custom_parts()
        req = OptimizeRequest(
            ms_role=ms_detail["role"],
            ms_level_data=ms_lv,
            enhancements=enhs,
            ext_skill=ext_skill,
            objective=payload.objective,
            secondary_objective=payload.secondary_objective,
            tertiary_objective=payload.tertiary_objective,
            attack_attr_filter=payload.attack_attr_filter,
            ehp_weights=payload.ehp_weights,
            fixed_part_ids=payload.fixed_part_ids,
            excluded_part_ids=payload.excluded_part_ids,
            exclude_demerit_parts=payload.exclude_demerit_parts,
            owned_only=payload.owned_only,
            enabled_conditional_part_ids=payload.enabled_conditional_part_ids,
            enhance_stage_override=payload.enhance_stage_override,
            timeout_sec=payload.timeout_sec,
        )
        try:
            res = optimize_parts(all_parts, req)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        res["ms"] = {
            "id": ms_detail["id"],
            "name": ms_detail["name"],
            "role": ms_detail["role"],
            "level": payload.ms_level,
            "cost": ms_lv.get("cost"),
        }
        res["weapons"] = _compute_weapons_report(
            ms_detail["weapons"],
            payload.ms_level,
            res["before"],
            res["after"],
            payload.enemy_res,
        )
        return res

    @app.post("/api/evaluate")
    def run_evaluate(payload: EvaluatePayload):
        ms_detail = repo.get_ms_detail(payload.ms_id)
        if ms_detail is None:
            raise HTTPException(status_code=404, detail="MS not found")
        ms_lv = next((l for l in ms_detail["levels"] if l["level"] == payload.ms_level), None)
        if ms_lv is None:
            raise HTTPException(status_code=400, detail=f"MS LV{payload.ms_level} not found")

        all_enh_for_lv = [e for e in ms_detail["enhancements"] if e["ms_level"] == payload.ms_level]
        if payload.selected_enhancement_ids is not None:
            sel_ids = set(payload.selected_enhancement_ids)
            enhs = [e for e in all_enh_for_lv if e["id"] in sel_ids]
        elif payload.use_max_enhancement:
            enhs = all_enh_for_lv
        else:
            enhs = []

        ext_skill = None
        if payload.extension_skill_id is not None:
            skills = repo.list_extension_skills()
            ext_skill = next((s for s in skills if s["id"] == payload.extension_skill_id), None)

        all_parts = repo.list_custom_parts()
        parts_by_id = {p["id"]: p for p in all_parts}
        chosen_parts: list[dict[str, Any]] = []
        fixed_set = set(payload.fixed_part_ids)
        for pid in payload.part_ids:
            p = parts_by_id.get(pid)
            if p is None:
                raise HTTPException(status_code=400, detail=f"Part id={pid} not found")
            chosen_parts.append(p)

        before_stats = evaluate_build(
            ms_detail["role"],
            ms_lv,
            enhs,
            ext_skill,
            [],
            ehp_weights=payload.ehp_weights,
            enhance_stage_override=payload.enhance_stage_override,
        )
        after_stats = evaluate_build(
            ms_detail["role"],
            ms_lv,
            enhs,
            ext_skill,
            chosen_parts,
            ehp_weights=payload.ehp_weights,
            enhance_stage_override=payload.enhance_stage_override,
        )

        return {
            "ms": {
                "id": ms_detail["id"],
                "name": ms_detail["name"],
                "role": ms_detail["role"],
                "level": payload.ms_level,
                "cost": ms_lv.get("cost"),
            },
            "objective": "manual",
            "attack_attr_filter": "all",
            "selected_parts": [
                {**p, "is_fixed": p["id"] in fixed_set, "pick_stage": 0 if p["id"] in fixed_set else 1}
                for p in chosen_parts
            ],
            "before": before_stats,
            "after": after_stats,
            "slots_cap": after_stats["slot_cap"],
            "slots_used": after_stats["slots_used"],
            "slots_remaining": after_stats["slots_remaining"],
            "part_count": len(chosen_parts),
            "is_optimal": False,
            "nodes_explored": 0,
            "elapsed_ms": 0.0,
            "candidate_count": 0,
            "weapons": _compute_weapons_report(
                ms_detail["weapons"],
                payload.ms_level,
                before_stats,
                after_stats,
                payload.enemy_res,
            ),
        }

    @app.get("/api/builds")
    def get_builds():
        return repo.list_builds()

    @app.post("/api/builds")
    def post_build(payload: BuildSavePayload):
        bid = repo.save_build(
            name=payload.name,
            ms_id=payload.ms_id,
            ms_level=payload.ms_level,
            config=payload.config,
            result=payload.result,
        )
        return {"id": bid}

    @app.delete("/api/builds/{build_id}")
    def del_build(build_id: int):
        ok = repo.delete_build(build_id)
        if not ok:
            raise HTTPException(status_code=404, detail="Build not found")
        return {"deleted": True}

    def _run_bg(fn, *args, **kwargs):
        with crawl_lock:
            thread_conn = init_db(db_path)
            try:
                thread_repo = Repository(thread_conn)
                client = AtwikiClient(cache_dir=Path(cache_dir), delay_sec=0.8)
                fn(thread_repo, client, *args, **kwargs)
            finally:
                thread_conn.close()

    @app.post("/api/crawl/refs")
    def trigger_crawl_refs(payload: CrawlRefsPayload = CrawlRefsPayload()):
        t = threading.Thread(
            target=_run_bg,
            args=(sync_references,),
            kwargs={"force_refresh": payload.force_refresh},
            daemon=True,
        )
        t.start()
        return {"started": True, "target": "refs"}

    @app.post("/api/crawl/ms")
    def trigger_crawl_ms(payload: CrawlMsPayload = CrawlMsPayload()):
        t = threading.Thread(
            target=_run_bg,
            args=(sync_ms,),
            kwargs={
                "page_ids": payload.page_ids,
                "force_refresh": payload.force_refresh,
                "limit": payload.limit,
            },
            daemon=True,
        )
        t.start()
        return {"started": True, "target": "ms"}

    @app.get("/api/crawl/runs")
    def get_crawl_runs(limit: int = Query(default=20, ge=1, le=100)):
        return repo.list_crawl_runs(limit=limit)

    return app


app = create_app()
