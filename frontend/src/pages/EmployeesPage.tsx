import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import {
  Button,
  Card,
  EmptyState,
  ErrorBox,
  LoadingBlock,
  PageHeader,
  Pagination,
  STATUS_LABEL,
  StatusBadge,
  formatDate,
  inputClass,
} from "../components/ui";
import { useAsync, useDebounced } from "../hooks/useAsync";
import { DEPARTMENTS, EMPLOYEE_STATUSES } from "../types/api";
import type { Department, EmployeeStatus } from "../types/api";

const PAGE_SIZE = 20;

export default function EmployeesPage() {
  const [params, setParams] = useSearchParams();
  const navigate = useNavigate();

  // The URL is the source of truth, so filtered views can be bookmarked and shared.
  // Unknown values are ignored rather than sent to the API (which would answer 422).
  const q = params.get("q") ?? "";
  const deptParam = params.get("department");
  const statusParam = params.get("status");
  const department = DEPARTMENTS.includes(deptParam as Department) ? (deptParam as Department) : "";
  const status = EMPLOYEE_STATUSES.includes(statusParam as EmployeeStatus) ? (statusParam as EmployeeStatus) : "";
  const page = Math.max(1, Number.parseInt(params.get("page") ?? "1", 10) || 1);

  const [search, setSearch] = useState(q);
  const debouncedSearch = useDebounced(search);

  function update(changes: Record<string, string | null>, resetPage = true) {
    const next = new URLSearchParams(params);
    for (const [k, v] of Object.entries(changes)) {
      if (v) next.set(k, v);
      else next.delete(k);
    }
    if (resetPage) next.delete("page");
    setParams(next, { replace: true });
  }

  // Push the debounced search text into the URL.
  useEffect(() => {
    if (debouncedSearch.trim() !== q) update({ q: debouncedSearch.trim() || null });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [debouncedSearch]);

  const { data, error, loading, reload } = useAsync(
    () => api.employees({ q: q || undefined, department, status, page, page_size: PAGE_SIZE }),
    [q, department, status, page],
  );

  const filtered = Boolean(q || department || status);

  return (
    <>
      <PageHeader
        title="Employees"
        subtitle="Search and filter the employee directory."
        action={
          <Button onClick={() => navigate("/onboard")}>Onboard employee</Button>
        }
      />
      <Card className="overflow-hidden !p-0">
        <div className="grid gap-3 border-b border-slate-200 p-4 sm:grid-cols-[1fr_180px_200px_auto]">
          <input
            aria-label="Search employees"
            className={inputClass()}
            placeholder="Search name, username or job title"
            value={search}
            maxLength={100}
            onChange={(e) => setSearch(e.target.value)}
          />
          <select
            aria-label="Filter by department"
            className={inputClass()}
            value={department}
            onChange={(e) => update({ department: e.target.value || null })}
          >
            <option value="">All departments</option>
            {DEPARTMENTS.map((d) => (
              <option key={d} value={d}>
                {d}
              </option>
            ))}
          </select>
          <select
            aria-label="Filter by status"
            className={inputClass()}
            value={status}
            onChange={(e) => update({ status: e.target.value || null })}
          >
            <option value="">All statuses</option>
            {EMPLOYEE_STATUSES.map((s) => (
              <option key={s} value={s}>
                {STATUS_LABEL[s]}
              </option>
            ))}
          </select>
          <Button
            variant="secondary"
            disabled={!filtered && !search}
            onClick={() => {
              setSearch("");
              setParams({}, { replace: true });
            }}
          >
            Clear
          </Button>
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
                  title={filtered ? "No employees match these filters" : "No employees yet"}
                  hint={filtered ? "Try a different search or clear the filters." : "Onboard the first employee to get started."}
                />
              ) : (
                <div className="overflow-x-auto">
                  <table className="min-w-full text-left text-sm">
                    <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                      <tr>
                        <th className="px-5 py-3 font-medium">Name</th>
                        <th className="px-5 py-3 font-medium">Username</th>
                        <th className="px-5 py-3 font-medium">Department</th>
                        <th className="px-5 py-3 font-medium">Job title</th>
                        <th className="px-5 py-3 font-medium">Start date</th>
                        <th className="px-5 py-3 font-medium">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {data.items.map((e) => (
                        <tr key={e.id} className="hover:bg-slate-50">
                          <td className="px-5 py-3 font-medium">
                            <Link to={`/employees/${e.id}`} className="text-blue-700 hover:underline">
                              {e.first_name} {e.last_name}
                            </Link>
                          </td>
                          <td className="px-5 py-3 text-slate-600">{e.username}</td>
                          <td className="px-5 py-3">{e.department}</td>
                          <td className="px-5 py-3">{e.job_title}</td>
                          <td className="whitespace-nowrap px-5 py-3">{formatDate(e.start_date)}</td>
                          <td className="px-5 py-3">
                            <StatusBadge status={e.status} />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
            <Pagination
              page={data.page}
              pageSize={data.page_size}
              total={data.total}
              onPage={(p) => update({ page: p > 1 ? String(p) : null }, false)}
            />
          </>
        )}
      </Card>
    </>
  );
}
