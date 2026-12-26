import { createBrowserRouter } from "react-router-dom";
import App from "./App";
import SignIn from "./pages/SignIn";
import Overview from "./pages/Overview";
import Prospects from "./pages/Prospects";
import History from "./pages/history";
import SavedProfiles from "./pages/saved_profile";
import AdminDashboard from "./pages/AdminDashboard";

export const router = createBrowserRouter([
  {
    path: "/",
    element: <App />,
    children: [
      { index: true, element: <SignIn /> },
      { path: "sign-in", element: <SignIn /> },
      { path: "overview", element: <Overview /> },
      { path: "prospects", element: <Prospects /> },
      { path: "history", element: <History /> },
      { path: "saved-profiles", element: <SavedProfiles /> },
      { path: "admin", element: <AdminDashboard /> },
    ],
  },
]);