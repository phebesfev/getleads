import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import App from "./App";
import "./index.css";
import "./styles.css";

const sessionFetchFlag = "__getleadsSessionFetchPatched";
const windowWithSessionFlag = window as Window & { [sessionFetchFlag]?: boolean };

if (!windowWithSessionFlag[sessionFetchFlag]) {
  const originalFetch = window.fetch.bind(window);
  window.fetch = async (input: RequestInfo | URL, init?: RequestInit) => {
    const response = await originalFetch(input, init);
    if (response.status === 401 && localStorage.getItem("access_token")) {
      const requestUrl = input instanceof Request ? input.url : String(input);
      const { pathname } = new URL(requestUrl, window.location.href);
      const isPublicAuthRequest = /^\/api\/v1\/auth\/(login|register|forgot-password|reset-password)$/.test(pathname);
      if (!isPublicAuthRequest) {
        ["access_token", "token_type", "full_name", "email", "role"].forEach((key) => localStorage.removeItem(key));
        window.dispatchEvent(new Event("getleads:session-expired"));
      }
    }
    return response;
  };
  windowWithSessionFlag[sessionFetchFlag] = true;
}

const queryClient = new QueryClient();

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>
);