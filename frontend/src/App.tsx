import React, { useEffect, useMemo, useState } from "react";
import { api } from "./api";
import FixedPartPickerModal from "./FixedPartPickerModal";
import type {
  CrawlRun,
  CustomPart,
  ExtensionSkill,
  HealthResponse,
  MsDetail,
  MsSummary,
  OptimizeResult,
  SavedBuild,
} from "./types";

type TabKey = "optimize" | "parts" | "compare" | "crawl";

const ROLE_LABEL: Record<string, string> = {
  raid: "強襲",
  general: "汎用",
  support: "支援",
  unknown: "不明",
};

const CAT_LABEL: Record<string, string> = {
  attack: "攻撃",
  defense: "防御",
  mobility: "移動",
  assist: "補助",
  special: "特殊",
};

const OBJECTIVES = [
  { id: "ranged_effective", label: "射撃実質火力 最大" },
  { id: "melee_effective", label: "格闘実質火力 最大" },
  { id: "hp_max", label: "機体HP 最大" },
  { id: "ballistic_res", label: "対実弾補正 最大" },
  { id: "beam_res", label: "対ビーム補正 最大" },
  { id: "melee_res", label: "対格闘補正 最大" },
  { id: "bal_beam_res_sum", label: "対実弾＋対ビーム合計 最大" },
  { id: "ballistic_ehp", label: "対実弾 実質HP(EHP) 最大" },
  { id: "beam_ehp", label: "対ビーム 実質HP(EHP) 最大" },
  { id: "melee_ehp", label: "対格闘 実質HP(EHP) 最大" },
  { id: "weighted_ehp", label: "重み付け総合EHP 最大" },
  { id: "reload_reduce", label: "リロード時間 短縮" },
  { id: "oh_reduce", label: "OH復帰時間 短縮" },
  { id: "thruster_max", label: "スラスター 最大" },
];

