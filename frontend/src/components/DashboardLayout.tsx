import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";

const links = [
	{ to: "/overview", label: "Overview", icon: "overview" },
	{ to: "/today", label: "Today", icon: "today" },
	{ to: "/find", label: "Find prospects", icon: "search" },
	{ to: "/icps", label: "Saved profiles", icon: "icps" },
	{ to: "/outreach", label: "Prospect workspace", icon: "outreach" },
	{ to: "/contacted", label: "Contacted people", icon: "contacted" },
	{ to: "/results", label: "Search history", icon: "history" },
	{ to: "/settings", label: "Administration", icon: "settings" },
];

function NavIcon({ name }: { name: string }) {
	const common = {
		fill: "none",
		stroke: "currentColor",
		strokeWidth: 1.7,
		strokeLinecap: "round" as const,
		strokeLinejoin: "round" as const,
	};
	return (
		<svg
			className="nav-icon"
			viewBox="0 0 24 24"
			aria-hidden="true"
			{...common}
		>
			{name === "overview" && (
				<>
					<rect x="3.5" y="3.5" width="7" height="7" rx="1.5" />
					<rect x="13.5" y="3.5" width="7" height="7" rx="1.5" />
					<rect x="3.5" y="13.5" width="7" height="7" rx="1.5" />
					<rect x="13.5" y="13.5" width="7" height="7" rx="1.5" />
				</>
			)}
			{name === "today" && (
				<>
					<rect x="4" y="5.5" width="16" height="15" rx="2" />
					<path d="M8 3.5v4M16 3.5v4M4 10h16M8 14h3m-3 3h6" />
				</>
			)}
			{name === "search" && (
				<>
					<circle cx="10.8" cy="10.8" r="6.5" />
					<path d="m16 16 4.3 4.3" />
				</>
			)}
			{name === "icps" && (
				<>
					<path d="M7 4.5h10a1.5 1.5 0 0 1 1.5 1.5v13l-3.2-2.1L12 19l-3.3-2.1L5.5 19V6A1.5 1.5 0 0 1 7 4.5Z" />
					<path d="M9 9h6M9 12.5h6" />
				</>
			)}
			{name === "history" && (
				<>
					<path d="M3.8 11a8.2 8.2 0 1 1 .8 4.8" />
					<path d="M3.5 5.4v5.3h5.3M12 7.5v5l3.2 1.8" />
				</>
			)}
			{name === "outreach" && (
				<>
					<path d="M4 6.5h16v11H4z" />
					<path d="m4 7 8 6 8-6" />
				</>
			)}
			{name === "contacted" && (
				<>
					<circle cx="9" cy="8" r="3.2" />
					<path d="M3.5 18.5c.8-3.2 3-5 5.5-5s4.7 1.8 5.5 5" />
					<path d="M16 8.5h5M18.5 6v5" />
				</>
			)}
			{name === "learn" && (
				<>
					<path d="M5 19V6.5A1.5 1.5 0 0 1 6.5 5H12v14H6.5A1.5 1.5 0 0 1 5 17.5" />
					<path d="M12 5h5.5A1.5 1.5 0 0 1 19 6.5V17.5a1.5 1.5 0 0 1-1.5 1.5H12" />
				</>
			)}
			{name === "settings" && (
				<>
					<circle cx="12" cy="12" r="3" />
					<path d="M12 3.5v2.2M12 18.3v2.2M4.9 6.5l1.6 1.6M17.5 17.9l1.6 1.6M3.5 12h2.2M18.3 12h2.2M4.9 17.5l1.6-1.6M17.5 6.1l1.6-1.6" />
				</>
			)}
		</svg>
	);
}

export default function DashboardLayout() {
	const session = {
		name: localStorage.getItem("full_name") || "GetLeads user",
		email: localStorage.getItem("email") || "",
	};
	const isAdmin = localStorage.getItem("role") === "admin";
	const navigate = useNavigate();
	const location = useLocation();
	const isResultsPage = location.pathname === "/results" || location.pathname.startsWith("/results/");

	function onLogout() {
		["access_token", "token_type", "full_name", "email", "role"].forEach((k) =>
			localStorage.removeItem(k)
		);
		navigate("/login", { replace: true });
	}

	return (
		<div className="dash">
			<aside className="sidebar">
				<div className="sidebar-brand">
					<span className="brand-mark">G</span>GetLeads
				</div>
				<div className="workspace-label">Workspace</div>
				<nav className="sidebar-nav">
					{links
						.filter((l) => l.to !== "/settings" || isAdmin)
						.map((link) => (
							<NavLink
								key={link.to}
								to={link.to}
								className={({ isActive }) =>
									isActive ? "side-link active" : "side-link"
								}
							>
								<NavIcon name={link.icon} />
								{link.label}
							</NavLink>
						))}
				</nav>
				<div className="sidebar-foot">
					<div className="user-chip">
						<span className="user-avatar">
							{(session?.name || "U").slice(0, 1).toUpperCase()}
						</span>
						<div>
							<div className="user-name">{session?.name}</div>
							<div className="user-email">{session?.email}</div>
						</div>
					</div>
					<button
						type="button"
						className="btn btn-ghost btn-sm"
						onClick={onLogout}
					>
						Log out
					</button>
				</div>
			</aside>

			<div className={isResultsPage ? "dash-main results-main" : "dash-main"}>
				<header className="topbar">
					<div className="topbar-title">Sales workspace</div>
				</header>
				<div className="dash-content">
					<Outlet />
				</div>
			</div>
		</div>
	);
}
