from decimal import Decimal, ROUND_FLOOR
import math
from typing import Any

DEFAULT_ATK_CAP = 100
DEFAULT_DEF_CAP = 50


def floor_2dp(value: float) -> float:
    """Truncate at the 3rd decimal place (atwiki specification)."""
    d = Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_FLOOR)
    return float(d)


def calc_damage(
    weapon_power: int,
    atk_mod: float,
    etc_a_pct: float = 0.0,
    enemy_res: float = 0.0,
    etc_b_reduce_pct: float = 0.0,
    atk_cap_bonus: float = 0.0,
    enemy_res_cap_bonus: float = 0.0,
    melee_dir_mult: float = 1.0,
    combo_mult: float = 1.0,
    affinity_mult: float = 1.0,
) -> int:
    """Calculate damage strictly following atwiki pages/83.html rounding & caps."""
    eff_atk_mod = min(atk_mod, DEFAULT_ATK_CAP + atk_cap_bonus)
    eff_def_res = min(enemy_res, DEFAULT_DEF_CAP + enemy_res_cap_bonus)

    att = 1.0 + (eff_atk_mod / 100.0)
    etc_a = 1.0 + (etc_a_pct / 100.0)
    atk_mult = floor_2dp(att * etc_a)

    def_ = 1.0 - (eff_def_res / 100.0)
    etc_b = 1.0 - (etc_b_reduce_pct / 100.0)
    def_mult = floor_2dp(def_ * etc_b)

    dmg = math.floor(weapon_power * atk_mult)
    dmg = math.floor(dmg * def_mult)
    if melee_dir_mult != 1.0:
        dmg = math.floor(dmg * floor_2dp(melee_dir_mult))
    if combo_mult != 1.0:
        dmg = math.floor(dmg * floor_2dp(combo_mult))
    if affinity_mult != 1.0:
        dmg = math.floor(dmg * floor_2dp(affinity_mult))
    return max(0, int(dmg))


def calc_ehp(hp: float, res: float, reduce_pct: float = 0.0) -> float:
    denom = max(0.01, (1.0 - res / 100.0) * (1.0 - reduce_pct / 100.0))
    return float(hp) / denom


def calc_weighted_ehp(
    hp: float,
    res_bal: float,
    res_beam: float,
    res_melee: float,
    red_bal: float = 0.0,
    red_beam: float = 0.0,
    red_melee: float = 0.0,
    weights: tuple[float, float, float] = (1.0, 1.0, 1.0),
) -> float:
    total_w = sum(max(0.0, w) for w in weights)
    if total_w <= 0:
        wb, wm, wme = 1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0
    else:
        wb, wm, wme = (max(0.0, w) / total_w for w in weights)

    d_bal = max(0.01, (1.0 - res_bal / 100.0) * (1.0 - red_bal / 100.0))
    d_beam = max(0.01, (1.0 - res_beam / 100.0) * (1.0 - red_beam / 100.0))
    d_melee = max(0.01, (1.0 - res_melee / 100.0) * (1.0 - red_melee / 100.0))
    avg_d = max(0.01, wb * d_bal + wm * d_beam + wme * d_melee)
    return float(hp) / avg_d


def calc_weapon_dps(weapon: dict[str, Any], dmg_per_hit: int) -> float | None:
    pellets = max(1, int(weapon.get("pellet_count") or 1))
    total_shot = dmg_per_hit * pellets
    rpm = weapon.get("rpm")
    if rpm and rpm > 0:
        return total_shot * (float(rpm) / 60.0)
    interval = weapon.get("fire_interval_sec")
    if interval and interval > 0:
        return total_shot / float(interval)
    return None


def _compute_enhance_stage(enhancements: list[dict[str, Any]]) -> int:
    """Return reached hangar enhancement stage (0..6).

    In GBO2 each MS level has up to 6 enhancement slots (stages 1..6),
    and the DB stores 1 row per slot.
    """
    return min(6, len(enhancements))


