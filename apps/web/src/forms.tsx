import { useState } from "react";
import { Button } from "./button";
import { Trash2, Upload, Play, ArrowRight } from "lucide-react";
import { titles, modules, fmt, human, type Obj, type Space } from "./lib";

export function Workspaces({
  readOnly,
  spaces,
  demos,
  create,
  select,
  remove,
}: {
  readOnly: boolean;
  spaces: Space[];
  demos: Obj;
  create: (body: FormData) => void;
  select: (w: Space) => void;
  remove: (w: Space) => void;
}) {
  return (
    <>
      {!readOnly && (
        <form
          className="card stack"
          onSubmit={(e) => {
            e.preventDefault();
            const data = new FormData(e.currentTarget);
            for (const k of ["train", "reference"])
              if (!(data.get(k) as File).name) data.delete(k);
            create(data);
          }}
        >
          <h2>Upload a dataset</h2>
          <p>
            CSV, XLSX or Parquet · 4 MiB, 20,000 rows and 60 columns per file.
            Use a trusted local instance for private data. Workspaces expire
            after 24 hours by default. Access is tied to this tab.
          </p>
          <label>
            Workspace name
            <input
              name="name"
              placeholder="My evaluation"
              required
              maxLength={64}
            />
          </label>
          <div className="grid3">
            {["current", "train", "reference"].map((k, i) => (
              <label key={k}>
                {
                  [
                    "Evaluation / current",
                    "Training (optional)",
                    "Reference (optional)",
                  ][i]
                }
                <input
                  name={k}
                  type="file"
                  accept=".csv,.xlsx,.parquet"
                  required={!i}
                />
              </label>
            ))}
          </div>
          <Button className="self-start">
            <Upload size={16} />
            Upload & configure
          </Button>
        </form>
      )}
      {!readOnly && spaces.length > 0 && (
        <section className="card stack">
          <h2>Session workspaces</h2>
          {spaces.map((s) => (
            <div className="between" key={s.id}>
              <button className="link" onClick={() => select(s)}>
                {s.name} · {s.demo ? "Synthetic" : "Uploaded"} ·{" "}
                {fmt(s.info.current.rows)} rows · {s.id.slice(0, 6)}
              </button>
              <button aria-label={"Delete " + s.name} onClick={() => remove(s)}>
                <Trash2 size={16} />
              </button>
            </div>
          ))}
        </section>
      )}
      <section className="card stack">
        <h2>Synthetic examples</h2>
        {Object.entries(demos).map(([k, v]) => (
          <div key={k} className="between">
            <div>
              <b>{v.name}</b>
              <p>{v.expected.join(" · ") || "Clean baseline"}</p>
            </div>
            <Button
              variant="outline"
              onClick={() => {
                if (readOnly) return select(spaces.find((s) => s.demo === k)!);
                const data = new FormData();
                data.set("demo", k);
                create(data);
              }}
            >
              Open <ArrowRight size={15} />
            </Button>
          </div>
        ))}
      </section>
    </>
  );
}