export default function App() {
  const [tab, setTab] = useState<TabKey>("optimize");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [msList, setMsList] = useState<MsSummary[]>([]);
  const [parts, setParts] = useState<CustomPart[]>([]);
  const [extSkills, setExtSkills] = useState<ExtensionSkill[]>([]);
  const [builds, setBuilds] = useState<SavedBuild[]>([]);
  const [crawlRuns, setCrawlRuns] = useState<CrawlRun[]>([]);

  // MS Filter & selection
  const [msQuery, setMsQuery] = useState("");
  const [msRoleFilter, setMsRoleFilter] = useState("");
  const [msCostFilter, setMsCostFilter] = useState("");
  const [selectedMsId, setSelectedMsId] = useState<number | null>(null);
  const [msDetail, setMsDetail] = useState<MsDetail | null>(null);
  const [selectedLv, setSelectedLv] = useState(1);

  // Enhancements (default all enabled = max enhancement)
  const [selectedEnhIds, setSelectedEnhIds] = useState<number[]>([]);
  const [extSkillId, setExtSkillId] = useState<string>("");

  // Optimization options
  const [objective, setObjective] = useState("ranged_effective");
  const [secondaryObjective, setSecondaryObjective] = useState("none");
  const [tertiaryObjective, setTertiaryObjective] = useState("none");
  const [attrFilter, setAttrFilter] = useState("all");
  const [wBal, setWBal] = useState(0.4);
  const [wBeam, setWBeam] = useState(0.4);
  const [wMelee, setWMelee] = useState(0.2);
  const [ownedOnly, setOwnedOnly] = useState(true);
  const [excludeDemerit, setExcludeDemerit] = useState(false);
  const [fixedIds, setFixedIds] = useState<number[]>([]);
  const [excludedIds, setExcludedIds] = useState<number[]>([]);
  const [fixedModalOpen, setFixedModalOpen] = useState(false);
  const [manualModalOpen, setManualModalOpen] = useState(false);
  const [isManualEdited, setIsManualEdited] = useState(false);
  const [enabledCondIds, setEnabledCondIds] = useState<number[]>([]);
  const [enemyRes, setEnemyRes] = useState({ ballistic: 0, beam: 0, melee: 0 });

  const [optResult, setOptResult] = useState<OptimizeResult | null>(null);
  const [optError, setOptError] = useState<string | null>(null);
  const [optLoading, setOptLoading] = useState(false);

  // Parts management
  const [partFilter, setPartFilter] = useState<"all" | "needs_review" | "conditional">("all");
  const [partSearch, setPartSearch] = useState("");
  const [editingPartId, setEditingPartId] = useState<number | null>(null);
  const [editEffectsJson, setEditEffectsJson] = useState("[]");

  const refreshCore = async () => {
    const [h, m, p, s] = await Promise.all([
      api.health(),
      api.listMs({}),
      api.listParts(),
      api.listExtensionSkills(),
    ]);
    setHealth(h);
    setMsList(m);
    setParts(p);
    setExtSkills(s);
    if (m.length > 0 && selectedMsId === null) {
      setSelectedMsId(m[0].id);
    }
  };

  useEffect(() => {
    refreshCore().catch(console.error);
  }, []);

  useEffect(() => {
    if (tab === "compare") {
      api.listBuilds().then(setBuilds).catch(console.error);
    } else if (tab === "crawl") {
      api.crawlRuns().then(setCrawlRuns).catch(console.error);
    }
  }, [tab]);

  useEffect(() => {
    if (selectedMsId === null) {
      setMsDetail(null);
      setFixedIds([]);
      setExcludedIds([]);
      setOptResult(null);
      setIsManualEdited(false);
      return;
    }
    let cancelled = false;
    setFixedIds([]);
    setExcludedIds([]);
    setOptResult(null);
    setIsManualEdited(false);
    api
      .getMs(selectedMsId)
      .then((d) => {
        if (cancelled) return;
        setMsDetail(d);
        const lv1 = d.levels[0]?.level ?? 1;
        setSelectedLv(lv1);
        setSelectedEnhIds(d.enhancements.filter((e) => e.ms_level === lv1).map((e) => e.id));
      })
      .catch(console.error);
    return () => {
      cancelled = true;
    };
  }, [selectedMsId]);

  const enhForLv = useMemo(
    () => (msDetail ? msDetail.enhancements.filter((e) => e.ms_level === selectedLv) : []),
    [msDetail, selectedLv]
  );

  const onChangeLv = (lv: number) => {
    setSelectedLv(lv);
    if (msDetail) {
      setSelectedEnhIds(msDetail.enhancements.filter((e) => e.ms_level === lv).map((e) => e.id));
    }
  };

  const filteredMs = useMemo(() => {
    return msList.filter((m) => {
      if (msRoleFilter && m.role !== msRoleFilter) return false;
      if (msCostFilter) {
        const c = Number(msCostFilter);
        if (m.min_cost !== c && m.max_cost !== c) return false;
      }
      if (msQuery && !m.name.toLowerCase().includes(msQuery.toLowerCase())) return false;
      return true;
    });
  }, [msList, msQuery, msRoleFilter, msCostFilter]);

  useEffect(() => {
    if (msList.length === 0) return;
    if (filteredMs.length === 0) {
      if (selectedMsId !== null) setSelectedMsId(null);
      return;
    }
    if (!filteredMs.some((m) => m.id === selectedMsId)) {
      setSelectedMsId(filteredMs[0].id);
    }
  }, [msList.length, filteredMs, selectedMsId]);

  const conditionalParts = useMemo(() => parts.filter((p) => p.is_conditional === 1), [parts]);
  const demeritParts = useMemo(
    () => parts.filter((p) => p.effects.some((e) => e.base_value < 0)),
    [parts]
  );

  const currentSlotCap = useMemo(() => {
    const lvRow = msDetail?.levels.find((l) => l.level === selectedLv);
    let short = lvRow?.slot_short ?? 0;
    let mid = lvRow?.slot_mid ?? 0;
    let long = lvRow?.slot_long ?? 0;
    for (const e of enhForLv) {
      if (!selectedEnhIds.includes(e.id)) continue;
      if (e.effect_type === "slot_all_add") {
        const add = Math.round(e.effect_value || 0);
        short += add;
        mid += add;
        long += add;
      }
    }
    return { short, mid, long };
  }, [msDetail, selectedLv, enhForLv, selectedEnhIds]);

  const toggleFixedPart = (partId: number) => {
    setFixedIds((prev) =>
      prev.includes(partId) ? prev.filter((id) => id !== partId) : [...prev, partId]
    );
  };

  const partById = useMemo(() => new Map(parts.map((p) => [p.id, p])), [parts]);

  const runOptimize = async (override?: { fixedIds?: number[]; excludedIds?: number[] }) => {
    if (!selectedMsId) return;
    const useFixed = override?.fixedIds ?? fixedIds;
    const useExcluded = override?.excludedIds ?? excludedIds;
    setOptError(null);
    setOptLoading(true);
    try {
      const res = await api.optimize({
        ms_id: selectedMsId,
        ms_level: selectedLv,
        objective,
        secondary_objective: secondaryObjective === "none" ? null : secondaryObjective,
        tertiary_objective: tertiaryObjective === "none" ? null : tertiaryObjective,
        attack_attr_filter: attrFilter,
        ehp_weights: [wBal, wBeam, wMelee],
        use_max_enhancement: false,
        selected_enhancement_ids: selectedEnhIds,
        extension_skill_id: extSkillId ? Number(extSkillId) : null,
        fixed_part_ids: useFixed,
        excluded_part_ids: useExcluded,
        exclude_demerit_parts: excludeDemerit,
        owned_only: ownedOnly,
        enabled_conditional_part_ids: enabledCondIds,
        enemy_res: enemyRes,
        timeout_sec: 3.5,
      });
      setOptResult(res);
      setIsManualEdited(false);
    } catch (err) {
      setOptError(err instanceof Error ? err.message : String(err));
    } finally {
      setOptLoading(false);
    }
  };

  const reEvaluateParts = async (nextPartIds: number[], nextFixedIds?: number[]) => {
    if (!selectedMsId) return;
    setOptError(null);
    try {
      const res = await api.evaluate({
        ms_id: selectedMsId,
        ms_level: selectedLv,
        part_ids: nextPartIds,
        fixed_part_ids: nextFixedIds ?? fixedIds,
        ehp_weights: [wBal, wBeam, wMelee],
        use_max_enhancement: false,
        selected_enhancement_ids: selectedEnhIds,
        extension_skill_id: extSkillId ? Number(extSkillId) : null,
        enemy_res: enemyRes,
      });
      setOptResult(res);
      setIsManualEdited(true);
    } catch (err) {
      setOptError(err instanceof Error ? err.message : String(err));
    }
  };

  const handleExcludeAndReopt = (partId: number) => {
    const nextFixed = fixedIds.filter((id) => id !== partId);
    const nextExcluded = excludedIds.includes(partId) ? excludedIds : [...excludedIds, partId];
    setFixedIds(nextFixed);
    setExcludedIds(nextExcluded);
    void runOptimize({ fixedIds: nextFixed, excludedIds: nextExcluded });
  };

  const handlePromoteToFixed = (partId: number) => {
    if (fixedIds.includes(partId)) return;
    const nextFixed = [...fixedIds, partId];
    const nextExcluded = excludedIds.filter((id) => id !== partId);
    setFixedIds(nextFixed);
    setExcludedIds(nextExcluded);
    setOptResult((prev) =>
      prev
        ? {
            ...prev,
            selected_parts: prev.selected_parts.map((p) =>
              p.id === partId ? { ...p, is_fixed: true, pick_stage: 0 } : p
            ),
          }
        : prev
    );
  };

  const handleManualRemove = (partId: number) => {
    if (!optResult) return;
    const nextIds = optResult.selected_parts.filter((p) => p.id !== partId).map((p) => p.id);
    void reEvaluateParts(nextIds);
  };

  const handleManualTogglePart = (partId: number) => {
    if (!optResult) return;
    const curIds = optResult.selected_parts.map((p) => p.id);
    const nextIds = curIds.includes(partId)
      ? curIds.filter((id) => id !== partId)
      : [...curIds, partId];
    void reEvaluateParts(nextIds);
  };

  const handleSaveBuild = async () => {
    if (!optResult || !msDetail) return;
    const objLabel = OBJECTIVES.find((o) => o.id === objective)?.label ?? objective;
    const name = window.prompt("保存名を入力", `${msDetail.name} LV${selectedLv} - ${objLabel}`);
    if (!name) return;
    await api.saveBuild({
      name,
      ms_id: msDetail.id,
      ms_level: selectedLv,
      config: { objective, attrFilter, extSkillId, fixedIds, enemyRes },
      result: optResult,
    });
    alert("構成を比較用に保存しました");
  };

  const toggleOwned = async (p: CustomPart) => {
    const updated = await api.patchPart(p.id, { is_owned: p.is_owned !== 1 });
    setParts((prev) => prev.map((x) => (x.id === p.id ? updated : x)));
  };

  const openPartEditor = (p: CustomPart) => {
    setEditingPartId(p.id);
    setEditEffectsJson(JSON.stringify(p.effects, null, 2));
  };

  const savePartEditor = async (p: CustomPart) => {
    try {
      const parsed = JSON.parse(editEffectsJson);
      const updated = await api.patchPart(p.id, {
        effects: parsed,
        review_status: "verified",
      });
      setParts((prev) => prev.map((x) => (x.id === p.id ? updated : x)));
      setEditingPartId(null);
      const h = await api.health();
      setHealth(h);
    } catch (err) {
      alert(`JSONエラーまたは更新失敗: ${err instanceof Error ? err.message : String(err)}`);
    }
  };

  const displayedParts = useMemo(() => {
    return parts.filter((p) => {
      if (partFilter === "needs_review" && p.review_status !== "needs_review") return false;
      if (partFilter === "conditional" && p.is_conditional !== 1) return false;
      if (partSearch && !`${p.name} ${p.raw_description}`.toLowerCase().includes(partSearch.toLowerCase())) {
        return false;
      }
      return true;
    });
  }, [parts, partFilter, partSearch]);

  const diffFmt = (before: number, after: number, suffix = "") => {
    const d = Math.round((after - before) * 10) / 10;
    if (d === 0) return null;
    return <span className="diff">{d > 0 ? `+${d}` : d}{suffix}</span>;
  };

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <h1>バトオペ2 カスタムパーツ最適化</h1>
          <small>
            {health
              ? `MS: ${health.counts.ms}機 / パーツ: ${health.counts.custom_parts}件 / 拡張スキル: ${health.counts.extension_skills}件`
              : "読み込み中..."}
          </small>
        </div>
        <nav className="tabs">
          <button className={`tab ${tab === "optimize" ? "active" : ""}`} onClick={() => setTab("optimize")}>
            最適化
          </button>
          <button className={`tab ${tab === "parts" ? "active" : ""}`} onClick={() => setTab("parts")}>
            パーツ管理
            {health && health.counts.needs_review > 0 ? ` (${health.counts.needs_review})` : ""}
          </button>
          <button className={`tab ${tab === "compare" ? "active" : ""}`} onClick={() => setTab("compare")}>
            構成比較
          </button>
          <button className={`tab ${tab === "crawl" ? "active" : ""}`} onClick={() => setTab("crawl")}>
            データ更新
          </button>
        </nav>
      </header>

      {health && health.counts.needs_review > 0 && (
        <div className="banner-warn">
          <span>新規／説明文が変更された要確認パーツが {health.counts.needs_review} 件あります（最適化からデフォルト除外中）。</span>
          <button
            className="btn"
            onClick={() => {
              setTab("parts");
              setPartFilter("needs_review");
            }}
          >
            確認する
          </button>
        </div>
      )}

      <main className="main">
        {tab === "optimize" && (
          <div className="grid-2">
            <div>
              <section className="card">
                <h2>1. 機体・強化・拡張スキル</h2>
                <div className="row">
                  <label className="field">
                    兵科
                    <select value={msRoleFilter} onChange={(e) => setMsRoleFilter(e.target.value)}>
                      <option value="">すべて</option>
                      <option value="raid">強襲</option>
                      <option value="general">汎用</option>
                      <option value="support">支援</option>
                    </select>
                  </label>
                  <label className="field">
                    コスト
                    <input
                      type="number"
                      step="50"
                      placeholder="例: 500"
                      value={msCostFilter}
                      onChange={(e) => setMsCostFilter(e.target.value)}
                    />
                  </label>
                </div>
                <label className="field">
                  機体名検索
                  <input
                    placeholder="機体名で絞り込み..."
                    value={msQuery}
                    onChange={(e) => setMsQuery(e.target.value)}
                  />
                </label>
                <label className="field">
                  対象MS（{filteredMs.length}機）
                  <select
                    value={selectedMsId ?? ""}
                    disabled={filteredMs.length === 0}
                    onChange={(e) => setSelectedMsId(e.target.value ? Number(e.target.value) : null)}
                  >
                    {filteredMs.length === 0 ? (
                      <option value="">該当するMSなし</option>
                    ) : (
                      filteredMs.map((m) => (
                        <option key={m.id} value={m.id}>
                          [{ROLE_LABEL[m.role]}] {m.name} ({m.min_cost ?? "?"}〜)
                        </option>
                      ))
                    )}
                  </select>
                </label>

                {msDetail && (
                  <>
                    <label className="field">
                      機体LV
                      <select value={selectedLv} onChange={(e) => onChangeLv(Number(e.target.value))}>
                        {msDetail.levels.map((l) => (
                          <option key={l.level} value={l.level}>
                            LV{l.level} (Cost {l.cost} / HP {l.hp} / 近{l.slot_short} 中{l.slot_mid} 遠{l.slot_long})
                          </option>
                        ))}
                      </select>
                    </label>

                    <div className="row" style={{ marginBottom: 6 }}>
                      <span className="muted" style={{ fontSize: 12 }}>
                        強化リスト（{selectedEnhIds.length}/{enhForLv.length}）
                      </span>
                      <button
                        className="btn"
                        style={{ flex: "0 0 auto" }}
                        onClick={() => setSelectedEnhIds(enhForLv.map((e) => e.id))}
                      >
                        全ON
                      </button>
                      <button
                        className="btn"
                        style={{ flex: "0 0 auto" }}
                        onClick={() => setSelectedEnhIds([])}
                      >
                        全OFF
                      </button>
                    </div>
                    <div className="enh-list">
                      {enhForLv.map((e) => (
                        <label key={e.id} className="checkbox-row">
                          <input
                            type="checkbox"
                            checked={selectedEnhIds.includes(e.id)}
                            onChange={(ev) => {
                              setSelectedEnhIds((prev) =>
                                ev.target.checked ? [...prev, e.id] : prev.filter((id) => id !== e.id)
                              );
                            }}
                          />
                          <span>
                            {e.enhance_name} LV{e.enhance_level}
                            <span className="muted"> — {e.raw_effect.slice(0, 36)}</span>
                          </span>
                        </label>
                      ))}
                    </div>
                  </>
                )}

                <label className="field" style={{ marginTop: 10 }}>
                  拡張スキル
                  <select value={extSkillId} onChange={(e) => setExtSkillId(e.target.value)}>
                    <option value="">なし</option>
                    {extSkills.map((s) => (
                      <option key={s.id} value={s.id}>
                        [{s.category}] {s.name} LV{s.skill_level}
                      </option>
                    ))}
                  </select>
                </label>
              </section>

              <section className="card">
                <h2>2. 最適化条件</h2>
                <label className="field">
                  最適化モード（第1優先）
                  <select value={objective} onChange={(e) => setObjective(e.target.value)}>
                    {OBJECTIVES.map((o) => (
                      <option key={o.id} value={o.id}>{o.label}</option>
                    ))}
                  </select>
                </label>

                <div className="row">
                  <label className="field">
                    第2優先（余り枠）
                    <select value={secondaryObjective} onChange={(e) => setSecondaryObjective(e.target.value)}>
                      <option value="none">なし</option>
                      {OBJECTIVES.map((o) => (
                        <option key={o.id} value={o.id}>{o.label}</option>
                      ))}
                    </select>
                  </label>
                  <label className="field">
                    第3優先（さらに余り）
                    <select value={tertiaryObjective} onChange={(e) => setTertiaryObjective(e.target.value)}>
                      <option value="none">なし</option>
                      {OBJECTIVES.map((o) => (
                        <option key={o.id} value={o.id}>{o.label}</option>
                      ))}
                    </select>
                  </label>
                </div>

                {objective === "ranged_effective" && (
                  <label className="field">
                    射撃属性フィルタ
                    <select value={attrFilter} onChange={(e) => setAttrFilter(e.target.value)}>
                      <option value="all">全射撃（汎用）</option>
                      <option value="ballistic">実弾限定</option>
                      <option value="beam">ビーム限定</option>
                    </select>
                  </label>
                )}

                {objective === "weighted_ehp" && (
                  <div className="row">
                    <label className="field">
                      実弾比率
                      <input type="number" step="0.1" min="0" value={wBal} onChange={(e) => setWBal(Number(e.target.value))} />
                    </label>
                    <label className="field">
                      ビーム比率
                      <input type="number" step="0.1" min="0" value={wBeam} onChange={(e) => setWBeam(Number(e.target.value))} />
                    </label>
                    <label className="field">
                      格闘比率
                      <input type="number" step="0.1" min="0" value={wMelee} onChange={(e) => setWMelee(Number(e.target.value))} />
                    </label>
                  </div>
                )}

                <h3>仮想敵耐性（兵装ダメージ試算用 / デフォルト0）</h3>
                <div className="row">
                  <label className="field">
                    耐実弾
                    <input type="number" min="0" max="70" value={enemyRes.ballistic} onChange={(e) => setEnemyRes({ ...enemyRes, ballistic: Number(e.target.value) })} />
                  </label>
                  <label className="field">
                    耐ビーム
                    <input type="number" min="0" max="70" value={enemyRes.beam} onChange={(e) => setEnemyRes({ ...enemyRes, beam: Number(e.target.value) })} />
                  </label>
                  <label className="field">
                    耐格闘
                    <input type="number" min="0" max="70" value={enemyRes.melee} onChange={(e) => setEnemyRes({ ...enemyRes, melee: Number(e.target.value) })} />
                  </label>
                </div>

                <label className="checkbox-row">
                  <input type="checkbox" checked={ownedOnly} onChange={(e) => setOwnedOnly(e.target.checked)} />
                  所持パーツのみ候補にする
                </label>
                <label className="checkbox-row">
                  <input
                    type="checkbox"
                    checked={excludeDemerit}
                    onChange={(e) => setExcludeDemerit(e.target.checked)}
                  />
                  デメリット付きパーツを除外（{demeritParts.length}件）
                </label>
                {demeritParts.length > 0 && (
                  <div className="muted" style={{ fontSize: 11, margin: "-2px 0 8px 20px" }}>
                    対象: {demeritParts.map((p) => `${p.name} LV${p.part_level}`).join(" / ")}
                  </div>
                )}

                <h3>固定パーツ（先に装備して残りを最適化）</h3>
                <button
                  className="btn"
                  style={{ width: "100%" }}
                  disabled={!msDetail || msDetail.id !== selectedMsId}
                  onClick={() => setFixedModalOpen(true)}
                >
                  ＋ 固定パーツを選択（{fixedIds.length} / 8枠）
                </button>
                <div className="chips">
                  {fixedIds.map((id) => {
                    const p = partById.get(id);
                    return (
                      <span key={id} className="chip">
                        {p ? `${p.name} LV${p.part_level}` : id}
                        <button onClick={() => setFixedIds((prev) => prev.filter((x) => x !== id))}>×</button>
                      </span>
                    );
                  })}
                </div>

                {excludedIds.length > 0 && (
                  <>
                    <div className="row" style={{ marginTop: 10, marginBottom: 2 }}>
                      <h3 style={{ margin: 0 }}>除外パーツ（{excludedIds.length}件）</h3>
                      <button
                        className="btn danger"
                        style={{ flex: "0 0 auto", padding: "2px 8px", fontSize: 11 }}
                        onClick={() => setExcludedIds([])}
                      >
                        全解除
                      </button>
                    </div>
                    <div className="chips">
                      {excludedIds.map((id) => {
                        const p = partById.get(id);
                        return (
                          <span key={id} className="chip chip-excluded">
                            {p ? `${p.name} LV${p.part_level}` : id}
                            <button onClick={() => setExcludedIds((prev) => prev.filter((x) => x !== id))}>×</button>
                          </span>
                        );
                      })}
                    </div>
                  </>
                )}

                {conditionalParts.length > 0 && (
                  <>
                    <h3>条件付きパーツ（デフォルト除外・必要時のみON）</h3>
                    <div className="enh-list">
                      {conditionalParts.map((p) => (
                        <label key={p.id} className="checkbox-row">
                          <input
                            type="checkbox"
                            checked={enabledCondIds.includes(p.id)}
                            onChange={(ev) =>
                              setEnabledCondIds((prev) =>
                                ev.target.checked ? [...prev, p.id] : prev.filter((x) => x !== p.id)
                              )
                            }
                          />
                          <span>{p.name} LV{p.part_level}</span>
                        </label>
                      ))}
                    </div>
                  </>
                )}

                <div style={{ marginTop: 14 }}>
                  <button className="btn primary" disabled={optLoading || !selectedMsId} onClick={() => void runOptimize()}>
                    {optLoading ? "最適化計算中..." : "最適化を実行"}
                  </button>
                </div>
              </section>
            </div>

            <div>
              {optError && <div className="error-box">{optError}</div>}

              {!optResult ? (
                <section className="card">
                  <h2>結果パネル</h2>
                  <p className="muted">左の条件を指定して「最適化を実行」をクリックしてください。</p>
                </section>
              ) : (
                <>
                  <section className="card">
                    <div className="row" style={{ justifyContent: "space-between", marginBottom: 8 }}>
                      <h2 style={{ margin: 0 }}>
                        採用パーツ（{optResult.part_count} / 8枠）
                        {isManualEdited ? (
                          <span className="badge fixed" style={{ marginLeft: 8 }}>手動編集中</span>
                        ) : (
                          <span className={`badge ${optResult.is_optimal ? "good" : "warn"}`} style={{ marginLeft: 8 }}>
                            {optResult.is_optimal ? "厳密最適" : "暫定最良"}
                          </span>
                        )}
                      </h2>
                      <div style={{ flex: "0 0 auto", display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
                        <span className="muted" style={{ fontSize: 12 }}>
                          {optResult.elapsed_ms}ms / 残スロ 近{optResult.slots_remaining.short} 中{optResult.slots_remaining.mid} 遠{optResult.slots_remaining.long}
                        </span>
                        <button className="btn" onClick={() => setManualModalOpen(true)}>＋ 手動でパーツを追加</button>
                        <button className="btn" onClick={handleSaveBuild}>比較用に保存</button>
                      </div>
                    </div>

                    <div className="table-wrap">
                      <table>
                        <thead>
                          <tr>
                            <th>区分</th>
                            <th>パーツ名</th>
                            <th>分類</th>
                            <th>消費スロ (近/中/遠)</th>
                            <th>説明</th>
                            <th style={{ width: 175 }}>操作</th>
                          </tr>
                        </thead>
                        <tbody>
                          {optResult.selected_parts.map((p) => (
                            <tr key={p.id}>
                              <td>
                                {p.is_fixed ? (
                                  <span className="badge fixed">固定</span>
                                ) : p.pick_stage === 2 ? (
                                  <span className="badge stage2">第2</span>
                                ) : p.pick_stage === 3 ? (
                                  <span className="badge stage3">第3</span>
                                ) : (
                                  <span className="badge good">第1</span>
                                )}
                              </td>
                              <td><strong>{p.name}</strong> LV{p.part_level}</td>
                              <td>{CAT_LABEL[p.category] ?? p.category}</td>
                              <td>{p.slot_short} / {p.slot_mid} / {p.slot_long}</td>
                              <td className="notes-cell">{p.raw_description}</td>
                              <td>
                                <div className="action-btns">
                                  {!p.is_fixed && (
                                    <button
                                      className="btn btn-sm"
                                      title="このパーツを固定パーツに追加"
                                      onClick={() => handlePromoteToFixed(p.id)}
                                    >
                                      固定
                                    </button>
                                  )}
                                  <button
                                    className="btn btn-sm"
                                    title="再計算せずこの構成から外す"
                                    onClick={() => handleManualRemove(p.id)}
                                  >
                                    外す
                                  </button>
                                  <button
                                    className="btn btn-sm danger"
                                    title="除外リストに追加して再最適化"
                                    onClick={() => handleExcludeAndReopt(p.id)}
                                  >
                                    除外再計算
                                  </button>
                                </div>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </section>

                  <section className="card">
                    <h2>ステータス &amp; 実質HP（Before → After）</h2>
                    <div className="stats-grid">
                      <div className="stat-box">
                        <div className="lbl">機体HP</div>
                        <div className="val">{optResult.after.hp.toLocaleString()}{diffFmt(optResult.before.hp, optResult.after.hp)}</div>
                      </div>
                      <div className="stat-box">
                        <div className="lbl">射撃補正 (上限{optResult.after.ranged_cap})</div>
                        <div className="val">{optResult.after.ranged_mod}{diffFmt(optResult.before.ranged_mod, optResult.after.ranged_mod)}</div>
                      </div>
                      <div className="stat-box">
                        <div className="lbl">格闘補正 (上限{optResult.after.melee_cap})</div>
                        <div className="val">{optResult.after.melee_mod}{diffFmt(optResult.before.melee_mod, optResult.after.melee_mod)}</div>
                      </div>
                      <div className="stat-box">
                        <div className="lbl">射撃与ダメ倍率 (OT込)</div>
                        <div className="val">×{optResult.after.effective_ranged_mult}{optResult.after.dmg_mult_ranged_pct > 0 ? <span className="diff">+{optResult.after.dmg_mult_ranged_pct}%</span> : null}</div>
                      </div>
                      <div className="stat-box">
                        <div className="lbl">耐実弾 (上限{optResult.after.ballistic_cap})</div>
                        <div className="val">{optResult.after.ballistic_res}{diffFmt(optResult.before.ballistic_res, optResult.after.ballistic_res)}</div>
                      </div>
                      <div className="stat-box">
                        <div className="lbl">耐ビーム (上限{optResult.after.beam_cap})</div>
                        <div className="val">{optResult.after.beam_res}{diffFmt(optResult.before.beam_res, optResult.after.beam_res)}</div>
                      </div>
                      <div className="stat-box">
                        <div className="lbl">耐格闘 (上限{optResult.after.melee_res_cap})</div>
                        <div className="val">{optResult.after.melee_res}{diffFmt(optResult.before.melee_res, optResult.after.melee_res)}</div>
                      </div>
                      <div className="stat-box">
                        <div className="lbl">対実弾 EHP</div>
                        <div className="val">{Math.round(optResult.after.ehp_ballistic).toLocaleString()}{diffFmt(Math.round(optResult.before.ehp_ballistic), Math.round(optResult.after.ehp_ballistic))}</div>
                      </div>
                      <div className="stat-box">
                        <div className="lbl">対ビーム EHP</div>
                        <div className="val">{Math.round(optResult.after.ehp_beam).toLocaleString()}{diffFmt(Math.round(optResult.before.ehp_beam), Math.round(optResult.after.ehp_beam))}</div>
                      </div>
                      <div className="stat-box">
                        <div className="lbl">対格闘 EHP</div>
                        <div className="val">{Math.round(optResult.after.ehp_melee).toLocaleString()}{diffFmt(Math.round(optResult.before.ehp_melee), Math.round(optResult.after.ehp_melee))}</div>
                      </div>
                      <div className="stat-box">
                        <div className="lbl">重み付け総合 EHP</div>
                        <div className="val">{Math.round(optResult.after.ehp_weighted).toLocaleString()}{diffFmt(Math.round(optResult.before.ehp_weighted), Math.round(optResult.after.ehp_weighted))}</div>
                      </div>
                    </div>
                  </section>

                  <section className="card">
                    <h2>兵装別ダメージ &amp; 参考DPS（ベース威力・説明文併記）</h2>
                    <div className="table-wrap">
                      <table>
                        <thead>
                          <tr>
                            <th>枠</th>
                            <th>兵装名</th>
                            <th>属性</th>
                            <th>ベース威力</th>
                            <th>実ダメ (前→後)</th>
                            <th>参考DPS</th>
                            <th>備考／説明原文</th>
                          </tr>
                        </thead>
                        <tbody>
                          {optResult.weapons.map((w) => (
                            <tr key={`${w.slot_type}-${w.id}`}>
                              <td>{w.slot_type === "main" ? "主" : "副"}</td>
                              <td><strong>{w.weapon_name}</strong> LV{w.weapon_level}</td>
                              <td>{w.damage_attr}</td>
                              <td>
                                {w.power}
                                {w.power_charge ? ` / フル${w.power_charge}` : ""}
                              </td>
                              <td>
                                {w.damage_before} → <strong>{w.damage_after}</strong>
                                {w.damage_charge_after ? ` (フル${w.damage_charge_after})` : ""}
                              </td>
                              <td>{w.dps_after !== null ? `${Math.round(w.dps_after)}` : "-"}</td>
                              <td className="notes-cell">{w.raw_notes || "-"}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </section>
                </>
              )}
            </div>
          </div>
        )}

        {tab === "parts" && (
          <section className="card">
            <div className="row" style={{ marginBottom: 10 }}>
              <select value={partFilter} onChange={(e) => setPartFilter(e.target.value as "all" | "needs_review" | "conditional")} style={{ flex: "0 0 190px" }}>
                <option value="all">すべて ({parts.length})</option>
                <option value="needs_review">要確認のみ ({parts.filter((p) => p.review_status === "needs_review").length})</option>
                <option value="conditional">条件付きのみ ({conditionalParts.length})</option>
              </select>
              <input
                placeholder="パーツ名・説明文で検索..."
                value={partSearch}
                onChange={(e) => setPartSearch(e.target.value)}
              />
            </div>

            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>所持</th>
                    <th>状態</th>
                    <th>パーツ名</th>
                    <th>スロ (近/中/遠)</th>
                    <th>説明原文 / 前回差分</th>
                    <th>操作</th>
                  </tr>
                </thead>
                <tbody>
                  {displayedParts.map((p) => (
                    <React.Fragment key={p.id}>
                      <tr>
                        <td>
                          <input type="checkbox" checked={p.is_owned === 1} onChange={() => toggleOwned(p)} style={{ width: "auto" }} />
                        </td>
                        <td>
                          <span className={`badge ${p.review_status === "needs_review" ? "warn" : "good"}`}>
                            {p.review_status}
                          </span>
                        </td>
                        <td>
                          <strong>{p.name}</strong> LV{p.part_level}
                          <div className="muted" style={{ fontSize: 11 }}>{CAT_LABEL[p.category]}</div>
                        </td>
                        <td>{p.slot_short} / {p.slot_mid} / {p.slot_long}</td>
                        <td className="notes-cell">
                          {p.raw_description}
                          {p.previous_description && (
                            <div style={{ color: "var(--warn)", marginTop: 4 }}>
                              [変更前] {p.previous_description}
                            </div>
                          )}
                        </td>
                        <td>
                          <button className="btn" onClick={() => openPartEditor(p)}>編集/確定</button>
                        </td>
                      </tr>
                      {editingPartId === p.id && (
                        <tr>
                          <td colSpan={6}>
                            <textarea
                              rows={6}
                              value={editEffectsJson}
                              onChange={(e) => setEditEffectsJson(e.target.value)}
                              style={{ width: "100%", fontFamily: "monospace" }}
                            />
                            <div className="row" style={{ marginTop: 6, justifyContent: "flex-end" }}>
                              <button className="btn" style={{ flex: "0 0 auto" }} onClick={() => setEditingPartId(null)}>キャンセル</button>
                              <button className="btn primary" style={{ flex: "0 0 auto", width: "auto" }} onClick={() => savePartEditor(p)}>この内容で確定</button>
                            </div>
                          </td>
                        </tr>
                      )}
                    </React.Fragment>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        )}

        {tab === "compare" && (
          <section className="card">
            <h2>保存済み構成の比較</h2>
            {builds.length === 0 ? (
              <p className="muted">保存された構成はありません。最適化結果の「比較用に保存」から追加してください。</p>
            ) : (
              <div className="compare-grid">
                {builds.map((b) => (
                  <div key={b.id} className="stat-box">
                    <div className="row" style={{ justifyContent: "space-between", marginBottom: 6 }}>
                      <strong>{b.name}</strong>
                      <button
                        className="btn danger"
                        style={{ flex: "0 0 auto", padding: "2px 7px" }}
                        onClick={async () => {
                          await api.deleteBuild(b.id);
                          setBuilds((prev) => prev.filter((x) => x.id !== b.id));
                        }}
                      >
                        削除
                      </button>
                    </div>
                    <div className="muted" style={{ fontSize: 12, marginBottom: 6 }}>
                      {b.ms_name} LV{b.ms_level} / 目的: {String(b.config.objective ?? "")}
                    </div>
                    <div style={{ fontSize: 12 }}>
                      HP: <strong>{b.result.after?.hp?.toLocaleString()}</strong> / 射撃倍率: <strong>×{b.result.after?.effective_ranged_mult}</strong><br />
                      耐実弾/ビ/格: {b.result.after?.ballistic_res} / {b.result.after?.beam_res} / {b.result.after?.melee_res}<br />
                      総合EHP: <strong>{b.result.after?.ehp_weighted ? Math.round(b.result.after.ehp_weighted).toLocaleString() : "-"}</strong>
                    </div>
                    <div className="chips">
                      {(b.result.selected_parts ?? []).map((p) => (
                        <span key={p.id} className="chip">{p.name} LV{p.part_level}</span>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>
        )}

        {tab === "crawl" && (
          <section className="card">
            <h2>データ更新（atwikiクロール）</h2>
            <div className="row" style={{ marginBottom: 14, maxWidth: 520 }}>
              <button
                className="btn"
                onClick={async () => {
                  await api.crawlRefs(true);
                  alert("参照データ（パーツ・拡張スキル・強化詳細）の更新を開始しました");
                  setTimeout(() => {
                    api.crawlRuns().then(setCrawlRuns).catch(console.error);
                    refreshCore().catch(console.error);
                  }, 2500);
                }}
              >
                参照データを更新
              </button>
              <button
                className="btn"
                onClick={async () => {
                  await api.crawlMs(false);
                  alert("MSデータの更新を開始しました（未キャッシュ機体を順次取得します）");
                  setTimeout(() => api.crawlRuns().then(setCrawlRuns).catch(console.error), 2000);
                }}
              >
                全MSを更新（差分キャッシュ）
              </button>
              <button className="btn" onClick={() => api.crawlRuns().then(setCrawlRuns)}>
                履歴再読込
              </button>
            </div>

            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>対象</th>
                    <th>状態</th>
                    <th>処理件数</th>
                    <th>新規パーツ</th>
                    <th>変更検知</th>
                    <th>エラー</th>
                    <th>開始時刻</th>
                  </tr>
                </thead>
                <tbody>
                  {crawlRuns.map((r) => (
                    <tr key={r.id}>
                      <td>{r.id}</td>
                      <td>{r.target_type}</td>
                      <td><span className={`badge ${r.status === "success" ? "good" : "warn"}`}>{r.status}</span></td>
                      <td>{r.processed_count}</td>
                      <td>{r.inserted_parts}</td>
                      <td>{r.changed_parts}</td>
                      <td>{r.error_count}</td>
                      <td className="muted">{r.started_at}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        )}
      </main>

      {msDetail && (
        <FixedPartPickerModal
          open={fixedModalOpen}
          onClose={() => setFixedModalOpen(false)}
          parts={parts}
          fixedIds={fixedIds}
          onToggleFixed={toggleFixedPart}
          onClearFixed={() => setFixedIds([])}
          msName={`${msDetail.name} LV${selectedLv}`}
          msRole={msDetail.role}
          slotCap={currentSlotCap}
          ownedOnly={ownedOnly}
        />
      )}

      {msDetail && optResult && (
        <FixedPartPickerModal
          open={manualModalOpen}
          onClose={() => setManualModalOpen(false)}
          parts={parts}
          fixedIds={optResult.selected_parts.map((p) => p.id)}
          onToggleFixed={handleManualTogglePart}
          onClearFixed={() => void reEvaluateParts([])}
          msName={`${msDetail.name} LV${selectedLv}`}
          msRole={msDetail.role}
          slotCap={currentSlotCap}
          ownedOnly={ownedOnly}
          title="構成を手動編集"
          selectLabel="追加"
          selectedLabel="装備中"
        />
      )}
    </div>
  );
}
