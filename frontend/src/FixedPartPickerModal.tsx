import { useEffect, useMemo, useState } from "react";
import type { CustomPart, Role } from "./types";

const CAT_TABS: { key: "all" | CustomPart["category"]; label: string }[] = [
  { key: "all", label: "すべて" },
  { key: "attack", label: "攻撃" },
  { key: "defense", label: "防御" },
  { key: "mobility", label: "移動" },
  { key: "assist", label: "補助" },
  { key: "special", label: "特殊" },
];

const CAT_LABEL: Record<string, string> = {
  attack: "攻撃",
  defense: "防御",
  mobility: "移動",
  assist: "補助",
  special: "特殊",
};

interface Props {
  open: boolean;
  onClose: () => void;
  parts: CustomPart[];
  fixedIds: number[];
  onToggleFixed: (partId: number) => void;
  onClearFixed: () => void;
  msName: string;
  msRole: Role;
  slotCap: { short: number; mid: number; long: number };
  ownedOnly: boolean;
  title?: string;
  selectLabel?: string;
  selectedLabel?: string;
}

const MAX_PARTS = 8;

export default function FixedPartPickerModal({
  open,
  onClose,
  parts,
  fixedIds,
  onToggleFixed,
  onClearFixed,
  msName,
  msRole,
  slotCap,
  ownedOnly,
  title = "固定パーツを選択",
  selectLabel = "固定",
  selectedLabel = "固定中",
}: Props) {
  const [catTab, setCatTab] = useState<"all" | CustomPart["category"]>("all");
  const [query, setQuery] = useState("");
  const [equippableOnly, setEquippableOnly] = useState(true);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  const fixedSet = useMemo(() => new Set(fixedIds), [fixedIds]);
  const fixedParts = useMemo(
    () => parts.filter((p) => fixedSet.has(p.id)),
    [parts, fixedSet]
  );

  const slotsUsed = useMemo(
    () =>
      fixedParts.reduce(
        (acc, p) => ({
          short: acc.short + p.slot_short,
          mid: acc.mid + p.slot_mid,
          long: acc.long + p.slot_long,
        }),
        { short: 0, mid: 0, long: 0 }
      ),
    [fixedParts]
  );

  const slotsRem = {
    short: slotCap.short - slotsUsed.short,
    mid: slotCap.mid - slotsUsed.mid,
    long: slotCap.long - slotsUsed.long,
  };

  const usedGroups = useMemo(() => {
    const s = new Set<string>();
    for (const p of fixedParts) {
      for (const g of p.exclusive_groups) s.add(g);
    }
    return s;
  }, [fixedParts]);

  const usedNoMultiNames = useMemo(() => {
    const s = new Set<string>();
    for (const p of fixedParts) {
      if (p.no_same_name_multi_lv === 1) s.add(p.name);
    }
    return s;
  }, [fixedParts]);

  const getDisableReasons = (p: CustomPart): string[] => {
    if (fixedSet.has(p.id)) return [];
    const reasons: string[] = [];
    if (p.review_status !== "verified" && p.review_status !== "auto_verified") {
      reasons.push("要確認");
    }
    if (ownedOnly && p.is_owned !== 1) {
      reasons.push("未所持");
    }
    if (p.required_role && p.required_role !== msRole) {
      reasons.push("兵科制限");
    }
    if (fixedParts.length >= MAX_PARTS) {
      reasons.push("枠上限");
    }
    if (
      p.slot_short > slotsRem.short ||
      p.slot_mid > slotsRem.mid ||
      p.slot_long > slotsRem.long
    ) {
      reasons.push("スロ不足");
    }
    if (p.no_same_name_multi_lv === 1 && usedNoMultiNames.has(p.name)) {
      reasons.push("同名重複");
    }
    if (p.exclusive_groups.some((g) => usedGroups.has(g))) {
      reasons.push("排他競合");
    }
    return reasons;
  };

  const evaluated = useMemo(
    () =>
      parts.map((p) => {
        const isSelected = fixedSet.has(p.id);
        const reasons = getDisableReasons(p);
        return { part: p, isSelected, reasons, equippable: isSelected || reasons.length === 0 };
      }),
    [parts, fixedSet, fixedParts.length, slotsRem.short, slotsRem.mid, slotsRem.long, ownedOnly, msRole, usedGroups, usedNoMultiNames]
  );

  const tabCounts = useMemo(() => {
    const counts: Record<string, number> = { all: 0 };
    for (const item of evaluated) {
      if (equippableOnly && !item.equippable) continue;
      counts.all += 1;
      counts[item.part.category] = (counts[item.part.category] ?? 0) + 1;
    }
    return counts;
  }, [evaluated, equippableOnly]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return evaluated.filter(({ part, equippable }) => {
      if (catTab !== "all" && part.category !== catTab) return false;
      if (equippableOnly && !equippable) return false;
      if (q && !`${part.name} LV${part.part_level} ${part.raw_description}`.toLowerCase().includes(q)) {
        return false;
      }
      return true;
    });
  }, [evaluated, catTab, equippableOnly, query]);

  if (!open) return null;

  return (
    <div className="modal-backdrop" onClick={onClose} role="dialog" aria-modal="true">
      <div className="modal-panel" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <div>
            <h2>{title} — {msName}</h2>
            <div className="modal-slot-bar">
              <span>
                枠: <strong>{fixedParts.length} / {MAX_PARTS}</strong>
              </span>
              <span className={slotsRem.short < 0 ? "text-danger" : ""}>
                残スロ 近: <strong>{slotsRem.short}</strong> / {slotCap.short}
              </span>
              <span className={slotsRem.mid < 0 ? "text-danger" : ""}>
                中: <strong>{slotsRem.mid}</strong> / {slotCap.mid}
              </span>
              <span className={slotsRem.long < 0 ? "text-danger" : ""}>
                遠: <strong>{slotsRem.long}</strong> / {slotCap.long}
              </span>
              {fixedParts.length > 0 && (
                <button className="btn danger" style={{ padding: "2px 8px", fontSize: 12 }} onClick={onClearFixed}>
                  すべて解除
                </button>
              )}
            </div>
          </div>
          <button className="btn" onClick={onClose}>閉じる</button>
        </div>

        <div className="modal-controls">
          <div className="tabs">
            {CAT_TABS.map((t) => (
              <button
                key={t.key}
                className={`tab ${catTab === t.key ? "active" : ""}`}
                onClick={() => setCatTab(t.key)}
              >
                {t.label} ({tabCounts[t.key] ?? 0})
              </button>
            ))}
          </div>
          <div className="row" style={{ marginTop: 8 }}>
            <input
              placeholder="パーツ名・説明文で絞り込み..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
            <label className="checkbox-row" style={{ flex: "0 0 auto", marginBottom: 0 }}>
              <input
                type="checkbox"
                checked={equippableOnly}
                onChange={(e) => setEquippableOnly(e.target.checked)}
              />
              装備可能のみ表示
            </label>
          </div>
        </div>

        <div className="modal-body table-wrap">
          <table>
            <thead>
              <tr>
                <th style={{ width: 92 }}>選択</th>
                <th>パーツ名</th>
                <th>分類</th>
                <th>スロ (近/中/遠)</th>
                <th>説明</th>
              </tr>
            </thead>
            <tbody>
              {filtered.length === 0 ? (
                <tr>
                  <td colSpan={5} className="muted" style={{ textAlign: "center", padding: 24 }}>
                    該当するパーツがありません
                  </td>
                </tr>
              ) : (
                filtered.map(({ part: p, isSelected, reasons, equippable }) => (
                  <tr
                    key={p.id}
                    className={`${isSelected ? "row-selected" : ""} ${!equippable ? "row-disabled" : ""}`}
                  >
                    <td>
                      <button
                        className={`btn ${isSelected ? "btn-fixed-active" : ""}`}
                        style={{ padding: "4px 10px", width: "100%" }}
                        disabled={!equippable}
                        onClick={() => onToggleFixed(p.id)}
                      >
                        {isSelected ? selectedLabel : selectLabel}
                      </button>
                    </td>
                    <td>
                      <strong>{p.name}</strong> LV{p.part_level}
                      {p.is_conditional === 1 && (
                        <span className="badge warn" style={{ marginLeft: 6 }}>条件付</span>
                      )}
                      {reasons.length > 0 && (
                        <div className="chips" style={{ marginTop: 4 }}>
                          {reasons.map((r) => (
                            <span key={r} className="badge bad">{r}</span>
                          ))}
                        </div>
                      )}
                    </td>
                    <td>{CAT_LABEL[p.category] ?? p.category}</td>
                    <td style={{ whiteSpace: "nowrap" }}>
                      {p.slot_short} / {p.slot_mid} / {p.slot_long}
                    </td>
                    <td className="notes-cell">{p.raw_description}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        <div className="modal-footer">
          <div className="chips" style={{ flex: 1 }}>
            {fixedParts.length === 0 ? (
              <span className="muted" style={{ fontSize: 12 }}>選択中のパーツなし</span>
            ) : (
              fixedParts.map((p) => (
                <span key={p.id} className="chip">
                  {p.name} LV{p.part_level}
                  <button onClick={() => onToggleFixed(p.id)}>×</button>
                </span>
              ))
            )}
          </div>
          <button className="btn primary" style={{ width: "auto", padding: "8px 20px" }} onClick={onClose}>
            決定して閉じる
          </button>
        </div>
      </div>
    </div>
  );
}