export function Settings({ w, run }: { w: Space; run: (c: Obj) => void }) {
  const [c, set] = useState(w.config);
  const [rules, edit] = useState(JSON.stringify(c.rules, null, 2));
  const [probs, prob] = useState(JSON.stringify(c.probabilities));
  const [error, fail] = useState("");
  const cols: string[] = w.info.current.columns;
  function change(k: string, v: any) {
    set({ ...c, [k]: v });
  }
  function pick(k: string, label: string, list?: string[]) {
    return (
      <label key={k}>
        {label}
        <select
          aria-label={label}
          value={c[k]}
          onChange={(e) => change(k, e.target.value)}
        >
          {!list && <option value="">Unassigned</option>}
          {(list || cols).map((s) => (
            <option key={s} value={s}>
              {list ? human(s) : s}
            </option>
          ))}
        </select>
      </label>
    );
  }
  function checks(k: string, items: string[]) {
    return (
      <div className="actions">
        {items.map((v) => (
          <label className="check" key={v}>
            <input
              type="checkbox"
              checked={c[k].includes(v)}
              onChange={(e) =>
                change(
                  k,
                  e.target.checked
                    ? [...c[k], v]
                    : c[k].filter((x: string) => x !== v),
                )
              }
            />
            {titles[v] && k === "modules" ? titles[v] : v}
          </label>
        ))}
      </div>
    );
  }
  return (
    <form
      className="stack"
      onSubmit={(e) => {
        e.preventDefault();
        try {
          const cls = c.task === "classification";
          run({
            ...c,
            probability: cls ? c.probability : "",
            probabilities: cls ? JSON.parse(probs) : {},
            rules: JSON.parse(rules),
          });
        } catch {
          fail("Check JSON syntax in schema and probability mappings.");
        }
      }}
    >
      <section className="card stack">
        <h2>Dataset roles</h2>
        <p>
          {Object.entries(w.info)
            .map(([k, v]) => human(k) + " · " + fmt(v.rows) + " rows")
            .join("   /   ")}
        </p>
        <div className="grid3">
          {pick("task", "Task", ["classification", "regression"])}
          {pick("target", "Ground truth")}
          {pick("prediction", "Predictions")}
          {c.task === "classification" && (
            <>
              {pick("probability", "Positive probability")}
              <label>
                Positive label
                <input
                  value={c.positive}
                  onChange={(e) => change("positive", e.target.value)}
                  placeholder="e.g. 1"
                />
              </label>
              <label>
                Per-class columns (JSON)
                <input value={probs} onChange={(e) => prob(e.target.value)} />
              </label>
            </>
          )}
          {pick("group", "Protected group (opt-in)")}
          {pick("entity", "Split entity")}
          {pick("time", "Event time")}
          {pick("strategy", "Split strategy", [
            "unknown",
            "random",
            "temporal",
            "group",
          ])}
          {pick("preprocessing", "Preprocessing fit", [
            "unknown",
            "training only",
            "before split",
          ])}
        </div>
        <p>
          Use either a single probability column with a positive label or a
          class-to-column map such as {'{"0":"p_no","1":"p_yes"}'}.
        </p>
        <h2>Features</h2>
        <p>
          Leave empty to use all unassigned fields. Exclude label and score
          columns.
        </p>
        {checks("features", cols)}
      </section>
      <section className="card stack">
        <h2>Audit modules</h2>
        {checks("modules", modules)}
        <label className="check">
          <input
            type="checkbox"
            checked={c.adapter}
            onChange={(e) => change("adapter", e.target.checked)}
          />
          Fit linear benchmark for explanations and stress tests
        </label>
        <p>
          Requires separate training data and numeric features. Benchmark
          results describe this fitted model only.
        </p>
      </section>
      <section className="card stack">
        <h2>Thresholds & reproducibility</h2>
        <div className="grid3">
          {Object.entries({
            missing_limit: "Missing fraction",
            association: "Target association",
            min_group: "Minimum group denominator",
            gap: "Group rate gap",
            effect: "Drift effect",
            alpha: "Significance level",
            threshold: "Decision threshold to inspect",
            stress: "Stress intensity",
            seed: "Random seed",
            local_row: "Explanation row (zero-based)",
            zero: "MAPE zero tolerance",
          }).map(([k, l]) => (
            <label key={k}>
              {l}
              <input
                required
                type="number"
                step="any"
                value={c[k]}
                onChange={(e) =>
                  change(k, e.target.value === "" ? "" : +e.target.value)
                }
              />
            </label>
          ))}
        </div>
        <label>
          Schema rules (JSON)
          <textarea
            rows={5}
            value={rules}
            onChange={(e) => edit(e.target.value)}
          />
        </label>
        <p>
          Example {'{"age":{"kind":"numeric","minimum":0,"maximum":110}}'}.
          Types include numeric, text and datetime. Use allowed for a list of
          permitted strings.
        </p>
      </section>
      {error && <p role="alert">{error}</p>}
      <Button className="self-start" disabled={!c.modules.length}>
        <Play size={16} />
        Run configured audit
      </Button>
    </form>
  );
}
