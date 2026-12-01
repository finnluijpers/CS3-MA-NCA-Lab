import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { Link } from "react-router-dom";
import { ApiError, api } from "../api/client";
import { useToast } from "../components/Toasts";
import {
  Alert,
  Button,
  Card,
  Field,
  Modal,
  OperationBadge,
  PageHeader,
  inputClass,
} from "../components/ui";
import { DEPARTMENTS } from "../types/api";
import type { Department, LifecycleResult } from "../types/api";

// Same rules as the backend (app/schemas/employee.py). The backend remains authoritative;
// these only give instant feedback.
const NAME_RE = /^\p{L}(?:[\p{L} '\-]){0,63}$/u;
const TEXT_RE = /^[\p{L}\p{N}_][\p{L}\p{N}_ ./(),'+\-]{0,99}$/u;

const FIELDS = ["first_name", "last_name", "department", "job_title", "start_date", "manager"] as const;
type FieldName = (typeof FIELDS)[number];
type Errors = Partial<Record<FieldName | "form", string>>;

interface FormState {
  first_name: string;
  last_name: string;
  department: Department | "";
  job_title: string;
  start_date: string;
  manager: string;
}

function localDate(offsetDays = 0): string {
  const d = new Date();
  d.setDate(d.getDate() + offsetDays);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

const emptyForm = (): FormState => ({
  first_name: "",
  last_name: "",
  department: "",
  job_title: "",
  start_date: localDate(),
  manager: "",
});

function validate(f: FormState): Errors {
  const e: Errors = {};
  const first = f.first_name.trim();
  const last = f.last_name.trim();
  const title = f.job_title.trim();
  const manager = f.manager.trim();
  if (!first) e.first_name = "First name is required.";
  else if (!NAME_RE.test(first)) e.first_name = "Use letters, spaces, apostrophes and hyphens only.";
  if (!last) e.last_name = "Last name is required.";
  else if (!NAME_RE.test(last)) e.last_name = "Use letters, spaces, apostrophes and hyphens only.";
  if (!f.department) e.department = "Select a department.";
  if (title.length < 2) e.job_title = "Job title is required (at least 2 characters).";
  else if (!TEXT_RE.test(title)) e.job_title = "Contains characters that are not allowed.";
  if (!f.start_date) e.start_date = "Start date is required.";
  else if (f.start_date < localDate(-365) || f.start_date > localDate(730))
    e.start_date = "Must be within one year in the past and two years in the future.";
  if (manager && !TEXT_RE.test(manager)) e.manager = "Contains characters that are not allowed.";
  return e;
}

/** Shows the one-time temporary password. It lives only in this component's props/state. */
function PasswordDialog({ password, username, onClose }: { password: string; username: string; onClose: () => void }) {
  const [visible, setVisible] = useState(false);
  const [copied, setCopied] = useState(false);

  async function copy() {
    try {
      await navigator.clipboard.writeText(password);
      setCopied(true);
    } catch {
      setCopied(false); // clipboard unavailable (e.g. plain HTTP); the user can reveal and copy by hand
    }
  }

  return (
    <Modal title="Temporary password" onClose={onClose} dismissible={false}>
      <p className="text-sm text-slate-700">
        The Active Directory account <strong>{username}</strong> was created. Hand this temporary password to the employee through a
        secure channel. The employee must change it at first sign-in.
      </p>
      <div className="mt-4 flex items-center gap-2">
        <input
          readOnly
          aria-label="Temporary password"
          type={visible ? "text" : "password"}
          value={password}
          className={`${inputClass()} font-mono`}
          onFocus={(e) => e.currentTarget.select()}
        />
        <Button variant="secondary" onClick={() => setVisible((v) => !v)}>
          {visible ? "Hide" : "Show"}
        </Button>
        <Button variant="secondary" onClick={copy}>
          {copied ? "Copied" : "Copy"}
        </Button>
      </div>
      <div className="mt-4">
        <Alert tone="warning" title="This is the only time it is shown">
          The portal does not store it. If it is lost, an administrator must reset the password in Active Directory.
        </Alert>
      </div>
      <div className="mt-6 flex justify-end">
        <Button onClick={onClose}>I have stored it securely</Button>
      </div>
    </Modal>
  );
}

export default function OnboardPage() {
  const { notify } = useToast();
  const [form, setForm] = useState<FormState>(emptyForm);
  const [errors, setErrors] = useState<Errors>({});
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<LifecycleResult | null>(null);
  const [secret, setSecret] = useState<string | null>(null);

  // Drop any password still held in memory if the user navigates away.
  useEffect(() => () => setSecret(null), []);

  const set = (name: FieldName) => (e: { target: { value: string } }) => {
    setForm((f) => ({ ...f, [name]: e.target.value }));
    setErrors((prev) => ({ ...prev, [name]: undefined, form: undefined }));
  };

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    const found = validate(form);
    if (Object.keys(found).length > 0) {
      setErrors(found);
      return;
    }
    setBusy(true);
    setErrors({});
    try {
      const res = await api.createEmployee({
        first_name: form.first_name.trim(),
        last_name: form.last_name.trim(),
        department: form.department as Department,
        job_title: form.job_title.trim(),
        start_date: form.start_date,
        manager: form.manager.trim() || null,
      });
      // Take the password out of the result object right away so it is not kept in `result`.
      const { temporary_password, ...rest } = res;
      setResult({ ...rest, temporary_password: null });
      if (temporary_password) setSecret(temporary_password);

      const name = `${res.employee.first_name} ${res.employee.last_name}`;
      if (res.employee.status === "active") notify("success", `${name} was onboarded.`);
      else notify("error", `${name} was saved, but the Active Directory account was not fully created.`);
    } catch (err) {
      if (err instanceof ApiError && err.status === 422) {
        const next: Errors = {};
        for (const [key, msg] of Object.entries(err.fieldErrors)) {
          if ((FIELDS as readonly string[]).includes(key)) next[key as FieldName] = msg;
          else next.form = msg;
        }
        setErrors(next);
      } else {
        const msg = err instanceof ApiError ? err.message : "Onboarding failed.";
        setErrors({ form: msg });
        notify("error", msg);
      }
    } finally {
      setBusy(false);
    }
  }

  function reset() {
    setForm(emptyForm());
    setErrors({});
    setResult(null);
    setSecret(null);
  }

  const invalid = (n: FieldName) => (errors[n] ? true : undefined);

  if (result) {
    const ok = result.employee.status === "active";
    return (
      <>
        <PageHeader title="Onboard employee" />
        <Card>
          {ok ? (
            <Alert tone="success" title={`${result.employee.first_name} ${result.employee.last_name} was onboarded`}>
              Account <strong>{result.employee.username}</strong> was created in Active Directory and added to the {result.employee.department} and
              employee groups.
            </Alert>
          ) : (
            <Alert tone="error" title="Onboarding did not complete">
              <p>
                The employee was saved as <strong>{result.employee.username}</strong>, but the Active Directory step{" "}
                {result.operation.status === "partial" ? "only partly succeeded" : "failed"}.
              </p>
              {result.operation.error_summary && <p className="mt-2">{result.operation.error_summary}</p>}
            </Alert>
          )}
          <div className="mt-4 flex items-center gap-2 text-sm text-slate-600">
            AD operation: <OperationBadge status={result.operation.status} />
          </div>
          <div className="mt-6 flex gap-3">
            <Link to={`/employees/${result.employee.id}`}>
              <Button variant="secondary">View employee</Button>
            </Link>
            <Button onClick={reset}>Onboard another employee</Button>
          </div>
        </Card>
        {secret && <PasswordDialog password={secret} username={result.employee.username} onClose={() => setSecret(null)} />}
      </>
    );
  }

  return (
    <>
      <PageHeader
        title="Onboard employee"
        subtitle="Creates the employee record and the Active Directory account with the department's groups."
      />
      <Card className="max-w-2xl">
        <form onSubmit={onSubmit} noValidate className="space-y-5">
          {errors.form && <Alert tone="error">{errors.form}</Alert>}
          <div className="grid gap-5 sm:grid-cols-2">
            <Field label="First name" htmlFor="first_name" error={errors.first_name}>
              <input id="first_name" className={inputClass(!!errors.first_name)} value={form.first_name} onChange={set("first_name")} maxLength={64} autoComplete="off" aria-invalid={invalid("first_name")} />
            </Field>
            <Field label="Last name" htmlFor="last_name" error={errors.last_name}>
              <input id="last_name" className={inputClass(!!errors.last_name)} value={form.last_name} onChange={set("last_name")} maxLength={64} autoComplete="off" aria-invalid={invalid("last_name")} />
            </Field>
          </div>
          <div className="grid gap-5 sm:grid-cols-2">
            <Field label="Department" htmlFor="department" error={errors.department}>
              <select id="department" className={inputClass(!!errors.department)} value={form.department} onChange={set("department")} aria-invalid={invalid("department")}>
                <option value="">Select…</option>
                {DEPARTMENTS.map((d) => (
                  <option key={d} value={d}>
                    {d}
                  </option>
                ))}
              </select>
            </Field>
            <Field label="Start date" htmlFor="start_date" error={errors.start_date}>
              <input id="start_date" type="date" className={inputClass(!!errors.start_date)} value={form.start_date} min={localDate(-365)} max={localDate(730)} onChange={set("start_date")} aria-invalid={invalid("start_date")} />
            </Field>
          </div>
          <Field label="Job title" htmlFor="job_title" error={errors.job_title}>
            <input id="job_title" className={inputClass(!!errors.job_title)} value={form.job_title} onChange={set("job_title")} maxLength={100} autoComplete="off" aria-invalid={invalid("job_title")} />
          </Field>
          <Field label="Manager" htmlFor="manager" error={errors.manager} optional hint="Free text for now.">
            <input id="manager" className={inputClass(!!errors.manager)} value={form.manager} onChange={set("manager")} maxLength={100} autoComplete="off" aria-invalid={invalid("manager")} />
          </Field>
          <p className="text-xs text-slate-500">
            The username is generated automatically. A one-time temporary password is shown after the account is created.
          </p>
          <div className="flex justify-end gap-3">
            <Button type="button" variant="secondary" disabled={busy} onClick={reset}>
              Reset
            </Button>
            <Button type="submit" loading={busy}>
              Onboard employee
            </Button>
          </div>
        </form>
      </Card>
    </>
  );
}
