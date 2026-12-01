import { Link } from "react-router-dom";
import { api } from "../api/client";
import { Alert, Card, ErrorBox, LoadingBlock, PageHeader, STATUS_LABEL } from "../components/ui";
import { useAsync } from "../hooks/useAsync";
import { DEPARTMENTS, EMPLOYEE_STATUSES } from "../types/api";

function StatCard({ label, value, to, tone = "slate" }: { label: string; value: number; to?: string; tone?: "slate" | "red" }) {
  const body = (
    <div className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
      <p className="text-sm text-slate-600">{label}</p>
      <p className={`mt-2 text-3xl font-semibold ${tone === "red" && value > 0 ? "text-red-700" : "text-slate-900"}`}>{value}</p>
    </div>
  );
  return to ? (
    <Link to={to} className="block rounded-lg hover:ring-2 hover:ring-blue-200">
      {body}
    </Link>
  ) : (
    body
  );
}

export default function OverviewPage() {
  const { data, error, loading, reload } = useAsync(() => api.stats(), []);

  return (
    <>
      <PageHeader title="Overview" subtitle="Current employee numbers across Innovatech." />
      {loading && !data && <LoadingBlock />}
      {error && !data && <ErrorBox error={error} onRetry={reload} />}
      {data && (
        <div className="space-y-6">
          {data.needs_attention > 0 && (
            <Alert tone="warning" title={`${data.needs_attention} employee${data.needs_attention === 1 ? "" : "s"} need attention`}>
              An onboarding or offboarding did not complete in Active Directory. Review{" "}
              <Link className="font-medium underline" to="/employees?status=provisioning_failed">
                failed onboardings
              </Link>{" "}
              and{" "}
              <Link className="font-medium underline" to="/employees?status=offboarding_failed">
                failed offboardings
              </Link>
              .
            </Alert>
          )}

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard label="Total employees" value={data.total_employees} to="/employees" />
            <StatCard label="Active" value={data.by_status.active ?? 0} to="/employees?status=active" />
            <StatCard label="Offboarded" value={data.by_status.offboarded ?? 0} to="/employees?status=offboarded" />
            <StatCard label="Need attention" value={data.needs_attention} tone="red" />
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card title="Employees by department">
              <ul className="space-y-3">
                {DEPARTMENTS.map((d) => {
                  const n = data.by_department[d] ?? 0;
                  const pct = data.total_employees ? Math.round((n / data.total_employees) * 100) : 0;
                  return (
                    <li key={d}>
                      <div className="mb-1 flex justify-between text-sm">
                        <Link to={`/employees?department=${d}`} className="font-medium text-slate-800 hover:underline">
                          {d}
                        </Link>
                        <span className="text-slate-600">{n}</span>
                      </div>
                      <div className="h-2 rounded bg-slate-100">
                        <div className="h-2 rounded bg-blue-600" style={{ width: `${pct}%` }} />
                      </div>
                    </li>
                  );
                })}
              </ul>
            </Card>

            <Card title="Employees by status">
              <table className="w-full text-sm">
                <tbody>
                  {EMPLOYEE_STATUSES.map((s) => (
                    <tr key={s} className="border-b border-slate-100 last:border-0">
                      <td className="py-2 text-slate-700">{STATUS_LABEL[s]}</td>
                      <td className="py-2 text-right font-medium text-slate-900">{data.by_status[s] ?? 0}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Card>
          </div>
        </div>
      )}
    </>
  );
}
