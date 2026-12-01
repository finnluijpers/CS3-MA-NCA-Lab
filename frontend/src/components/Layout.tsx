import { useEffect, useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { Badge, Button, ROLE_LABEL, cx } from "./ui";

const NAV = [
  { to: "/", label: "Overview", end: true },
  { to: "/employees", label: "Employees", end: false },
  { to: "/onboard", label: "Onboard employee", end: false },
  { to: "/departments", label: "Departments", end: false },
  { to: "/audit", label: "Audit log", end: false },
];

export default function Layout() {
  const { user, logout } = useAuth();
  const [open, setOpen] = useState(false);
  const location = useLocation();

  // Close the mobile menu after navigating.
  useEffect(() => setOpen(false), [location.pathname]);

  return (
    <div className="min-h-screen lg:flex">
      <aside
        className={cx(
          "fixed inset-y-0 left-0 z-30 w-64 transform bg-slate-900 text-slate-200 transition-transform lg:static lg:translate-x-0",
          open ? "translate-x-0" : "-translate-x-full",
        )}
      >
        <div className="px-6 py-5">
          <p className="text-lg font-semibold text-white">Innovatech</p>
          <p className="text-xs text-slate-400">HR &amp; IT administration</p>
        </div>
        <nav aria-label="Main" className="px-3">
          {NAV.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                cx(
                  "mb-1 block rounded-md px-3 py-2 text-sm font-medium",
                  isActive ? "bg-slate-700 text-white" : "text-slate-300 hover:bg-slate-800 hover:text-white",
                )
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>
      </aside>

      {open && (
        <div className="fixed inset-0 z-20 bg-slate-900/40 lg:hidden" onClick={() => setOpen(false)} aria-hidden="true" />
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between gap-3 border-b border-slate-200 bg-white px-4 py-3 sm:px-6">
          <button
            type="button"
            className="rounded-md border border-slate-300 px-3 py-1.5 text-sm lg:hidden"
            aria-label="Open navigation"
            aria-expanded={open}
            onClick={() => setOpen((v) => !v)}
          >
            Menu
          </button>
          <div className="ml-auto flex items-center gap-3">
            <div className="text-right text-sm">
              <p className="font-medium text-slate-900">{user?.username}</p>
            </div>
            {user?.roles.map((r) => (
              <Badge key={r} tone="blue">
                {ROLE_LABEL[r] ?? r}
              </Badge>
            ))}
            <Button variant="secondary" onClick={logout}>
              Sign out
            </Button>
          </div>
        </header>
        <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 sm:px-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
