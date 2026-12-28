import type {
  CrawlRun,
  CustomPart,
  ExtensionSkill,
  HealthResponse,
  MsDetail,
  MsSummary,
  OptimizeResult,
  PartEffect,
  SavedBuild,
} from "./types";

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    let msg = `HTTP ${res.status}`;
    try {
      const data = await res.json();
      if (data?.detail) msg = String(data.detail);
    } catch {
      // ignore
    }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => req<HealthResponse>("/api/health"),
  listMs: (params: { q?: string; role?: string; cost?: string }) => {
    const sp = new URLSearchParams();
    if (params.q) sp.set("q", params.q);
    if (params.role) sp.set("role", params.role);
    if (params.cost) sp.set("cost", params.cost);
    const qs = sp.toString();
    return req<MsSummary[]>(`/api/ms${qs ? `?${qs}` : ""}`);
  },
  getMs: (id: number) => req<MsDetail>(`/api/ms/${id}`),
  listParts: () => req<CustomPart[]>("/api/parts"),
  patchPart: (
    partId: number,
    payload: {
      is_owned?: boolean;
      review_status?: string;
      is_conditional?: boolean;
      effects?: PartEffect[];
    }
  ) =>
    req<CustomPart>(`/api/parts/${partId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  listExtensionSkills: () => req<ExtensionSkill[]>("/api/extension-skills"),
  optimize: (payload: Record<string, unknown>) =>
    req<OptimizeResult>("/api/optimize", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  evaluate: (payload: Record<string, unknown>) =>
    req<OptimizeResult>("/api/evaluate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listBuilds: () => req<SavedBuild[]>("/api/builds"),
  saveBuild: (payload: {
    name: string;
    ms_id: number;
    ms_level: number;
    config: Record<string, unknown>;
    result: OptimizeResult;
  }) =>
    req<{ id: number }>("/api/builds", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteBuild: (id: number) =>
    req<{ deleted: boolean }>(`/api/builds/${id}`, { method: "DELETE" }),
  crawlRefs: (force_refresh = true) =>
    req<{ started: boolean }>("/api/crawl/refs", {
      method: "POST",
      body: JSON.stringify({ force_refresh }),
    }),
  crawlMs: (force_refresh = false) =>
    req<{ started: boolean }>("/api/crawl/ms", {
      method: "POST",
      body: JSON.stringify({ force_refresh }),
    }),
  crawlRuns: () => req<CrawlRun[]>("/api/crawl/runs"),
};