def evaluate_build(
    ms_role: str,
    ms_level_data: dict[str, Any],
    enhancements: list[dict[str, Any]],
    ext_skill: dict[str, Any] | None,
    equipped_parts: list[dict[str, Any]],
    ehp_weights: tuple[float, float, float] = (0.4, 0.4, 0.2),
    enhance_stage_override: int | None = None,
) -> dict[str, Any]:
    ms_lv = int(ms_level_data.get("level") or 1)
    enhance_stage = (
        enhance_stage_override
        if enhance_stage_override is not None
        else _compute_enhance_stage(enhancements)
    )

    hp = float(ms_level_data.get("hp") or 0)
    ranged_mod = float(ms_level_data.get("ranged_mod") or 0)
    melee_mod = float(ms_level_data.get("melee_mod") or 0)
    bal_res = float(ms_level_data.get("ballistic_res") or 0)
    beam_res = float(ms_level_data.get("beam_res") or 0)
    melee_res = float(ms_level_data.get("melee_res") or 0)
    speed = float(ms_level_data.get("speed") or 0)
    high_speed = float(ms_level_data.get("high_speed") or 0)
    thruster = float(ms_level_data.get("thruster") or 0)

    slot_short_cap = int(ms_level_data.get("slot_short") or 0)
    slot_mid_cap = int(ms_level_data.get("slot_mid") or 0)
    slot_long_cap = int(ms_level_data.get("slot_long") or 0)

    ranged_cap_bonus = 0.0
    melee_cap_bonus = 0.0
    bal_cap_bonus = 0.0
    beam_cap_bonus = 0.0
    melee_res_cap_bonus = 0.0

    # 1. Enhancements
    for enh in enhancements:
        et = enh.get("effect_type")
        ev = float(enh.get("effect_value") or 0)
        if et == "hp_add":
            hp += ev
        elif et == "ranged_mod_add":
            ranged_mod += ev
        elif et == "melee_mod_add":
            melee_mod += ev
        elif et == "ballistic_res_add":
            bal_res += ev
        elif et == "beam_res_add":
            beam_res += ev
        elif et == "melee_res_add":
            melee_res += ev
        elif et == "thruster_add":
            thruster += ev
        elif et == "slot_all_add":
            slot_short_cap += int(ev)
            slot_mid_cap += int(ev)
            slot_long_cap += int(ev)

    # 2. Extension skill (direct + per-category)
    part_cat_counts: dict[str, int] = {}
    for p in equipped_parts:
        c = p.get("category", "")
        part_cat_counts[c] = part_cat_counts.get(c, 0) + 1

    if ext_skill:
        for eff in ext_skill.get("effects", []):
            et = eff.get("effect_type")
            ev = float(eff.get("base_value") or 0)
            if et == "ranged_mod_add":
                ranged_mod += ev
            elif et == "ranged_cap_add":
                ranged_cap_bonus += ev
            elif et == "melee_mod_add":
                melee_mod += ev
            elif et == "melee_cap_add":
                melee_cap_bonus += ev
            elif et == "ballistic_res_add":
                bal_res += ev
            elif et == "ballistic_res_cap_add":
                bal_cap_bonus += ev
            elif et == "beam_res_add":
                beam_res += ev
            elif et == "beam_res_cap_add":
                beam_cap_bonus += ev
            elif et == "melee_res_add":
                melee_res += ev
            elif et == "melee_res_cap_add":
                melee_res_cap_bonus += ev
            elif et == "thruster_add":
                thruster += ev
            elif et == "high_speed_add":
                high_speed += ev
            elif et.startswith("per_part_cat_"):
                target_cats = eff.get("target_categories") or []
                match_cnt = sum(part_cat_counts.get(tc, 0) for tc in target_cats)
                bonus = ev * match_cnt
                if et == "per_part_cat_hp_add":
                    hp += bonus
                elif et == "per_part_cat_melee_mod_add":
                    melee_mod += bonus
                elif et == "per_part_cat_ranged_mod_add":
                    ranged_mod += bonus
                elif et == "per_part_cat_ballistic_res_add":
                    bal_res += bonus
                elif et == "per_part_cat_beam_res_add":
                    beam_res += bonus
                elif et == "per_part_cat_melee_res_add":
                    melee_res += bonus
                elif et == "per_part_cat_thruster_add":
                    thruster += bonus
                elif et == "per_part_cat_high_speed_add":
                    high_speed += bonus

    # Save pre-percent base for % enhancement parts (特殊強化フレーム/装置)
    base_hp = hp
    base_ranged = ranged_mod
    base_melee = melee_mod
    base_bal = bal_res
    base_beam = beam_res
    base_melee_res = melee_res

    hp_pct = 0.0
    ranged_pct = 0.0
    melee_pct = 0.0
    bal_pct = 0.0
    beam_pct = 0.0
    melee_res_pct = 0.0

    # Stack-group capped sums: group -> (sum_val, max_cap)
    stacked: dict[str, list[float]] = {}
    dmg_mult_ranged = 0.0
    dmg_mult_melee = 0.0
    dmg_mult_ballistic = 0.0
    dmg_mult_beam = 0.0

    red_bal = 0.0
    red_beam = 0.0
    red_melee = 0.0
    reload_reduce_pct = 0.0
    oh_reduce_pct = 0.0

    def _add_effect_value(
        et: str,
        target: str | None,
        val: float,
    ) -> None:
        nonlocal hp, ranged_mod, melee_mod, bal_res, beam_res, melee_res
        nonlocal speed, high_speed, thruster
        nonlocal ranged_cap_bonus, melee_cap_bonus, bal_cap_bonus, beam_cap_bonus, melee_res_cap_bonus
        nonlocal hp_pct, ranged_pct, melee_pct, bal_pct, beam_pct, melee_res_pct
        nonlocal dmg_mult_ranged, dmg_mult_melee, dmg_mult_ballistic, dmg_mult_beam
        nonlocal red_bal, red_beam, red_melee, reload_reduce_pct, oh_reduce_pct

        if et == "hp_add":
            hp += val
        elif et == "hp_pct":
            hp_pct += val
        elif et == "ranged_mod_add":
            ranged_mod += val
        elif et == "ranged_mod_pct":
            ranged_pct += val
        elif et == "melee_mod_add":
            melee_mod += val
        elif et == "melee_mod_pct":
            melee_pct += val
        elif et == "ballistic_res_add":
            bal_res += val
        elif et == "ballistic_res_pct":
            bal_pct += val
        elif et == "beam_res_add":
            beam_res += val
        elif et == "beam_res_pct":
            beam_pct += val
        elif et == "melee_res_add":
            melee_res += val
        elif et == "melee_res_pct":
            melee_res_pct += val
        elif et == "ballistic_res_cap_add":
            bal_cap_bonus += val
        elif et == "beam_res_cap_add":
            beam_cap_bonus += val
        elif et == "melee_res_cap_add":
            melee_res_cap_bonus += val
        elif et == "ranged_cap_add":
            ranged_cap_bonus += val
        elif et == "melee_cap_add":
            melee_cap_bonus += val
        elif et == "speed_add":
            speed += val
        elif et == "high_speed_add":
            high_speed += val
        elif et == "thruster_add":
            thruster += val
        elif et == "reload_reduce_pct":
            reload_reduce_pct += val
        elif et == "oh_reduce_pct":
            oh_reduce_pct += val
        elif et == "dmg_mult_pct":
            if target == "all":
                dmg_mult_ranged += val
                dmg_mult_melee += val
                dmg_mult_ballistic += val
                dmg_mult_beam += val
            elif target == "ranged":
                dmg_mult_ranged += val
                dmg_mult_ballistic += val
                dmg_mult_beam += val
            elif target == "melee":
                dmg_mult_melee += val
            elif target == "ballistic":
                dmg_mult_ballistic += val
            elif target == "beam":
                dmg_mult_beam += val
        elif et == "dmg_taken_reduce_pct":
            if target == "all":
                red_bal += val
                red_beam += val
                red_melee += val
            elif target == "ranged":
                red_bal += val
                red_beam += val
            elif target == "ballistic":
                red_bal += val
            elif target == "beam":
                red_beam += val
            elif target == "melee":
                red_melee += val

    # 3. Custom parts effects
    stacked_meta: dict[str, tuple[str, str | None]] = {}
    for p in equipped_parts:
        for eff in p.get("effects", []):
            cond = eff.get("condition_tag")
            if cond == "enhance_stage_3" and enhance_stage < 3:
                continue
            if cond == "enhance_stage_6" and enhance_stage < 6:
                continue
            if cond and cond not in ("enhance_stage_3", "enhance_stage_6"):
                # Non-automatic condition tags (blast, piercing, psycommu, after_4min, etc.)
                continue

            et = eff["effect_type"]
            target = eff.get("target_attr")
            val = float(eff.get("base_value") or 0) + float(eff.get("per_ms_level_value") or 0) * max(0, ms_lv - 1)
            sg = eff.get("stack_group")
            cap = eff.get("cap_value")
            if cap is not None:
                val = min(val, float(cap))

            if sg:
                if sg not in stacked:
                    stacked[sg] = [0.0, float(cap) if cap is not None else float("inf")]
                    stacked_meta[sg] = (et, target)
                stacked[sg][0] += val
                if cap is not None:
                    # Multiple OT parts: max of their caps applies (e.g. OT1 cap 10 + OT3 cap 12 -> 12)
                    cur_cap = stacked[sg][1]
                    stacked[sg][1] = float(cap) if cur_cap == float("inf") else max(cur_cap, float(cap))
            else:
                _add_effect_value(et, target, val)

    for sg, (total_val, max_cap) in stacked.items():
        et, target = stacked_meta[sg]
        _add_effect_value(et, target, min(total_val, max_cap))

    # Apply % bonuses
    hp += math.floor(base_hp * hp_pct / 100.0)
    ranged_mod += math.floor(base_ranged * ranged_pct / 100.0)
    melee_mod += math.floor(base_melee * melee_pct / 100.0)
    bal_res += math.floor(base_bal * bal_pct / 100.0)
    beam_res += math.floor(base_beam * beam_pct / 100.0)
    melee_res += math.floor(base_melee_res * melee_res_pct / 100.0)

    ranged_cap = DEFAULT_ATK_CAP + ranged_cap_bonus
    melee_cap = DEFAULT_ATK_CAP + melee_cap_bonus
    bal_cap = DEFAULT_DEF_CAP + bal_cap_bonus
    beam_cap = DEFAULT_DEF_CAP + beam_cap_bonus
    melee_res_cap = DEFAULT_DEF_CAP + melee_res_cap_bonus

    eff_ranged = max(0.0, min(ranged_mod, ranged_cap))
    eff_melee = max(0.0, min(melee_mod, melee_cap))
    eff_bal = max(0.0, min(bal_res, bal_cap))
    eff_beam = max(0.0, min(beam_res, beam_cap))
    eff_melee_res = max(0.0, min(melee_res, melee_res_cap))

    hp = max(1.0, hp)

    ehp_bal = calc_ehp(hp, eff_bal, red_bal)
    ehp_beam = calc_ehp(hp, eff_beam, red_beam)
    ehp_melee = calc_ehp(hp, eff_melee_res, red_melee)
    ehp_weighted = calc_weighted_ehp(
        hp, eff_bal, eff_beam, eff_melee_res, red_bal, red_beam, red_melee, ehp_weights
    )

    used_short = sum(int(p.get("slot_short") or 0) for p in equipped_parts)
    used_mid = sum(int(p.get("slot_mid") or 0) for p in equipped_parts)
    used_long = sum(int(p.get("slot_long") or 0) for p in equipped_parts)

    return {
        "hp": round(hp),
        "ranged_mod": eff_ranged,
        "ranged_mod_raw": ranged_mod,
        "ranged_cap": ranged_cap,
        "melee_mod": eff_melee,
        "melee_mod_raw": melee_mod,
        "melee_cap": melee_cap,
        "ballistic_res": eff_bal,
        "ballistic_res_raw": bal_res,
        "ballistic_cap": bal_cap,
        "beam_res": eff_beam,
        "beam_res_raw": beam_res,
        "beam_cap": beam_cap,
        "melee_res": eff_melee_res,
        "melee_res_raw": melee_res,
        "melee_res_cap": melee_res_cap,
        "speed": speed,
        "high_speed": high_speed,
        "thruster": thruster,
        "reload_reduce_pct": round(reload_reduce_pct, 2),
        "oh_reduce_pct": round(oh_reduce_pct, 2),
        "dmg_mult_ranged_pct": round(dmg_mult_ranged, 2),
        "dmg_mult_melee_pct": round(dmg_mult_melee, 2),
        "dmg_mult_ballistic_pct": round(dmg_mult_ballistic, 2),
        "dmg_mult_beam_pct": round(dmg_mult_beam, 2),
        "reduce_ballistic_pct": round(red_bal, 2),
        "reduce_beam_pct": round(red_beam, 2),
        "reduce_melee_pct": round(red_melee, 2),
        "effective_ranged_mult": floor_2dp((1.0 + eff_ranged / 100.0) * (1.0 + dmg_mult_ranged / 100.0)),
        "effective_ballistic_mult": floor_2dp((1.0 + eff_ranged / 100.0) * (1.0 + dmg_mult_ballistic / 100.0)),
        "effective_beam_mult": floor_2dp((1.0 + eff_ranged / 100.0) * (1.0 + dmg_mult_beam / 100.0)),
        "effective_melee_mult": floor_2dp((1.0 + eff_melee / 100.0) * (1.0 + dmg_mult_melee / 100.0)),
        "ehp_ballistic": round(ehp_bal, 1),
        "ehp_beam": round(ehp_beam, 1),
        "ehp_melee": round(ehp_melee, 1),
        "ehp_weighted": round(ehp_weighted, 1),
        "slot_cap": {"short": slot_short_cap, "mid": slot_mid_cap, "long": slot_long_cap},
        "slots_used": {"short": used_short, "mid": used_mid, "long": used_long},
        "slots_remaining": {
            "short": slot_short_cap - used_short,
            "mid": slot_mid_cap - used_mid,
            "long": slot_long_cap - used_long,
        },
        "enhance_stage": enhance_stage,
    }
