import { CheckCircle2, Loader2, XCircle } from "lucide-react";

export function StatusBadge({ loading, data, error }) {
  if (loading) {
    return (
      <span className="inline-flex items-center gap-2 rounded-full bg-slate-100 px-3 py-1 text-sm font-medium text-slate-700">
        <Loader2 className="h-4 w-4 animate-spin" />
        Checking backend...
      </span>
    );
  }

  if (error || data?.status !== "ok") {
    return (
      <span className="inline-flex items-center gap-2 rounded-full bg-rose-50 px-3 py-1 text-sm font-medium text-rose-700 ring-1 ring-rose-200">
        <XCircle className="h-4 w-4" />
        Backend disconnected
      </span>
    );
  }

  return (
    <span className="inline-flex items-center gap-2 rounded-full bg-emerald-50 px-3 py-1 text-sm font-medium text-emerald-700 ring-1 ring-emerald-200">
      <CheckCircle2 className="h-4 w-4" />
      Backend connected
    </span>
  );
}
