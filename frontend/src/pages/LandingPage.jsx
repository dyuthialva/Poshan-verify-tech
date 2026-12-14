import { RefreshCw, ShieldCheck } from "lucide-react";
import { StatusBadge } from "../components/StatusBadge";
import { useBackendHealth } from "../hooks/useBackendHealth";

export function LandingPage() {
  const { loading, data, error, refresh } = useBackendHealth();

  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
      <div className="flex items-start justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-teal-50 text-teal-700 ring-1 ring-teal-200">
            <ShieldCheck className="h-6 w-6" />
          </div>
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">
              Poshan Verify
            </h1>
            <p className="text-sm text-slate-600">
              Data Reliability and Nutrition Decision Support
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={refresh}
          disabled={loading}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 transition hover:bg-slate-50 disabled:opacity-50"
        >
          <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
          Refresh
        </button>
      </div>

      <div className="mt-6 border-t border-slate-100 pt-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <span className="text-sm font-medium text-slate-700">
            Backend API Status (GET /api/health)
          </span>
          <StatusBadge loading={loading} data={data} error={error} />
        </div>

        {data && (
          <dl className="mt-4 grid grid-cols-1 gap-3 rounded-xl bg-slate-50 p-4 text-sm sm:grid-cols-3">
            <div>
              <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">
                Database
              </dt>
              <dd className="mt-0.5 font-medium text-slate-800">{data.database}</dd>
            </div>
            <div>
              <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">
                Environment
              </dt>
              <dd className="mt-0.5 font-medium text-slate-800">{data.environment}</dd>
            </div>
            <div>
              <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">
                Checked At
              </dt>
              <dd className="mt-0.5 truncate font-medium text-slate-800" title={data.timestamp}>
                {new Date(data.timestamp).toLocaleTimeString()}
              </dd>
            </div>
          </dl>
        )}

        {error && (
          <p className="mt-4 rounded-xl bg-rose-50 p-3 text-sm text-rose-700">
            {error}
          </p>
        )}
      </div>
    </section>
  );
}
