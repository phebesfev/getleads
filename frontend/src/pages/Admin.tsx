import { useEffect, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";

interface AdminUser {
  id: string;
  full_name: string;
  email: string;
  role: "seller" | "admin";
  is_active: boolean;
}

export default function Admin() {
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [showAddUser, setShowAddUser] = useState(false);
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<"seller" | "admin">("seller");
  const [isActive, setIsActive] = useState(true);
  const [statusMessage, setStatusMessage] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const navigate = useNavigate();

  function authHeaders(includeJson = false): HeadersInit {
    const token = localStorage.getItem("access_token");
    return {
      ...(includeJson ? { "Content-Type": "application/json" } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    };
  }

  async function readApiError(response: Response, fallback: string) {
    try {
      const body = await response.json();
      return body?.error?.message || body?.detail || fallback;
    } catch {
      return fallback;
    }
  }

  async function loadUsers() {
    setIsLoading(true);
    setStatusMessage("");
    try {
      const response = await fetch("/api/v1/admin/users", {
        headers: authHeaders(),
      });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to load users."));
      setUsers((await response.json()) as AdminUser[]);
    } catch (caughtError) {
      setStatusMessage(caughtError instanceof Error ? caughtError.message : "Unable to load users.");
    } finally {
      setIsLoading(false);
    }
  }

  useEffect(() => {
    const controller = new AbortController();

    async function load() {
      const token = localStorage.getItem("access_token");
      try {
        const response = await fetch("/api/v1/admin/users", {
          headers: {
            ...(token ? { Authorization: `Bearer ${token}` } : {}),
          },
          signal: controller.signal,
        });
        if (response.ok) setUsers((await response.json()) as AdminUser[]);
      } catch {
        // The page remains usable and can retry actions.
      }
    }

    void load();
    return () => controller.abort();
  }, []);

  async function submitCreateUser(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!email.trim() || password.length < 8) {
      setStatusMessage("A valid email and password of at least 8 characters are required.");
      return;
    }

    setIsLoading(true);
    setStatusMessage("");
    try {
      const response = await fetch("/api/v1/admin/users", {
        method: "POST",
        headers: authHeaders(true),
        body: JSON.stringify({
          full_name: fullName.trim(),
          email: email.trim(),
          password,
          role,
          is_active: isActive,
        }),
      });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to create user."));

      setFullName("");
      setEmail("");
      setPassword("");
      setRole("seller");
      setIsActive(true);
      setStatusMessage("User created successfully.");
      setShowAddUser(false);
      await loadUsers();
    } catch (caughtError) {
      setStatusMessage(caughtError instanceof Error ? caughtError.message : "Unable to create user.");
      setIsLoading(false);
    }
  }

  async function updateUser(userId: string, changes: Partial<Pick<AdminUser, "role" | "is_active">>) {
    setIsLoading(true);
    setStatusMessage("");
    try {
      const response = await fetch(`/api/v1/admin/users/${userId}`, {
        method: "PATCH",
        headers: authHeaders(true),
        body: JSON.stringify(changes),
      });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to update user."));

      const updated = (await response.json()) as AdminUser;
      setUsers((current) => current.map((user) => (user.id === updated.id ? updated : user)));
      setStatusMessage("User updated successfully.");
    } catch (caughtError) {
      setStatusMessage(caughtError instanceof Error ? caughtError.message : "Unable to update user.");
    } finally {
      setIsLoading(false);
    }
  }

  function handleLogout() {
    localStorage.removeItem("access_token");
    localStorage.removeItem("token_type");
    localStorage.removeItem("full_name");
    localStorage.removeItem("email");
    localStorage.removeItem("role");
    navigate("/login", { replace: true });
  }

  return (
    <main className="min-h-screen bg-[var(--bg)] text-[var(--ink)]">
      <div className="mx-auto max-w-[900px] px-5 py-8 max-sm:px-4">
        <div className="mx-auto max-w-[1040px] px-8 py-12 max-md:px-4 max-md:py-8">
          <p className="mb-2 text-[10px] font-bold uppercase tracking-[0.12em] text-[var(--muted)]">Admin</p>
          <div className="mb-5 flex items-start justify-between gap-4">
            <div>
              <h1 className="text-[30px] leading-none tracking-[-0.02em] text-[var(--ink)]">Users</h1>
              <p className="mt-3 text-[13px] text-[var(--muted)]">Create accounts, reset passwords, and turn access on or off.</p>
            </div>
            <div className="flex shrink-0 gap-2">
              <button type="button" onClick={() => setShowAddUser(true)} className="h-12 rounded-md bg-[var(--accent)] px-6 text-[12px] font-semibold text-white">
                Add user
              </button>
              <button type="button" onClick={handleLogout} className="h-12 rounded-md border border-[var(--line)] bg-[var(--surface)] px-5 text-[12px] font-semibold text-[var(--ink)]">
                Logout
              </button>
            </div>
          </div>

          <section className="hidden mb-6 rounded-xl border border-[var(--line)] bg-[var(--surface)] px-5 py-5">
            <h2 className="mb-4 text-[13px] font-semibold">Create user</h2>
            <form onSubmit={submitCreateUser} className="grid grid-cols-[1.2fr_1.2fr_1fr_0.7fr_0.8fr_auto] items-end gap-3 max-lg:grid-cols-2 max-sm:grid-cols-1">
              <label className="block text-[10px] font-bold uppercase tracking-[0.04em] text-[var(--muted)]">
                Full name
                <input value={fullName} onChange={(event) => setFullName(event.target.value)} className="mt-2 h-11 w-full rounded-md border border-[var(--line)] bg-white px-3 text-[12px] normal-case tracking-normal outline-none" />
              </label>
              <label className="block text-[10px] font-bold uppercase tracking-[0.04em] text-[var(--muted)]">
                Email
                <input type="email" value={email} onChange={(event) => setEmail(event.target.value)} className="mt-2 h-11 w-full rounded-md border border-[var(--line)] bg-white px-3 text-[12px] normal-case tracking-normal outline-none" />
              </label>
              <label className="block text-[10px] font-bold uppercase tracking-[0.04em] text-[var(--muted)]">
                Password
                <input type="password" value={password} onChange={(event) => setPassword(event.target.value)} className="mt-2 h-11 w-full rounded-md border border-[var(--line)] bg-white px-3 text-[12px] normal-case tracking-normal outline-none" />
              </label>
              <label className="block text-[10px] font-bold uppercase tracking-[0.04em] text-[var(--muted)]">
                Role
                <select value={role} onChange={(event) => setRole(event.target.value as "seller" | "admin")} className="mt-2 h-11 w-full rounded-md border border-[var(--line)] bg-white px-3 text-[12px] normal-case tracking-normal outline-none">
                  <option value="seller">Seller</option>
                  <option value="admin">Admin</option>
                </select>
              </label>
              <label className="flex h-11 items-center gap-2 text-[12px]">
                <input type="checkbox" checked={isActive} onChange={(event) => setIsActive(event.target.checked)} />
                Active
              </label>
              <button type="submit" disabled={isLoading} className="h-11 rounded-md bg-[var(--accent)] px-5 text-[12px] font-semibold text-white disabled:opacity-70">
                Create
              </button>
            </form>
          </section>

          {statusMessage && (
            <p className="mb-4 rounded-md border border-[var(--line)] bg-white px-4 py-3 text-[12px]">{statusMessage}</p>
          )}

          <section className="mb-6 grid grid-cols-2 gap-4 rounded-xl border border-[var(--line)] bg-[var(--surface)] px-5 py-4 max-sm:grid-cols-1">
            <div>
              <p className="text-[10px] font-bold uppercase tracking-[0.04em] text-[var(--muted)]">Admin email</p>
              <p className="mt-2 text-[12px] font-semibold text-[var(--ink)]">admin@example.com</p>
            </div>
            <div>
              <p className="text-[10px] font-bold uppercase tracking-[0.04em] text-[var(--muted)]">Admin password</p>
              <p className="mt-2 text-[12px] font-semibold text-[var(--ink)]">adminpassword123</p>
            </div>
          </section>

          <section className="overflow-hidden rounded-xl border border-[var(--line)] bg-[var(--surface)]">
            <div className="grid grid-cols-[1.4fr_1.4fr_0.8fr_0.8fr] border-b border-[var(--line)] px-5 py-3 text-[10px] font-bold uppercase tracking-[0.04em] text-[var(--muted)] max-md:hidden">
            </div>
            {users.map((user) => (
              <article key={user.id} className="grid min-h-[78px] grid-cols-[1fr_auto] items-center gap-4 border-b border-[var(--line)] px-6 py-3 last:border-b-0 max-md:grid-cols-1">
                <div className="min-w-0">
                  <p className="truncate text-[13px] font-bold">{user.full_name || "Unnamed user"}</p>
                  <p className="mt-1 truncate text-[12px] text-[var(--muted)]">{user.email}</p>
                </div>
                <div className="flex items-center gap-2 max-md:w-full max-md:flex-wrap">
                  <span className="h-8 rounded-full border border-[var(--line)] bg-white px-3 py-2 text-[10px] text-[var(--muted)]">{user.role === "admin" ? "Admin" : "Salesperson"}</span>
                  <span className={`h-8 rounded-full border px-3 py-2 text-[10px] font-semibold ${user.is_active ? "border-[var(--accent)] text-[var(--accent)]" : "border-[var(--muted)] text-[var(--muted)]"}`}>{user.is_active ? "Active" : "Disabled"}</span>
                  <button type="button" onClick={() => setStatusMessage("Password reset is not currently available from this page.")} className="h-11 rounded-md border border-[var(--line)] bg-white px-5 text-[12px] font-semibold text-[var(--ink)]">Reset password</button>
                  <button type="button" disabled={isLoading} onClick={() => void updateUser(user.id, { is_active: !user.is_active })} className={`h-11 rounded-md border px-5 text-[12px] font-semibold ${user.is_active ? "border-[var(--line)] bg-white text-[var(--ink)]" : "border-[var(--accent)] bg-[var(--accent)] text-white"}`}>{user.is_active ? "Disable" : "Enable"}</button>
                </div>
              </article>
            ))}
            {!isLoading && users.length === 0 && (
              <p className="px-5 py-8 text-center text-[12px] text-[var(--muted)]">No users found.</p>
            )}
          </section>

          {showAddUser && (
            <div className="fixed inset-0 z-50 flex items-center justify-center bg-[var(--ink)]/30 px-4">
              <section className="w-full max-w-[440px] rounded-xl border border-[var(--line)] bg-[var(--surface)] p-6 shadow-xl">
                <div className="mb-5 flex items-center justify-between">
                  <h2 className="text-[22px]">Add user</h2>
                  <button type="button" onClick={() => setShowAddUser(false)} className="text-[18px] text-[var(--muted)]">
                    ×
                  </button>
                </div>
                <form onSubmit={submitCreateUser} className="grid gap-3">
                  <label className="text-[10px] font-bold uppercase tracking-[0.04em] text-[var(--muted)]">
                    Full name
                    <input value={fullName} onChange={(event) => setFullName(event.target.value)} className="mt-2 h-11 w-full rounded-md border border-[var(--line)] bg-white px-3 text-[12px] normal-case tracking-normal outline-none" />
                  </label>
                  <label className="text-[10px] font-bold uppercase tracking-[0.04em] text-[var(--muted)]">
                    Email
                    <input type="email" value={email} onChange={(event) => setEmail(event.target.value)} className="mt-2 h-11 w-full rounded-md border border-[var(--line)] bg-white px-3 text-[12px] normal-case tracking-normal outline-none" />
                  </label>
                  <label className="text-[10px] font-bold uppercase tracking-[0.04em] text-[var(--muted)]">
                    Password
                    <input type="password" value={password} onChange={(event) => setPassword(event.target.value)} className="mt-2 h-11 w-full rounded-md border border-[var(--line)] bg-white px-3 text-[12px] normal-case tracking-normal outline-none" />
                  </label>
                  <div className="grid grid-cols-2 gap-3">
                    <label className="text-[10px] font-bold uppercase tracking-[0.04em] text-[var(--muted)]">
                      Role
                      <select value={role} onChange={(event) => setRole(event.target.value as "seller" | "admin")} className="mt-2 h-11 w-full rounded-md border border-[var(--line)] bg-white px-3 text-[12px] normal-case tracking-normal outline-none">
                        <option value="seller">Salesperson</option>
                        <option value="admin">Admin</option>
                      </select>
                    </label>
                    <label className="flex h-11 items-end gap-2 pb-3 text-[12px]">
                      <input type="checkbox" checked={isActive} onChange={(event) => setIsActive(event.target.checked)} />
                      Active
                    </label>
                  </div>
                  <div className="mt-2 flex justify-end gap-2">
                    <button type="button" onClick={() => setShowAddUser(false)} className="h-11 rounded-md border border-[var(--line)] bg-white px-5 text-[12px] font-semibold">
                      Cancel
                    </button>
                    <button type="submit" disabled={isLoading} className="h-11 rounded-md bg-[var(--accent)] px-5 text-[12px] font-semibold text-white disabled:opacity-70">
                      Add user
                    </button>
                  </div>
                </form>
              </section>
            </div>
          )}
        </div>
      </div>
    </main>
  );
}
