// Mirrors backend/app/schemas/* and backend/app/models/enums.py exactly.

export type Department = "IT" | "HR" | "Finance" | "Sales";
export const DEPARTMENTS: Department[] = ["IT", "HR", "Finance", "Sales"];

export type EmployeeStatus =
  | "pending"
  | "active"
  | "provisioning_failed"
  | "offboarding"
  | "offboarded"
  | "offboarding_failed";
export const EMPLOYEE_STATUSES: EmployeeStatus[] = [
  "pending",
  "active",
  "provisioning_failed",
  "offboarding",
  "offboarded",
  "offboarding_failed",
];

export type ADOperationType = "create_account" | "disable_account";
export type ADOperationStatus = "pending" | "succeeded" | "failed" | "partial";
export type Outcome = "success" | "failure";
export type Role = "hr_admin" | "it_admin";

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number; // seconds
}

export interface Me {
  username: string;
  roles: Role[];
}

export interface Employee {
  id: string;
  username: string;
  first_name: string;
  last_name: string;
  department: Department;
  job_title: string;
  start_date: string; // YYYY-MM-DD
  manager: string | null;
  status: EmployeeStatus;
  created_by: string;
  created_at: string;
  updated_at: string;
  offboarded_at: string | null;
  offboarded_by: string | null;
}

export interface ADStep {
  step: string;
  ok: boolean;
  message: string;
}

export interface ADOperation {
  id: string;
  operation: ADOperationType;
  status: ADOperationStatus;
  requested_by: string;
  error_summary: string | null;
  started_at: string;
  finished_at: string | null;
  /** Only populated for IT administrators; null for everyone else. */
  steps: ADStep[] | null;
}

export interface EmployeeDetail extends Employee {
  ad_operations: ADOperation[];
}

export interface LifecycleResult {
  employee: Employee;
  operation: ADOperation;
  /** Present once, only after a fully successful onboarding. */
  temporary_password: string | null;
}

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface EmployeeCreate {
  first_name: string;
  last_name: string;
  department: Department;
  job_title: string;
  start_date: string;
  manager?: string | null;
}

export interface AuditLog {
  id: string;
  timestamp: string;
  actor: string;
  action: string;
  target_type: string;
  target_id: string | null;
  outcome: Outcome;
  detail: Record<string, unknown> | null;
}

export interface DepartmentInfo {
  name: Department;
  group: string;
  employee_count: number;
  active_count: number;
}

export interface Stats {
  total_employees: number;
  by_status: Record<string, number>;
  by_department: Record<string, number>;
  needs_attention: number;
}
