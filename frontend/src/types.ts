export type Role = "raid" | "general" | "support" | "unknown";

export interface HealthResponse {
  status: string;
  counts: {
    ms: number;
    custom_parts: number;
    extension_skills: number;
    needs_review: number;
  };
}

export interface MsSummary {
  id: number;
  page_id: string;
  url: string;
  name: string;
  role: Role;
  min_cost: number | null;
  max_cost: number | null;
  level_count: number;
}

export interface MsLevel {
  id: number;
  level: number;
  cost: number | null;
  hp: number | null;
  ballistic_res: number | null;
  beam_res: number | null;
  melee_res: number | null;
  ranged_mod: number | null;
  melee_mod: number | null;
  speed: number | null;
  high_speed: number | null;
  thruster: number | null;
  slot_short: number | null;
  slot_mid: number | null;
  slot_long: number | null;
}

export interface MsEnhancement {
  id: number;
  ms_level: number;
  enhance_name: string;
  enhance_level: number;
  required_value: string | null;
  effect_type: string;
  effect_value: number;
  raw_effect: string;
  order_index: number;
}

export interface MsDetail {
  id: number;
  page_id: string;
  url: string;
  name: string;
  role: Role;
  levels: MsLevel[];
  enhancements: MsEnhancement[];
}

export interface PartEffect {
  effect_type: string;
  target_attr?: string | null;
  base_value: number;
  per_ms_level_value?: number;
  cap_value?: number | null;
  stack_group?: string | null;
  condition_tag?: string | null;
  notes?: string | null;
}

export interface CustomPart {
  id: number;
  part_key: string;
  name: string;
  part_level: number;
  category: "attack" | "defense" | "mobility" | "assist" | "special";
  rarity: number | null;
  slot_short: number;
  slot_mid: number;
  slot_long: number;
  raw_description: string;
  previous_description: string | null;
  exclusive_groups: string[];
  no_same_name_multi_lv: number;
  required_role: string | null;
  is_conditional: number;
  is_owned: number;
  review_status: "auto_verified" | "verified" | "needs_review" | "ignored";
  is_manual_override: number;
  effects: PartEffect[];
  is_fixed?: boolean;
  pick_stage?: number;
}

export interface ExtensionSkill {
  id: number;
  name: string;
  skill_level: number;
  category: string;
  raw_effect: string;
}

export interface BuildStats {
  hp: number;
  ranged_mod: number;
  ranged_cap: number;
  melee_mod: number;
  melee_cap: number;
  ballistic_res: number;
  ballistic_cap: number;
  beam_res: number;
  beam_cap: number;
  melee_res: number;
  melee_res_cap: number;
  speed: number;
  high_speed: number;
  thruster: number;
  reload_reduce_pct?: number;
  oh_reduce_pct?: number;
  dmg_mult_ranged_pct: number;
  dmg_mult_melee_pct: number;
  dmg_mult_ballistic_pct: number;
  dmg_mult_beam_pct: number;
  effective_ranged_mult: number;
  effective_ballistic_mult: number;
  effective_beam_mult: number;
  effective_melee_mult: number;
  ehp_ballistic: number;
  ehp_beam: number;
  ehp_melee: number;
  ehp_weighted: number;
}

export interface WeaponReport {
  id: number;
  slot_type: "main" | "sub";
  weapon_name: string;
  weapon_level: number;
  attack_category: string;
  damage_attr: string;
  power: number;
  power_charge: number | null;
  pellet_count: number;
  fire_interval_sec: number | null;
  rpm: number | null;
  damage_before: number;
  damage_after: number;
  damage_charge_after: number | null;
  dps_before: number | null;
  dps_after: number | null;
  raw_notes: string;
}

export interface OptimizeResult {
  ms: { id: number; name: string; role: Role; level: number; cost: number | null };
  objective: string;
  attack_attr_filter: string;
  selected_parts: CustomPart[];
  before: BuildStats;
  after: BuildStats;
  slots_cap: { short: number; mid: number; long: number };
  slots_used: { short: number; mid: number; long: number };
  slots_remaining: { short: number; mid: number; long: number };
  part_count: number;
  is_optimal: boolean;
  nodes_explored: number;
  elapsed_ms: number;
  candidate_count: number;
  weapons: WeaponReport[];
}

export interface SavedBuild {
  id: number;
  name: string;
  ms_id: number;
  ms_name: string;
  ms_role: Role;
  ms_level: number;
  config: Record<string, unknown>;
  result: OptimizeResult;
  created_at: string;
}

export interface CrawlRun {
  id: number;
  target_type: string;
  started_at: string;
  finished_at: string | null;
  status: string;
  processed_count: number;
  inserted_parts: number;
  changed_parts: number;
  error_count: number;
  errors: { id: number; url: string; error_type: string; message: string }[];
}
