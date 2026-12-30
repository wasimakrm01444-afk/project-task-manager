"use client";

import { useCallback, useEffect, useState } from "react";
import { apiRequest } from "../lib/api";
import Badge from "./Badge";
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

  // Cross-company bench candidate search
  const [qualification, setQualification] = useState("");
  const [benchCandidates, setBenchCandidates] = useState([]);
  const [benchSearched, setBenchSearched] = useState(false);
  const [benchLoading, setBenchLoading] = useState(false);
  const [benchError, setBenchError] = useState("");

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

  const loadBenchCandidates = useCallback(
    async (queryText) => {
      setBenchLoading(true);
      setBenchError("");
      try {
        const q = queryText.trim();
        const qs = q ? `?qualification=${encodeURIComponent(q)}` : "";
        const data = await apiRequest(`/projects/${projectId}/bench-candidates${qs}`);
        setBenchCandidates(data);
        setBenchSearched(true);
      } catch (err) {
        setBenchError(err.message || "Could not search bench candidates.");
      } finally {
        setBenchLoading(false);
      }
    },
    [projectId]
  );

  const memberIds = new Set(members.map((m) => m.employee_id));
  const availableEmployees = employees.filter((e) => !memberIds.has(e.id));

  async function addMemberById(empId) {
    setError("");
    setBenchError("");
    setBusy(true);
    try {
      await apiRequest(`/projects/${projectId}/members`, {
        method: "POST",
        body: { employee_id: Number(empId) },
      });
      setSelectedEmpId("");
      await loadMembers();
      if (benchSearched) {
        await loadBenchCandidates(qualification);
      }
    } catch (err) {
      setError(err.message || "Could not add member.");
    } finally {
      setBusy(false);
    }
  }

  async function handleAdd(event) {
    event.preventDefault();
    if (!selectedEmpId) return;
    await addMemberById(selectedEmpId);
  }

  async function handleBenchSearch(event) {
    event.preventDefault();
    await loadBenchCandidates(qualification);
  }

  async function handleRemove(member) {
    setError("");
    setBusy(true);
    try {
      await apiRequest(`/projects/${projectId}/members/${member.employee_id}`, {
        method: "DELETE",
      });
      await loadMembers();
      if (benchSearched) {
        await loadBenchCandidates(qualification);
      }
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
            <span
              key={member.id}
              className={`${styles.chip} ${member.is_external ? styles.externalChip : ""}`}
            >
              <strong>{member.name}</strong>
              <span className={styles.role}>{member.role}</span>
              {member.is_external && member.company_name && (
                <Badge label={member.company_name} tone="blue" />
              )}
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

      {isAdmin && !isArchived && (
        <div className={styles.benchSection}>
          <div className={styles.benchHeader}>
            <div>
              <h3 className={styles.benchTitle}>Add from Bench (Other Companies)</h3>
              <p className={styles.muted}>
                Find employees from other companies who have 0 open tasks and match the required
                qualification/role.
              </p>
            </div>
            <form onSubmit={handleBenchSearch} className={styles.benchForm}>
              <input
                type="text"
                className="input"
                aria-label="Required qualification or role"
                placeholder="Qualification / role (e.g. QA, Backend)"
                value={qualification}
                onChange={(e) => setQualification(e.target.value)}
              />
              <button type="submit" className="btn btnSmall" disabled={benchLoading}>
                {benchLoading ? "Searching..." : "Find bench staff"}
              </button>
            </form>
          </div>

          {benchError && (
            <p className="formError" role="alert">
              {benchError}
            </p>
          )}

          {benchSearched && !benchLoading && benchCandidates.length === 0 && (
            <p className={styles.muted}>
              No matching benched employees found in other companies.
            </p>
          )}

          {benchCandidates.length > 0 && (
            <div className={styles.benchList}>
              {benchCandidates.map((cand) => (
                <div key={cand.employee_id} className={styles.benchItem}>
                  <div className={styles.benchInfo}>
                    <strong>{cand.name}</strong>
                    <span className={styles.role}>{cand.role}</span>
                    <div className={styles.benchBadges}>
                      <Badge label={cand.company_name} tone="neutral" />
                      <Badge label="On Bench" tone="green" />
                    </div>
                  </div>
                  <button
                    type="button"
                    className="btn btnSmall btnPrimary"
                    disabled={busy}
                    onClick={() => addMemberById(cand.employee_id)}
                  >
                    Add to project
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
