import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

import { login, signup, TOKEN_STORAGE_KEY, hasToken } from "../api";

type Mode = "login" | "signup";

export function LoginPage() {
  const navigate = useNavigate();
  const [mode, setMode] = useState<Mode>("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState("operator");
  const [outletId, setOutletId] = useState("");
  const [status, setStatus] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (hasToken()) {
      navigate("/count", { replace: true });
    }
  }, [navigate]);

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setStatus(null);

    try {
      const payload = mode === "login"
        ? await login(email.trim(), password)
        : await signup(email.trim(), password, role.trim() || "operator", outletId.trim());

      window.sessionStorage.setItem(TOKEN_STORAGE_KEY, payload.access_token);
      navigate("/count", { replace: true });
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Unable to continue.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="page page--centered">
      <section className="card auth-card">
        <span className="eyebrow">Barometers</span>
        <h1 className="page-title">{mode === "login" ? "Sign in" : "Create account"}</h1>
        <p className="page-subtitle">Use your outlet account to open live counting and history.</p>
        <form className="auth-form" onSubmit={handleSubmit}>
          <label>
            Email
            <input required type="email" value={email} onChange={(event) => setEmail(event.target.value)} />
          </label>
          <label>
            Password
            <input required minLength={8} type="password" value={password} onChange={(event) => setPassword(event.target.value)} />
          </label>
          {mode === "signup" ? (
            <>
              <label>
                Role
                <input value={role} onChange={(event) => setRole(event.target.value)} />
              </label>
              <label>
                Outlet ID
                <input required value={outletId} onChange={(event) => setOutletId(event.target.value)} />
              </label>
            </>
          ) : null}
          <button className="button button--primary button--full" disabled={submitting} type="submit">
            {submitting ? "Working..." : mode === "login" ? "Continue" : "Create Account"}
          </button>
        </form>
        {status ? <div className="banner banner--error">{status}</div> : null}
        <button className="link-button" onClick={() => setMode(mode === "login" ? "signup" : "login")} type="button">
          {mode === "login" ? "Need an account? Sign up" : "Already have an account? Login"}
        </button>
      </section>
    </div>
  );
}