import { useState } from "react";
import { fmt, human, type Obj, type Run } from "./lib";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
  BarChart,
  Bar,
} from "recharts";
const pct = (v: number) => +(v * 100).toFixed(1) + "%";
const axis = { fontSize: 11, fill: "#788299" };
export default function Distribution({ r }: { r: Run }) {
  const plots = r.data.drift || {};
  const fields = Object.keys(plots);
  const [field, set] = useState(fields[0]);
  const [index, pick] = useState(0);
  const col = r.data.columns?.[index];
  const bins = col?.distribution;
  const series =
    bins?.counts?.map((n: number, i: number) => ({
      name: fmt(bins.edges[i]),
      rows: n,
    })) ||
    Object.entries(bins?.top || {}).map(([name, rows]) => ({ name, rows }));
  return (
    <section className="card chart">
      <div className="between">
        <h2>{field ? "Distribution shift" : "Column distribution"}</h2>
        {field ? (
          <select
            aria-label="Chart feature"
            value={field}
            onChange={(e) => set(e.target.value)}
          >
            {fields.map((k) => (
              <option key={k} value={k}>
                {human(k)}
              </option>
            ))}
          </select>
        ) : (
          col && (
            <select
              aria-label="Chart column"
              value={index}
              onChange={(e) => pick(+e.target.value)}
            >
              {r.data.columns.map((v: Obj, i: number) => (
                <option key={i} value={i}>
                  {human(v.column)}
                </option>
              ))}
            </select>
          )
        )}
      </div>
      {field ? (
        <>
          <div className="legend">
            <span>
              <i />
              Reference
            </span>
            <span>
              <i />
              Current
            </span>
          </div>
          <ResponsiveContainer width="100%" height={207}>
            <AreaChart
              data={plots[field]}
              margin={{ top: 6, right: 17, left: -18, bottom: 0 }}
            >
              <defs>
                {["#685ae8", "#14b7aa"].map((v, i) => (
                  <linearGradient
                    id={"fill" + i}
                    key={i}
                    x1="0"
                    y1="0"
                    x2="0"
                    y2="1"
                  >
                    <stop offset="0%" stopColor={v} stopOpacity=".28" />
                    <stop offset="100%" stopColor={v} stopOpacity=".015" />
                  </linearGradient>
                ))}
              </defs>
              <CartesianGrid
                vertical={false}
                strokeDasharray="4 4"
                stroke="#e3e8f1"
              />
              <XAxis
                dataKey="value"
                tick={axis}
                tickLine={false}
                axisLine={false}
                tickMargin={9}
                minTickGap={27}
                tickFormatter={(x) =>
                  Math.abs(x) >= 1000 ? Math.round(x / 1000) + "k" : fmt(x)
                }
              />
              <YAxis
                tick={axis}
                tickFormatter={pct}
                axisLine={false}
                tickLine={false}
              />
              <Tooltip
                labelFormatter={(v) => human(field) + " · " + fmt(v)}
                formatter={(v) => pct(Number(v))}
              />
              {["reference", "current"].map((v, i) => (
                <Area
                  key={v}
                  dataKey={v}
                  name={human(v)}
                  stroke={i ? "#0ab1a0" : "#6254e8"}
                  strokeWidth={2.5}
                  fill={"url(#fill" + i + ")"}
                  type="monotone"
                  isAnimationActive={false}
                />
              ))}
            </AreaChart>
          </ResponsiveContainer>
        </>
      ) : col ? (
        <div className="mt-5">
          <ResponsiveContainer width="100%" height={225}>
            <BarChart data={series}>
              <XAxis dataKey="name" tick={axis} />
              <YAxis tick={axis} />
              <Tooltip />
              <Bar dataKey="rows" fill="#635bf1" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      ) : (
        <p className="empty">
          Run data quality or compare a numeric feature with a reference dataset
          to see its distribution.
        </p>
      )}
    </section>
  );
}
