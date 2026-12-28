"use client";

import { useCallback, useEffect, useState } from "react";
import StateMessage from "../../components/StateMessage";
import { apiRequest, formatDate } from "../../lib/api";
import styles from "./page.module.css";

export default function EmployeesPage() {
  const [employees, setEmployees] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [name, setName] = useState("");
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [role, setRole] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState("");

  const loadEmployees = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await apiRequest("/employees");
      setEmployees(data);
    } catch (err) {
      setError(err.message || "Could not load employees.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadEmployees();
  }, [loadEmployees]);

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
      await apiRequest("/employees", {
        method: "POST",
        body: {
          name: name.trim(),
          username: username.trim(),
          email: email.trim(),
          role: role.trim(),
          password,
        },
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

      <h2 className="sectionTitle">Team Directory</h2>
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
          <table className="table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Username</th>
                <th>Email</th>
                <th>Role</th>
                <th className={styles.dateCol}>Added</th>
              </tr>
            </thead>
            <tbody>
              {employees.map((emp) => (
                <tr key={emp.id}>
                  <td className={styles.empName}>{emp.name}</td>
                  <td>{emp.username}</td>
                  <td>{emp.email}</td>
                  <td>{emp.role}</td>
                  <td className={styles.dateCol}>{formatDate(emp.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
