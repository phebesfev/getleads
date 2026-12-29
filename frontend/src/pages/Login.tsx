import { useState, type FormEvent, type InputHTMLAttributes } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import PasswordInput from "../components/PasswordInput";
import logo from "../assets/logo.png";

interface LoginResponse {
  access_token: string;
  token_type: string;
}

interface ApiErrorResponse {
  error?: { message?: string; details?: { msg?: string }[] };
}

interface CurrentUserResponse {
  full_name: string;
  email: string;
  role: "seller" | "admin";
}

type Mode = "login" | "register" | "forgot" | "reset";

const titles: Record<Mode, [string, string, string]> = {
  login: ["Sign in", "Access your sales prospecting workspace.", "Sign in"],
  register: ["Create account", "Create your sales prospecting workspace.", "Register"],
  forgot: ["Forgot password", "Enter your email and we’ll send a password reset link.", "Send reset link"],
  reset: ["Reset password", "Choose a new password for your account.", "Reset password"],
};

async function readError(response: Response, fallback: string) {
  const body = (await response.json().catch(() => null)) as ApiErrorResponse | null;
  return body?.error?.details?.[0]?.msg?.replace("Value error, ", "") || body?.error?.message || fallback;
}

function post(path: string, body: unknown) {
  return fetch(`/api/v1/auth/${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export default function Login() {
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const token = params.get("token");
  const [mode, setMode] = useState<Mode>(token ? "reset" : "login");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [companyName, setCompanyName] = useState("");
  const [companyRole, setCompanyRole] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [title, hint, action] = titles[mode];

  function switchMode(nextMode: Mode) {
    setMode(nextMode);
    setPassword("");
    setConfirmPassword("");
    setError("");
    setSuccess("");
  }

  async function signIn(normalizedEmail: string) {
    ["access_token", "token_type", "full_name", "email", "role"].forEach((key) => localStorage.removeItem(key));
    const response = await post("login", { email: normalizedEmail, password });
    if (!response.ok) throw new Error(await readError(response, "The email or password is incorrect."));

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

    navigate(localStorage.getItem("role") === "admin" ? "/admin" : "/today", { replace: true });
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSuccess("");

    if (mode === "register") {
      if (!fullName.trim()) return setError("Full name is required.");
      if (password !== confirmPassword) return setError("The passwords don’t match.");
    }

    setIsLoading(true);
    const normalizedEmail = email.trim().toLowerCase();

    try {
      if (mode === "login") {
        await signIn(normalizedEmail);
      } else if (mode === "register") {
        const response = await post("register", {
          full_name: fullName.trim(),
          email: normalizedEmail,
          password,
          phone_number: phone.replace(/[\s-]/g, "") || null,
          company_name: companyName.trim(),
          company_role: companyRole.trim(),
        });
        if (!response.ok) throw new Error(await readError(response, "Unable to create your account."));
        switchMode("login");
        setSuccess("Account created successfully. You can now sign in.");
      } else {
        const response = await post(
          `${mode}-password`,
          mode === "forgot" ? { email: normalizedEmail } : { token, new_password: password },
        );
        if (!response.ok) throw new Error(await readError(response, "Request failed."));
        const data = (await response.json()) as { message: string };
        if (mode === "reset") {
          setParams({});
          switchMode("login");
        }
        setSuccess(data.message);
      }
    } catch (caughtError) {
      setError(caughtError instanceof Error ? caughtError.message : "Something went wrong.");
    } finally {
      setIsLoading(false);
    }
  }

  const field = (
    id: string,
    label: string,
    value: string,
    onChange: (value: string) => void,
    props: InputHTMLAttributes<HTMLInputElement>,
  ) => {
    if (props.type === "password") {
      return (
        <PasswordInput
          id={id}
          label={label}
          value={value}
          onChange={onChange}
          autoComplete={props.autoComplete}
          maxLength={props.maxLength}
          minLength={props.minLength}
          required={props.required}
        />
      );
    }

    return (
      <div className="field">
        <label htmlFor={id}>{label}</label>
        <input id={id} value={value} onChange={(event) => onChange(event.target.value)} {...props} />
      </div>
    );
  };

  const newPassword = mode === "register" || mode === "reset";

  return (
    <div className="login-screen">
      <div className="login-card">
        <div className="login-brand"><img src={logo} alt="GetLeads" /></div>
        <h1>{title}</h1>
        <p className="hint">{hint}</p>
        <form className="form-grid" onSubmit={handleSubmit}>
          {mode === "register" && field("fullName", "Full name", fullName, setFullName, { required: true, autoComplete: "name", maxLength: 100 })}
          {mode !== "reset" && field("email", "Email", email, setEmail, { type: "email", required: true, autoComplete: "email", maxLength: 255 })}
          {mode === "register" && (
            <>
              {field("phone", "Phone number (optional)", phone, setPhone, { type: "tel", autoComplete: "tel", maxLength: 20, placeholder: "+2519XXXXXXXX", pattern: "\\+?[0-9 \\-]{9,20}" })}
              {field("companyName", "Company name (optional)", companyName, setCompanyName, { autoComplete: "organization", maxLength: 150 })}
              {field("companyRole", "Your role (optional)", companyRole, setCompanyRole, { autoComplete: "organization-title", maxLength: 100 })}
            </>
          )}
          {mode !== "forgot" && field("password", mode === "reset" ? "New password" : "Password", password, setPassword, {
            type: "password",
            required: true,
            autoComplete: newPassword ? "new-password" : "current-password",
            minLength: newPassword ? 8 : undefined,
            maxLength: 128,
          })}
          {mode === "register" && field("confirmPassword", "Confirm password", confirmPassword, setConfirmPassword, { type: "password", required: true, autoComplete: "new-password" })}
          {newPassword && <p className="hint">At least 8 characters, with a letter and a number.</p>}
          {error && <p className="error" role="alert">{error}</p>}
          {success && <p role="status">{success}</p>}
          <button className="btn btn-primary btn-block" type="submit" disabled={isLoading}>
            {isLoading ? "Please wait…" : action}
          </button>
        </form>
        {mode === "login" && (
          <button className="login-mode-toggle" type="button" onClick={() => switchMode("forgot")}>Forgot password?</button>
        )}
        <button className="login-mode-toggle" type="button" onClick={() => switchMode(mode === "login" ? "register" : "login")}>
          {mode === "login" ? "Create an account" : mode === "register" ? "Sign in" : "Back to sign in"}
        </button>
      </div>
    </div>
  );
}