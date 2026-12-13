import { useState } from "react";
import {
  ChartNoAxesCombined,
  ChevronRight,
  Database,
  Columns3,
  ListChecks,
  TriangleAlert,
  Search,
  X,
} from "lucide-react";
import {
  colors,
  states,
  fmt,
  human,
  titles,
  type Finding,
  type Run,
  type Obj,
} from "./lib";
import { lazy, Suspense } from "react";
const Plot = lazy(() => import("./distribution"));
export function Distribution({ r }: { r: Run }) {
  return (
    <Suspense
      fallback={<section className="card">Loading distributions…</section>}
    >
      <Plot r={r} />
    </Suspense>
  );
}
export function Summary({
  r,
  onFilter,
}: {
  r: Run;
  onFilter: (s: string) => void;
}) {
  const total = r.findings.length;
  let offset = 0;
  return (
    <section className="card">
      <h2>Check outcomes</h2>
      <div className="donutbox">
        <svg
          viewBox="0 0 172 172"
          role="img"
          aria-label={total + " total checks"}
        >
          {[3, 0, 1, 2].map((i) => {
            const share =
              (r.findings.filter((f) => f.status === states[i]).length /
                total) *
              100;
            const start = offset;
            offset += share;
            return (
              share > 0 && (
                <circle
                  key={i}
                  cx="86"
                  cy="86"
                  r="70"
                  pathLength="100"
                  strokeWidth="19"
                  fill="none"
                  transform="rotate(-90 86 86)"
                  stroke={colors[i]}
                  strokeDasharray={Math.max(0.2, share - 0.55) + " 100"}
                  strokeDashoffset={-start}
                />
              )
            );
          })}
          <text
            x="86"
            y="86"
            textAnchor="middle"
            fontSize="32"
            fontWeight="650"
            fill="#15223b"
          >
            {total}
          </text>
          <text x="86" y="107" textAnchor="middle" fontSize="12" fill="#758199">
            Total checks
          </text>
        </svg>
        <div className="outcomes">
          {[3, 0, 1, 2].map((i) => (
            <button key={i} onClick={() => onFilter(states[i])}>
              <i style={{ background: colors[i] }} />
              {["Issues", "Inconclusive", "Not tested", "No issue detected"][i]}
              <b>{r.findings.filter((f) => f.status === states[i]).length}</b>
            </button>
          ))}
        </div>
      </div>
    </section>
  );
}
export function Stats({ r }: { r: Run }) {
  const values = [
    r.inputs.current.rows,
    r.features.length,
    r.findings.length,
    r.findings.filter((f) => f.status === states[0]).length,
  ];
  return (
    <div className="stats">
      {[Database, Columns3, ListChecks, TriangleAlert].map((Icon, i) => (
        <div className={"card stat s" + i} key={i}>
          <div className="symbol">
            <Icon size={21} />
          </div>
          <div>
            <small>
              {["Rows audited", "Features", "Checks", "Issues detected"][i]}
            </small>
            <strong>{fmt(values[i])}</strong>
          </div>
        </div>
      ))}
    </div>
  );
}
export function Badge({ status }: { status: string }) {
  return (
    <span className={"status b" + states.indexOf(status)}>
      <i style={{ background: colors[states.indexOf(status)] }} />
      {human(status)}
    </span>
  );
}
export function Findings({
  rows,
  open,
  filter,
  setFilter,
  overview = false,
}: {
  rows: Finding[];
  open: (f: Finding) => void;
  filter: string;
  setFilter: (s: string) => void;
  overview?: boolean;
}) {
  const [search, set] = useState("");
  const selected = rows
    .filter(
      (f) =>
        (!filter || f.status === filter) &&
        (f.title + f.module + f.id)
          .toLowerCase()
          .includes(search.toLowerCase()),
    )
    .sort((a, b) => states.indexOf(a.status) - states.indexOf(b.status));
  return (
    <section className="card tablecard" id="findings">
      <div className="between">
        <h2>
          {overview ? "Audit findings" : "Checks & evidence"}{" "}
          <em>{selected.length}</em>
        </h2>
        <div className="actions">
          <label className="search">
            <Search size={15} />
            <input
              placeholder="Search checks"
              value={search}
              onChange={(e) => set(e.target.value)}
            />
          </label>
          <select
            aria-label="Filter checks"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
          >
            <option value="">All outcomes</option>
            {states.map((s) => (
              <option key={s} value={s}>
                {human(s)}
              </option>
            ))}
          </select>
        </div>
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Check</th>
              <th>Module</th>
              <th>Status</th>
              <th>Evidence</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {selected.map((f) => (
              <tr className="click" key={f.id} onClick={() => open(f)}>
                <td>
                  <button>
                    <ChartNoAxesCombined size={15} />
                    {human(f.title)}
                  </button>
                </td>
                <td>{titles[f.module]}</td>
                <td>
                  <Badge status={f.status} />
                </td>
                <td className="truncateCell">{preview(f.evidence)}</td>
                <td>
                  <ChevronRight size={16} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {!selected.length && (
        <p className="empty">No checks match this selection.</p>
      )}
    </section>
  );
}
function preview(e: Obj) {
  if (e.affected)
    return e.columns
      ? Object.entries(e.affected)
          .slice(0, 2)
          .map(([k, v]) => human(k) + " · " + fmt(v))
          .join(", ")
      : "0 affected columns";
  if (e.reason) return e.reason;
  const [key, value] = Object.entries(e)[0] || [];
  return key ? human(key) + " · " + fmt(value) : "Open details";
}
export function Table({ title, rows }: { title: string; rows?: Obj[] }) {
  if (!rows?.length) return null;
  const keys = Object.keys(rows[0]);
  return (
    <section className="card tablecard">
      <h2>{title}</h2>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {keys.map((k) => (
                <th key={k}>{human(k)}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, i) => (
              <tr key={i}>
                {keys.map((k) => (
                  <td key={k} className="wrap">
                    {fmt(row[k])}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
export function Detail({
  finding: f,
  close,
}: {
  finding: Finding;
  close: () => void;
}) {
  return (
    <div className="shade" onClick={close}>
      <aside
        className="detail"
        role="dialog"
        aria-label="Check evidence"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="between">
          <small>
            {titles[f.module]} / {f.id}
          </small>
          <button onClick={close} aria-label="Close evidence">
            <X />
          </button>
        </div>
        <h1>{human(f.title)}</h1>
        <Badge status={f.status} />
        <h3>Measured evidence · n = {fmt(f.n)}</h3>
        <pre>{JSON.stringify(f.evidence, null, 2)}</pre>
        {(["reference", "method", "limitations", "next_step"] as const).map(
          (k) => (
            <div key={k}>
              <h3>{human(k)}</h3>
              <p>{f[k]}</p>
            </div>
          ),
        )}
      </aside>
    </div>
  );
}
