import { Navigate, Route, Routes } from "react-router-dom";
import DashboardLayout from "./components/DashboardLayout";
import FindProspects from "./pages/FindProspects";
import LandingPage from "./pages/LandingPage";
import Login from "./pages/Login";
import Outreach from "./pages/Outreach";
import Overview from "./pages/Overview";
import Results from "./pages/Results";
import SavedIcps from "./pages/SavedIcps";
import Settings from "./pages/Settings";
import Contacted from "./pages/contacted";
import Today from "./pages/Today";

function RequireAuth({ children }: { children: React.ReactNode }) {
  const session = localStorage.getItem("access_token");
  if (!session) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

export default function App() {
  return (
    <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/login" element={<Login />} />
        <Route path="/sign-in" element={<Login />} />
        <Route
          element={
            <RequireAuth>
              <DashboardLayout />
            </RequireAuth>
          }
        >
          <Route path="/overview" element={<Overview />} />
          <Route path="/find" element={<FindProspects />} />
          <Route path="/icps" element={<SavedIcps />} />
          <Route path="/outreach" element={<Outreach />} />
          <Route path="/contacted" element={<Contacted />} />
          <Route path="/today" element={<Today />} />
          <Route path="/settings" element={<Settings />} />
          <Route path="/results" element={<Results />} />
          <Route path="/results/:runId" element={<Results />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
  );
}
