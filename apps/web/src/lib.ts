export type Obj = Record<string, any>;
export type Finding = {
  id: string;
  module: string;
  title: string;
  status: string;
  evidence: Obj;
  reference: string;
  n: number;
  method: string;
  limitations: string;
  next_step: string;
};
export type Run = {
  id: string;
  timestamp: string;
  config: Obj;
  inputs: Obj;
  data: Obj;
  findings: Finding[];
  features: string[];
  definitions: Obj;
  versions: Obj;
};
export type Space = {
  id: string;
  name: string;
  demo: string;
  info: Obj;
  config: Obj;
  runs: { id: string; created: number; status: string }[];
};
export const states = [
    "issue detected",
    "inconclusive",
    "not tested",
    "no issue detected",
  ],
  colors = ["#ef7955", "#e7b13b", "#cbd3e2", "#19ae95"],
  modules = [
    "Quality",
    "Leakage",
    "Evaluation",
    "Drift",
    "Fairness",
    "Explainability",
    "Robustness",
  ];
export const titles: Record<string, string> = {
  Overview: "Audit overview",
  Workspaces: "Datasets",
  Quality: "Data quality",
  Leakage: "Leakage & methodology",
  Evaluation: "Model evaluation",
  Errors: "Error analysis",
  Drift: "Drift monitoring",
  Fairness: "Fairness",
  Explainability: "Explainability",
  Robustness: "Robustness",
  Reports: "Audit reports",
  Settings: "Audit settings",
};
export const human = (k: string) =>
  k.replaceAll("_", " ").replace(/^./, (c) => c.toUpperCase());
export const fmt = (v: unknown): string =>
  v == null
    ? "—"
    : typeof v === "number"
      ? Number.isInteger(v)
        ? v.toLocaleString("en-US")
        : Number(v.toPrecision(4)).toString()
      : typeof v === "object"
        ? JSON.stringify(v, (_, x) =>
            typeof x === "number" ? Number(x.toPrecision(5)) : x,
          )
        : String(v);
export const when = (s: string | number) =>
  new Date(s).toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
let key = sessionStorage.getItem("audit-key");
if (!key) {
  key = Array.from(crypto.getRandomValues(new Uint8Array(32)), (b) =>
    b.toString(16).padStart(2, "0"),
  ).join("");
  sessionStorage.setItem("audit-key", key);
}
export async function api(
  path: string,
  options: RequestInit = {},
  blob = false,
) {
  const response = await fetch("/api/workspaces" + path, {
    ...options,
    headers: {
      "X-Workspace-Key": key!,
      ...(sessionStorage.getItem("studio-access")
        ? { Authorization: "Bearer " + sessionStorage.getItem("studio-access") }
        : {}),
      ...options.headers,
    },
  });
  if (response.status === 401) {
    sessionStorage.removeItem("studio-access");
    window.dispatchEvent(new Event("studio-locked"));
  }
  if (!response.ok)
    throw Error(
      (await response.json().catch(() => ({}))).detail || "Request failed",
    );
  return blob ? response.blob() : response.json();
}
export async function download(w: Space, r: Run, ext: string) {
  const b = await api(
    "/" + w.id + "/runs/" + r.id + "?format=" + ext,
    {},
    true,
  );
  const link = document.createElement("a");
  link.href = URL.createObjectURL(b);
  link.download = "audit-" + r.id + "." + ext;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 3000);
}
