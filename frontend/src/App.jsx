import { createContext, useContext, useEffect, useState } from "react";
import {
  BrowserRouter,
  NavLink,
  Routes,
  Route,
  useLocation,
  useNavigate,
  Link,
} from "react-router-dom";
import {
  Sprout,
  LayoutDashboard,
  ShieldCheck,
  Users,
  ClipboardCheck,
  ChartColumn,
  RefreshCw,
  Building2,
  Baby,
  Scale,
  TriangleAlert,
  CalendarDays,
  UserRoundSearch,
  FolderOpen,
  Clock3,
  ArrowRight,
  Menu,
} from "lucide-react";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
  BarChart,
  Bar,
  Legend,
  ReferenceLine,
  PieChart,
  Pie,
  Cell,
} from "recharts";
import Evaluation from "./Evaluation";
const Context = createContext(null);
const nav = [
  ["/", "Overview", LayoutDashboard, Overview],
  ["/verify", "Verify", ShieldCheck, Verify],
  ["/prioritise", "Prioritise", Users, Prioritise],
  ["/cases", "Act & Close", ClipboardCheck, Cases],
  ["/evaluation", "Evaluation", ChartColumn, Evaluation],
];
async function api(path, data, method = "POST") {
  const res = await fetch(
    "/api/" + path,
    data
      ? {
          method,
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(data),
        }
      : {},
  );
  const json = await res.json();
  if (!res.ok) throw Error(json.error?.message || "Request failed");
  return json;
}
const DEMO_PASSCODES = {
  CDPO: "demo-cdpo",
  SUPERVISOR: "demo-sup",
  HEALTHCARE: "demo-hc",
  AWW: "demo-aww",
};

