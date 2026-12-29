import { useEffect, useState, type FormEvent, type InputHTMLAttributes } from "react";
import { Navigate, NavLink, useNavigate } from "react-router-dom";
import logo from "../assets/logo.png";

interface AdminUser {
  id: string;
  full_name: string;
  email: string;
  phone_number: string | null;
  company_name: string;
  company_role: string;
  role: "seller" | "admin";
  is_active: boolean;
}

const emptyForm = {
  full_name: "", email: "", phone_number: "", company_name: "", company_role: "",
  password: "", role: "seller" as AdminUser["role"], is_active: true,
};

const button = "h-10 rounded-md border border-[var(--line)] bg-white px-4 text-[12px] font-semibold text-[var(--ink)] disabled:opacity-50";
const primary = "h-10 rounded-md bg-[var(--accent)] px-5 text-[12px] font-semibold text-white disabled:opacity-60";
const input = "mt-1 h-10 w-full rounded-md border border-[var(--line)] bg-white px-3 text-[13px] outline-none";

async function api<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const res = await fetch(`/api/v1${path}`, {
    method,
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${localStorage.getItem("access_token")}`,
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const detail = data?.error?.details?.[0]?.msg?.replace("Value error, ", "");
    throw new Error(detail || data?.error?.message || `Request failed (${res.status}).`);
  }
  return data as T;
}

export default function Admin() {
  const navigate = useNavigate();
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [search, setSearch] = useState("");
  const [form, setForm] = useState(emptyForm);
  const [showForm, setShowForm] = useState(false);
  const [busy, setBusy] = useState(true);
  const [message, setMessage] = useState("");
  const token = localStorage.getItem("access_token");
  const isAdmin = localStorage.getItem("role") === "admin";
  const myEmail = localStorage.getItem("email");
  const myName = localStorage.getItem("full_name") || "Administrator";

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setMessage("");
    try {
      await action();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Something went wrong.");
    } finally {
      setBusy(false);
    }
  }

  const loadUsers = async () => api<AdminUser[]>("/admin/users?limit=100");

  useEffect(() => {
    if (!token || !isAdmin) return;

    let cancelled = false;
    api<AdminUser[]>("/admin/users?limit=100")
      .then((loadedUsers) => {
        if (!cancelled) setUsers(loadedUsers);
      })
      .catch((error: unknown) => {
        if (!cancelled) setMessage(error instanceof Error ? error.message : "Something went wrong.");
      })
      .finally(() => {
        if (!cancelled) setBusy(false);
      });

    return () => {
      cancelled = true;
    };
  }, [isAdmin, token]);

  // The backend enforces admin access; this only keeps others off the screen.
  if (!token || !isAdmin) return <Navigate to="/admin/login" replace />;

  function createUser(event: FormEvent) {
    event.preventDefault();
    void run(async () => {
      await api("/admin/users", "POST", { ...form, phone_number: form.phone_number.trim() || null });
      setForm(emptyForm);
      setShowForm(false);
      setUsers(await loadUsers());
      setMessage("User created.");
    });
  }

  function update(user: AdminUser, changes: Partial<Pick<AdminUser, "role" | "is_active">>, question: string) {
    if (!window.confirm(question)) return;
    void run(async () => {
      const updated = await api<AdminUser>(`/admin/users/${user.id}`, "PATCH", changes);
      setUsers((current) => current.map((item) => (item.id === updated.id ? updated : item)));
      setMessage("User updated.");
    });
  }

  function sendReset(user: AdminUser) {
    if (!window.confirm(`Email a password reset link to ${user.email}?`)) return;
    void run(async () => {
      await api("/auth/forgot-password", "POST", { email: user.email });
      setMessage("Reset link requested.");
    });
  }

  function logout() {
    ["access_token", "token_type", "full_name", "email", "role"].forEach((key) => localStorage.removeItem(key));
    navigate("/admin/login", { replace: true });
  }

  const field = (key: keyof typeof emptyForm, label: string, props: InputHTMLAttributes<HTMLInputElement> = {}) => (
    <label className="block text-[11px] font-bold text-(--muted)">
      {label}
      <input className={input} {...props} value={String(form[key])} onChange={(e) => setForm({ ...form, [key]: e.target.value })} />
    </label>
  );

  const term = search.trim().toLowerCase();
  const visible = users.filter((u) => `${u.full_name} ${u.email} ${u.company_name}`.toLowerCase().includes(term));

  return (
    <div className="admin-shell">
      <aside className="admin-sidebar">
        <div className="admin-brand"><img src={logo} alt="GetLeads" /></div>
        <p className="admin-sidebar-label">Admin panel</p>
        <nav className="admin-nav" aria-label="Admin navigation">
          <NavLink to="/admin" end className={({ isActive }) => isActive ? "admin-nav-link active" : "admin-nav-link"}>
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M16 20v-1.5a4 4 0 0 0-4-4H7a4 4 0 0 0-4 4V20M9.5 10.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7ZM17 11h4m-2-2v4" />
            </svg>
            Users
          </NavLink>
        </nav>
        <div className="admin-account">
          <span className="admin-avatar">{myName.slice(0, 1).toUpperCase()}</span>
          <div className="admin-account-details">
            <strong>{myName}</strong>
            <span>{myEmail}</span>
          </div>
          <button type="button" className="admin-logout" onClick={logout}>Log out</button>
        </div>
      </aside>

      <main className="admin-main">
       <div className="admin-content">
        <header className="mb-5 flex flex-wrap items-start justify-between gap-4">
          <div>
            <h1 className="text-[30px]">Users</h1>
            <p className="text-[13px] text-(--muted)">
              {users.length} accounts, {users.filter((u) => u.is_active).length} active
            </p>
          </div>
          <div className="flex gap-2">
            <button type="button" className={primary} onClick={() => setShowForm(!showForm)}>
              {showForm ? "Close form" : "Add user"}
            </button>
          </div>
        </header>

        {message && <p role="status" className="mb-4 rounded-md border border-(--line) bg-white px-4 py-3 text-[12px]">{message}</p>}

        {showForm && (
          <form onSubmit={createUser} className="mb-5 grid grid-cols-2 gap-3 rounded-xl border border-(--line) bg-(--surface) p-5 max-sm:grid-cols-1">
            {field("full_name", "Full name", { maxLength: 100 })}
            {field("email", "Email", { type: "email", required: true })}
            {field("phone_number", "Phone number", { type: "tel", maxLength: 20 })}
            {field("company_name", "Company name", { maxLength: 150 })}
            {field("company_role", "Company role", { maxLength: 100 })}
            {field("password", "Password (8+, letter and number)", { type: "password", required: true, minLength: 8, autoComplete: "new-password" })}
            <label className="block text-[11px] font-bold text-(--muted)">
              Account type
              <select className={input} value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value as AdminUser["role"] })}>
                <option value="seller">Salesperson</option>
                <option value="admin">Admin</option>
              </select>
            </label>
            <label className="flex items-end gap-2 pb-3 text-[12px]">
              <input type="checkbox" checked={form.is_active} onChange={(e) => setForm({ ...form, is_active: e.target.checked })} />
              Active
            </label>
            <button type="submit" className={primary} disabled={busy}>Create user</button>
          </form>
        )}

        <input aria-label="Search users" placeholder="Search name, email or company" className={`${input} mb-4`} value={search} onChange={(e) => setSearch(e.target.value)} />

        <section className="overflow-hidden rounded-xl border border-(--line) bg-(--surface)">
          {visible.map((user) => {
            const isMe = user.email === myEmail;
            return (
              <article key={user.id} className="flex flex-wrap items-center justify-between gap-3 border-b border-(--line) px-5 py-3 last:border-b-0">
                <div className="min-w-0">
                  <p className="text-[13px] font-bold">{user.full_name || "Unnamed user"}{isMe ? " (you)" : ""}</p>
                  <p className="text-[12px] text-(--muted)">{[user.email, user.phone_number, user.company_name].filter(Boolean).join(" · ")}</p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <select
                    aria-label={`Account type for ${user.email}`}
                    className={button}
                    value={user.role}
                    disabled={busy || isMe}
                    onChange={(e) => update(user, { role: e.target.value as AdminUser["role"] }, `Change ${user.email} to ${e.target.value}?`)}
                  >
                    <option value="seller">Salesperson</option>
                    <option value="admin">Admin</option>
                  </select>
                  <button type="button" className={button} disabled={busy} onClick={() => sendReset(user)}>Send reset link</button>
                  <button
                    type="button"
                    className={user.is_active ? button : primary}
                    disabled={busy || isMe}
                    onClick={() => update(user, { is_active: !user.is_active }, `${user.is_active ? "Disable" : "Enable"} ${user.email}?`)}
                  >
                    {user.is_active ? "Disable" : "Enable"}
                  </button>
                </div>
              </article>
            );
          })}
          {visible.length === 0 && (
            <p className="px-5 py-8 text-center text-[12px] text-(--muted)">{busy ? "Loading…" : "No users found."}</p>
          )}
        </section>
       </div>
      </main>
    </div>
  );
}
