import { createBrowserRouter } from "react-router-dom";
import App from "./App";
import SignIn from "./pages/SignIn";
import Overview from "./pages/Overview";
import Prospects from "./pages/Prospects";

export const router = createBrowserRouter([
  {
    path: "/",
    element: <App />,
    children: [
      { index: true, element: <SignIn /> },
      { path: "sign-in", element: <SignIn /> },
      { path: "overview", element: <Overview /> },
      { path: "prospects", element: <Prospects /> },
    ],
  },
]);