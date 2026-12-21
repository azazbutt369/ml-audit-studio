import { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  Layers,
  LayoutDashboard,
  Database,
  ScanSearch,
  ShieldAlert,
  ChartSpline,
  Bug,
  ChartNoAxesCombined,
  Scale,
  BrainCircuit,
  ShieldCheck,
  FileText,
  Settings2,
  Menu,
  ChevronRight,
  Download,
  Play,
  Plus,
  Clock3,
  LoaderCircle,
  FolderOpen,
  SlidersHorizontal,
  X,
  FlaskConical,
} from "lucide-react";
import "@fontsource-variable/inter";
import "./style.css";
import { Button } from "./button";
import {
  Distribution,
  Summary,
  Stats,
  Detail,
  Table,
  Findings,
} from "./charts";
import { Settings, Workspaces } from "./forms";
import {
  api,
  download,
  fmt,
  human,
  titles,
  when,
  type Obj,
  type Finding,
  type Space,
  type Run,
} from "./lib";

function Results({ page, r }: { page: string; r: Run }) {
  const d = r.data;
  switch (page) {
    case "Quality":
      return (
        <>
          <Distribution r={{ ...r, data: { ...d, drift: {} } }} />
          <Table
            title="Column profile"
            rows={d.columns?.map(({ distribution, ...x }: Obj) => x)}
          />
          <Table title="Missingness patterns · top 10" rows={d.patterns} />
        </>
      );
    case "Drift":
      return <Distribution r={r} />;
    case "Evaluation":
      return (
        <>
          <Table
            title="Prediction metrics"
            rows={Object.entries(d.metrics || {}).map(([metric, value]) => ({
              metric: human(metric),
              value,
            }))}
          />
          <Table title="Class performance" rows={d.by_class} />
          <Table
            title="Confusion matrix · rows are actual labels"
            rows={d.matrix?.map((row: number[], i: number) =>
              Object.fromEntries([
                ["actual", d.classes[i]],
                ...row.map((n, j) => ["predicted " + d.classes[j], n]),
              ]),
            )}
          />
          <Table title="Ranking metrics" rows={d.curves} />
          <Table
            title="Calibration · equal-width probability bins"
            rows={d.calibration}
          />
          <Table title="Decision thresholds" rows={d.thresholds} />
        </>
      );
    case "Errors":
      return (
        <>
          <Table title="Prediction quantiles" rows={d.segments} />
          {d.residuals && (
            <Table
              title="Residual distribution · actual minus predicted"
              rows={
                d.residuals.counts?.map((rows: number, i: number) => ({
                  interval:
                    "[" +
                    fmt(d.residuals.edges[i]) +
                    ", " +
                    fmt(d.residuals.edges[i + 1]) +
                    (i === d.residuals.counts.length - 1 ? "]" : ")"),
                  rows,
                })) ??
                Object.entries(d.residuals.top ?? {}).map(
                  ([residual, rows]) => ({ residual, rows }),
                )
              }
            />
          )}
          <Table
            title={
              (r.config.task === "regression"
                ? "Largest absolute residuals"
                : "Misclassifications") +
              " · up to 200 of " +
              d.error_rows +
              " · zero-based row"
            }
            rows={d.errors}
          />
          {d.error_rows === 0 && <p className="card">No misclassified rows.</p>}
        </>
      );
    case "Fairness":
      return (
        <Table
          title="Group evidence · 95% marginal intervals"
          rows={d.groups}
        />
      );
    case "Explainability":
      return (
        <Table
          title={
            "Surrogate linear benchmark · " +
            d.benchmark?.output +
            " · row " +
            r.config.local_row
          }
          rows={d.importance}
        />
      );
    case "Robustness":
      return (
        <>
          <Table
            title={
              "Surrogate linear benchmark · " +
              (r.config.task === "regression" ? "MAE" : "error rate")
            }
            rows={d.stress}
          />
          <Table title="Group sensitivity" rows={d.stress_groups} />
        </>
      );
    default:
      return null;
  }
}
function App() {
  const [page, show] = useState("Overview"),
    [locked, lock] = useState(false),
    [readOnly, protect] = useState(true),
    [w, workspace] = useState<Space>(),
    [r, report] = useState<Run>(),
    [list, spaces] = useState<Space[]>([]),
    [demos, examples] = useState<Obj>({}),
    [busy, loading] = useState("Opening workspace"),
    [error, fail] = useState(""),
    [detail, inspect] = useState<Finding>(),
    [menu, toggle] = useState(false),
    [filter, setFilter] = useState(""),
    [other, compare] = useState<Run>();
  function go(p: string) {
    show(p);
    inspect(undefined);
    setFilter("");
    toggle(false);
    window.scrollTo(0, 0);
  }
  async function act(action: () => Promise<void>, msg = "Loading workspace") {
    fail("");
    loading(msg);
    try {
      await action();
    } catch (e) {
      fail(e instanceof Error ? e.message : "Request failed");
      window.scrollTo(0, 0);
    } finally {
      loading("");
    }
  }
  async function refresh() {
    const result = await api("");
    protect(!!result.read_only);
    spaces(result.workspaces);
    examples(result.demos);
    return result.workspaces as Space[];
  }
  async function load(s: Space, id: string) {
    loading("Reading audit evidence");
    let data;
    do {
      data = await api("/" + s.id + "/runs/" + id);
      if (data.status === "running") {
        loading("Running audit checks");
        await new Promise((res) => setTimeout(res, 450));
      }
    } while (data.status === "running");
    if (data.status !== "complete")
      throw Error(
        "Audit could not finish. Review field types and resource limits.",
      );
    const latest = (await refresh()).find((x) => x.id === s.id);
    workspace(latest);
    report(data);
    compare(undefined);
    go("Overview");
  }
  async function run(s: Space, c: Obj) {
    const row = await api("/" + s.id + "/runs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(c),
    });
    await load(s, row.id);
  }
  async function select(s: Space) {
    report(undefined);
    workspace(s);
    compare(undefined);
    if (s.runs.length && s.runs[0].status !== "failed")
      await load(s, s.runs[0].id);
    else if (s.demo && !s.runs.length) await run(s, s.config);
    else go("Settings");
  }
  async function create(data: FormData) {
    const s = await api("", { method: "POST", body: data });
    await refresh();
    await select(s);
  }
  useEffect(() => {
    const onLock = () => lock(true);
    window.addEventListener("studio-locked", onLock);
    act(async () => {
      const all = await refresh();
      if (all.length) await select(all[0]);
      else {
        const body = new FormData();
        body.set("demo", "credit");
        await create(body);
      }
    }, "Preparing synthetic audit");
    const esc = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        inspect(undefined);
        toggle(false);
      }
    };
    window.addEventListener("keydown", esc);
    return () => {
      window.removeEventListener("keydown", esc);
      window.removeEventListener("studio-locked", onLock);
    };
  }, []);
  if (locked)
    return (
      <div className="mx-auto max-w-lg pt-24">
        <form
          className="card stack"
          onSubmit={(e) => {
            e.preventDefault();
            sessionStorage.setItem(
              "studio-access",
              String(new FormData(e.currentTarget).get("token")),
            );
            location.reload();
          }}
        >
          <h1>Private ML Audit Studio</h1>
          <p>Use your local Studio access token. Access lasts for this tab.</p>
          <label>
            Access token
            <input
              name="token"
              type="password"
              autoComplete="off"
              required
              minLength={32}
            />
          </label>
          <Button>Unlock studio</Button>
        </form>
      </div>
    );
  const exportFile = (ext: string) =>
    w && r && act(() => download(w, r, ext), "Preparing report");
  const rows =
    r?.findings.filter(
      (f) =>
        page === "Overview" ||
        f.module === (page === "Errors" ? "Evaluation" : page),
    ) || [];
  return (
    <div>
      {menu && <div className="shade" onClick={() => toggle(false)} />}
      <nav className={menu ? "open" : ""}>
        <div className="brand">
          <span>
            <Layers size={22} />
          </span>
          ML Audit Studio
        </div>
        {[
          LayoutDashboard,
          Database,
          ScanSearch,
          ShieldAlert,
          ChartSpline,
          Bug,
          ChartNoAxesCombined,
          Scale,
          BrainCircuit,
          ShieldCheck,
          FileText,
          Settings2,
        ].map((Icon, i) => {
          const key = Object.keys(titles)[i];
          return (
            <div key={key}>
              {[0, 2, 10].includes(i) && (
                <div className="groupname">
                  {i === 0
                    ? "Workspace"
                    : i === 2
                      ? "Audit modules"
                      : "Management"}
                </div>
              )}
              <button
                className={page === key ? "active" : ""}
                onClick={() => go(key)}
              >
                <Icon size={18} />
                {titles[key] === "Audit overview" ? "Overview" : titles[key]}
              </button>
            </div>
          );
        })}
        <div className="navfoot">
          <button onClick={() => go("Workspaces")}>
            <Plus size={17} /> {readOnly ? "Browse examples" : "New workspace"}
          </button>
        </div>
      </nav>
      <main>
        <header>
          <div className="actions">
            <button
              className="mobile"
              aria-label="Open menu"
              onClick={() => toggle(true)}
            >
              <Menu />
            </button>
            <button className="crumb" onClick={() => go("Workspaces")}>
              <FolderOpen size={17} />
              Workspaces <ChevronRight size={14} />
            </button>
            {w && (
              <select
                aria-label="Workspace"
                value={w.id}
                onChange={(e) =>
                  act(() => select(list.find((s) => s.id === e.target.value)!))
                }
              >
                {list.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
            )}
            {w?.demo && (
              <span className="synthetic">
                <FlaskConical size={13} />
                {readOnly ? "Read-only demo" : "Synthetic demo"}
              </span>
            )}
          </div>
          <button
            className="gear"
            aria-label="Configure audit"
            onClick={() => go("Settings")}
          >
            <SlidersHorizontal size={18} />
          </button>
        </header>
        <div className="content stack">
          <div className="between heading">
            <div>
              <h1>{titles[page]}</h1>
              {r && (
                <p>
                  <Clock3 size={14} /> {when(r.timestamp)} <span>·</span>{" "}
                  {human(r.config.task)} <span>·</span> Run {r.id.slice(0, 6)}
                </p>
              )}
            </div>
            {w && !["Workspaces", "Settings"].includes(page) && (
              <div className="actions">
                {r && (
                  <Button variant="outline" onClick={() => exportFile("pdf")}>
                    <Download size={16} />
                    Export PDF
                  </Button>
                )}
                <Button
                  disabled={readOnly}
                  onClick={() =>
                    r
                      ? act(() => run(w, r.config), "Starting audit")
                      : go("Settings")
                  }
                >
                  <Play size={15} fill="currentColor" />
                  {readOnly ? "Fixed audit" : r ? "Run audit" : "Configure"}
                </Button>
              </div>
            )}
          </div>
          {error && (
            <div className="error between" role="alert">
              {error}
              <button onClick={() => fail("")}>
                <X size={16} />
              </button>
            </div>
          )}
          {page === "Workspaces" ? (
            <Workspaces
              readOnly={readOnly}
              spaces={list}
              demos={demos}
              create={(data) => act(() => create(data), "Validating dataset")}
              select={(s) => act(() => select(s))}
              remove={(s) => {
                if (confirm("Delete workspace and all its audits?"))
                  act(async () => {
                    await api("/" + s.id, { method: "DELETE" });
                    await refresh();
                    if (w?.id === s.id) {
                      workspace(undefined);
                      report(undefined);
                    }
                  });
              }}
            />
          ) : w && page === "Settings" ? (
            readOnly ? (
              <section className="card stack">
                <h2>Fixed synthetic configuration</h2>
                <p>
                  Run a private instance to change settings or upload files.
                </p>
                <pre>{JSON.stringify(w.config, null, 2)}</pre>
              </section>
            ) : (
              <Settings
                key={w.id}
                w={w}
                run={(c) => act(() => run(w, c), "Starting audit")}
              />
            )
          ) : w && r ? (
            <div className="stack" key={r.id + page}>
              {page === "Reports" ? (
                <>
                  <section className="card stack">
                    {!w.demo && (
                      <p>
                        Downloads omit row examples. Group names, category
                        values and other evidence can still be sensitive.
                      </p>
                    )}
                    <h2>Evidence package · {r.id.slice(0, 6)}</h2>
                    <div className="actions">
                      {["pdf", "json"].map((ext) => (
                        <Button
                          key={ext}
                          variant="outline"
                          onClick={() => exportFile(ext)}
                        >
                          <Download size={16} />
                          {ext.toUpperCase()}
                        </Button>
                      ))}
                    </div>
                    {[
                      "inputs",
                      "config",
                      "versions",
                      "resources",
                      "definitions",
                    ].map((k) => (
                      <details key={k}>
                        <summary>{human(k)}</summary>
                        <pre>{JSON.stringify(r[k as keyof Run], null, 2)}</pre>
                      </details>
                    ))}
                  </section>
                  <section className="card stack">
                    <h2>Run history</h2>
                    {w.runs.map((v) => (
                      <div className="between" key={v.id}>
                        <span>
                          {when(v.created * 1000)} · {v.id.slice(0, 6)} ·{" "}
                          {v.status}
                        </span>
                        {v.status === "complete" && v.id !== r.id && (
                          <div className="actions">
                            <Button
                              variant="outline"
                              onClick={() => act(() => load(w, v.id))}
                            >
                              Open
                            </Button>
                            <Button
                              onClick={() =>
                                act(async () =>
                                  compare(
                                    await api("/" + w.id + "/runs/" + v.id),
                                  ),
                                )
                              }
                            >
                              Compare
                            </Button>
                          </div>
                        )}
                      </div>
                    ))}
                  </section>
                  {other && (
                    <Table
                      title={"Selected run versus " + other.id.slice(0, 6)}
                      rows={Array.from(
                        new Set(
                          [...r.findings, ...other.findings].map((f) => f.id),
                        ),
                      ).map((id) => ({
                        id,
                        selected: r.findings.find((f) => f.id === id)?.status,
                        comparison: other.findings.find((f) => f.id === id)
                          ?.status,
                      }))}
                    />
                  )}
                </>
              ) : (
                <>
                  {page === "Overview" ? (
                    <>
                      <Stats r={r} />
                      <div className="plots">
                        <Distribution r={r} />
                        <Summary
                          r={r}
                          onFilter={(s) => {
                            setFilter(s);
                            document
                              .getElementById("findings")
                              ?.scrollIntoView({ behavior: "smooth" });
                          }}
                        />
                      </div>
                    </>
                  ) : (
                    <>
                      {["Robustness", "Explainability"].includes(page) && (
                        <p className="card">
                          <strong>Surrogate linear benchmark</strong> · These
                          results describe a separate model fitted here. The
                          model behind your uploaded predictions was never
                          accessed.
                        </p>
                      )}
                      <Results page={page} r={r} />
                    </>
                  )}
                  {rows.length ? (
                    <Findings
                      overview={page === "Overview"}
                      rows={rows}
                      filter={filter}
                      setFilter={setFilter}
                      open={inspect}
                    />
                  ) : (
                    <p className="card">
                      Not tested in this run.{" "}
                      <button className="link" onClick={() => go("Settings")}>
                        Configure modules
                      </button>
                    </p>
                  )}
                </>
              )}
            </div>
          ) : (
            !busy && (
              <div className="card stack">
                <p>
                  {w
                    ? "Configure and run an audit to review evidence."
                    : "Choose a dataset to begin."}
                </p>
                <Button
                  className="self-start"
                  onClick={() => go(w ? "Settings" : "Workspaces")}
                >
                  {w ? "Configure audit" : "Open datasets"}
                </Button>
              </div>
            )
          )}
        </div>
      </main>
      {detail && <Detail finding={detail} close={() => inspect(undefined)} />}
      {busy && (
        <div className="loading" role="status">
          <LoaderCircle className="animate-spin" size={21} />
          {busy}…
        </div>
      )}
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
