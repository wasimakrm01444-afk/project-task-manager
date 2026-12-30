"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { apiRequest } from "../../lib/api";
import styles from "./page.module.css";

export default function LoginPage() {
  const router = useRouter();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");

    if (!username.trim()) {
      setError("Username cannot be blank.");
      return;
    }
    if (!password) {
      setError("Password cannot be blank.");
      return;
    }

    setSubmitting(true);
    try {
      const user = await apiRequest("/auth/login", {
        method: "POST",
        body: { username: username.trim(), password },
        redirectOn401: false,
      });
      router.replace(user?.must_change_password ? "/change-password" : "/");
    } catch (err) {
      setError(err.message || "Could not sign in.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className={styles.wrap}>
      <div className={styles.leftPanel}>
        <div className={styles.formWrap}>
          <div className={styles.brandMark} aria-hidden="true" />
          <h1 className={styles.title}>Project &amp; Task Manager</h1>
          <p className={styles.subtitle}>Sign in with your employee username and password.</p>
          <form onSubmit={handleSubmit} noValidate>
            {error && (
              <p className="formError" role="alert">
                {error}
              </p>
            )}
            <div className="field">
              <label htmlFor="login-username">Username</label>
              <input
                id="login-username"
                type="text"
                className="input"
                autoComplete="username"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="Username"
              />
            </div>
            <div className="field">
              <label htmlFor="login-password">Password</label>
              <input
                id="login-password"
                type="password"
                className="input"
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Password"
              />
            </div>
            <button type="submit" className={`btn btnPrimary ${styles.submitBtn}`} disabled={submitting}>
              {submitting ? "Signing in..." : "Sign in"}
            </button>
          </form>
        </div>
      </div>

      <div className={styles.rightPanel} aria-hidden="true">
        <svg
          className={styles.curveSvg}
          viewBox="0 0 800 900"
          preserveAspectRatio="none"
          xmlns="http://www.w3.org/2000/svg"
        >
          <defs>
            <linearGradient id="loginVioletMagenta" x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stopColor="#2a0f5e" />
              <stop offset="100%" stopColor="#d01aa8" />
            </linearGradient>
          </defs>
          <path
            d="M 180 0 C 30 220, 290 420, 120 680 C 40 800, 10 855, 0 900 L 800 900 L 800 0 Z"
            fill="url(#loginVioletMagenta)"
          />
          <circle cx="540" cy="240" r="170" fill="rgba(255,255,255,0.08)" />
          <circle cx="420" cy="640" r="120" fill="rgba(255,255,255,0.07)" />
        </svg>
      </div>
    </div>
  );
}
