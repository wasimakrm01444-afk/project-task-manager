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

  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState("");

  const loadProjects = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await apiRequest("/projects");
      setProjects(data);
    } catch (err) {
      setError(err.message || "Could not load projects.");
    } finally {
      setLoading(false);
    }
  }, []);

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
      await apiRequest("/projects", {
        method: "POST",
        body: { name: name.trim(), description: description.trim() },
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

      <h2 className="sectionTitle">All Projects</h2>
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
                  <td className={styles.description}>{project.description}</td>
                  <td className={styles.dateCol}>{formatDate(project.updated_at)}</td>
                  <td className={styles.actionCol}>
                    <Link href={`/projects/${project.id}`} className="btn btnSmall">
                      Open
                    </Link>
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
