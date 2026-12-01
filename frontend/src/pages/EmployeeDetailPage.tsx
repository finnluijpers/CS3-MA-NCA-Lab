import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ApiError, api } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { useToast } from "../components/Toasts";
import {
  Alert,
  Button,
  Card,
  ErrorBox,
  LoadingBlock,
  Modal,
  OperationBadge,
  PageHeader,
  StatusBadge,
  formatDate,
  formatDateTime,
} from "../components/ui";
import { useAsync } from "../hooks/useAsync";
import type { ADOperation, EmployeeDetail } from "../types/api";

function Info({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-xs text-slate-500">{label}</dt>
      <dd className="mt-0.5 text-sm text-slate-900">{value}</dd>
    </div>
  );
}

const OPERATION_LABEL = { create_account: "Create AD account", disable_account: "Disable AD account" } as const;

function OperationItem({ op }: { op: ADOperation }) {
  return (
    <li className="rounded-md border border-slate-200 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm font-medium text-slate-900">{OPERATION_LABEL[op.operation]}</p>
        <OperationBadge status={op.status} />
      </div>
      <p className="mt-1 text-xs text-slate-500">
        Requested by {op.requested_by} · {formatDateTime(op.started_at)}
        {op.finished_at ? ` · finished ${formatDateTime(op.finished_at)}` : ""}
      </p>
      {op.error_summary && (
        <p className="mt-2 rounded bg-amber-50 p-2 text-sm text-amber-900">{op.error_summary}</p>
      )}
      {op.steps && op.steps.length > 0 && (
        <ul className="mt-3 space-y-1 text-sm">
          {op.steps.map((s, i) => (
            <li key={i} className="flex gap-2">
              <span className={s.ok ? "text-green-700" : "text-red-700"} aria-label={s.ok ? "succeeded" : "failed"}>
                {s.ok ? "✓" : "✗"}
              </span>
              <span className="text-slate-700">
                <span className="font-mono text-xs">{s.step}</span>
                {s.message ? ` — ${s.message}` : ""}
              </span>
            </li>
          ))}
        </ul>
      )}
    </li>
  );
}

export default function EmployeeDetailPage() {
  const { id = "" } = useParams();
  const { hasRole } = useAuth();
  const { notify } = useToast();
  const { data, error, loading, reload } = useAsync(() => api.employee(id), [id]);

  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);

  async function offboard(employee: EmployeeDetail) {
    setBusy(true);
    try {
      const result = await api.offboard(employee.id);
      const name = `${result.employee.first_name} ${result.employee.last_name}`;
      if (result.employee.status === "offboarded") {
        notify("success", `${name} has been offboarded and the AD account disabled.`);
      } else {
        notify(
          "error",
          `Offboarding of ${name} did not complete. ${result.operation.error_summary ?? "Review the account in Active Directory."}`,
        );
      }
    } catch (err) {
      notify("error", err instanceof ApiError ? err.message : "Offboarding failed.");
    } finally {
      setBusy(false);
      setConfirming(false);
      reload(); // always refresh: the status may have changed even when the request errored
    }
  }

  if (loading && !data) return <LoadingBlock />;
  if (error && !data) {
    return (
      <>
        <PageHeader title="Employee" />
        {error.status === 404 ? <Alert tone="error" title="Employee not found" /> : <ErrorBox error={error} onRetry={reload} />}
        <Link to="/employees" className="mt-4 inline-block text-sm font-medium text-blue-700 hover:underline">
          ← Back to employees
        </Link>
      </>
    );
  }
  if (!data) return null;

  const canOffboard = data.status === "active" || data.status === "offboarding_failed";
  const isRetry = data.status === "offboarding_failed";
  const fullName = `${data.first_name} ${data.last_name}`;

  return (
    <>
      <Link to="/employees" className="mb-3 inline-block text-sm font-medium text-blue-700 hover:underline">
        ← Back to employees
      </Link>
      <PageHeader
        title={fullName}
        subtitle={`${data.job_title} · ${data.department}`}
        action={
          <div className="flex items-center gap-3">
            <StatusBadge status={data.status} />
            {canOffboard && (
              <Button variant="danger" onClick={() => setConfirming(true)}>
                {isRetry ? "Retry offboarding" : "Offboard"}
              </Button>
            )}
          </div>
        }
      />

      {data.status === "provisioning_failed" && (
        <div className="mb-6">
          <Alert tone="error" title="Account creation did not complete">
            The Active Directory account may be missing or incomplete. Review the operation below and check Active Directory.
            Retrying a failed onboarding is not supported yet.
          </Alert>
        </div>
      )}
      {data.status === "offboarding_failed" && (
        <div className="mb-6">
          <Alert tone="error" title="Offboarding did not complete">
            The account may still be enabled or in groups. Review the operation below, then retry.
          </Alert>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        <Card title="Details" className="lg:col-span-1">
          <dl className="grid gap-4">
            <Info label="Username" value={data.username} />
            <Info label="Department" value={data.department} />
            <Info label="Job title" value={data.job_title} />
            <Info label="Start date" value={formatDate(data.start_date)} />
            <Info label="Manager" value={data.manager ?? "—"} />
            <Info label="Created" value={`${formatDateTime(data.created_at)} by ${data.created_by}`} />
            {data.offboarded_at && (
              <Info label="Offboarded" value={`${formatDateTime(data.offboarded_at)} by ${data.offboarded_by ?? "unknown"}`} />
            )}
          </dl>
        </Card>

        <Card title="Active Directory operations" className="lg:col-span-2">
          {data.ad_operations.length === 0 ? (
            <p className="text-sm text-slate-500">No operations recorded.</p>
          ) : (
            <ul className="space-y-3">
              {data.ad_operations.map((op) => (
                <OperationItem key={op.id} op={op} />
              ))}
            </ul>
          )}
          {!hasRole("it_admin") && (
            <p className="mt-4 text-xs text-slate-500">Technical step details are visible to IT administrators.</p>
          )}
        </Card>
      </div>

      {confirming && (
        <Modal title={isRetry ? "Retry offboarding?" : "Offboard employee?"} onClose={() => !busy && setConfirming(false)} dismissible={!busy}>
          <p className="text-sm text-slate-700">
            This will disable the Active Directory account <strong>{data.username}</strong> and remove its group memberships.
            {" "}The employee record stays in the portal for audit history.
          </p>
          <p className="mt-2 text-sm font-medium text-slate-900">{fullName} will lose access to company systems.</p>
          <div className="mt-6 flex justify-end gap-3">
            <Button variant="secondary" disabled={busy} onClick={() => setConfirming(false)}>
              Cancel
            </Button>
            <Button variant="danger" loading={busy} onClick={() => offboard(data)}>
              {isRetry ? "Retry offboarding" : "Confirm offboarding"}
            </Button>
          </div>
        </Modal>
      )}
    </>
  );
}
