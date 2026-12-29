"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useCurrentUser } from "../../components/AuthShell";
import StateMessage from "../../components/StateMessage";
import { apiRequest, formatDate } from "../../lib/api";
import styles from "./page.module.css";

function buildDefaultAlertMessage(emp) {
  const parts = [];
  if (emp.overdue_count > 0) {
    parts.push(`${emp.overdue_count} overdue task${emp.overdue_count === 1 ? "" : "s"}`);
  }
  if (emp.due_soon_count > 0) {
    parts.push(
      `${emp.due_soon_count} task${emp.due_soon_count === 1 ? "" : "s"} due within 2 days`
    );
  }
  return `Please check your upcoming priorities: you have ${parts.join(" and ")}.`;
}

export default function EmployeesPage() {
  const currentUser = useCurrentUser();
  const isAdmin = Boolean(currentUser?.is_admin);
  const isSuperAdmin = Boolean(currentUser?.is_super_admin);

  const [employees, setEmployees] = useState([]);
  const [companies, setCompanies] = useState([]);
  const [filterCompanyId, setFilterCompanyId] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [name, setName] = useState("");
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [role, setRole] = useState("");
  const [password, setPassword] = useState("");
  const [companyId, setCompanyId] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState("");

  // Alert box state
  const [alertTarget, setAlertTarget] = useState(null);
  const [alertMessage, setAlertMessage] = useState("");
  const [sendingAlert, setSendingAlert] = useState(false);
  const [alertError, setAlertError] = useState("");
  const [alertSuccess, setAlertSuccess] = useState("");
  const [alertBannerError, setAlertBannerError] = useState("");

  // One-time password reset result (kept only in memory, never saved in browser storage).
  const [resettingId, setResettingId] = useState(null);
  const [resetResult, setResetResult] = useState(null);
  const [resetError, setResetError] = useState("");
  const [copiedReset, setCopiedReset] = useState(false);

  const loadCompanies = useCallback(async () => {
    if (!isSuperAdmin) return;
    try {
      const list = await apiRequest("/companies");
      setCompanies(list);
      setCompanyId((prev) => prev || (list[0] ? String(list[0].id) : ""));
    } catch (_err) {
      setCompanies([]);
    }
  }, [isSuperAdmin]);

  const loadEmployees = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const query = isSuperAdmin && filterCompanyId ? `?company_id=${filterCompanyId}` : "";
      const data = await apiRequest(`/employees${query}`);
      setEmployees(data);
    } catch (err) {
      setError(err.message || "Could not load employees.");
    } finally {
      setLoading(false);
    }
  }, [isSuperAdmin, filterCompanyId]);

  useEffect(() => {
    if (isAdmin) {
      loadCompanies();
      loadEmployees();
    } else {
      setEmployees([]);
      setCompanies([]);
      setAlertTarget(null);
      setResetResult(null);
      setResetError("");
      setLoading(false);
    }
  }, [isAdmin, loadCompanies, loadEmployees]);

  async function handleCreate(event) {
    event.preventDefault();
    setFormError("");

    if (!name.trim()) {
      setFormError("Name cannot be blank.");
      return;
    }
    if (!username.trim()) {
      setFormError("Username cannot be blank.");
      return;
    }
    if (!email.trim()) {
      setFormError("Email cannot be blank.");
      return;
    }
    if (!role.trim()) {
      setFormError("Role cannot be blank.");
      return;
    }
    if (password.length < 8) {
      setFormError("Password must be at least 8 characters long.");
      return;
    }

    setSubmitting(true);
    try {
      const payload = {
        name: name.trim(),
        username: username.trim(),
        email: email.trim(),
        role: role.trim(),
        password,
      };
      if (isSuperAdmin && companyId) {
        payload.company_id = Number(companyId);
      }
      await apiRequest("/employees", {
        method: "POST",
        body: payload,
      });
      setName("");
      setUsername("");
      setEmail("");
      setRole("");
      setPassword("");
      await loadEmployees();
    } catch (err) {
      setFormError(err.message || "Could not add employee.");
    } finally {
      setSubmitting(false);
    }
  }

  function openAlertBox(emp) {
    setAlertTarget(emp);
    setAlertMessage(buildDefaultAlertMessage(emp));
    setAlertError("");
    setAlertSuccess("");
    setAlertBannerError("");
  }

  function closeAlertBox() {
    setAlertTarget(null);
    setAlertMessage("");
    setAlertError("");
  }

  async function handleSendAlert(event) {
    event.preventDefault();
    if (!alertTarget) return;

    setAlertError("");
    setAlertSuccess("");
    setAlertBannerError("");

    const trimmed = alertMessage.trim();
    if (!trimmed) {
      setAlertError("Message cannot be blank.");
      return;
    }
    if (trimmed.length > 500) {
      setAlertError("Message cannot exceed 500 characters.");
      return;
    }

    setSendingAlert(true);
    try {
      const result = await apiRequest(`/employees/${alertTarget.id}/alert`, {
        method: "POST",
        body: { message: trimmed },
      });
      setAlertSuccess(result?.detail || `Alert email sent to ${alertTarget.name}.`);
      closeAlertBox();
    } catch (err) {
      const msg = err.message || "Could not send alert email.";
      setAlertError(msg);
      setAlertBannerError(msg);
    } finally {
      setSendingAlert(false);
    }
  }

  async function handleResetPassword(emp) {
    const confirmed = window.confirm(
      `Reset password for ${emp.name} (${emp.username})? Their current sessions will end and they will have to set a new password on next sign-in.`
    );
    if (!confirmed) return;

    setResetError("");
    setResetResult(null);
    setCopiedReset(false);
    setResettingId(emp.id);
    try {
      const result = await apiRequest(`/employees/${emp.id}/reset-password`, {
        method: "POST",
      });
      setResetResult(result);
      await loadEmployees();
    } catch (err) {
      setResetError(err.message || "Could not reset password.");
    } finally {
      setResettingId(null);
    }
  }

  async function handleCopyTempPassword() {
    if (!resetResult?.temporary_password || !navigator?.clipboard) return;
    try {
      await navigator.clipboard.writeText(resetResult.temporary_password);
      setCopiedReset(true);
    } catch (_err) {
      setCopiedReset(false);
    }
  }

  function dismissResetResult() {
    setResetResult(null);
    setCopiedReset(false);
  }

  if (!isAdmin) {
    return (
      <section>
        <div className="pageHeader">
          <div>
            <h1 className="pageTitle">Employees</h1>
          </div>
        </div>
        <StateMessage
          kind="error"
          title="Admin access required"
          message="Only administrators can view or manage the employee directory."
        />
        <p style={{ marginTop: "12px" }}>
          <Link href="/" className="btn">
            Back to dashboard
          </Link>
        </p>
      </section>
    );
  }

  return (
    <section>
      <div className="pageHeader">
        <div>
          <h1 className="pageTitle">Employees</h1>
          <p className="pageSubtitle">Add team members so they can sign in and be assigned tasks.</p>
        </div>
      </div>

      <div className={`card ${styles.formCard}`}>
        <h2 className="sectionTitle">Add Employee</h2>
        <form onSubmit={handleCreate} noValidate>
          {formError && <p className="formError" role="alert">{formError}</p>}
          <div className={styles.formGrid}>
            <div className="field">
              <label htmlFor="emp-name">Name</label>
              <input
                id="emp-name"
                type="text"
                className="input"
                maxLength={120}
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g. Ananya Rao"
              />
            </div>
            <div className="field">
              <label htmlFor="emp-username">Username</label>
              <input
                id="emp-username"
                type="text"
                className="input"
                maxLength={60}
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="e.g. ananya"
              />
            </div>
            <div className="field">
              <label htmlFor="emp-email">Email</label>
              <input
                id="emp-email"
                type="email"
                className="input"
                maxLength={255}
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="e.g. ananya.rao@example.com"
              />
            </div>
            <div className="field">
              <label htmlFor="emp-role">Role</label>
              <input
                id="emp-role"
                type="text"
                className="input"
                maxLength={100}
                value={role}
                onChange={(e) => setRole(e.target.value)}
                placeholder="e.g. Backend Developer"
              />
            </div>
            {isSuperAdmin && (
              <div className="field">
                <label htmlFor="emp-company">Company</label>
                <select
                  id="emp-company"
                  className="select"
                  value={companyId}
                  onChange={(e) => setCompanyId(e.target.value)}
                >
                  {companies.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </select>
              </div>
            )}
            <div className="field">
              <label htmlFor="emp-password">Password (min 8 characters)</label>
              <input
                id="emp-password"
                type="password"
                className="input"
                autoComplete="new-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="At least 8 characters"
              />
            </div>
          </div>
          <div className="formActions">
            <button type="submit" className="btn btnPrimary" disabled={submitting}>
              {submitting ? "Adding..." : "Add employee"}
            </button>
          </div>
        </form>
      </div>

      {resetError && (
        <p className="formError" role="alert">
          {resetError}
        </p>
      )}
      {resetResult && (
        <div className={`card ${styles.resetCard}`} role="region" aria-label="Temporary password">
          <h2 className="sectionTitle">Temporary Password for {resetResult.name}</h2>
          <p className={styles.alertMeta}>
            Username: <strong>{resetResult.username}</strong>. {resetResult.detail}
          </p>
          <div className={styles.tempPasswordRow}>
            <code className={styles.tempPassword}>{resetResult.temporary_password}</code>
            <button type="button" className="btn btnSmall btnPrimary" onClick={handleCopyTempPassword}>
              {copiedReset ? "Copied" : "Copy"}
            </button>
            <button type="button" className="btn btnSmall" onClick={dismissResetResult}>
              Dismiss
            </button>
          </div>
        </div>
      )}

      {alertSuccess && (
        <p className={styles.alertSuccess} role="status">
          {alertSuccess}
        </p>
      )}
      {alertBannerError && !alertTarget && (
        <p className="formError" role="alert">
          {alertBannerError}
        </p>
      )}

      {alertTarget && (
        <div className={`card ${styles.alertCard}`} role="region" aria-label="Send alert">
          <h2 className="sectionTitle">Send Alert to {alertTarget.name}</h2>
          <p className={styles.alertMeta}>
            Includes {alertTarget.overdue_count} overdue and {alertTarget.due_soon_count} due-soon
            task{alertTarget.overdue_count + alertTarget.due_soon_count === 1 ? "" : "s"}. Sent to
            the email address stored for this employee.
          </p>
          <form onSubmit={handleSendAlert} noValidate>
            {alertError && (
              <p className="formError" role="alert">
                {alertError}
              </p>
            )}
            <div className="field">
              <label htmlFor="alert-message">Message (max 500 characters)</label>
              <textarea
                id="alert-message"
                className="textarea"
                maxLength={500}
                value={alertMessage}
                onChange={(e) => setAlertMessage(e.target.value)}
              />
              <span className={styles.charCount}>{alertMessage.length} / 500</span>
            </div>
            <div className="formActions">
              <button type="submit" className="btn btnPrimary" disabled={sendingAlert}>
                {sendingAlert ? "Sending..." : "Send"}
              </button>
              <button
                type="button"
                className="btn"
                onClick={closeAlertBox}
                disabled={sendingAlert}
              >
                Cancel
              </button>
            </div>
          </form>
        </div>
      )}

      <div className="pageHeader">
        <h2 className="sectionTitle" style={{ margin: 0 }}>Team Directory</h2>
        {isSuperAdmin && (
          <div className="field" style={{ margin: 0, minWidth: "200px" }}>
            <label htmlFor="filter-emp-company">Filter by company</label>
            <select
              id="filter-emp-company"
              className="select"
              value={filterCompanyId}
              onChange={(e) => setFilterCompanyId(e.target.value)}
            >
              <option value="">All companies</option>
              {companies.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </div>
        )}
      </div>
      {loading ? (
        <StateMessage kind="loading" message="Loading employees..." />
      ) : error ? (
        <StateMessage
          kind="error"
          title="Unable to load employees"
          message={error}
          onRetry={loadEmployees}
        />
      ) : employees.length === 0 ? (
        <StateMessage
          title="No employees yet"
          message="Use the form above to add your first employee."
        />
      ) : (
        <div className="tableWrap">
          <table className={`table ${styles.empTable}`}>
            <thead>
              <tr>
                <th>Name</th>
                {isSuperAdmin && <th>Company</th>}
                <th>Username</th>
                <th>Email</th>
                <th>Role</th>
                <th className={styles.numCol}>Overdue</th>
                <th className={styles.numCol}>Due in 2 days</th>
                <th className={styles.dateCol}>Added</th>
                <th className={styles.actionCol}>Alert</th>
                <th className={styles.resetCol}>Password</th>
              </tr>
            </thead>
            <tbody>
              {employees.map((emp) => {
                const canAlert = emp.overdue_count > 0 || emp.due_soon_count > 0;
                return (
                  <tr key={emp.id}>
                    <td className={styles.empName}>
                      {emp.name}
                      {emp.must_change_password && (
                        <span className={styles.mustChangeTag}>Reset pending</span>
                      )}
                    </td>
                    {isSuperAdmin && <td>{emp.company_name}</td>}
                    <td>{emp.username}</td>
                    <td>{emp.email}</td>
                    <td>{emp.role}</td>
                    <td
                      className={`${styles.numCol} ${
                        emp.overdue_count > 0 ? styles.overdueNum : ""
                      }`}
                    >
                      {emp.overdue_count}
                    </td>
                    <td
                      className={`${styles.numCol} ${
                        emp.due_soon_count > 0 ? styles.dueSoonNum : ""
                      }`}
                    >
                      {emp.due_soon_count}
                    </td>
                    <td className={styles.dateCol}>{formatDate(emp.created_at)}</td>
                    <td className={styles.actionCol}>
                      {canAlert ? (
                        <button
                          type="button"
                          className="btn btnSmall"
                          onClick={() => openAlertBox(emp)}
                        >
                          Send alert
                        </button>
                      ) : (
                        <span className={styles.noneText}>-</span>
                      )}
                    </td>
                    <td className={styles.resetCol}>
                      <button
                        type="button"
                        className="btn btnSmall"
                        onClick={() => handleResetPassword(emp)}
                        disabled={resettingId === emp.id}
                      >
                        {resettingId === emp.id ? "Resetting..." : "Reset password"}
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
