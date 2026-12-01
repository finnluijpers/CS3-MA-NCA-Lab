import { useState } from "react";
import { api } from "../api/client";
import {
  Card,
  EmptyState,
  ErrorBox,
  LoadingBlock,
  OutcomeBadge,
  PageHeader,
  Pagination,
  formatDateTime,
  inputClass,
} from "../components/ui";
import { useAsync, useDebounced } from "../hooks/useAsync";
import type { Outcome } from "../types/api";

const PAGE_SIZE = 25;
// Actions the backend currently writes (employee_service.py).
const ACTIONS = ["employee.onboard", "employee.offboard"];

function detailSummary(detail: Record<string, unknown> | null): string {
  if (!detail) return "—";
  return Object.entries(detail)
    .filter(([, v]) => v !== null && v !== undefined && v !== "")
    .map(([k, v]) => `${k}: ${String(v)}`)
    .join(" · ");
}

export default function AuditLogPage() {
  const [outcome, setOutcome] = useState<Outcome | "">("");
  const [action, setAction] = useState("");
  const [actorInput, setActorInput] = useState("");
  const actor = useDebounced(actorInput.trim());
  const [page, setPage] = useState(1);

  const { data, error, loading, reload } = useAsync(
    () => api.auditLogs({ outcome, action: action || undefined, actor: actor || undefined, page, page_size: PAGE_SIZE }),
    [outcome, action, actor, page],
  );

  const filtered = Boolean(outcome || action || actor);

  return (
    <>
      <PageHeader title="Audit log" subtitle="Who did what, when, and whether it succeeded." />
      <Card className="overflow-hidden !p-0">
        <div className="grid gap-3 border-b border-slate-200 p-4 sm:grid-cols-3">
          <input
            aria-label="Filter by actor"
            className={inputClass()}
            placeholder="Actor (exact username)"
            value={actorInput}
            maxLength={128}
            onChange={(e) => {
              setActorInput(e.target.value);
              setPage(1);
            }}
          />
          <select
            aria-label="Filter by action"
            className={inputClass()}
            value={action}
            onChange={(e) => {
              setAction(e.target.value);
              setPage(1);
            }}
          >
            <option value="">All actions</option>
            {ACTIONS.map((a) => (
              <option key={a} value={a}>
                {a}
              </option>
            ))}
          </select>
          <select
            aria-label="Filter by outcome"
            className={inputClass()}
            value={outcome}
            onChange={(e) => {
              setOutcome(e.target.value as Outcome | "");
              setPage(1);
            }}
          >
            <option value="">All outcomes</option>
            <option value="success">Success</option>
            <option value="failure">Failure</option>
          </select>
        </div>

        {loading && !data && <LoadingBlock />}
        {error && (
          <div className="p-4">
            <ErrorBox error={error} onRetry={reload} />
          </div>
        )}

        {data && (
          <>
            <div className={loading ? "opacity-60 transition-opacity" : ""}>
              {data.items.length === 0 ? (
                <EmptyState
                  title={filtered ? "No entries match these filters" : "No activity recorded yet"}
                  hint={filtered ? "Try different filters." : "Entries appear when employees are onboarded or offboarded."}
                />
              ) : (
                <div className="overflow-x-auto">
                  <table className="min-w-full text-left text-sm">
                    <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                      <tr>
                        <th className="px-5 py-3 font-medium">Time</th>
                        <th className="px-5 py-3 font-medium">Actor</th>
                        <th className="px-5 py-3 font-medium">Action</th>
                        <th className="px-5 py-3 font-medium">Outcome</th>
                        <th className="px-5 py-3 font-medium">Details</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 align-top">
                      {data.items.map((l) => (
                        <tr key={l.id} className="hover:bg-slate-50">
                          <td className="whitespace-nowrap px-5 py-3 text-slate-600">{formatDateTime(l.timestamp)}</td>
                          <td className="px-5 py-3">{l.actor}</td>
                          <td className="whitespace-nowrap px-5 py-3 font-mono text-xs">{l.action}</td>
                          <td className="px-5 py-3">
                            <OutcomeBadge outcome={l.outcome} />
                          </td>
                          <td className="px-5 py-3 text-slate-600">{detailSummary(l.detail)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
            <Pagination page={data.page} pageSize={data.page_size} total={data.total} onPage={setPage} />
          </>
        )}
      </Card>
    </>
  );
}
