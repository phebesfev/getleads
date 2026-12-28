import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import logo from "../assets/logo.png";

interface LoginResponse {
  access_token: string;
  token_type: string;
}

interface ApiErrorResponse {
  error?: {
    message?: string;
  };
}

interface CurrentUserResponse {
  full_name: string;
  email: string;
  role: "seller" | "admin";
}

export default function Login() {
  const navigate = useNavigate();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [isLoading, setIsLoading] = useState(false);

  function switchMode(nextMode: "login" | "register") {
    setMode(nextMode);
    setError("");
    setSuccess("");
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSuccess("");

    if (mode === "register" && !fullName.trim()) {
      setError("Full name is required.");
      return;
    }

    setIsLoading(true);

    if (mode === "login") {
      ["access_token", "token_type", "full_name", "email", "role"].forEach((key) => localStorage.removeItem(key));
    }

    try {
      const normalizedEmail = email.trim().toLowerCase();
      const response = await fetch(
        mode === "login" ? "/api/v1/auth/login" : "/api/v1/auth/register",
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify(
            mode === "register"
              ? { full_name: fullName.trim(), email: normalizedEmail, password }
              : { email: normalizedEmail, password },
          ),
        },
      );

      if (!response.ok) {
        const body = (await response.json()) as ApiErrorResponse;
        throw new Error(
          body.error?.message ||
            (mode === "login"
              ? "The email or password is incorrect."
              : "Unable to create your account."),
        );
      }

      if (mode === "register") {
        setSuccess("Account created successfully. You can now log in.");
        setMode("login");
        setPassword("");
        return;
      }

      const data = (await response.json()) as LoginResponse;
      localStorage.setItem("access_token", data.access_token);
      localStorage.setItem("token_type", data.token_type);

      try {
        const meResponse = await fetch("/api/v1/auth/me", {
          headers: { Authorization: `Bearer ${data.access_token}` },
        });
        if (meResponse.ok) {
          const currentUser = (await meResponse.json()) as CurrentUserResponse;
          localStorage.setItem("full_name", currentUser.full_name);
          localStorage.setItem("email", currentUser.email);
          localStorage.setItem("role", currentUser.role);
        }
      } catch {
        // Navigation can continue if the profile request is temporarily unavailable.
      }

      const role = localStorage.getItem("role");
      navigate(role === "admin" ? "/settings" : "/overview", { replace: true });
    } catch (caughtError) {
      setError(
        caughtError instanceof Error
          ? caughtError.message
          : mode === "login"
            ? "The email or password is incorrect."
            : "Unable to create your account.",
      );
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <div className="login-screen">
      <div className="login-card">
        <div className="login-brand"><img src={logo} alt="GetLeads" /></div>
        <h1>{mode === "login" ? "Sign in" : "Create account"}</h1>
        <p className="hint">{mode === "login" ? "Access your sales prospecting workspace." : "Create your sales prospecting workspace."}</p>
        <form className="form-grid" onSubmit={handleSubmit}>
          {mode === "register" && <div className="field"><label htmlFor="fullName">Full name</label><input id="fullName" type="text" autoComplete="name" required value={fullName} onChange={(e) => setFullName(e.target.value)} /></div>}
          <div className="field"><label htmlFor="email">Email</label><input id="email" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} /></div>
          <div className="field"><label htmlFor="password">Password</label><input id="password" type="password" autoComplete={mode === "login" ? "current-password" : "new-password"} required value={password} onChange={(e) => setPassword(e.target.value)} minLength={mode === "register" ? 8 : undefined} /></div>
          {error && <p className="error" role="alert">{error}</p>}
          {success && <p role="status">{success}</p>}
          <button className="btn btn-primary btn-block" type="submit" disabled={isLoading}>
            {isLoading ? "Please wait…" : mode === "login" ? "Sign in" : "Register"}
          </button>
        </form>
        <button className="login-mode-toggle" type="button" onClick={() => switchMode(mode === "login" ? "register" : "login")}>
          {mode === "login" ? "Create an account" : "Sign in"}
        </button>
      </div>
    </div>
  );
}