async function load() {
  const [quality, p, cases, visits, auth, roles, syncStatus, exclData] =
    await Promise.all(
      [
        "quality/centres",
        "priorities",
        "cases",
        "visits",
        "auth/me",
        "auth/roles",
        "sync/status",
        "exclusions",
      ].map((x) => api(x)),
    );
  return {
    centres: quality.centres,
    peerBenchmarks: quality.peer_benchmarks || {},
    p,
    cases,
    visits,
    auth,
    roles: roles.roles || [],
    syncStatus,
    exclusions: exclData.exclusions || [],
    exclusionReasons: exclData.reasons || {},
  };
}
export default function App() {
  return (
    <BrowserRouter>
      <Shell />
    </BrowserRouter>
  );
}
function Shell() {
  const [state, set] = useState(null),
    [busy, lock] = useState(false),
    [msg, say] = useState(""),
    [show, toggle] = useState(false);
  const path = useLocation().pathname;
  useEffect(() => {
    load()
      .then(set)
      .catch((e) => say(e.message));
  }, []);
  useEffect(() => {
    toggle(false);
    say("");
    window.scrollTo(0, 0);
  }, [path]);
  async function save(url, data = {}, method) {
    lock(true);
    say("");
    try {
      const result = await api(url, data, method);
      if (
        url === "sync" ||
        url.startsWith("auth/") ||
        url.startsWith("exclusions") ||
        url === "cases/escalate"
      ) {
        set(await load());
      } else {
        const key = url.split("/")[0];
        const records = await api(key);
        set((old) => ({ ...old, [key]: records }));
      }
      say(
        url === "sync"
          ? "Measurements synchronised"
          : url === "cases/escalate"
            ? `Escalation sweep complete · ${result.escalated_count} escalated`
            : result.difference != null
              ? "Difference recorded · " + result.difference + " kg"
              : "Saved successfully",
      );
      return result;
    } catch (e) {
      say(e.message);
    } finally {
      lock(false);
    }
  }
  const can = (perm) => state?.auth?.permissions?.includes(perm);
  const [loginRole, setLoginRole] = useState("CDPO");
  return (
    <Context.Provider value={{ ...state, save, can }}>
      <aside className={show ? "show" : ""}>
        <div className="brand">
          <Sprout size={31} /> Poshan Verify
        </div>
        <small>FIELD OPERATIONS</small>
        {nav.map(([url, label, Icon]) => (
          <NavLink key={url} to={url} onClick={() => toggle(false)}>
            <Icon size={19} />
            {label}
          </NavLink>
        ))}
        <footer>
          India @ 71/100 Challenge
          <br />
          Team Prism · Round 2
        </footer>
      </aside>
      <main>
        <header className="flex-wrap gap-2">
          <button
            className="mobile"
            aria-label="Menu"
            onClick={() => toggle(!show)}
          >
            <Menu />
          </button>
          <span>Prototype • Synthetic child-level data</span>
          <span>Demo date · {state?.p.day}</span>
          {state && (
            <div className="flex items-center gap-2">
              <span className="badge secondary">
                {state.auth?.authenticated
                  ? `Role: ${state.auth.role}`
                  : "Signed out (read-only)"}
              </span>
              <select
                aria-label="Prototype role"
                value={state.auth?.authenticated ? state.auth.role : loginRole}
                onChange={async (e) => {
                  const r = e.target.value;
                  setLoginRole(r);
                  await save("auth/login", {
                    role: r,
                    passcode: DEMO_PASSCODES[r],
                  });
                }}
                style={{ width: "auto", padding: "4px 8px", fontSize: "12px" }}
              >
                {(state.roles || []).map((r) => (
                  <option key={r.role} value={r.role}>
                    {r.label}
                  </option>
                ))}
              </select>
              {state.auth?.authenticated ? (
                <button
                  type="button"
                  className="secondary"
                  style={{ padding: "5px 10px", fontSize: "12px" }}
                  onClick={() => save("auth/logout", {})}
                >
                  Sign out
                </button>
              ) : (
                <button
                  type="button"
                  style={{ padding: "5px 10px", fontSize: "12px" }}
                  onClick={() =>
                    save("auth/login", {
                      role: loginRole,
                      passcode: DEMO_PASSCODES[loginRole],
                    })
                  }
                >
                  Prototype sign-in
                </button>
              )}
            </div>
          )}
        </header>
        <div className="wrap">
          <div className="row">
            <h1>{nav.find((n) => n[0] === path)?.[1]}</h1>
            {path === "/" && (
              <button onClick={() => save("sync")} disabled={busy}>
                <RefreshCw size={16} />
                Sync Measurements
              </button>
            )}
          </div>
          {msg && (
            <button role="status" className="notice" onClick={() => say("")}>
              {msg} ×
            </button>
          )}
          {busy && (
            <div role="status" className="notice">
              Saving…
            </div>
          )}
          {state ? (
            <fieldset disabled={busy}>
              <Routes>
                {nav.map(([url, , , Page]) => (
                  <Route key={url} path={url} element={<Page />} />
                ))}
              </Routes>
            </fieldset>
          ) : (
            !msg && "Loading records…"
          )}
        </div>
      </main>
    </Context.Provider>
  );
}
const colors = {
  "High priority": "#bc4240",
  Review: "#d68a1a",
  Routine: "#138379",
  "Insufficient data": "#8496a0",
};
function Badge({ children }) {
  return (
    <span
      className={
        "badge " +
        (["High priority", "Overdue", "Urgent"].includes(children)
          ? "red"
          : ["Routine", "Closed", "COMPLETED"].includes(children)
            ? "green"
            : "amber")
      }
    >
      {children}
    </span>
  );
}
const pending = (c) =>
  c.referrals.some((r) => r.status !== "COMPLETED" || !r.notes?.trim());
