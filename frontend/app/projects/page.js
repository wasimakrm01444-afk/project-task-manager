"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useCurrentUser } from "../../components/AuthShell";
import StateMessage from "../../components/StateMessage";
import { apiRequest, formatDate } from "../../lib/api";
import styles from "./page.module.css";

function formatDateTimeIst(value) {
  if (!value) return "-";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString("en-IN", {
    timeZone: "Asia/Kolkata",
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function ProjectsPage() {
  const currentUser = useCurrentUser();
  const isAdmin = Boolean(currentUser?.is_admin);
  const isSuperAdmin = Boolean(currentUser?.is_super_admin);

  const [projects, setProjects] = useState([]);
  const [companies, setCompanies] = useState([]);
  const [filterCompanyId, setFilterCompanyId] = useState("");
  const [showArchived, setShowArchived] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [actionError, setActionError] = useState("");
  const [busyProjectId, setBusyProjectId] = useState(null);

  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [companyId, setCompanyId] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState("");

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

  const loadProjects = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const params = new URLSearchParams();
      if (isSuperAdmin && filterCompanyId) {
        params.set("company_id", filterCompanyId);
      }
      if (showArchived) {
        params.set("archived", "true");
      }
      const qs = params.toString();
      const data = await apiRequest(`/projects${qs ? `?${qs}` : ""}`);
      setProjects(data);
    } catch (err) {
      setError(err.message || "Could not load projects.");
    } finally {
      setLoading(false);
    }
  }, [isSuperAdmin, filterCompanyId, showArchived]);

  useEffect(() => {
    loadCompanies();
  }, [loadCompanies]);

  useEffect(() => {
    loadProjects();
  }, [loadProjects]);

  async function handleCreate(event) {
    event.preventDefault();
    setFormError("");

    if (!name.trim()) {
      setFormError("Project name cannot be blank.");
      return;
    }
    if (!description.trim()) {
      setFormError("Project description cannot be blank.");
      return;
    }

    setSubmitting(true);
    try {
      const payload = { name: name.trim(), description: description.trim() };
      if (isSuperAdmin && companyId) {
        payload.company_id = Number(companyId);
      }
      await apiRequest("/projects", {
        method: "POST",
        body: payload,
      });
      setName("");
      setDescription("");
      await loadProjects();
    } catch (err) {
      setFormError(err.message || "Could not create project.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleArchive(project) {
    const confirmed = window.confirm(
      `Archive "${project.name}"? Its tasks will be read-only and hidden from dashboards, progress, and alerts until restored. No data is deleted.`
    );
    if (!confirmed) return;

    setActionError("");
    setBusyProjectId(project.id);
    try {
      await apiRequest(`/projects/${project.id}/archive`, { method: "POST" });
      await loadProjects();
    } catch (err) {
      setActionError(err.message || "Could not archive project.");
    } finally {
      setBusyProjectId(null);
    }
  }

  async function handleRestore(project) {
    setActionError("");
    setBusyProjectId(project.id);
    try {
      await apiRequest(`/projects/${project.id}/restore`, { method: "POST" });
      await loadProjects();
    } catch (err) {
      setActionError(err.message || "Could not restore project.");
    } finally {
      setBusyProjectId(null);
    }
  }

  return (
    <section>
      <div className="pageHeader">
        <div>
          <h1 className="pageTitle">Projects</h1>
          <p className="pageSubtitle">Create projects and open one to manage its tasks.</p>
        </div>
        <div className={styles.viewTabs} role="tablist" aria-label="Project status filter">
          <button
            type="button"
            className={`${styles.viewTab} ${!showArchived ? styles.viewTabActive : ""}`}
            onClick={() => {
              setActionError("");
              setShowArchived(false);
            }}
          >
            Active
          </button>
          <button
            type="button"
            className={`${styles.viewTab} ${showArchived ? styles.viewTabActive : ""}`}
            onClick={() => {
              setActionError("");
              setShowArchived(true);
            }}
          >
            Archived
          </button>
        </div>
      </div>

      {actionError && (
        <p className="formError" role="alert">
          {actionError}
        </p>
      )}

      {isAdmin && !showArchived && (
        <div className={`card ${styles.formCard}`}>
          <h2 className="sectionTitle">New Project</h2>
          <form onSubmit={handleCreate} noValidate>
            {formError && <p className="formError" role="alert">{formError}</p>}
            <div className={styles.formGrid}>
              <div className="field">
                <label htmlFor="project-name">Name</label>
                <input
                  id="project-name"
                  type="text"
                  className="input"
                  maxLength={150}
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g. Internal Portal Redesign"
                />
              </div>
              {isSuperAdmin && (
                <div className="field">
                  <label htmlFor="project-company">Company</label>
                  <select
                    id="project-company"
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
                <label htmlFor="project-description">Description</label>
                <textarea
                  id="project-description"
                  className="textarea"
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Short summary of the project"
                />
              </div>
            </div>
            <div className="formActions">
              <button type="submit" className="btn btnPrimary" disabled={submitting}>
                {submitting ? "Creating..." : "Create project"}
              </button>
            </div>
          </form>
        </div>
      )}

      <div className="pageHeader">
        <h2 className="sectionTitle" style={{ margin: 0 }}>
          {showArchived ? "Archived Projects" : "Active Projects"}
        </h2>
        {isSuperAdmin && (
          <div className="field" style={{ margin: 0, minWidth: "200px" }}>
            <label htmlFor="filter-project-company">Filter by company</label>
            <select
              id="filter-project-company"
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
        <StateMessage kind="loading" message="Loading projects..." />
      ) : error ? (
        <StateMessage
          kind="error"
          title="Unable to load projects"
          message={error}
          onRetry={loadProjects}
        />
      ) : projects.length === 0 ? (
        <StateMessage
          title={showArchived ? "No archived projects" : "No projects yet"}
          message={
            showArchived
              ? "Archived projects will appear here and can be restored by admins."
              : "Use the form above to create your first project."
          }
        />
      ) : (
        <div className="tableWrap">
          <table className="table">
            <thead>
              <tr>
                <th>Project</th>
                {isSuperAdmin && <th>Company</th>}
                <th>Description</th>
                {showArchived ? (
                  <>
                    <th className={styles.dateCol}>Archived At</th>
                    <th>Archived By</th>
                  </>
                ) : (
                  <>
                    <th>Health &amp; Progress</th>
                    <th className={styles.dateCol}>Updated</th>
                  </>
                )}
                <th className={styles.actionCol}>Action</th>
              </tr>
            </thead>
            <tbody>
              {projects.map((project) => (
                <tr key={project.id}>
                  <td>
                    <Link href={`/projects/${project.id}`} className={styles.projectName}>
                      {project.name}
                    </Link>
                  </td>
                  {isSuperAdmin && <td>{project.company_name}</td>}
                  <td className={styles.description}>{project.description}</td>
                  {showArchived ? (
                    <>
                      <td className={styles.dateCol}>{formatDateTimeIst(project.archived_at)}</td>
                      <td>{project.archived_by_name || "-"}</td>
                    </>
                  ) : (
                    <>
                      <td className={styles.healthCol}>
                        <div className={styles.healthTop}>
                          <span
                            className={`${styles.healthBadge} ${
                              project.health === "Delayed"
                                ? styles.healthDelayed
                                : project.health === "At risk"
                                ? styles.healthRisk
                                : styles.healthOk
                            }`}
                          >
                            {project.health || "On track"}
                          </span>
                          <span className={styles.progressPct}>
                            {project.progress_percent || 0}%
                          </span>
                        </div>
                        <div
                          className={styles.progressTrack}
                          role="progressbar"
                          aria-valuenow={project.progress_percent || 0}
                          aria-valuemin={0}
                          aria-valuemax={100}
                        >
                          <div
                            className={styles.progressFill}
                            style={{ width: `${project.progress_percent || 0}%` }}
                          />
                        </div>
                      </td>
                      <td className={styles.dateCol}>{formatDate(project.updated_at)}</td>
                    </>
                  )}
                  <td className={styles.actionCol}>
                    <div className={styles.actionBtns}>
                      <Link href={`/projects/${project.id}`} className="btn btnSmall">
                        List
                      </Link>
                      <Link href={`/projects/${project.id}/board`} className="btn btnSmall">
                        Board
                      </Link>
                      <Link href={`/projects/${project.id}/issues`} className="btn btnSmall">
                        Issues
                      </Link>
                      {isAdmin && showArchived && (
                        <button
                          type="button"
                          className="btn btnSmall btnPrimary"
                          disabled={busyProjectId === project.id}
                          onClick={() => handleRestore(project)}
                        >
                          {busyProjectId === project.id ? "Restoring..." : "Restore"}
                        </button>
                      )}
                      {isAdmin && !showArchived && (
                        <button
                          type="button"
                          className="btn btnSmall"
                          disabled={busyProjectId === project.id}
                          onClick={() => handleArchive(project)}
                        >
                          {busyProjectId === project.id ? "Archiving..." : "Archive"}
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
