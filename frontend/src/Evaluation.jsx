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

  const {
    summary,
    runs,
    capacity,
    targeted,
    limit,
    preserved_baseline,
    updated_baseline,
    extended_8_scenario,
  } = data;

  const seeds = new Set(runs.map((r) => r.seed)).size;
  const baseSuite = updated_baseline || {
    summary,
    uncertainty: {},
    classifier_confusion_matrix: null,
    scenario_breakdown: [],
    bias_audit_comparison: null,
  };
  const biasComp = baseSuite.bias_audit_comparison;
  const cm = baseSuite.classifier_confusion_matrix;

  return (
    <>
      <section>
        <h2>
          Synthetic simulation · {seeds} seeds × {runs[0].population} centres
          (Preserved Baseline)
        </h2>
        <p>
          Each strategy receives {capacity} visits per seed. Combined selection
          reserves {capacity - targeted} for random checks. These results
          describe simulated records only.
        </p>
        <h3>Detection yield per 100 visits</h3>
        <ResponsiveContainer width="100%" height={230}>
          <BarChart
            data={(preserved_baseline?.summary || summary).map((r) => ({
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
              name="Selection yield (injected reached)"
              fill="#106659"
              maxBarSize={65}
            />
            <Bar
              dataKey="verified"
              name="Confirmation yield (also confirmed)"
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
                  "Selection yield / 100",
                  "Confirmation yield / 100",
                  "Recall",
                  "Ordinary-centre visit rate",
                ].map((k) => (
                  <th key={k}>{k}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {(preserved_baseline?.summary || summary).map((r) => (
                <tr key={r.method}>
                  <td>{r.method}</td>
                  <td>{r.visited}</td>
                  <td>{r.flagged_visited}</td>
                  <td>{r.identified}</td>
                  <td>{r.confirmed_injected}</td>
                  <td>{r.yield_per_100}%</td>
                  <td>
                    {((100 * r.confirmed_injected) / r.visited).toFixed(1)}%
                  </td>
                  <td>{pct(r.recall)}</td>
                  <td>{pct(r.false_positive_rate)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <small>
          ¹ Injected hits with at least two of eight independent repeat readings
          differing by ≥ {limit} kg. Precision here is audit-budget selection
          yield; ordinary-centre visit rate includes deliberate random checks.
        </small>
      </section>

      {baseSuite.uncertainty && Object.keys(baseSuite.uncertainty).length > 0 && (
        <section className="mt-4">
          <h2>Uncertainty across seeds & statistical classifier matrix</h2>
          <div className="grid md:grid-cols-2 gap-5">
            <div className="overflow-auto">
              <table>
                <thead>
                  <tr>
                    <th>Strategy</th>
                    <th>Selection precision (mean ± SD)</th>
                    <th>Min – Max</th>
                    <th>Confirmation yield (mean ± SD)</th>
                  </tr>
                </thead>
                <tbody>
                  {["Random", "Rule-based", "Combined"].map((m) => {
                    const u = baseSuite.uncertainty[m];
                    return (
                      <tr key={m}>
                        <td>{m}</td>
                        <td>
                          {pct(u.precision_mean)} ± {pct(u.precision_sd)}
                        </td>
                        <td>
                          {pct(u.precision_min)} – {pct(u.precision_max)}
                        </td>
                        <td>
                          {u.confirmation_yield_mean}% ±{" "}
                          {u.confirmation_yield_sd}%
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            {cm && (
              <div className="overflow-auto">
                <table>
                  <thead>
                    <tr>
                      <th>Classifier (1,000 centres)</th>
                      <th>Flagged</th>
                      <th>Not flagged</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr>
                      <td>
                        <b>Affected (400)</b>
                      </td>
                      <td>TP: {cm.tp}</td>
                      <td>FN: {cm.fn}</td>
                    </tr>
                    <tr>
                      <td>
                        <b>Ordinary (600)</b>
                      </td>
                      <td>FP: {cm.fp}</td>
                      <td>TN: {cm.tn}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </section>
      )}

      {baseSuite.scenario_breakdown?.length > 0 && (
        <section className="mt-4">
          <h2>Scenario-wise breakdown & uniform +300 g systematic bias</h2>
          {biasComp && (
            <p>
              <b>Systematic bias finding:</b> Out of{" "}
              {biasComp.total_bias_centres} uniform +300 g bias centres,{" "}
              {biasComp.statistically_flagged} were statistically flagged.
              Combined auditing reached {biasComp.combined_unflagged_hits}{" "}
              unflagged bias centres via random slots, but its total bias hits
              were {biasComp.combined_hits} compared with{" "}
              {biasComp.rule_based_hits} for Rule-based auditing. Combined
              auditing provides exploratory bias coverage rather than universal
              outperformance.
            </p>
          )}
          <ResponsiveContainer width="100%" height={220}>
            <BarChart
              data={baseSuite.scenario_breakdown.map((s) => ({
                scenario: s.scenario,
                flagged_pct: s.flag_rate_pct,
                rule_recall: s["Rule-based"].scenario_recall_pct,
                combined_recall: s["Combined"].scenario_recall_pct,
                random_recall: s["Random"].scenario_recall_pct,
              }))}
            >
              <CartesianGrid vertical={false} strokeDasharray="4 4" />
              <XAxis dataKey="scenario" />
              <YAxis domain={[0, 100]} unit="%" />
              <Tooltip />
              <Legend />
              <Bar
                dataKey="flagged_pct"
                name="Statistically flagged %"
                fill="#08675d"
              />
              <Bar
                dataKey="rule_recall"
                name="Rule-based recall %"
                fill="#138379"
              />
              <Bar
                dataKey="combined_recall"
                name="Combined recall %"
                fill="#d68a1a"
              />
              <Bar
                dataKey="random_recall"
                name="Random recall %"
                fill="#8496a0"
              />
            </BarChart>
          </ResponsiveContainer>
          <div className="overflow-auto">
            <table>
              <thead>
                <tr>
                  <th>Scenario</th>
                  <th>Centres</th>
                  <th>Flagged</th>
                  <th>Random (sel / conf)</th>
                  <th>Rule-based (sel / conf / recall)</th>
                  <th>Combined (sel / conf / recall)</th>
                </tr>
              </thead>
              <tbody>
                {baseSuite.scenario_breakdown.map((s) => (
                  <tr key={s.scenario}>
                    <td>{s.scenario}</td>
                    <td>{s.total_centres}</td>
                    <td>
                      {s.statistically_flagged} ({s.flag_rate_pct}%)
                    </td>
                    <td>
                      {s.Random.selected} / {s.Random.confirmed} (
                      {s.Random.scenario_recall_pct}%)
                    </td>
                    <td>
                      {s["Rule-based"].selected} / {s["Rule-based"].confirmed} (
                      {s["Rule-based"].scenario_recall_pct}%)
                    </td>
                    <td>
                      {s.Combined.selected} / {s.Combined.confirmed} (
                      {s.Combined.scenario_recall_pct}%)
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {extended_8_scenario?.scenario_breakdown?.length > 0 && (
        <section className="mt-4">
          <h2>
            Extended 8-scenario WHO-enriched stress test (10 seeds × 120 centres)
          </h2>
          <p>
            Evaluates updated Layer 1 checks (WHO WHZ dispersion, 0.1 kg
            precision adjustment, compressed distribution) separately from the
            preserved baseline. Pooled selection yields:{" "}
            {extended_8_scenario.summary
              .map(
                (r) =>
                  `${r.method}: ${r.yield_per_100}% (${r.confirmation_yield_per_100}% confirmed)`,
              )
              .join(" · ")}
            .
          </p>
          <div className="overflow-auto">
            <table>
              <thead>
                <tr>
                  <th>Scenario</th>
                  <th>Problem?</th>
                  <th>Centres</th>
                  <th>Flagged</th>
                  <th>Rule-based (sel / conf)</th>
                  <th>Combined (sel / conf)</th>
                  <th>Random (sel / conf)</th>
                </tr>
              </thead>
              <tbody>
                {extended_8_scenario.scenario_breakdown.map((s) => (
                  <tr key={s.scenario}>
                    <td>{s.scenario}</td>
                    <td>{s.is_problem ? "Yes" : "No"}</td>
                    <td>{s.total_centres}</td>
                    <td>
                      {s.statistically_flagged} ({s.flag_rate_pct}%)
                    </td>
                    <td>
                      {s["Rule-based"].selected} / {s["Rule-based"].confirmed} (
                      {s["Rule-based"].scenario_recall_pct}%)
                    </td>
                    <td>
                      {s.Combined.selected} / {s.Combined.confirmed} (
                      {s.Combined.scenario_recall_pct}%)
                    </td>
                    <td>
                      {s.Random.selected} / {s.Random.confirmed} (
                      {s.Random.scenario_recall_pct}%)
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="tabs mt-4">
            {[
              "summary.csv",
              "runs.csv",
              "results.json",
              "baseline_summary.csv",
              "extended_scenarios.csv",
            ].map((file) => (
              <a key={file} href={"/simulation/" + file} download>
                {file} ↓
              </a>
            ))}
          </div>
        </section>
      )}
    </>
  );
}
