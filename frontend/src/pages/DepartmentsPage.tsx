import { Link } from "react-router-dom";
import { api } from "../api/client";
import { Card, ErrorBox, LoadingBlock, PageHeader } from "../components/ui";
import { useAsync } from "../hooks/useAsync";

export default function DepartmentsPage() {
  const { data, error, loading, reload } = useAsync(() => api.departments(), []);

  return (
    <>
      <PageHeader title="Departments" subtitle="Approved departments and the Active Directory group each one maps to." />
      {loading && !data && <LoadingBlock />}
      {error && !data && <ErrorBox error={error} onRetry={reload} />}
      {data && (
        <div className="grid gap-4 sm:grid-cols-2">
          {data.map((d) => (
            <Card key={d.name}>
              <div className="flex items-start justify-between">
                <div>
                  <h2 className="text-lg font-semibold text-slate-900">{d.name}</h2>
                  <p className="mt-1 text-xs text-slate-500">
                    AD group <code className="rounded bg-slate-100 px-1 py-0.5">{d.group}</code>
                  </p>
                </div>
                <Link to={`/employees?department=${d.name}`} className="text-sm font-medium text-blue-700 hover:underline">
                  View employees
                </Link>
              </div>
              <dl className="mt-4 grid grid-cols-2 gap-4">
                <div>
                  <dt className="text-xs text-slate-500">All employees</dt>
                  <dd className="text-2xl font-semibold text-slate-900">{d.employee_count}</dd>
                </div>
                <div>
                  <dt className="text-xs text-slate-500">Active</dt>
                  <dd className="text-2xl font-semibold text-slate-900">{d.active_count}</dd>
                </div>
              </dl>
            </Card>
          ))}
        </div>
      )}
    </>
  );
}
