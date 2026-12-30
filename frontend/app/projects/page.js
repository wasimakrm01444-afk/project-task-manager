"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useCurrentUser } from "../../components/AuthShell";
import StateMessage from "../../components/StateMessage";
import { apiRequest, formatDate } from "../../lib/api";
import styles from "./page.module.css";

export default function ProjectsPage() {
  const currentUser = useCurrentUser();
  const isAdmin = Boolean(currentUser?.is_admin);
  const isSuperAdmin = Boolean(currentUser?.is_super_admin);

  const [projects, setProjects] = useState([]);
  const [companies, setCompanies] = useState([]);
  const [filterCompanyId, setFilterCompanyId] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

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
      const query = isSuperAdmin && filterCompanyId ? `?company_id=${filterCompanyId}` : "";
      const data = await apiRequest(`/projects${query}`);
      setProjects(data);
    } catch (err) {
      setError(err.message || "Could not load projects.");
    } finally {
      setLoading(false);
    }
  }, [isSuperAdmin, filterCompanyId]);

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

  return (
    <section>
      <div className="pageHeader">
        <div>
          <h1 className="pageTitle">Projects</h1>
          <p className="pageSubtitle">Create projects and open one to manage its tasks.</p>
        </div>
      </div>

      {isAdmin && (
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
        <h2 className="sectionTitle" style={{ margin: 0 }}>All Projects</h2>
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
          title="No projects yet"
          message="Use the form above to create your first project."
        />
      ) : (
        <div className="tableWrap">
          <table className="table">
            <thead>
              <tr>
                <th>Project</th>
                {isSuperAdmin && <th>Company</th>}
                <th>Description</th>
                <th className={styles.dateCol}>Updated</th>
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
                  <td className={styles.dateCol}>{formatDate(project.updated_at)}</td>
                  <td className={styles.actionCol}>
                    <div className={styles.actionBtns}>
                      <Link href={`/projects/${project.id}`} className="btn btnSmall">
                        List
                      </Link>
                      <Link href={`/projects/${project.id}/board`} className="btn btnSmall">
                        Board
                      </Link>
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
