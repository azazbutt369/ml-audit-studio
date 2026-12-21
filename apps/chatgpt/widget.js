import { App } from "@modelcontextprotocol/ext-apps";
const app = new App({ name: "ml-audit-studio", version: "1.0.0" });
const el = (id) => document.getElementById(id);
const value = (id) => el(id).value;
const fieldset = document.querySelector("fieldset");
function state(text) {
  el("state").textContent = text;
}
function evidence(data) {
  el("evidence").textContent = JSON.stringify(data, null, 2);
}
async function call(name, args = {}) {
  const res = await app.callServerTool({ name, arguments: args });
  if (res.isError || !res.structuredContent)
    throw Error("Tool failed. Check workspace and input.");
  return res.structuredContent;
}
function action(fn) {
  return async () => {
    fieldset.disabled = true;
    state("Working…");
    try {
      await fn();
    } catch (e) {
      state(e.message);
    } finally {
      fieldset.disabled = false;
    }
  };
}
const options = (id, rows) =>
  el(id).replaceChildren(...rows.map(([v, k]) => new Option(k, v)));
const wid = () => ({ workspace_id: value("space") });
async function select() {
  el("results").replaceChildren();
  evidence({});
  el("panel").style.display = value("space") ? "block" : "none";
  if (!value("space")) {
    state("Choose a synthetic example or import files through ChatGPT.");
    return;
  }
  const w = await call("select_dataset", wid());
  el("config").value = JSON.stringify(w.config, null, 2);
  el("fields").textContent = JSON.stringify(w.info, null, 2);
  const rows = w.runs.map((r) => [r.id, r.id.slice(0, 7) + " · " + r.status]);
  options("runs", rows);
  options("baseline", rows.slice().reverse());
  state(
    (w.demo ? "Synthetic" : "Uploaded") +
      " · " +
      w.info.current.rows +
      " evaluation rows",
  );
}
async function render(data, id) {
  el("config").readOnly = !!data.read_only;
  el("create").textContent = data.read_only ? "Open example" : "Create demo";
  el("run").textContent = data.read_only ? "Show fixed audit" : "Run audit";
  el("compare").hidden = el("baseline").hidden = !!data.read_only;
  options(
    "demo",
    Object.entries(data.demos).map(([k, v]) => [k, v.name]),
  );
  options(
    "space",
    data.workspaces.map((w) => [w.id, w.name + " · " + w.id.slice(0, 5)]),
  );
  if (id) el("space").value = id;
  await select();
}
function display(r) {
  el("results").replaceChildren();
  state(
    r.status === "complete"
      ? (r.synthetic ? "Synthetic · " : "") +
          r.checks.length +
          " checks · " +
          r.checks.filter((f) => f.status === "issue detected").length +
          " issues"
      : r.status + " · refresh to check status",
  );
  evidence(r.metrics || {});
  for (const f of r.checks || []) {
    const b = document.createElement("button"),
      s = document.createElement("b");
    b.textContent = f.title;
    s.textContent = f.status;
    b.append(s);
    b.className = f.status.split(" ")[0];
    b.onclick = action(async () => {
      evidence(
        await call("inspect_finding", {
          ...wid(),
          run_id: r.run_id,
          check_id: f.id,
        }),
      );
      state(f.title);
      el("evidence").scrollIntoView();
    });
    el("results").append(b);
  }
}
el("space").onchange = action(select);
el("refresh").onclick = action(async () =>
  render(await call("list_workspaces")),
);
el("create").onclick = action(async () => {
  const w = await call("create_audit", { demo: value("demo") });
  await render(await call("list_workspaces"), w.id);
});
el("run").onclick = action(async () => {
  const id = value("space"),
    r = await call("run_audit", {
      ...wid(),
      configuration: JSON.parse(value("config")),
    });
  await render(await call("list_workspaces"), id);
  display(r);
  for (let i = 0; r.status === "running" && i < 80; i++) {
    await new Promise((resolve) => setTimeout(resolve, 2000));
    const update = await call("report_summary", { ...wid(), run_id: r.run_id });
    display(update);
    if (update.status !== "running") break;
  }
});
el("view").onclick = action(async () =>
  display(await call("report_summary", { ...wid(), run_id: value("runs") })),
);
el("compare").onclick = action(async () => {
  evidence(
    await call("compare_runs", {
      ...wid(),
      first: value("baseline"),
      second: value("runs"),
    }),
  );
  state("Comparison · baseline → selected run");
});
app.ontoolresult = (res) => action(() => render(res.structuredContent))();
app.connect().catch(() => state("Open this component in an MCP Apps host."));
