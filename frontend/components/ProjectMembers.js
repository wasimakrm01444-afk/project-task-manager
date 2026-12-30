"use client";

import { useCallback, useEffect, useState } from "react";
import { apiRequest } from "../lib/api";
import styles from "./ProjectMembers.module.css";

export default function ProjectMembers({
  projectId,
  employees,
  isAdmin,
  isArchived,
  onMembersChange,
}) {
  const [members, setMembers] = useState([]);
  const [selectedEmpId, setSelectedEmpId] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const loadMembers = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await apiRequest(`/projects/${projectId}/members`);
      setMembers(data);
      if (onMembersChange) onMembersChange(data);
    } catch (err) {
      setError(err.message || "Could not load project members.");
    } finally {
      setLoading(false);
    }
  }, [projectId, onMembersChange]);

  useEffect(() => {
    loadMembers();
  }, [loadMembers]);

  const memberIds = new Set(members.map((m) => m.employee_id));
  const availableEmployees = employees.filter((e) => !memberIds.has(e.id));

  async function handleAdd(event) {
    event.preventDefault();
    if (!selectedEmpId) return;
    setError("");
    setBusy(true);
    try {
      await apiRequest(`/projects/${projectId}/members`, {
        method: "POST",
        body: { employee_id: Number(selectedEmpId) },
      });
      setSelectedEmpId("");
      await loadMembers();
    } catch (err) {
      setError(err.message || "Could not add member.");
    } finally {
      setBusy(false);
    }
  }

  async function handleRemove(member) {
    setError("");
    setBusy(true);
    try {
      await apiRequest(`/projects/${projectId}/members/${member.employee_id}`, {
        method: "DELETE",
      });
      await loadMembers();
    } catch (err) {
      setError(err.message || "Could not remove member.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className={`card ${styles.card}`}>
      <div className={styles.header}>
        <h2 className="sectionTitle" style={{ margin: 0 }}>
          Project Members ({members.length})
        </h2>
        {isAdmin && !isArchived && availableEmployees.length > 0 && (
          <form onSubmit={handleAdd} className={styles.addForm}>
            <select
              aria-label="Select employee to add as member"
              className="select"
              value={selectedEmpId}
              onChange={(e) => setSelectedEmpId(e.target.value)}
            >
              <option value="">Add member...</option>
              {availableEmployees.map((emp) => (
                <option key={emp.id} value={String(emp.id)}>
                  {emp.name} ({emp.role})
                </option>
              ))}
            </select>
            <button type="submit" className="btn btnSmall btnPrimary" disabled={!selectedEmpId || busy}>
              Add
            </button>
          </form>
        )}
      </div>

      {error && (
        <p className="formError" role="alert">
          {error}
        </p>
      )}

      {loading ? (
        <p className={styles.muted}>Loading members...</p>
      ) : members.length === 0 ? (
        <p className={styles.muted}>No members yet. Assigning a task adds the employee automatically.</p>
      ) : (
        <div className={styles.chips}>
          {members.map((member) => (
            <span key={member.id} className={styles.chip}>
              <strong>{member.name}</strong>
              <span className={styles.role}>{member.role}</span>
              {isAdmin && !isArchived && (
                <button
                  type="button"
                  className={styles.removeBtn}
                  onClick={() => handleRemove(member)}
                  disabled={busy}
                  aria-label={`Remove ${member.name}`}
                  title="Remove member"
                >
                  &times;
                </button>
              )}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}
