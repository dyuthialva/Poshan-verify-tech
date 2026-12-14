import { useEffect, useState } from "react";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from "recharts";
const pct = (x) => +(100 * x).toFixed(2) + "%";
export default function Evaluation() {
  const [data, set] = useState(null);
  useEffect(() => {
    fetch("/simulation/results.json")
      .then((r) => r.json())
      .then(set)
      .catch(() => set(false));
  }, []);
  if (!data)
    return data === false
      ? "Simulation results unavailable"
      : "Loading simulation…";
  const { summary, runs, capacity, targeted, limit } = data;
  const seeds = new Set(runs.map((r) => r.seed)).size;
  return (
    <>
      <section>
        <h2>
          Synthetic simulation · {seeds} seeds × {runs[0].population} centres
        </h2>
        <p>
          Each strategy receives {capacity} visits per seed. Combined selection
          reserves {capacity - targeted} for random checks. These results
          describe simulated records only.
        </p>
        <h3>Detection yield per 100 visits</h3>
        <ResponsiveContainer width="100%" height={230}>
          <BarChart
            data={summary.map((r) => ({
              ...r,
              verified: (100 * r.confirmed_injected) / r.visited,
            }))}
          >
            <CartesianGrid vertical={false} strokeDasharray="4 4" />
            <XAxis dataKey="method" />
            <YAxis domain={[0, 100]} />
            <Tooltip />
            <Legend />
            <Bar
              dataKey="yield_per_100"
              name="Injected problem reached"
              fill="#106659"
              maxBarSize={65}
            />
            <Bar
              dataKey="verified"
              name="Also confirmed"
              fill="#d68a1a"
              maxBarSize={65}
            />
          </BarChart>
        </ResponsiveContainer>
        <div className="overflow-auto">
          <table>
            <thead>
              <tr>
                {[
                  "Method",
                  "Visits",
                  "Flagged visits",
                  "Injected hits",
                  "Confirmed¹",
                  "Precision",
                  "Recall",
                  "False positive rate",
                  "Yield / 100",
                ].map((k) => (
                  <th key={k}>{k}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {summary.map((r) => (
                <tr key={r.method}>
                  <td>{r.method}</td>
                  <td>{r.visited}</td>
                  <td>{r.flagged_visited}</td>
                  <td>{r.identified}</td>
                  <td>{r.confirmed_injected}</td>
                  <td>{pct(r.precision)}</td>
                  <td>{pct(r.recall)}</td>
                  <td>{pct(r.false_positive_rate)}</td>
                  <td>{r.yield_per_100}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <small>
          ¹ Injected hits with at least two of eight independent repeat readings
          differing by ≥ {limit} kg. Flags alone do not confirm discrepancies.
        </small>
      </section>
      <section className="mt-4">
        <h2>How to read the comparison</h2>
        <p>
          Across {summary[0].population} centres, {summary[0].problems} received
          rounding, repetition, +0.3 kg bias or mixed errors. Frozen statistical
          rules flagged {summary[0].flagged} centres before selection. Hidden
          labels were used only for scoring.
        </p>
        <p>
          Precision counts injected hits per visit. Recall counts the share of
          affected centres visited. The false positive rate counts the share of
          ordinary centres visited, including deliberate random checks.
        </p>
        <div className="tabs mt-4">
          {["summary.csv", "runs.csv", "results.json"].map((file) => (
            <a key={file} href={"/simulation/" + file} download>
              {file} ↓
            </a>
          ))}
        </div>
      </section>
    </>
  );
}
