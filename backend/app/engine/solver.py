from dataclasses import dataclass, field
import time
from typing import Any

from app.engine.calculator import evaluate_build

MAX_EQUIPPED_PARTS = 8


@dataclass
class OptimizeRequest:
    ms_role: str
    ms_level_data: dict[str, Any]
    enhancements: list[dict[str, Any]]
    ext_skill: dict[str, Any] | None
    objective: str = "ranged_effective"
    secondary_objective: str | None = None
    tertiary_objective: str | None = None
    attack_attr_filter: str = "all"  # 'all' | 'ballistic' | 'beam'
    ehp_weights: tuple[float, float, float] = (0.4, 0.4, 0.2)
    fixed_part_ids: list[int] = field(default_factory=list)
    excluded_part_ids: list[int] = field(default_factory=list)
    exclude_demerit_parts: bool = False
    owned_only: bool = True
    enabled_conditional_part_ids: list[int] = field(default_factory=list)
    enhance_stage_override: int | None = None
    timeout_sec: float = 4.0


def _score_stats(stats: dict[str, Any], objective: str, attack_attr_filter: str) -> tuple[float, float, float]:
    """Return lexicographic score tuple (primary, tiebreaker1, tiebreaker2)."""
    rem_slots = sum(stats["slots_remaining"].values())
    if objective == "ranged_effective":
        if attack_attr_filter == "ballistic":
            p = stats["effective_ballistic_mult"]
        elif attack_attr_filter == "beam":
            p = stats["effective_beam_mult"]
        else:
            p = stats["effective_ranged_mult"]
        return (p, stats["ranged_mod"], rem_slots)
    if objective == "melee_effective":
        return (stats["effective_melee_mult"], stats["melee_mod"], rem_slots)
    if objective == "hp_max":
        return (stats["hp"], stats["ehp_weighted"], rem_slots)
    if objective == "ballistic_res":
        return (stats["ballistic_res"], stats["ehp_ballistic"], rem_slots)
    if objective == "beam_res":
        return (stats["beam_res"], stats["ehp_beam"], rem_slots)
    if objective == "melee_res":
        return (stats["melee_res"], stats["ehp_melee"], rem_slots)
    if objective == "bal_beam_res_sum":
        return (stats["ballistic_res"] + stats["beam_res"], stats["ehp_weighted"], rem_slots)
    if objective == "ballistic_ehp":
        return (stats["ehp_ballistic"], stats["ballistic_res"], rem_slots)
    if objective == "beam_ehp":
        return (stats["ehp_beam"], stats["beam_res"], rem_slots)
    if objective == "melee_ehp":
        return (stats["ehp_melee"], stats["melee_res"], rem_slots)
    if objective == "weighted_ehp":
        return (stats["ehp_weighted"], stats["hp"], rem_slots)
    if objective == "reload_reduce":
        return (stats["reload_reduce_pct"], stats["ehp_weighted"], rem_slots)
    if objective == "oh_reduce":
        return (stats["oh_reduce_pct"], stats["ehp_weighted"], rem_slots)
    if objective == "thruster_max":
        return (stats["thruster"], stats["ehp_weighted"], rem_slots)
    raise ValueError(f"Unknown objective: {objective}")


def _relevant_effect_types(objective: str, attack_attr_filter: str) -> set[str]:
    if objective == "ranged_effective":
        return {"ranged_mod_add", "ranged_mod_pct", "ranged_cap_add", "dmg_mult_pct"}
    if objective == "melee_effective":
        return {"melee_mod_add", "melee_mod_pct", "melee_cap_add", "dmg_mult_pct"}
    if objective == "hp_max":
        return {"hp_add", "hp_pct"}
    if objective == "ballistic_res":
        return {"ballistic_res_add", "ballistic_res_pct", "ballistic_res_cap_add"}
    if objective == "beam_res":
        return {"beam_res_add", "beam_res_pct", "beam_res_cap_add"}
    if objective == "melee_res":
        return {"melee_res_add", "melee_res_pct", "melee_res_cap_add"}
    if objective == "bal_beam_res_sum":
        return {
            "ballistic_res_add", "ballistic_res_pct", "ballistic_res_cap_add",
            "beam_res_add", "beam_res_pct", "beam_res_cap_add",
        }
    if objective == "ballistic_ehp":
        return {"hp_add", "hp_pct", "ballistic_res_add", "ballistic_res_pct", "ballistic_res_cap_add", "dmg_taken_reduce_pct"}
    if objective == "beam_ehp":
        return {"hp_add", "hp_pct", "beam_res_add", "beam_res_pct", "beam_res_cap_add", "dmg_taken_reduce_pct"}
    if objective == "melee_ehp":
        return {"hp_add", "hp_pct", "melee_res_add", "melee_res_pct", "melee_res_cap_add", "dmg_taken_reduce_pct"}
    if objective == "reload_reduce":
        return {"reload_reduce_pct"}
    if objective == "oh_reduce":
        return {"oh_reduce_pct"}
    if objective == "thruster_max":
        return {"thruster_add"}
    # weighted_ehp
    return {
        "hp_add", "hp_pct",
        "ballistic_res_add", "ballistic_res_pct", "ballistic_res_cap_add",
        "beam_res_add", "beam_res_pct", "beam_res_cap_add",
        "melee_res_add", "melee_res_pct", "melee_res_cap_add",
        "dmg_taken_reduce_pct",
    }


