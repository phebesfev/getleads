import { useEffect } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { useLocation, useNavigate } from "react-router-dom";
import DashboardLayout from "./components/DashboardLayout";
import Admin from "./pages/Admin";
import AdminLogin from "./pages/AdminLogin";
import FindProspects from "./pages/FindProspects";
import LandingPage from "./pages/LandingPage";
import Login from "./pages/Login";
import Insights from "./pages/Insights";
import Outreach from "./pages/Outreach";
import History from "./pages/History";
import Results from "./pages/Results";
import SavedIcps from "./pages/SavedIcps";
import Contacted from "./pages/Contacted";
import Today from "./pages/Today";

function RequireAuth({ children }: { children: React.ReactNode }) {
  const session = localStorage.getItem("access_token");
  if (!session) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

function RequireAdmin({ children }: { children: React.ReactNode }) {
  const session = localStorage.getItem("access_token");
  if (!session || localStorage.getItem("role") !== "admin") return <Navigate to="/admin/login" replace />;
  return <>{children}</>;
}

function SessionExpiryRedirect() {
  const navigate = useNavigate();
  const location = useLocation();

  useEffect(() => {
    const handleExpiredSession = () => {
      navigate(location.pathname.startsWith("/admin") ? "/admin/login" : "/login", { replace: true });
    };
    window.addEventListener("getleads:session-expired", handleExpiredSession);
    return () => window.removeEventListener("getleads:session-expired", handleExpiredSession);
  }, [location.pathname, navigate]);

  return null;
}

export default function App() {
  return (
    <>
      <SessionExpiryRedirect />
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/login" element={<Login />} />
        <Route path="/sign-in" element={<Login />} />
        <Route path="/reset-password" element={<Login />} />
        <Route path="/admin/login" element={<AdminLogin />} />
        <Route path="/admin" element={<RequireAdmin><Admin /></RequireAdmin>} />
        <Route
          element={
            <RequireAuth>
              <DashboardLayout />
            </RequireAuth>
          }
        >
          <Route path="/overview" element={<Navigate to="/today" replace />} />
          <Route path="/find" element={<FindProspects />} />
          <Route path="/icps" element={<SavedIcps />} />
          <Route path="/outreach" element={<Outreach />} />
          <Route path="/contacted" element={<Contacted />} />
          <Route path="/today" element={<Today />} />
          <Route path="/insights" element={<Insights />} />
          <Route path="/results" element={<History />} />
          <Route path="/results/:runId" element={<Results />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </>
  );
}
