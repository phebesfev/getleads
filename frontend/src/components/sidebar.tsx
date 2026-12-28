import { useLocation, useNavigate } from "react-router-dom";
import logo from "../assets/logo.png";

const navItems = [
  { label: "Overview", path: "/overview" },
  { label: "Find prospects", path: "/prospects" },
  { label: "Saved profiles", path: "/saved-profiles" },
  { label: "Prospect workspace", path: "/prospects" },
  { label: "Reply tracker", path: "/prospects" },
  { label: "Search history", path: "/history" },
  { label: "Administration", path: "/admin", adminOnly: true },
];

export default function Sidebar() {
  const navigate = useNavigate();
  const location = useLocation();
  const fullName = localStorage.getItem("full_name") || "GetLeads user";
  const role = localStorage.getItem("role");

  function logout() {
    localStorage.removeItem("access_token");
    localStorage.removeItem("token_type");
    localStorage.removeItem("full_name");
    localStorage.removeItem("email");
    localStorage.removeItem("role");
    navigate("/sign-in", { replace: true });
  }

  return (
    <aside className="fixed inset-y-0 left-0 z-20 flex w-[180px] flex-col border-r border-[#e7e5de] bg-[#F4F2EA] px-4 py-6 max-lg:hidden">
      <img className="mb-7 h-auto w-full object-contain object-left" src={logo} alt="GetLeads" />

      <nav className="flex flex-1 flex-col gap-0.5">
        {navItems
          .filter((item) => !("adminOnly" in item) || role === "admin")
          .map((item) => {
            const active =
              (item.path === "/overview" && location.pathname === "/overview") ||
              (item.path === "/prospects" &&
                item.label === "Find prospects" &&
                location.pathname === "/prospects") ||
              (item.path === "/saved-profiles" &&
                location.pathname === "/saved-profiles") ||
              (item.path === "/history" && location.pathname === "/history") ||
              (item.path === "/admin" && location.pathname === "/admin");
            return (
              <button
                key={item.label}
                type="button"
                onClick={() => navigate(item.path)}
                className={`h-9 w-full rounded-md px-2 text-left text-[13px] ${
                  active
                    ? "bg-[#dce8e5] font-semibold text-[#08706d]"
                    : "text-[#969994]"
                }`}
              >
                {item.label}
              </button>
            );
          })}
      </nav>

      <div className="border-t border-[#ece9df] pt-3 text-[11px]">
        <p className="mb-1 font-medium">{fullName}</p>
        <button
          type="button"
          onClick={logout}
          className="text-[#08706d] underline underline-offset-2"
        >
          Log out
        </button>
      </div>
    </aside>
  );
}