def _ext_skill_bonus_categories(ext_skill: dict[str, Any] | None, objective: str) -> set[str]:
    if not ext_skill:
        return set()
    wanted: set[str] = set()
    obj_to_per_cat = {
        "ranged_effective": {"per_part_cat_ranged_mod_add"},
        "melee_effective": {"per_part_cat_melee_mod_add"},
        "hp_max": {"per_part_cat_hp_add"},
        "ballistic_res": {"per_part_cat_ballistic_res_add"},
        "beam_res": {"per_part_cat_beam_res_add"},
        "melee_res": {"per_part_cat_melee_res_add"},
        "bal_beam_res_sum": {"per_part_cat_ballistic_res_add", "per_part_cat_beam_res_add"},
        "ballistic_ehp": {"per_part_cat_hp_add", "per_part_cat_ballistic_res_add"},
        "beam_ehp": {"per_part_cat_hp_add", "per_part_cat_beam_res_add"},
        "melee_ehp": {"per_part_cat_hp_add", "per_part_cat_melee_res_add"},
        "weighted_ehp": {
            "per_part_cat_hp_add", "per_part_cat_ballistic_res_add",
            "per_part_cat_beam_res_add", "per_part_cat_melee_res_add",
        },
    }.get(objective, set())
    for eff in ext_skill.get("effects", []):
        if eff.get("effect_type") in obj_to_per_cat:
            wanted.update(eff.get("target_categories") or [])
    return wanted


def _is_part_relevant(
    part: dict[str, Any],
    rel_types: set[str],
    objective: str,
    attack_attr_filter: str,
    enhance_stage: int,
) -> float:
    """Return a positive heuristic value if the part contributes positively to the objective."""
    score = 0.0
    for eff in part.get("effects", []):
        cond = eff.get("condition_tag")
        if cond == "enhance_stage_3" and enhance_stage < 3:
            continue
        if cond == "enhance_stage_6" and enhance_stage < 6:
            continue
        if cond and cond not in ("enhance_stage_3", "enhance_stage_6"):
            continue

        et = eff.get("effect_type")
        val = float(eff.get("base_value") or 0) + float(eff.get("per_ms_level_value") or 0)
        if et not in rel_types or val <= 0:
            continue

        target = eff.get("target_attr")
        if objective == "ranged_effective" and et == "dmg_mult_pct":
            if attack_attr_filter == "all" and target not in ("all", "ranged"):
                continue
            if attack_attr_filter == "ballistic" and target not in ("all", "ranged", "ballistic"):
                continue
            if attack_attr_filter == "beam" and target not in ("all", "ranged", "beam"):
                continue
        if objective == "melee_effective" and et == "dmg_mult_pct":
            if target not in ("all", "melee"):
                continue
        if objective in ("ballistic_ehp", "ballistic_res") and et == "dmg_taken_reduce_pct":
            if target not in ("all", "ranged", "ballistic"):
                continue
        if objective in ("beam_ehp", "beam_res") and et == "dmg_taken_reduce_pct":
            if target not in ("all", "ranged", "beam"):
                continue
        if objective in ("melee_ehp", "melee_res") and et == "dmg_taken_reduce_pct":
            if target not in ("all", "melee"):
                continue

        weight = 1.0
        if et in ("hp_add",):
            weight = 0.01
        elif et in ("hp_pct",):
            weight = 15.0
        elif et in ("dmg_mult_pct", "dmg_taken_reduce_pct"):
            weight = 4.0
        score += val * weight
    return score


def _check_conflict(
    part: dict[str, Any],
    used_groups: set[str],
    used_no_multi_names: set[str],
) -> bool:
    if part.get("no_same_name_multi_lv") and part["name"] in used_no_multi_names:
        return True
    for g in part.get("exclusive_groups", []):
        if g in used_groups:
            return True
    return False


