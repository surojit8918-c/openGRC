"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api, ApiError, ensureCsrf } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export default function LoginPage() {
  const router = useRouter();
  const { refresh } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    ensureCsrf();
  }, []);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api("/auth/login/", { body: { email, password } });
      await refresh();
      router.replace("/");
    } catch (err) {
      if (err instanceof ApiError && (err.status === 423 || err.status === 429)) {
        setError("Too many failed sign-in attempts. Try again in 15 minutes, or ask an admin for help.");
      } else if (err instanceof ApiError && err.status === 400) {
        setError(err.errors?.non_field_errors?.[0] ?? "Invalid email or password.");
      } else {
        setError("Could not sign in. Try again.");
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="container">
      <div className="row justify-content-center">
        <div className="col-md-5 col-lg-4">
          <div className="card shadow-sm mt-5">
            <div className="card-body p-4">
              <h1 className="h4 mb-3">Sign in to openGRC</h1>
              {error && <div className="alert alert-danger">{error}</div>}
              <form onSubmit={onSubmit}>
                <div className="mb-3">
                  <label className="form-label" htmlFor="email">Email</label>
                  <input id="email" type="email" className="form-control" value={email}
                         onChange={(e) => setEmail(e.target.value)} required autoFocus />
                </div>
                <div className="mb-3">
                  <label className="form-label" htmlFor="password">Password</label>
                  <input id="password" type="password" className="form-control" value={password}
                         onChange={(e) => setPassword(e.target.value)} required />
                </div>
                <button className="btn btn-primary w-100" disabled={busy}>
                  {busy ? "Signing in..." : "Sign in"}
                </button>
              </form>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
