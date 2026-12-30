"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useCurrentUser } from "../../../../components/AuthShell";
import Badge from "../../../../components/Badge";
import StateMessage from "../../../../components/StateMessage";
import { apiRequest } from "../../../../lib/api";
import styles from "./page.module.css";

const SEVERITY_OPTIONS = ["Critical", "High", "Medium", "Low"];
const STATUS_OPTIONS = ["Open", "In Progress", "Resolved", "Closed"];
const CLOSED_STATUSES = new Set(["Resolved", "Closed"]);

function severityTone(severity) {
  if (severity === "Critical" || severity === "High") return "red";
  if (severity === "Medium") return "blue";
  return "neutral";
}

function statusTone(status) {
  if (status === "Resolved" || status === "Closed") return "green";
  if (status === "In Progress") return "blue";
  return "neutral";
}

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

function notifyBellRefresh() {
  if (typeof window !== "undefined") {
    window.dispatchEvent(new CustomEvent("notifications:refresh"));
  }
}

export default function ProjectIssuesPage() {
  const params = useParams();
  const currentUser = useCurrentUser();
  const isAdmin = Boolean(currentUser?.is_admin);
  const projectId = params.id;

  const [project, setProject] = useState(null);
  const [employees, setEmployees] = useState([]);
  const [tasks, setTasks] = useState([]);
  const [members, setMembers] = useState([]);
  const [issues, setIssues] = useState([]);
  const [selectedIssue, setSelectedIssue] = useState(null);

  const [loadingPage, setLoadingPage] = useState(true);
  const [pageError, setPageError] = useState("");
  const [loadingIssues, setLoadingIssues] = useState(false);
  const [actionError, setActionError] = useState("");

  // Filters
  const [filterStatus, setFilterStatus] = useState("");
  const [filterSeverity, setFilterSeverity] = useState("");

  // Create issue form
  const [showForm, setShowForm] = useState(false);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [severity, setSeverity] = useState("Medium");
  const [taskId, setTaskId] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState("");

  // Comment form
  const [commentBody, setCommentBody] = useState("");
  const [postingComment, setPostingComment] = useState(false);

  const isArchived = Boolean(project?.is_archived);
  const isMember = members.some((m) => m.employee_id === currentUser?.id);
  const canRaise = !isArchived && (isAdmin || isMember);

  const loadIssues = useCallback(async () => {
    setLoadingIssues(true);
    setActionError("");
    const query = new URLSearchParams();
    if (filterStatus) query.set("status", filterStatus);
    if (filterSeverity) query.set("severity", filterSeverity);
    try {
      const qs = query.toString();
      const data = await apiRequest(`/projects/${projectId}/issues${qs ? `?${qs}` : ""}`);
      setIssues(data);
    } catch (err) {
      setActionError(err.message || "Could not load issues.");
    } finally {
      setLoadingIssues(false);
    }
  }, [projectId, filterStatus, filterSeverity]);

  const loadIssueDetail = useCallback(async (issueId) => {
    try {
      const detail = await apiRequest(`/issues/${issueId}`);
      setSelectedIssue(detail);
    } catch (err) {
      setActionError(err.message || "Could not load issue details.");
    }
  }, []);

  const loadPage = useCallback(async () => {
    setLoadingPage(true);
    setPageError("");
    try {
      const projData = await apiRequest(`/projects/${projectId}`);
      const [empData, taskData, memberData] = await Promise.all([
        apiRequest(`/employees?company_id=${projData.company_id}`),
        apiRequest(`/projects/${projectId}/tasks`),
        apiRequest(`/projects/${projectId}/members`),
      ]);
      const mergedEmployees = [
        ...empData,
        ...memberData
          .filter((m) => m.is_external && !empData.some((e) => e.id === m.employee_id))
          .map((m) => ({
            id: m.employee_id,
            name: m.company_name ? `${m.name} (${m.company_name})` : m.name,
            role: m.role,
            is_external: true,
          })),
      ];
      setProject(projData);
      setEmployees(mergedEmployees);
      setTasks(taskData);
      setMembers(memberData);
    } catch (err) {
      setPageError(err.message || "Could not load project.");
    } finally {
      setLoadingPage(false);
    }
  }, [projectId]);

  useEffect(() => {
    loadPage();
  }, [loadPage]);

  useEffect(() => {
    if (project) {
      loadIssues();
    }
  }, [project, loadIssues]);

  async function handleCreateIssue(event) {
    event.preventDefault();
    setFormError("");
    if (!title.trim()) {
      setFormError("Issue title cannot be blank.");
      return;
    }
    setSubmitting(true);
    try {
      const created = await apiRequest(`/projects/${projectId}/issues`, {
        method: "POST",
        body: {
          title: title.trim(),
          description: description.trim(),
          severity,
          task_id: taskId ? Number(taskId) : null,
        },
      });
      setTitle("");
      setDescription("");
      setSeverity("Medium");
      setTaskId("");
      setShowForm(false);
      setSelectedIssue(created);
      await loadIssues();
      notifyBellRefresh();
    } catch (err) {
      setFormError(err.message || "Could not raise issue.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleUpdateIssue(issueId, patch) {
    setActionError("");
    try {
      const updated = await apiRequest(`/issues/${issueId}`, {
        method: "PATCH",
        body: patch,
      });
      setSelectedIssue(updated);
      await loadIssues();
      notifyBellRefresh();
    } catch (err) {
      setActionError(err.message || "Could not update issue.");
    }
  }

  async function handleReopen(issueId) {
    setActionError("");
    try {
      const updated = await apiRequest(`/issues/${issueId}/reopen`, { method: "POST" });
      setSelectedIssue(updated);
      await loadIssues();
      notifyBellRefresh();
    } catch (err) {
      setActionError(err.message || "Could not reopen issue.");
    }
  }

  async function handleAddComment(event) {
    event.preventDefault();
    if (!selectedIssue || !commentBody.trim()) return;
    setActionError("");
    setPostingComment(true);
    try {
      const updated = await apiRequest(`/issues/${selectedIssue.id}/comments`, {
        method: "POST",
        body: { body: commentBody.trim() },
      });
      setCommentBody("");
      setSelectedIssue(updated);
      notifyBellRefresh();
    } catch (err) {
      setActionError(err.message || "Could not post comment.");
    } finally {
      setPostingComment(false);
    }
  }

  if (loadingPage) {
    return (
      <section>
        <p className={styles.backLink}>
          <Link href="/projects">&larr; Back to projects</Link>
        </p>
        <StateMessage kind="loading" message="Loading issues..." />
      </section>
    );
  }

  if (pageError || !project) {
    return (
      <section>
        <p className={styles.backLink}>
          <Link href="/projects">&larr; Back to projects</Link>
        </p>
        <StateMessage
          kind="error"
          title="Unable to open issues"
          message={pageError || "Project not found."}
          onRetry={loadPage}
        />
      </section>
    );
  }

  const canReopenSelected =
    selectedIssue &&
    !isArchived &&
    CLOSED_STATUSES.has(selectedIssue.status) &&
    (isAdmin || selectedIssue.reporter_id === currentUser?.id);
  const canChangeSelectedStatus =
    selectedIssue &&
    !isArchived &&
    (isAdmin ||
      (selectedIssue.assigned_to === currentUser?.id &&
        (!CLOSED_STATUSES.has(selectedIssue.status) ||
          selectedIssue.reporter_id === currentUser?.id)));
  const selectableStatuses =
    selectedIssue &&
    CLOSED_STATUSES.has(selectedIssue.status) &&
    !isAdmin &&
    selectedIssue.reporter_id !== currentUser?.id
      ? STATUS_OPTIONS.filter((opt) => CLOSED_STATUSES.has(opt))
      : STATUS_OPTIONS;

  return (
    <section>
      <p className={styles.backLink}>
        <Link href="/projects">&larr; Back to projects</Link>
      </p>

      <div className="pageHeader">
        <div>
          <h1 className="pageTitle">{project.name}</h1>
          <p className="pageSubtitle">Track bugs, blockers, @username comments, and activity history.</p>
        </div>
        <div className={styles.headerRight}>
          <div className={styles.viewTabs} role="tablist" aria-label="Project view">
            <Link href={`/projects/${projectId}`} className={styles.viewTab}>
              List
            </Link>
            <Link href={`/projects/${projectId}/board`} className={styles.viewTab}>
              Board
            </Link>
            <Link
              href={`/projects/${projectId}/issues`}
              className={`${styles.viewTab} ${styles.viewTabActive}`}
              aria-current="page"
            >
              Issues
            </Link>
          </div>
          {canRaise && !showForm && (
            <button type="button" className="btn btnPrimary btnSmall" onClick={() => setShowForm(true)}>
              Raise issue
            </button>
          )}
        </div>
      </div>

      {isArchived && (
        <div className={styles.archivedBanner} role="status">
          This project is archived and read-only. Restore it to raise or update issues.
        </div>
      )}

      {!isAdmin && !isMember && !isArchived && (
        <p className={styles.infoNote}>
          Only project members and admins can raise or comment on issues.
        </p>
      )}

      {actionError && (
        <p className="formError" role="alert">
          {actionError}
        </p>
      )}

      {canRaise && showForm && (
        <div className={`card ${styles.formCard}`}>
          <h2 className="sectionTitle">Raise New Issue</h2>
          <form onSubmit={handleCreateIssue} noValidate>
            {formError && (
              <p className="formError" role="alert">
                {formError}
              </p>
            )}
            <div className={styles.formGrid}>
              <div className="field">
                <label htmlFor="issue-title">Title</label>
                <input
                  id="issue-title"
                  type="text"
                  className="input"
                  maxLength={200}
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                />
              </div>
              <div className="field">
                <label htmlFor="issue-severity">Severity</label>
                <select
                  id="issue-severity"
                  className="select"
                  value={severity}
                  onChange={(e) => setSeverity(e.target.value)}
                >
                  {SEVERITY_OPTIONS.map((opt) => (
                    <option key={opt} value={opt}>
                      {opt}
                    </option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label htmlFor="issue-task">Linked task (optional)</label>
                <select
                  id="issue-task"
                  className="select"
                  value={taskId}
                  onChange={(e) => setTaskId(e.target.value)}
                >
                  <option value="">Project level</option>
                  {tasks.map((t) => (
                    <option key={t.id} value={String(t.id)}>
                      {t.title}
                    </option>
                  ))}
                </select>
              </div>
            </div>
            <div className="field">
              <label htmlFor="issue-desc">Description</label>
              <textarea
                id="issue-desc"
                className="textarea"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
              />
            </div>
            <div className="formActions">
              <button type="submit" className="btn btnPrimary" disabled={submitting}>
                {submitting ? "Submitting..." : "Submit issue"}
              </button>
              <button type="button" className="btn" onClick={() => setShowForm(false)}>
                Cancel
              </button>
            </div>
          </form>
        </div>
      )}

      <div className={`card ${styles.filterBar}`}>
        <div className={styles.filterGroup}>
          <label htmlFor="issue-filter-status">Status</label>
          <select
            id="issue-filter-status"
            className="select"
            value={filterStatus}
            onChange={(e) => setFilterStatus(e.target.value)}
          >
            <option value="">All statuses</option>
            {STATUS_OPTIONS.map((opt) => (
              <option key={opt} value={opt}>
                {opt}
              </option>
            ))}
          </select>
        </div>
        <div className={styles.filterGroup}>
          <label htmlFor="issue-filter-severity">Severity</label>
          <select
            id="issue-filter-severity"
            className="select"
            value={filterSeverity}
            onChange={(e) => setFilterSeverity(e.target.value)}
          >
            <option value="">All severities</option>
            {SEVERITY_OPTIONS.map((opt) => (
              <option key={opt} value={opt}>
                {opt}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className={styles.layout}>
        <div className={styles.listCol}>
          {loadingIssues ? (
            <StateMessage kind="loading" message="Loading issues..." />
          ) : issues.length === 0 ? (
            <StateMessage title="No issues found" message="Raise an issue to start tracking it here." />
          ) : (
            <div className={styles.issueList}>
              {issues.map((issue) => (
                <button
                  key={issue.id}
                  type="button"
                  onClick={() => loadIssueDetail(issue.id)}
                  className={`card ${styles.issueCard} ${
                    selectedIssue?.id === issue.id ? styles.issueCardSelected : ""
                  }`}
                >
                  <div className={styles.issueCardTop}>
                    <span className={styles.issueTitle}>{issue.title}</span>
                    <div className={styles.badges}>
                      <Badge label={issue.severity} tone={severityTone(issue.severity)} />
                      <Badge label={issue.status} tone={statusTone(issue.status)} />
                    </div>
                  </div>
                  <div className={styles.issueMeta}>
                    <span>Reporter: {issue.reporter_name || "-"}</span>
                    <span>&middot;</span>
                    <span>Assignee: {issue.assignee_name || "Unassigned"}</span>
                    {issue.task_title && (
                      <>
                        <span>&middot;</span>
                        <span>Task: {issue.task_title}</span>
                      </>
                    )}
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>

        <div className={styles.detailCol}>
          {!selectedIssue ? (
            <div className="card">
              <p className={styles.muted}>Select an issue to view details, comments, and activity history.</p>
            </div>
          ) : (
            <div className={`card ${styles.detailCard}`}>
              <div className={styles.detailHeader}>
                <h2 className={styles.detailTitle}>{selectedIssue.title}</h2>
                <div className={styles.badges}>
                  <Badge label={selectedIssue.severity} tone={severityTone(selectedIssue.severity)} />
                  <Badge label={selectedIssue.status} tone={statusTone(selectedIssue.status)} />
                </div>
              </div>

              {selectedIssue.description && (
                <p className={styles.detailDesc}>{selectedIssue.description}</p>
              )}

              <div className={styles.metaGrid}>
                <div>
                  <span className={styles.metaLabel}>Reporter</span>
                  <div>{selectedIssue.reporter_name || "-"}</div>
                </div>
                {selectedIssue.task_title && (
                  <div>
                    <span className={styles.metaLabel}>Linked Task</span>
                    <div>
                      <Link href={`/projects/${projectId}`}>{selectedIssue.task_title}</Link>
                    </div>
                  </div>
                )}
                <div>
                  <span className={styles.metaLabel}>Assignee</span>
                  {isAdmin && !isArchived ? (
                    <select
                      aria-label="Issue assignee"
                      className="select"
                      value={selectedIssue.assigned_to === null ? "" : String(selectedIssue.assigned_to)}
                      onChange={(e) =>
                        handleUpdateIssue(selectedIssue.id, {
                          assigned_to: e.target.value ? Number(e.target.value) : null,
                        })
                      }
                    >
                      <option value="">Unassigned</option>
                      {employees.map((emp) => (
                        <option key={emp.id} value={String(emp.id)}>
                          {emp.name}
                        </option>
                      ))}
                    </select>
                  ) : (
                    <div>{selectedIssue.assignee_name || "Unassigned"}</div>
                  )}
                </div>
                <div>
                  <span className={styles.metaLabel}>Status</span>
                  {canChangeSelectedStatus ? (
                    <select
                      aria-label="Issue status"
                      className="select"
                      value={selectedIssue.status}
                      onChange={(e) =>
                        handleUpdateIssue(selectedIssue.id, { status: e.target.value })
                      }
                    >
                      {selectableStatuses.map((opt) => (
                        <option key={opt} value={opt}>
                          {opt}
                        </option>
                      ))}
                    </select>
                  ) : (
                    <div>{selectedIssue.status}</div>
                  )}
                </div>
                <div>
                  <span className={styles.metaLabel}>Created</span>
                  <div>{formatDateTimeIst(selectedIssue.created_at)}</div>
                </div>
                <div>
                  <span className={styles.metaLabel}>Updated</span>
                  <div>{formatDateTimeIst(selectedIssue.updated_at)}</div>
                </div>
                {selectedIssue.resolved_at && (
                  <div>
                    <span className={styles.metaLabel}>Resolved</span>
                    <div>{formatDateTimeIst(selectedIssue.resolved_at)}</div>
                  </div>
                )}
                {selectedIssue.closed_at && (
                  <div>
                    <span className={styles.metaLabel}>Closed</span>
                    <div>{formatDateTimeIst(selectedIssue.closed_at)}</div>
                  </div>
                )}
              </div>

              {canReopenSelected && (
                <div className={styles.reopenRow}>
                  <button
                    type="button"
                    className="btn btnSmall"
                    onClick={() => handleReopen(selectedIssue.id)}
                  >
                    Reopen issue
                  </button>
                </div>
              )}

              <div className={styles.sectionBlock}>
                <h3 className="sectionTitle">Comments ({selectedIssue.comments.length})</h3>
                {selectedIssue.comments.length === 0 ? (
                  <p className={styles.muted}>No comments yet.</p>
                ) : (
                  <div className={styles.comments}>
                    {selectedIssue.comments.map((c) => (
                      <div key={c.id} className={styles.comment}>
                        <div className={styles.commentMeta}>
                          <strong>{c.author_name || "Unknown"}</strong>
                          <span>{formatDateTimeIst(c.created_at)}</span>
                        </div>
                        <p className={styles.commentBody}>{c.body}</p>
                      </div>
                    ))}
                  </div>
                )}

                {canRaise && (
                  <form onSubmit={handleAddComment} className={styles.commentForm}>
                    <textarea
                      className="textarea"
                      placeholder="Add a comment (mention colleagues with @username)..."
                      value={commentBody}
                      onChange={(e) => setCommentBody(e.target.value)}
                    />
                    <button
                      type="submit"
                      className="btn btnPrimary btnSmall"
                      disabled={postingComment || !commentBody.trim()}
                    >
                      {postingComment ? "Posting..." : "Post comment"}
                    </button>
                  </form>
                )}
              </div>

              <div className={styles.sectionBlock}>
                <h3 className="sectionTitle">Activity History</h3>
                <ul className={styles.activityList}>
                  {selectedIssue.activities.map((a) => (
                    <li key={a.id} className={styles.activityItem}>
                      <span>
                        <strong>{a.actor_name || "System"}</strong> &middot; {a.action}
                        {a.old_value && a.new_value
                          ? `: ${a.old_value} -> ${a.new_value}`
                          : a.new_value
                          ? `: ${a.new_value}`
                          : ""}
                      </span>
                      <span className={styles.activityTime}>{formatDateTimeIst(a.created_at)}</span>
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
