import { useEffect, useMemo, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";

interface AdminUser {
  id: string;
  full_name: string;
  email: string;
  role: "seller" | "admin";
  is_active: boolean;
}

const navItems = [
  ["Dashboard", "grid"],
  ["Users", "users"],
  ["Roles & Permissions", "lock"],
  ["Settings", "gear"],
  ["Activity Log", "clock"],
  ["Billing", "card"],
] as const;

function Icon({ name }: { name: string }) {
  const common = "h-4 w-4";
  if (name === "users") return <svg className={common} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7"><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/></svg>;
  if (name === "grid") return <svg className={common} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7"><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/></svg>;
  if (name === "lock") return <svg className={common} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7"><rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>;
  if (name === "gear") return <svg className={common} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06-1.82 1.82-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V20h-2.58v-.18a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06-1.82-1.82.06-.06A1.65 1.65 0 0 0 7.8 15a1.65 1.65 0 0 0-1.51-1H6v-2.58h.29a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06L9.23 6.7l.06.06a1.65 1.65 0 0 0 1.82.33h.01a1.65 1.65 0 0 0 1-1.51V5.4h2.58v.18a1.65 1.65 0 0 0 1 1.51h.01a1.65 1.65 0 0 0 1.82-.33l.06-.06 1.82 1.82-.06.06a1.65 1.65 0 0 0-.33 1.82v.01a1.65 1.65 0 0 0 1.51 1h.18v2.58h-.18a1.65 1.65 0 0 0-1.51 1z"/></svg>;
  if (name === "clock") return <svg className={common} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>;
  if (name === "card") return <svg className={common} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7"><rect x="2" y="5" width="20" height="14" rx="2"/><path d="M2 10h20"/></svg>;
  return <svg className={common} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7"><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/></svg>;
}

export default function AdminDashboard() {
  const navigate = useNavigate();
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [search, setSearch] = useState("");
  const [roleFilter, setRoleFilter] = useState("All");
  const [statusFilter, setStatusFilter] = useState("All");
  const [showAddUser, setShowAddUser] = useState(false);
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [newRole, setNewRole] = useState<"seller" | "admin">("seller");
  const [isActive, setIsActive] = useState(true);
  const [isLoading, setIsLoading] = useState(false);
  const [statusMessage, setStatusMessage] = useState("");

  const fullNameTop = localStorage.getItem("full_name") || "Samrawit Kebede";

  function headers(json = false): HeadersInit {
    const token = localStorage.getItem("access_token");
    return { ...(json ? { "Content-Type": "application/json" } : {}), ...(token ? { Authorization: `Bearer ${token}` } : {}) };
  }

  async function readError(response: Response, fallback: string) {
    try { const body = await response.json(); return body?.error?.message || body?.detail || fallback; } catch { return fallback; }
  }

  async function loadUsers() {
    setIsLoading(true);
    try {
      const response = await fetch("/api/v1/admin/users", { headers: headers() });
      if (!response.ok) throw new Error(await readError(response, "Unable to load users."));
      setUsers((await response.json()) as AdminUser[]);
    } catch (error) {
      setStatusMessage(error instanceof Error ? error.message : "Unable to load users.");
    } finally { setIsLoading(false); }
  }

  useEffect(() => { void loadUsers(); }, []);

  async function createUser(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!email.trim() || password.length < 8) { setStatusMessage("Enter an email and a password with at least 8 characters."); return; }
    setIsLoading(true);
    setStatusMessage("");
    try {
      const response = await fetch("/api/v1/admin/users", {
        method: "POST", headers: headers(true),
        body: JSON.stringify({ full_name: fullName.trim(), email: email.trim(), password, role: newRole, is_active: isActive }),
      });
      if (!response.ok) throw new Error(await readError(response, "Unable to create user."));
      setFullName(""); setEmail(""); setPassword(""); setNewRole("seller"); setIsActive(true); setShowAddUser(false);
      setStatusMessage("User created successfully.");
      await loadUsers();
    } catch (error) { setStatusMessage(error instanceof Error ? error.message : "Unable to create user."); }
    finally { setIsLoading(false); }
  }

  async function updateUser(userId: string, changes: Partial<Pick<AdminUser, "role" | "is_active">>) {
    setIsLoading(true);
    try {
      const response = await fetch(`/api/v1/admin/users/${userId}`, { method: "PATCH", headers: headers(true), body: JSON.stringify(changes) });
      if (!response.ok) throw new Error(await readError(response, "Unable to update user."));
      const updated = (await response.json()) as AdminUser;
      setUsers((current) => current.map((user) => user.id === updated.id ? updated : user));
    } catch (error) { setStatusMessage(error instanceof Error ? error.message : "Unable to update user."); }
    finally { setIsLoading(false); }
  }

  function logout() {
    ["access_token", "token_type", "full_name", "email", "role"].forEach((key) => localStorage.removeItem(key));
    navigate("/sign-in", { replace: true });
  }

  const filteredUsers = useMemo(() => users.filter((user) => {
    const matchesSearch = `${user.full_name} ${user.email}`.toLowerCase().includes(search.toLowerCase());
    const matchesRole = roleFilter === "All" || (roleFilter === "Admin" ? user.role === "admin" : user.role === "seller");
    const matchesStatus = statusFilter === "All" || (statusFilter === "Active" ? user.is_active : !user.is_active);
    return matchesSearch && matchesRole && matchesStatus;
  }), [users, search, roleFilter, statusFilter]);

  return (
    <main className="min-h-screen bg-[#f7f7f5] text-[#202a2d]">
      <aside className="fixed inset-y-0 left-0 z-20 flex w-[240px] flex-col border-r border-[#e7e5de] bg-[#fbfbf9] px-5 py-5">
        <div className="mb-8 flex h-10 items-center gap-3"><div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#08706d] text-white">◆</div><span className="text-[16px] font-bold">Abyssinia Soft</span></div>
        <nav className="flex flex-1 flex-col gap-1">
          {navItems.map(([label, icon]) => (
            <button key={label} type="button" onClick={() => label === "Users" ? undefined : undefined} className={`flex h-10 items-center gap-3 rounded-md px-3 text-left text-[13px] ${label === "Users" ? "bg-[#e2ebe8] font-semibold text-[#08706d]" : "text-[#343c3b]"}`}><Icon name={icon}/>{label}</button>
          ))}
        </nav>
        <div className="flex items-center gap-3 border-t border-[#ece9df] pt-4"><div className="flex h-9 w-9 items-center justify-center rounded-full bg-[#d6e3df] text-[11px] font-bold">SK</div><button type="button" onClick={logout} className="text-[13px] font-semibold">{fullNameTop}</button></div>
      </aside>

      <section className="ml-[240px] min-h-screen">
        <header className="flex h-[72px] items-center justify-end border-b border-[#e7e5de] bg-[#fbfbf9] px-8">
          <div className="mr-6 flex h-10 w-[220px] items-center gap-2 rounded-md border border-[#dfe4df] bg-white px-3 text-[#969994]"><span>⌕</span><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search users..." className="w-full text-[12px] outline-none" /></div>
          <button type="button" className="mr-5 text-[18px] text-[#343c3b]">♧</button>
          <button type="button" onClick={logout} className="flex h-9 w-9 items-center justify-center rounded-full bg-[#d6e3df] text-[10px] font-bold">SK</button>
        </header>

        <div className="px-14 py-10 max-lg:px-8 max-md:px-4">
          <div className="mb-7 border-b border-[#e4e1d8] pb-7">
            <p className="mb-2 text-[10px] font-bold uppercase tracking-[0.08em] text-[#9b9b94]">Admin</p>
            <div className="flex items-start justify-between"><div><h1 className="font-serif text-[31px] leading-none">Users</h1><p className="mt-3 text-[13px] text-[#969994]">Create accounts, reset passwords, and turn access on or off.</p></div><button type="button" onClick={() => setShowAddUser(true)} className="h-12 rounded-md bg-[#08706d] px-6 text-[13px] font-semibold text-white">+&nbsp;&nbsp; Add user</button></div>
          </div>

          {statusMessage && <p className="mb-4 rounded-md border border-[#dfe4df] bg-white px-4 py-3 text-[12px]">{statusMessage}</p>}

          <section className="rounded-xl border border-[#dfe4df] bg-white">
            <div className="flex items-center justify-between gap-4 border-b border-[#ece9df] px-5 py-5"><div className="flex h-11 w-[360px] items-center gap-2 rounded-md border border-[#dfe4df] px-3 text-[#969994] max-sm:w-full"><span>⌕</span><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search users by name or email..." className="w-full text-[13px] outline-none" /></div><div className="flex gap-3"><select value={roleFilter} onChange={(event) => setRoleFilter(event.target.value)} className="h-11 rounded-md border border-[#dfe4df] bg-white px-3 text-[12px]"><option>Role: All</option><option>Role: Admin</option><option>Role: Salesperson</option></select><select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)} className="h-11 rounded-md border border-[#dfe4df] bg-white px-3 text-[12px]"><option>Status: All</option><option>Status: Active</option><option>Status: Disabled</option></select></div></div>

            {filteredUsers.map((user) => (
              <article key={user.id} className="grid min-h-[78px] grid-cols-[1fr_auto] items-center gap-4 border-b border-[#ece9df] px-5 py-3 last:border-b-0">
                <div><p className="text-[13px] font-bold">{user.full_name || "Unnamed user"}</p><p className="mt-1 text-[12px] text-[#969994]">{user.email}</p></div>
                <div className="flex items-center gap-3"><span className="rounded-full border border-[#dfe4df] px-3 py-2 text-[10px] text-[#969994]">{user.role === "admin" ? "Admin" : "Salesperson"}</span><span className={`rounded-full border px-3 py-2 text-[10px] ${user.is_active ? "border-[#08706d] text-[#08706d]" : "border-[#5c5c5c] text-[#343c3b]"}`}>{user.is_active ? "Active" : "Disabled"}</span><button type="button" onClick={() => setStatusMessage("Password reset requires a backend password-reset endpoint.")} className="h-11 rounded-md border border-[#dfe4df] bg-white px-5 text-[12px] font-semibold">Reset password</button><button type="button" disabled={isLoading} onClick={() => void updateUser(user.id, { is_active: !user.is_active })} className="h-11 min-w-[82px] rounded-md border border-[#dfe4df] bg-white px-4 text-[12px] font-semibold">{user.is_active ? "Disable" : "Enable"}</button></div>
              </article>
            ))}

            <div className="flex h-12 items-center justify-between px-5 text-[12px] text-[#969994]"><span>Showing {filteredUsers.length} of {users.length} users</span><div className="flex items-center gap-4"><button type="button" className="text-[18px]">‹</button><span className="text-[#343c3b]">1</span><button type="button" className="text-[18px]">›</button></div></div>
          </section>
        </div>
      </section>

      {showAddUser && <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#202a2d]/30 px-4"><section className="w-full max-w-[440px] rounded-xl border border-[#dfe4df] bg-[#fcfaf7] p-6 shadow-xl"><div className="mb-5 flex items-center justify-between"><h2 className="font-serif text-[22px]">Add user</h2><button type="button" onClick={() => setShowAddUser(false)} className="text-[18px] text-[#969994]">×</button></div><form onSubmit={createUser} className="grid gap-3"><label className="text-[10px] font-bold uppercase text-[#858b87]">Full name<input value={fullName} onChange={(event) => setFullName(event.target.value)} className="mt-2 h-11 w-full rounded-md border border-[#dfe4df] bg-white px-3 text-[12px] outline-none" /></label><label className="text-[10px] font-bold uppercase text-[#858b87]">Email<input type="email" value={email} onChange={(event) => setEmail(event.target.value)} className="mt-2 h-11 w-full rounded-md border border-[#dfe4df] bg-white px-3 text-[12px] outline-none" /></label><label className="text-[10px] font-bold uppercase text-[#858b87]">Password<input type="password" value={password} onChange={(event) => setPassword(event.target.value)} className="mt-2 h-11 w-full rounded-md border border-[#dfe4df] bg-white px-3 text-[12px] outline-none" /></label><div className="grid grid-cols-2 gap-3"><label className="text-[10px] font-bold uppercase text-[#858b87]">Role<select value={newRole} onChange={(event) => setNewRole(event.target.value as "seller" | "admin")} className="mt-2 h-11 w-full rounded-md border border-[#dfe4df] bg-white px-3 text-[12px]"><option value="seller">Salesperson</option><option value="admin">Admin</option></select></label><label className="flex h-11 items-end gap-2 pb-3 text-[12px]"><input type="checkbox" checked={isActive} onChange={(event) => setIsActive(event.target.checked)} />Active</label></div><div className="mt-2 flex justify-end gap-2"><button type="button" onClick={() => setShowAddUser(false)} className="h-11 rounded-md border border-[#dfe4df] bg-white px-5 text-[12px] font-semibold">Cancel</button><button type="submit" disabled={isLoading} className="h-11 rounded-md bg-[#08706d] px-5 text-[12px] font-semibold text-white disabled:opacity-70">Add user</button></div></form></section></div>}
    </main>
  );
}