def _optimize_single_stage(
    all_parts: list[dict[str, Any]],
    req: OptimizeRequest,
) -> dict[str, Any]:
    t_start = time.monotonic()
    deadline = t_start + max(0.2, req.timeout_sec)

    base_stats = evaluate_build(
        req.ms_role,
        req.ms_level_data,
        req.enhancements,
        req.ext_skill,
        [],
        ehp_weights=req.ehp_weights,
        enhance_stage_override=req.enhance_stage_override,
    )
    cap_s = base_stats["slot_cap"]["short"]
    cap_m = base_stats["slot_cap"]["mid"]
    cap_l = base_stats["slot_cap"]["long"]
    enhance_stage = base_stats["enhance_stage"]

    parts_by_id = {p["id"]: p for p in all_parts}
    fixed_parts: list[dict[str, Any]] = []
    fixed_ids = set(req.fixed_part_ids)
    used_groups: set[str] = set()
    used_no_multi_names: set[str] = set()
    fixed_s = fixed_m = fixed_l = 0

    for pid in req.fixed_part_ids:
        p = parts_by_id.get(pid)
        if p is None:
            raise ValueError(f"Fixed part id={pid} not found")
        if p.get("required_role") and p["required_role"] != req.ms_role:
            raise ValueError(f"固定パーツ「{p['name']}」は兵科制限により装備できません")
        if _check_conflict(p, used_groups, used_no_multi_names):
            raise ValueError(f"固定パーツ「{p['name']}」が排他/重複制限に違反しています")
        used_groups.update(p.get("exclusive_groups", []))
        if p.get("no_same_name_multi_lv"):
            used_no_multi_names.add(p["name"])
        fixed_s += int(p.get("slot_short") or 0)
        fixed_m += int(p.get("slot_mid") or 0)
        fixed_l += int(p.get("slot_long") or 0)
        fixed_parts.append(p)

    if len(fixed_parts) > MAX_EQUIPPED_PARTS:
        raise ValueError(f"固定パーツ数が上限({MAX_EQUIPPED_PARTS}枠)を超えています")
    if fixed_s > cap_s or fixed_m > cap_m or fixed_l > cap_l:
        raise ValueError("固定パーツの消費スロットが機体のスロット上限を超えています")

    rem_s = cap_s - fixed_s
    rem_m = cap_m - fixed_m
    rem_l = cap_l - fixed_l
    rem_k = MAX_EQUIPPED_PARTS - len(fixed_parts)

    enabled_cond = set(req.enabled_conditional_part_ids)
    excluded_ids = set(req.excluded_part_ids)
    rel_types = _relevant_effect_types(req.objective, req.attack_attr_filter)
    bonus_cats = _ext_skill_bonus_categories(req.ext_skill, req.objective)

    direct_candidates: list[tuple[float, dict[str, Any]]] = []
    filler_by_cat: dict[str, list[dict[str, Any]]] = {c: [] for c in bonus_cats}

    for p in all_parts:
        if p["id"] in fixed_ids:
            continue
        if p["id"] in excluded_ids:
            continue
        if req.exclude_demerit_parts and any(
            float(e.get("base_value") or 0) < 0 for e in p.get("effects", [])
        ):
            continue
        if p.get("review_status") not in ("verified", "auto_verified"):
            continue
        if req.owned_only and not p.get("is_owned", 1):
            continue
        if p.get("is_conditional") and p["id"] not in enabled_cond:
            continue
        if p.get("required_role") and p["required_role"] != req.ms_role:
            continue
        if _check_conflict(p, used_groups, used_no_multi_names):
            continue
        ps = int(p.get("slot_short") or 0)
        pm = int(p.get("slot_mid") or 0)
        pl = int(p.get("slot_long") or 0)
        if ps > rem_s or pm > rem_m or pl > rem_l:
            continue

        h_val = _is_part_relevant(p, rel_types, req.objective, req.attack_attr_filter, enhance_stage)
        if h_val > 0:
            # Efficiency density for ordering
            tot_slot = max(0.5, ps + pm + pl)
            direct_candidates.append((h_val / tot_slot, p))
        elif p.get("category") in filler_by_cat:
            filler_by_cat[p["category"]].append(p)

    # Sort direct candidates by efficiency desc
    direct_candidates.sort(key=lambda x: x[0], reverse=True)
    candidates: list[dict[str, Any]] = [p for _, p in direct_candidates]

    # Add up to 6 cheapest slot fillers per extension-skill bonus category (to capture slot-filler synergy)
    for cat, flist in filler_by_cat.items():
        flist.sort(key=lambda p: (int(p.get("slot_short") or 0) + int(p.get("slot_mid") or 0) + int(p.get("slot_long") or 0)))
        candidates.extend(flist[: min(6, rem_k)])

    # Precompute integer tuples for fast recursion
    c_len = len(candidates)
    c_s = [int(p.get("slot_short") or 0) for p in candidates]
    c_m = [int(p.get("slot_mid") or 0) for p in candidates]
    c_l = [int(p.get("slot_long") or 0) for p in candidates]
    c_tot = [c_s[i] + c_m[i] + c_l[i] for i in range(c_len)]
    c_groups = [tuple(p.get("exclusive_groups", [])) for p in candidates]
    c_nomulti = [p["name"] if p.get("no_same_name_multi_lv") else None for p in candidates]

    # Also build fast rough upper bound per part (non-tight, strictly conservative to avoid missing optimal)
    c_ub = []
    for p in candidates:
        hv = _is_part_relevant(p, rel_types, req.objective, req.attack_attr_filter, enhance_stage)
        if p.get("category") in bonus_cats:
            hv += 20.0
        c_ub.append(hv)

    best_stats = evaluate_build(
        req.ms_role,
        req.ms_level_data,
        req.enhancements,
        req.ext_skill,
        fixed_parts,
        ehp_weights=req.ehp_weights,
        enhance_stage_override=enhance_stage,
    )
    best_score = _score_stats(best_stats, req.objective, req.attack_attr_filter)
    best_parts: list[dict[str, Any]] = list(fixed_parts)

    # Greedy warm start
    cur_s, cur_m, cur_l = rem_s, rem_m, rem_l
    g_groups = set(used_groups)
    g_nomulti = set(used_no_multi_names)
    g_chosen = list(fixed_parts)
    for i, p in enumerate(candidates):
        if len(g_chosen) >= MAX_EQUIPPED_PARTS:
            break
        if c_s[i] <= cur_s and c_m[i] <= cur_m and c_l[i] <= cur_l:
            if c_nomulti[i] and c_nomulti[i] in g_nomulti:
                continue
            if any(g in g_groups for g in c_groups[i]):
                continue
            g_chosen.append(p)
            cur_s -= c_s[i]
            cur_m -= c_m[i]
            cur_l -= c_l[i]
            g_groups.update(c_groups[i])
            if c_nomulti[i]:
                g_nomulti.add(c_nomulti[i])
            st = evaluate_build(
                req.ms_role, req.ms_level_data, req.enhancements, req.ext_skill, g_chosen,
                ehp_weights=req.ehp_weights, enhance_stage_override=enhance_stage,
            )
            sc = _score_stats(st, req.objective, req.attack_attr_filter)
            if sc > best_score:
                best_score = sc
                best_stats = st
                best_parts = list(g_chosen)

    # Branch and bound search
    # Precompute min remaining heuristic via node limit + deadline for guaranteed responsiveness
    timed_out = False
    nodes = 0
    max_nodes = 150_000
    chosen: list[dict[str, Any]] = list(fixed_parts)
    active_groups = set(used_groups)
    active_nomulti = set(used_no_multi_names)

    # Keep track of whether objective already hits hard cap (only for pure single-stat res without cap bonus)
    def dfs(idx: int, rs: int, rm: int, rl: int, rk: int) -> None:
        nonlocal best_score, best_stats, best_parts, timed_out, nodes
        nodes += 1
        if (nodes & 1023) == 0 and time.monotonic() > deadline:
            timed_out = True
            return
        if nodes > max_nodes:
            timed_out = True
            return

        # Evaluate current node (only if we added something; root already evaluated)
        if len(chosen) > len(fixed_parts):
            st = evaluate_build(
                req.ms_role, req.ms_level_data, req.enhancements, req.ext_skill, chosen,
                ehp_weights=req.ehp_weights, enhance_stage_override=enhance_stage,
            )
            sc = _score_stats(st, req.objective, req.attack_attr_filter)
            if sc > best_score:
                best_score = sc
                best_stats = st
                best_parts = list(chosen)

        if rk == 0 or idx >= c_len:
            return

        # Simple safe pruning for pure single-stat res if already at cap and no remaining cap-adders
        if req.objective in ("ballistic_res", "beam_res", "melee_res"):
            key_res = req.objective
            key_cap = req.objective.replace("_res", "_cap")
            cur_raw = best_stats.get(key_res, 0)
            if len(chosen) > len(fixed_parts) and cur_raw >= best_stats.get(key_cap, 50):
                # Check if any remaining candidate raises cap
                cap_eff = key_res.replace("_res", "_res_cap_add")
                has_cap_adder = any(
                    any(e.get("effect_type") == cap_eff for e in candidates[j].get("effects", []))
                    for j in range(idx, c_len)
                )
                if not has_cap_adder and st.get(key_res, 0) >= st.get(key_cap, 50):
                    return

        rem_tot = rs + rm + rl
        for i in range(idx, c_len):
            if timed_out:
                return
            if c_tot[i] > rem_tot or c_s[i] > rs or c_m[i] > rm or c_l[i] > rl:
                continue
            nm = c_nomulti[i]
            if nm and nm in active_nomulti:
                continue
            grps = c_groups[i]
            if grps and any(g in active_groups for g in grps):
                continue

            chosen.append(candidates[i])
            if nm:
                active_nomulti.add(nm)
            added_grps = [g for g in grps if g not in active_groups]
            active_groups.update(added_grps)

            dfs(i + 1, rs - c_s[i], rm - c_m[i], rl - c_l[i], rk - 1)

            chosen.pop()
            if nm:
                active_nomulti.remove(nm)
            for g in added_grps:
                active_groups.remove(g)

    dfs(0, rem_s, rem_m, rem_l, rem_k)

    elapsed_ms = round((time.monotonic() - t_start) * 1000, 1)
    return {
        "objective": req.objective,
        "attack_attr_filter": req.attack_attr_filter,
        "selected_parts": [
            {**p, "is_fixed": p["id"] in fixed_ids} for p in best_parts
        ],
        "before": base_stats,
        "after": best_stats,
        "slots_cap": best_stats["slot_cap"],
        "slots_used": best_stats["slots_used"],
        "slots_remaining": best_stats["slots_remaining"],
        "part_count": len(best_parts),
        "is_optimal": not timed_out,
        "nodes_explored": nodes,
        "elapsed_ms": elapsed_ms,
        "candidate_count": c_len,
    }


