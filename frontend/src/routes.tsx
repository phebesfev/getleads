import { createBrowserRouter } from "react-router-dom";
import App from "./App";
import SignIn from "./pages/SignIn";
import Overview from "./pages/Overview";

export const router = createBrowserRouter([
  {
    path: "/",
    element: <App />,
    children: [
      { index: true, element: <SignIn /> },
      { path: "sign-in", element: <SignIn /> },
      { path: "overview", element: <Overview /> },
    ],
  },
]);