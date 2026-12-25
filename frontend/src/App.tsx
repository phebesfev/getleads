import { Navigate, Route, Routes, useSearchParams } from "react-router-dom";
import DashboardLayout from "./components/DashboardLayout";
import { AuthProvider, useAuth } from "./lib/auth";
import FindProspects from "./pages/FindProspects";
import Home from "./pages/Home";
import LandingPage from "./pages/LandingPage";
import Login from "./pages/Login";
import Outreach from "./pages/Outreach";
import Results from "./pages/Results";
import SavedIcps from "./pages/SavedIcps";
import Settings from "./pages/Settings";

function LearnRedirect() {
  const [params] = useSearchParams();
  const nextParams = new URLSearchParams(params);
  nextParams.set("tab", "learning");
  return <Navigate to={`/outreach?${nextParams.toString()}`} replace />;
}

function RequireAuth({ children }: { children: React.ReactNode }) {
  const { session } = useAuth();
  if (!session) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

export default function App() {
  return (
    <AuthProvider>
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/login" element={<Login />} />
        <Route
          element={
            <RequireAuth>
              <DashboardLayout />
            </RequireAuth>
          }
        >
          <Route path="/workspace" element={<Home />} />
          <Route path="/find" element={<FindProspects />} />
          <Route path="/icps" element={<SavedIcps />} />
          <Route path="/outreach" element={<Outreach />} />
          <Route path="/contacted" element={<Navigate to="/outreach?view=contacted" replace />} />
          <Route path="/learn" element={<LearnRedirect />} />
          <Route path="/settings" element={<Settings />} />
          <Route path="/results" element={<Results />} />
          <Route path="/results/:runId" element={<Results />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AuthProvider>
  );
}
