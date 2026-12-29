import { useState, type FormEvent } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import PasswordInput from "../components/PasswordInput";
import logo from "../assets/logo.png";

interface LoginResponse {
  access_token: string;
  token_type: string;
}

interface CurrentUserResponse {
  full_name: string;
  email: string;
  role: "seller" | "admin";
}

interface ApiErrorResponse {
  error?: { message?: string; details?: { msg?: string }[] };
}

async function responseError(response: Response, fallback: string) {
  const data = (await response.json().catch(() => null)) as ApiErrorResponse | null;
  return data?.error?.details?.[0]?.msg?.replace("Value error, ", "") || data?.error?.message || fallback;
}

export default function AdminLogin() {
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const currentToken = localStorage.getItem("access_token");
  const currentRole = localStorage.getItem("role");

  if (currentToken && currentRole === "admin") return <Navigate to="/admin" replace />;

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setIsLoading(true);

    try {
      const loginResponse = await fetch("/api/v1/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: email.trim().toLowerCase(), password }),
      });
      if (!loginResponse.ok) throw new Error(await responseError(loginResponse, "The email or password is incorrect."));

      const login = (await loginResponse.json()) as LoginResponse;
      const profileResponse = await fetch("/api/v1/auth/me", {
        headers: { Authorization: `Bearer ${login.access_token}` },
      });
      if (!profileResponse.ok) throw new Error("Unable to verify this account. Please try again.");

      const profile = (await profileResponse.json()) as CurrentUserResponse;
      if (profile.role !== "admin") throw new Error("This account does not have Admin access.");

      localStorage.setItem("access_token", login.access_token);
      localStorage.setItem("token_type", login.token_type);
      localStorage.setItem("full_name", profile.full_name);
      localStorage.setItem("email", profile.email);
      localStorage.setItem("role", profile.role);
      navigate("/admin", { replace: true });
    } catch (caughtError) {
      setError(caughtError instanceof Error ? caughtError.message : "Unable to sign in.");
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <div className="login-screen">
      <div className="login-card">
        <div className="login-brand"><img src={logo} alt="GetLeads" /></div>
        <h1>Admin sign in</h1>
        <p className="hint">Sign in with an administrator account.</p>
        <form className="form-grid" onSubmit={handleSubmit}>
          <div className="field">
            <label htmlFor="admin-email">Email</label>
            <input
              id="admin-email"
              type="email"
              autoComplete="username"
              maxLength={255}
              required
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
          </div>
          <PasswordInput
            id="admin-password"
            label="Password"
            autoComplete="current-password"
            maxLength={128}
            required
            value={password}
            onChange={setPassword}
          />
          {error && <p className="error" role="alert">{error}</p>}
          <button className="btn btn-primary btn-block" type="submit" disabled={isLoading}>
            {isLoading ? "Please wait…" : "Sign in"}
          </button>
        </form>
        <Link className="login-mode-toggle" to="/login">Return to workspace sign in</Link>
      </div>
    </div>
  );
}