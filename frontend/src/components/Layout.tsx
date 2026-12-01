import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../auth";
import { can } from "../api";

export default function Layout() {
  const { user, meta, signOut } = useAuth();
  const links = [
    { to: "/", label: "Dashboard", end: true, show: true },
    { to: "/quotations/new", label: "New quotation", show: can(user, "quotation.create") },
    { to: "/quotations", label: "Quotations", end: true, show: can(user, "quotation.history") },
    { to: "/customers", label: "Customers", show: true },
    { to: "/employees", label: "Employees", show: can(user, "admin.employees") },
  ];
  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">
          <strong>{meta?.company.short_name ?? "Nirmaan"}</strong>
          <span>Quotation Master</span>
        </div>
        <nav className="nav" aria-label="Main">
          {links.filter((l) => l.show).map((l) => (
            <NavLink key={l.to} to={l.to} end={l.end}>
              {l.label}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-foot">
          <NavLink to="/account" className="who" style={{ color: "#fff" }}>
            {user?.full_name}
          </NavLink>
          <div className="small" style={{ opacity: 0.75 }}>
            {user?.employee_id} · {user?.role}
          </div>
          <button type="button" onClick={() => void signOut()}>
            Sign out
          </button>
        </div>
      </aside>
      <main className="main">
        <Outlet />
      </main>
    </div>
  );
}