function Overview() {
  const { centres, p, cases, visits, syncStatus } = useContext(Context);
  const attention = centres.filter((c) => c.independent_warning_count);
  const dist = Object.keys(colors).map((name) => ({
    name,
    value: centres.filter((c) => c.priority === name).length,
  }));
  const stats = [
    ["Total centres", centres.length, Building2, 1],
    ["Registered children", p.registered, Baby, 2],
    ["Children measured", p.coverage.at(-1)?.count, Scale, 2],
    ["High-priority centres", dist[0].value, TriangleAlert, 1, "red"],
    [
      "Pending visits",
      visits.filter((v) => v.status === "PLANNED").length,
      CalendarDays,
      1,
      "amber",
    ],
    [
      "Missing vulnerable children",
      p.concerns.filter((r) => r.reasons.Missing).length,
      UserRoundSearch,
      2,
      "amber",
    ],
    [
      "Open cases",
      cases.filter((c) => c.status !== "Closed").length,
      FolderOpen,
      3,
    ],
    [
      "Overdue referrals",
      cases.filter((c) => c.overdue && pending(c)).length,
      Clock3,
      3,
      "red",
    ],
  ];
  return (
    <>
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        {stats.map(([name, num, Icon, i, tone]) => (
          <Link className="card stat" key={name} to={nav[i][0]}>
            <div>
              <small>{name}</small>
              <strong>{num.toLocaleString()}</strong>
            </div>
            <Icon className={tone || "green"} />
          </Link>
        ))}
      </div>
      <div className="charts">
        <section>
          <h2>Verification priority</h2>
          <div className="flex items-center gap-4">
            <ResponsiveContainer width="48%" height={176}>
              <PieChart>
                <Pie
                  data={dist.filter((d) => d.value)}
                  dataKey="value"
                  innerRadius="61%"
                  outerRadius="88%"
                  paddingAngle={2}
                  isAnimationActive={false}
                >
                  {dist
                    .filter((d) => d.value)
                    .map((d) => (
                      <Cell key={d.name} fill={colors[d.name]} />
                    ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
            <div className="grow">
              {dist.map((d) => (
                <div className="row my-2" key={d.name}>
                  <span>
                    <i style={{ background: colors[d.name] }} />
                    {d.name}
                  </span>
                  <b>{d.value}</b>
                </div>
              ))}
            </div>
          </div>
        </section>
        <section>
          <h2>Monthly measurement coverage</h2>
          <small>Share of registered children measured</small>
          <Trend
            data={p.coverage.map((r) => ({
              ...r,
              value: p.registered
                ? +((100 * r.count) / p.registered).toFixed(2)
                : 0,
            }))}
            unit="%"
          />
        </section>
      </div>
      <section>
        <div className="row">
          <h2>Centres requiring attention</h2>
          <Link to="/verify">
            View all centres <ArrowRight size={15} />
          </Link>
        </div>
        <Centres list={attention} choose={null} />
      </section>
      <section className="mt-4">
        <div className="row">
          <h2>Tracker synchronisation status & history</h2>
          <Badge>
            {syncStatus?.status === "synced" ? "Synced" : "Seeded baseline"}
          </Badge>
        </div>
        <small>
          Simulated tracker integration via swappable BasePoshanTrackerClient
          boundary; zero live government API access.
          {syncStatus?.last_successful_sync_at &&
            ` Last synced: ${syncStatus.last_successful_sync_at}.`}
        </small>
        {syncStatus?.recent_runs?.length > 0 && (
          <div className="overflow-auto">
            <table>
              <thead>
                <tr>
                  <th>Source</th>
                  <th>Status</th>
                  <th>Imported (C / Ch / M / Ref)</th>
                  <th>Duplicates skipped</th>
                  <th>Validation errors</th>
                </tr>
              </thead>
              <tbody>
                {syncStatus.recent_runs.map((run) => (
                  <tr key={run.id}>
                    <td>{run.source_name}</td>
                    <td>
                      <Badge>{run.status}</Badge>
                    </td>
                    <td>
                      {run.centres_imported} / {run.children_imported} /{" "}
                      {run.measurements_imported} / {run.referrals_imported}
                    </td>
                    <td>{run.records_skipped}</td>
                    <td>{run.validation_errors}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}
function Trend({ data, unit }) {
  return (
    <ResponsiveContainer width="100%" height={160}>
      <LineChart data={data} margin={{ top: 14, right: 22 }}>
        <CartesianGrid vertical={false} strokeDasharray="4 4" />
        <XAxis
          dataKey="month"
          tickFormatter={(m) =>
            new Date(m + "-01T12:00").toLocaleString("en", { month: "short" })
          }
        />
        <YAxis width={55} domain={["auto", "auto"]} unit={unit} />
        <Tooltip />
        <Line
          dataKey="value"
          name={unit === "%" ? "Coverage" : "Weight"}
          unit={unit}
          stroke="#078578"
          strokeWidth={3}
          dot={{ r: 4, fill: "white" }}
          isAnimationActive={false}
        />
      </LineChart>
    </ResponsiveContainer>
  );
}
function Centres({ list, choose, active }) {
  const go = useNavigate();
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            <th>Centre</th>
            <th>Priority</th>
            {!choose && (
              <>
                <th>Rounding</th>
                <th>Repeated</th>
                <th>Missing</th>
              </>
            )}
          </tr>
        </thead>
        <tbody>
          {list.map((c) => (
            <tr
              key={c.centre_id}
              className={active === c ? "selected" : ""}
              onClick={() =>
                choose ? choose(c) : go("/verify?id=" + c.centre_id)
              }
            >
              <td>
                <button className="plain">{c.centre_name}</button>
                <small>{c.sector_name}</small>
              </td>
              <td>
                <Badge>{c.priority}</Badge>
              </td>
              {!choose &&
                ["rounding_pct", "repeated_pct", "missing_pct"].map((k) => (
                  <td key={k}>{c.metrics[k]}%</td>
                ))}
            </tr>
          ))}
        </tbody>
      </table>
      {!list.length && "No centres found"}
    </div>
  );
}
function Verify() {
  const { centres, p, save } = useContext(Context);
  const [q, query] = useState(""),
    [id, select] = useState(
      new URLSearchParams(useLocation().search).get("id"),
    );
  const list = centres.filter((x) =>
    (x.centre_name + x.sector_name + x.priority)
      .toLowerCase()
      .includes(q.toLowerCase()),
  );
  const c = list.find((x) => String(x.centre_id) === id) || list[0];
  const vis = c?.visualisations || {};
  const precision = vis.device_precision || {};
  const whzDist = vis.whz_distribution || {};
  return (
    <>
      <div className="split">
        <section>
          <input
            type="search"
            aria-label="Search centres"
            placeholder="Search centre, sector or priority"
            value={q}
            onChange={(e) => query(e.target.value)}
          />
          <Centres
            list={list}
            active={c}
            choose={(x) => select(String(x.centre_id))}
          />
        </section>
        {c && (
          <section>
            <div className="row">
              <div>
                <h2>{c.centre_name}</h2>
                <small>
                  {c.sector_name} · Period: {c.reporting_period} ·{" "}
                  {c.independent_warning_count} independent warning(s)
                </small>
              </div>
              <Badge>{c.priority}</Badge>
            </div>
            {c.priority === "Insufficient data" && (
              <div className="badge amber mt-2 block">
                Insufficient sample size ({c.metrics.plausible_count} valid
                records) — automated statistical flags are suppressed.
              </div>
            )}
            <div className="flex flex-wrap gap-6 my-3">
              {["rounding", "repeated", "missing"].map((k) => (
                <div key={k}>
                  <small className="capitalize">{k}</small>
                  <b>{c.metrics[k + "_pct"] ?? "—"}%</b> ·{" "}
                  {c.peer_comparison[k + "_modified_z"] ?? "—"} z
                </div>
              ))}
              <div>
                <small>Scale step</small>
                <b>
                  {precision.estimated_step_kg != null
                    ? precision.estimated_step_kg + " kg"
                    : "—"}
                </b>
              </div>
              <div>
                <small>WHZ SD</small>
                <b>{c.metrics.whz_std ?? "—"}</b>
              </div>
            </div>
            <small>
              {precision.note} Peer comparison uses median and MAD with a
              small-MAD floor ({c.peer_comparison.mad_safeguard}).
            </small>
            <h3>Weight distribution · records per kg interval</h3>
            <ResponsiveContainer width="100%" height={115}>
              <BarChart
                data={
                  vis.weight_distribution?.length
                    ? vis.weight_distribution
                    : p.distribution[c.centre_id]
                }
              >
                <XAxis dataKey="kg" />
                <YAxis width={35} />
                <Tooltip />
                <Bar dataKey="count" fill="#108478" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
            <h3>
              Terminal-digit histogram (0–9) · Observed % vs 10% expected
              {c.metrics.terminal_digit_chi2 != null &&
                ` (χ² = ${c.metrics.terminal_digit_chi2}, p = ${c.metrics.terminal_digit_p_value})`}
            </h3>
            <ResponsiveContainer width="100%" height={125}>
              <BarChart data={vis.terminal_digit_histogram || []}>
                <XAxis dataKey="digit" />
                <YAxis width={38} unit="%" />
                <Tooltip />
                <ReferenceLine y={10} stroke="#d68a1a" strokeDasharray="3 3" />
                <Bar
                  dataKey="observed_pct"
                  name="Observed %"
                  fill="#08675d"
                  radius={[3, 3, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
            {whzDist.valid_whz_count > 0 && (
              <>
                <h3>
                  WHO WHZ distribution (n = {whzDist.valid_whz_count}, mean{" "}
                  {whzDist.whz_mean}, SD {whzDist.whz_std}) vs reference N(0,1)
                </h3>
                <ResponsiveContainer width="100%" height={135}>
                  <BarChart data={whzDist.bins || []}>
                    <XAxis dataKey="bin" />
                    <YAxis width={38} unit="%" />
                    <Tooltip />
                    <Legend />
                    <Bar
                      dataKey="observed_pct"
                      name="Observed %"
                      fill="#108478"
                      radius={[3, 3, 0, 0]}
                    />
                    <Bar
                      dataKey="who_reference_pct"
                      name="WHO Ref %"
                      fill="#94c8bb"
                      radius={[3, 3, 0, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </>
            )}
            <h3>Quality findings & explainable priority</h3>
            {c.reasons.map((x) => (
              <p key={x}>{x}</p>
            ))}
            <h3>Recommended action</h3>
            {c.recommended_actions.map((x) => (
              <p key={x}>{x}</p>
            ))}
            {c.indicators?.length > 0 && (
              <>
                <h3>Indicator breakdown vs peer median</h3>
                <div className="overflow-auto">
                  <table>
                    <thead>
                      <tr>
                        <th>Indicator</th>
                        <th>Value</th>
                        <th>Num / Denom</th>
                        <th>Peer med (Z)</th>
                        <th>Threshold</th>
                      </tr>
                    </thead>
                    <tbody>
                      {c.indicators.map((ind) => (
                        <tr key={ind.key}>
                          <td>
                            <b>{ind.label}</b>{" "}
                            {ind.flagged && (
                              <Badge>
                                {ind.counts_as_independent_warning
                                  ? "Warning"
                                  : "Note"}
                              </Badge>
                            )}
                            <small>{ind.explanation}</small>
                            <small>Limitation: {ind.limitations}</small>
                          </td>
                          <td>
                            {ind.value ?? "—"} {ind.unit}
                          </td>
                          <td>
                            {ind.numerator != null
                              ? `${ind.numerator} / ${ind.denominator}`
                              : `n = ${ind.denominator}`}
                          </td>
                          <td>
                            {ind.peer_median ?? "—"} (
                            {ind.modified_z != null ? `${ind.modified_z} z` : "—"})
                          </td>
                          <td>
                            <small>{ind.threshold}</small>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </>
            )}
          </section>
        )}
      </div>
      <section className="mt-4">
        <div className="row">
          <h2>Supervisory visits</h2>
          <button onClick={() => save("visits")}>
            Generate supervisory visits
          </button>
        </div>
        <div className="grid md:grid-cols-2 gap-5">
          {["TARGETED", "RANDOM"].map((kind) => (
            <VisitList key={kind} kind={kind} />
          ))}
        </div>
      </section>
    </>
  );
}
function VisitList({ kind }) {
  const { visits } = useContext(Context);
  const list = visits.filter((v) => v.visit_type === kind);
  return (
    <div>
      <h3>
        {kind} · {list.length}
      </h3>
      {list.map((v) => (
        <article key={v.id}>
          <div className="row">
            <b>{v.centre}</b>
            <Badge>{v.status}</Badge>
          </div>
          {v.results.length ? (
            v.results.map((r) => (
              <p key={r.id}>
                {r.original_weight_kg} → {r.verified_weight_kg} kg · Δ{" "}
                {r.difference} kg
                <br />
                {r.equipment_issue_note}
              </p>
            ))
          ) : (
            <Remeasure v={v} />
          )}
        </article>
      ))}
    </div>
  );
}
function Remeasure({ v }) {
  const { save } = useContext(Context);
  const [index, set] = useState(0),
    [kg, weigh] = useState("");
  const m = v.options[index];
  if (!m) return "No measurement available";
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        save("visits/" + v.id + "/verify", {
          ...Object.fromEntries(new FormData(e.target)),
          measurement_id: m.id,
        });
      }}
    >
      <label>
        Child and original weight
        <select onChange={(e) => set(e.target.value)}>
          {v.options.map((o, i) => (
            <option key={o.id} value={i}>
              Child #{o.code} · {o.kg} kg
            </option>
          ))}
        </select>
      </label>
      <label>
        Independent weight (kg)
        <input
          required
          type="number"
          name="kg"
          min=".01"
          max="60"
          step=".01"
          value={kg}
          onChange={(e) => weigh(e.target.value)}
        />
      </label>
      {kg && <p>Difference · {(kg - m.kg).toFixed(2)} kg</p>}
      <input
        name="issue"
        aria-label="Equipment issue"
        placeholder="Equipment issue (optional)"
      />
      <button>Save remeasurement</button>
    </form>
  );
}
function Queue({ groups, rows, render, detail }) {
  const [filter, change] = useState("All"),
    [id, select] = useState(
      Number(new URLSearchParams(useLocation().search).get("id")),
    );
  const list = filter === "All" ? rows : rows.filter(groups[filter]);
  const chosen = list.find((r) => r.id === id) || list[0];
  return (
    <>
      <div className="tabs">
        {Object.keys({ All: true, ...groups }).map((k) => (
          <button
            className={filter === k ? "" : "secondary"}
            key={k}
            onClick={() => change(k)}
          >
            {k} · {k === "All" ? rows.length : rows.filter(groups[k]).length}
          </button>
        ))}
      </div>
      <div className="split">
        <section className="queue">
          {list.map((x) => (
            <button
              key={x.id}
              className={"item " + (x === chosen ? "selected" : "")}
              onClick={() => select(x.id)}
            >
              {render(x)}
            </button>
          ))}
          {!list.length && "No matching records"}
        </section>
        {chosen && <section key={chosen.id}>{detail(chosen)}</section>}
      </div>
    </>
  );
}
function Prioritise() {
  const { p, cases, save, exclusions, exclusionReasons } = useContext(Context);
  const go = useNavigate();
  const [showExcl, setShowExcl] = useState(false);
  return (
    <>
      <div className="row mb-4">
        <p>
          Urgent source alerts bypass centre verification. Growth changes prompt
          review only and do not establish a diagnosis.
        </p>
        <button
          type="button"
          className="secondary"
          onClick={() => setShowExcl(!showExcl)}
        >
          Documented exceptions ({p.excluded_count || 0} active)
        </button>
      </div>
      {showExcl && (
        <section className="mb-4">
          <h2>Documented child exceptions (audit trail)</h2>
          <small>
            Children with active documented exceptions are excluded from
            unresolved missed-visit alerts without silently deleting them from
            monitoring.
          </small>
          {exclusions?.length ? (
            <div className="overflow-auto">
              <table>
                <thead>
                  <tr>
                    <th>Child</th>
                    <th>Reason</th>
                    <th>Period</th>
                    <th>Recorded by</th>
                    <th>Notes</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {exclusions.map((ex) => (
                    <tr key={ex.id}>
                      <td>
                        {ex.child_name} ({ex.child_code})
                      </td>
                      <td>{ex.kind_label}</td>
                      <td>
                        {ex.start} to {ex.end || "open"}
                      </td>
                      <td>
                        {ex.recorded_by} ({ex.recorded_role || "—"})
                      </td>
                      <td>{ex.notes}</td>
                      <td>
                        {ex.revoked_at ? (
                          <Badge>Closed</Badge>
                        ) : (
                          <button
                            type="button"
                            className="secondary"
                            style={{ padding: "4px 8px", fontSize: "12px" }}
                            onClick={() =>
                              save(`exclusions/${ex.id}/revoke`, {}, "PATCH")
                            }
                          >
                            Revoke
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p>No documented exceptions recorded yet.</p>
          )}
        </section>
      )}
      <Queue
        rows={p.concerns}
        groups={{
          Missing: (r) => r.reasons.Missing,
          Growth: (r) => r.reasons.Growth,
          Urgent: (r) => r.reasons.Urgent,
        }}
        render={(r) => (
          <>
            <div className="row">
              <b>{r.name}</b>
              <Badge>
                {r.rank === 0 ? "Urgent" : r.rank === 3 ? "Growth" : "Missing"}
              </Badge>
            </div>
            <small>
              {r.code} · {r.centre}
            </small>
          </>
        )}
        detail={(r) => {
          const active = cases.find(
            (c) => c.child_id === r.id && c.status !== "Closed",
          );
          return (
            <>
              <h2>{r.name}</h2>
              <small>
                {r.code} · {r.centre}
              </small>
              <h3>Reason for follow-up</h3>
              {Object.entries(r.reasons).map(([k, v]) => (
                <p key={k}>
                  <Badge>{k}</Badge> {v}
                </p>
              ))}
              <h3>Six-month weight history</h3>
              <Trend
                unit=" kg"
                data={r.history.map((m) => ({ ...m, value: m.kg }))}
              />
              <div className="overflow-auto">
                <table>
                  <tbody>
                    {[
                      ["Month", "month"],
                      ["kg", "kg"],
                      ["Δ kg", "change"],
                    ].map(([title, k]) => (
                      <tr key={k}>
                        <th>{title}</th>
                        {r.history.map((m) => (
                          <td key={m.month}>{m[k] ?? "—"}</td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <button
                className="mt-4"
                onClick={async () => {
                  const c = active || (await save("cases", { child_id: r.id }));
                  if (c) go("/cases?id=" + c.id);
                }}
              >
                {active ? "View active case" : "Create Case"}
              </button>
              <form
                className="mt-4"
                onSubmit={async (e) => {
                  e.preventDefault();
                  const fd = Object.fromEntries(new FormData(e.target));
                  const res = await save("exclusions", {
                    child_id: r.id,
                    ...fd,
                  });
                  if (res) e.target.reset();
                }}
              >
                <h3>Record documented exception</h3>
                <select name="kind" required defaultValue="migration">
                  {Object.entries(exclusionReasons || {})
                    .filter(([k]) => !["inactive", "exception"].includes(k))
                    .map(([k, lbl]) => (
                      <option key={k} value={k}>
                        {lbl}
                      </option>
                    ))}
                </select>
                <div className="grid grid-cols-2 gap-2">
                  <input
                    type="date"
                    name="start"
                    required
                    defaultValue={p.day}
                    aria-label="Start date"
                  />
                  <input
                    type="date"
                    name="end"
                    aria-label="End date (optional)"
                  />
                </div>
                <input
                  name="notes"
                  required
                  placeholder="Supporting notes (e.g., family migrated to Pune)"
                  aria-label="Exception notes"
                />
                <button type="submit" className="secondary">
                  Save exception
                </button>
              </form>
            </>
          );
        }}
      />
    </>
  );
}
function Cases() {
  const { cases, save } = useContext(Context);
  return (
    <>
      <div className="row mb-3">
        <small>
          Overdue cases escalate once without duplicate events. Case closure
          documents follow-up completion and does not imply clinical recovery.
        </small>
        <button
          type="button"
          className="secondary"
          onClick={() => save("cases/escalate", {})}
        >
          Run overdue escalation sweep
        </button>
      </div>
      <Queue
        rows={cases}
        groups={{
          Open: (c) => c.status !== "Closed",
          "Pending referrals": pending,
          Overdue: (c) => c.overdue,
          Escalated: (c) => (c.escalation_level || 0) > 0,
          Closed: (c) => c.status === "Closed",
        }}
        render={(c) => (
          <>
            <div className="row">
              <b>{c.name}</b>
              <Badge>{c.status}</Badge>
            </div>
            <small>
              {c.assigned_role || "Unassigned"} · Due {c.due_date}
            </small>
            {c.overdue && <Badge>Overdue</Badge>}
            {(c.escalation_level || 0) > 0 && (
              <Badge>Escalated → {c.escalated_to_role}</Badge>
            )}
          </>
        )}
        detail={(c) => <CaseDetail c={c} />}
      />
    </>
  );
}
function CaseDetail({ c }) {
  const { save } = useContext(Context);
  const [action, choose] = useState("Assign");
  const waiting = pending(c),
    assessed = c.events.some((e) => e.action === "Assessment");
  const actions = [
    "Assign",
    "Assessment",
    "Status",
    waiting ? "Outcome" : "Refer",
    ...(c.overdue && !(c.escalation_level > 0) ? ["Escalate"] : []),
  ];
  return (
    <>
      <div className="row">
        <h2>{c.name}</h2>
        <Badge>{c.status}</Badge>
      </div>
      <small>
        {c.code} · {c.case_code}
      </small>
      <p>
        {c.assigned_role || "Unassigned"} {c.assigned_to} · Due {c.due_date}{" "}
        {c.overdue && <Badge>Overdue</Badge>}
        {(c.escalation_level || 0) > 0 && (
          <Badge>Escalated → {c.escalated_to_role}</Badge>
        )}
      </p>
      {c.follow_up_plan && (
        <p>
          <b>Follow-up plan:</b> {c.follow_up_plan}
        </p>
      )}
      {c.referrals.map((r) => (
        <article key={r.id}>
          {r.facility_name} · {r.reason}
          <p>
            {r.status === "COMPLETED" && r.notes
              ? r.notes
              : "Awaiting referral outcome"}
          </p>
        </article>
      ))}
      {c.status !== "Closed" && (
        <>
          <div className="tabs mt-4">
            {actions.map((x) => (
              <button
                key={x}
                className={action === x ? "" : "secondary"}
                onClick={() => choose(x)}
              >
                {x}
              </button>
            ))}
            <button
              className={action === "Close" ? "" : "secondary"}
              disabled={!assessed || waiting}
              onClick={() => choose("Close")}
            >
              Close case
            </button>
          </div>
          <form
            key={action}
            onSubmit={async (e) => {
              e.preventDefault();
              const result = await save(
                "cases/" + c.id,
                { action, ...Object.fromEntries(new FormData(e.target)) },
                "PATCH",
              );
              if (result) {
                const next = {
                  Assign: "Assessment",
                  Assessment: waiting ? "Outcome" : "Refer",
                  Refer: "Outcome",
                  Outcome:
                    assessed &&
                    c.referrals.filter((r) => r.status !== "COMPLETED")
                      .length === 1
                      ? "Close"
                      : "Assessment",
                };
                choose(next[action] || "Assign");
              }
            }}
          >
            {action === "Assign" ? (
              <>
                <label>
                  Responsible role
                  <input
                    required
                    name="role"
                    defaultValue={c.assigned_role}
                    placeholder="e.g. ANM"
                  />
                </label>
                <input
                  name="person"
                  aria-label="Assigned person"
                  defaultValue={c.assigned_to}
                  placeholder="Assigned person (optional)"
                />
                <label>
                  Deadline
                  <input
                    type="date"
                    required
                    name="due"
                    defaultValue={c.due_date}
                  />
                </label>
              </>
            ) : action === "Status" ? (
              <label>
                Update status
                <select name="status" defaultValue={c.status}>
                  {(waiting
                    ? ["Referred", "Outcome pending"]
                    : [
                        "Open",
                        "Follow-up pending",
                        ...(c.assigned_role ? ["Assigned"] : []),
                      ]
                  ).map((s) => (
                    <option key={s}>{s}</option>
                  ))}
                </select>
              </label>
            ) : action === "Refer" ? (
              <>
                <select name="facility_type" defaultValue="PHC">
                  <option value="PHC">PHC</option>
                  <option value="NRC">NRC</option>
                  <option value="CHC">CHC</option>
                </select>
                <input
                  name="facility"
                  required
                  placeholder="Facility name"
                  aria-label="Facility"
                />
                <input
                  name="reason"
                  required
                  placeholder="Referral reason"
                  aria-label="Reason"
                />
              </>
            ) : action === "Escalate" ? (
              <label>
                Escalation reason (to CDPO)
                <textarea
                  name="note"
                  required
                  defaultValue={`Overdue beyond ${c.due_date}`}
                />
              </label>
            ) : (
              <>
                <label>
                  {action === "Close"
                    ? "Closure summary (does not imply clinical recovery)"
                    : action === "Outcome"
                      ? "Referral outcome"
                      : "Assessment"}
                  <textarea name="note" required />
                </label>
                {(action === "Assessment" || action === "Close") && (
                  <input
                    name="follow_up_plan"
                    defaultValue={c.follow_up_plan || ""}
                    placeholder="Follow-up plan (optional, e.g. reweigh in 14 days)"
                    aria-label="Follow-up plan"
                  />
                )}
              </>
            )}
            <button>
              {action === "Close"
                ? "Confirm closure"
                : action === "Refer"
                  ? "Create referral"
                  : "Save " + action.toLowerCase()}
            </button>
          </form>
          {(!assessed || waiting) && (
            <small>
              Closure requires an assessment and all referral outcomes.
            </small>
          )}
        </>
      )}
      <h3>Case history</h3>
      {c.events
        .slice()
        .reverse()
        .map((e, i) => (
          <div className="event" key={i}>
            <small>
              {e.day} · {e.action}
            </small>
            {e.detail}
          </div>
        ))}
    </>
  );
}