def optimize_parts(
    all_parts: list[dict[str, Any]],
    req: OptimizeRequest,
) -> dict[str, Any]:
    """Run 1 to 3 sequential priority stages, locking prior selections."""
    stages: list[tuple[int, str]] = [(1, req.objective)]
    if req.secondary_objective and req.secondary_objective != "none":
        stages.append((2, req.secondary_objective))
    if req.tertiary_objective and req.tertiary_objective != "none":
        stages.append((3, req.tertiary_objective))

    initial_fixed = list(req.fixed_part_ids)
    initial_fixed_set = set(initial_fixed)
    pick_stage_map: dict[int, int] = {pid: 0 for pid in initial_fixed}
    current_fixed = list(initial_fixed)

    total_elapsed = 0.0
    total_nodes = 0
    all_optimal = True
    base_before = None
    last_res = None

    for stage_num, obj in stages:
        stage_req = OptimizeRequest(
            ms_role=req.ms_role,
            ms_level_data=req.ms_level_data,
            enhancements=req.enhancements,
            ext_skill=req.ext_skill,
            objective=obj,
            attack_attr_filter=req.attack_attr_filter,
            ehp_weights=req.ehp_weights,
            fixed_part_ids=current_fixed,
            excluded_part_ids=req.excluded_part_ids,
            exclude_demerit_parts=req.exclude_demerit_parts,
            owned_only=req.owned_only,
            enabled_conditional_part_ids=req.enabled_conditional_part_ids,
            enhance_stage_override=req.enhance_stage_override,
            timeout_sec=max(0.5, req.timeout_sec / len(stages)),
        )
        res = _optimize_single_stage(all_parts, stage_req)
        if base_before is None:
            base_before = res["before"]
        total_elapsed += res["elapsed_ms"]
        total_nodes += res["nodes_explored"]
        all_optimal = all_optimal and res["is_optimal"]
        for p in res["selected_parts"]:
            pid = p["id"]
            if pid not in pick_stage_map:
                pick_stage_map[pid] = stage_num
        current_fixed = [p["id"] for p in res["selected_parts"]]
        last_res = res

    assert last_res is not None
    selected_tagged = [
        {
            **p,
            "is_fixed": p["id"] in initial_fixed_set,
            "pick_stage": pick_stage_map.get(p["id"], 1),
        }
        for p in last_res["selected_parts"]
    ]
    return {
        **last_res,
        "objective": req.objective,
        "secondary_objective": req.secondary_objective,
        "tertiary_objective": req.tertiary_objective,
        "selected_parts": selected_tagged,
        "before": base_before,
        "is_optimal": all_optimal,
        "nodes_explored": total_nodes,
        "elapsed_ms": round(total_elapsed, 1),
    }
