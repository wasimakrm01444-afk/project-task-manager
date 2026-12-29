"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCurrentUser } from "../../components/AuthShell";
import { apiRequest } from "../../lib/api";
import styles from "./page.module.css";

export default function ChangePasswordPage() {
  const currentUser = useCurrentUser();
  const router = useRouter();
  const mustChange = Boolean(currentUser?.must_change_password);

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setSuccess("");

    if (!currentPassword) {
      setError("Current password cannot be blank.");
      return;
    }
    if (newPassword.length < 8) {
      setError("New password must be at least 8 characters long.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setError("New password and confirm password do not match.");
      return;
    }
    if (newPassword === currentPassword) {
      setError("New password must be different from your current password.");
      return;
    }

    setSubmitting(true);
    try {
      await apiRequest("/auth/change-password", {
        method: "POST",
        redirectOn401: false,
        body: {
          current_password: currentPassword,
          new_password: newPassword,
          confirm_password: confirmPassword,
        },
      });
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      if (typeof window !== "undefined") {
        window.dispatchEvent(new CustomEvent("auth:refresh"));
      }
      if (mustChange) {
        router.replace("/");
      } else {
        setSuccess("Password updated. Your older sessions have been signed out.");
      }
    } catch (err) {
      setError(err.message || "Could not change password.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className={styles.wrap}>
      <div className="pageHeader">
        <div>
          <h1 className="pageTitle">Change Password</h1>
          <p className="pageSubtitle">
            Updating your password ends your other active sessions.
          </p>
        </div>
      </div>

      <div className={`card ${styles.card}`}>
        {mustChange && (
          <p className={styles.notice} role="status">
            Your password was reset by an administrator. Please choose a new password
            before accessing the rest of the application.
          </p>
        )}
        {success && (
          <p className={styles.success} role="status">
            {success}
          </p>
        )}
        {error && (
          <p className="formError" role="alert">
            {error}
          </p>
        )}
        <form onSubmit={handleSubmit} noValidate>
          <div className="field">
            <label htmlFor="cp-current">Current password</label>
            <input
              id="cp-current"
              type="password"
              className="input"
              autoComplete="current-password"
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              placeholder="Enter current password"
            />
          </div>
          <div className="field">
            <label htmlFor="cp-new">New password (min 8 characters)</label>
            <input
              id="cp-new"
              type="password"
              className="input"
              autoComplete="new-password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              placeholder="At least 8 characters"
            />
          </div>
          <div className="field">
            <label htmlFor="cp-confirm">Confirm new password</label>
            <input
              id="cp-confirm"
              type="password"
              className="input"
              autoComplete="new-password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              placeholder="Re-enter new password"
            />
          </div>
          <div className="formActions">
            <button type="submit" className="btn btnPrimary" disabled={submitting}>
              {submitting ? "Updating..." : "Update password"}
            </button>
            {!mustChange && (
              <Link href="/" className="btn">
                Back to dashboard
              </Link>
            )}
          </div>
        </form>
      </div>
    </section>
  );
}
