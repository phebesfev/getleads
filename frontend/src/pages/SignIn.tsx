import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";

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

export default function SignIn() {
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

    try {
      const response = await fetch(
        mode === "login" ? "/api/v1/auth/login" : "/api/v1/auth/register",
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify(
            mode === "register"
              ? { full_name: fullName.trim(), email, password }
              : { email, password },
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
      navigate(role === "admin" ? "/admin" : "/overview", { replace: true });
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
    <main className="min-h-screen bg-[#F4F2EA] px-4 flex items-center justify-center text-[#202a2d]">
      <section className="mx-auto w-full max-w-[400px] min-h-[560px] rounded-xl border border-[#dfe4e3] bg-[#FCFBF7] px-7 pb-7 pt-7 shadow-[0_1px_2px_rgba(24,39,40,0.04)]">
        <h1 className="mb-7 text-[15px] font-semibold tracking-[-0.01em] text-[#0d2d31]">
          GetLeads
        </h1>

        <h2 className="mb-3 text-[26px] font-bold leading-tight tracking-[-0.025em] text-[#202a2d]">
          {mode === "login" ? "Welcome back" : "Create account"}
        </h2>
        <p className="mb-5 text-[13px] leading-[1.55] text-[#858b8a]">
          Find the right people and keep every
          <br />
          conversation in one place.
        </p>

        <div className="mb-6 flex gap-2">
          <button
            type="button"
            onClick={() => switchMode("login")}
            className={`rounded-full border px-4 py-1.5 text-[11px] font-medium leading-none ${
              mode === "login"
                ? "border-[#1f776d] text-[#1f776d]"
                : "border-[#dfe4e3] text-[#3d8f86]"
            }`}
          >
            Log in
          </button>
          <button
            type="button"
            onClick={() => switchMode("register")}
            className={`rounded-full border px-4 py-1.5 text-[11px] font-medium leading-none ${
              mode === "register"
                ? "border-[#1f776d] text-[#1f776d]"
                : "border-[#dfe4e3] text-[#3d8f86]"
            }`}
          >
            Register
          </button>
        </div>

        <form onSubmit={handleSubmit}>
          {mode === "register" && (
            <>
              <label
                className="mb-2 block text-[10px] font-bold uppercase tracking-[0.02em] text-[#6f7776]"
                htmlFor="fullName"
              >
                Full name
              </label>
              <input
                id="fullName"
                type="text"
                autoComplete="name"
                required
                value={fullName}
                onChange={(event) => setFullName(event.target.value)}
                placeholder="Hana Tadesse"
                className="mb-4 h-12 w-full rounded-md border border-[#dde4e2] bg-white px-4 text-[13px] text-[#202a2d] outline-none focus:border-[#1f776d]"
              />
            </>
          )}

          <label
            className="mb-2 block text-[10px] font-bold uppercase tracking-[0.02em] text-[#6f7776]"
            htmlFor="email"
          >
            Work email
          </label>
          <input
            id="email"
            type="email"
            autoComplete="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            placeholder="name@example.com"
            className="mb-4 h-12 w-full rounded-md border border-[#dde4e2] bg-white px-4 text-[13px] text-[#202a2d] outline-none focus:border-[#1f776d]"
          />

          <label
            className="mb-2 block text-[10px] font-bold uppercase tracking-[0.02em] text-[#6f7776]"
            htmlFor="password"
          >
            Password
          </label>
          <input
            id="password"
            type="password"
            autoComplete={mode === "login" ? "current-password" : "new-password"}
            minLength={mode === "register" ? 8 : undefined}
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            className="mb-5 h-12 w-full rounded-md border-2 border-[#283334] bg-white px-4 text-[13px] text-[#202a2d] outline-none"
          />

          {error && (
            <div
              className="mb-4 flex min-h-13 items-center gap-2.5 rounded-md border-2 border-[#283334] px-3 py-2"
              role="alert"
            >
              <span className="flex h-3.5 w-3.5 shrink-0 items-center justify-center rounded-full bg-[#eadfdc] text-[9px] font-bold text-[#a56c61]">
                !
              </span>
              <div className="text-[10px] leading-[1.65]">
                <p className="font-medium text-[#252a2a]">{error}</p>
                <p className="text-[#252a2a]">Please check and try again.</p>
              </div>
            </div>
          )}

          {success && (
            <div
              className="mb-4 flex min-h-13 items-center gap-2.5 rounded-md border-2 border-[#283334] px-3 py-2"
              role="status"
            >
              <span className="flex h-3.5 w-3.5 shrink-0 items-center justify-center rounded-full bg-[#dcebe8] text-[9px] font-bold text-[#08706d]">
                ✓
              </span>
              <p className="text-[10px] font-medium leading-[1.65] text-[#252a2d]">
                {success}
              </p>
            </div>
          )}

          <button
            type="submit"
            disabled={isLoading}
            className="h-10 w-full rounded-md bg-[#08706d] text-[12px] font-semibold text-white shadow-sm disabled:cursor-not-allowed disabled:opacity-70"
          >
            {isLoading
              ? mode === "login"
                ? "Logging in..."
                : "Creating account..."
              : mode === "login"
                ? "Log in"
                : "Register"}
          </button>
        </form>

        <p className="mt-6 text-center text-[13px] text-[#858b8a]">
          {mode === "login" ? "New to GetLeads?" : "Already have an account?"}{" "}
          <button
            type="button"
            onClick={() => switchMode(mode === "login" ? "register" : "login")}
            className="font-medium text-[#3d8f86] underline underline-offset-2"
          >
            {mode === "login" ? "Create an account" : "Log in"}
          </button>
        </p>
      </section>
    </main>
  );
}