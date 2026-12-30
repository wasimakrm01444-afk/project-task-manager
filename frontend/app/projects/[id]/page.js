"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useCurrentUser } from "../../../components/AuthShell";
import Badge from "../../../components/Badge";
import ProjectAttachments from "../../../components/ProjectAttachments";
import ProjectMembers from "../../../components/ProjectMembers";
import StateMessage from "../../../components/StateMessage";
import { apiRequest, formatDate } from "../../../lib/api";
import {
  PRIORITY_OPTIONS,
  STATUS_OPTIONS,
  formatStatus,
  priorityTone,
} from "../../../lib/status";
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

export default function ProjectDetailPage() {
  const params = useParams();
  const router = useRouter();
  const currentUser = useCurrentUser();
  const isAdmin = Boolean(currentUser?.is_admin);
  const projectId = params.id;

  const [project, setProject] = useState(null);
  const [employees, setEmployees] = useState([]);
  const [tasks, setTasks] = useState([]);
  const [members, setMembers] = useState([]);

  const [loadingPage, setLoadingPage] = useState(true);
  const [pageError, setPageError] = useState("");
  const [loadingTasks, setLoadingTasks] = useState(false);
  const [tasksError, setTasksError] = useState("");
  const [actionError, setActionError] = useState("");
  const [actionSuccess, setActionSuccess] = useState("");
  const [remindingTaskId, setRemindingTaskId] = useState(null);
  const [togglingArchive, setTogglingArchive] = useState(false);

  // Filters, search, and sort
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [assigneeFilter, setAssigneeFilter] = useState("");
  const [sortBy, setSortBy] = useState("created_at");
  const [sortOrder, setSortOrder] = useState("desc");

  // Project edit state
  const [editingProject, setEditingProject] = useState(false);
  const [projName, setProjName] = useState("");
  const [projDescription, setProjDescription] = useState("");
  const [savingProject, setSavingProject] = useState(false);
  const [projectFormError, setProjectFormError] = useState("");

  // Task create/edit state
  const [showTaskForm, setShowTaskForm] = useState(false);
  const [editingTaskId, setEditingTaskId] = useState(null);
  const [taskTitle, setTaskTitle] = useState("");
  const [taskDescription, setTaskDescription] = useState("");
  const [taskStatus, setTaskStatus] = useState("Todo");
  const [taskPriority, setTaskPriority] = useState("Medium");
  const [taskAssignedTo, setTaskAssignedTo] = useState("");
  const [taskDueDate, setTaskDueDate] = useState("");
  const [savingTask, setSavingTask] = useState(false);
  const [taskFormError, setTaskFormError] = useState("");

  const loadTasks = useCallback(async () => {
    setLoadingTasks(true);
    setTasksError("");
    const query = new URLSearchParams();
    if (search.trim()) query.set("search", search.trim());
    if (statusFilter) query.set("status", statusFilter);
    if (assigneeFilter === "unassigned") {
      query.set("unassigned", "true");
    } else if (assigneeFilter) {
      query.set("assigned_to", assigneeFilter);
    }
    if (sortBy) query.set("sort_by", sortBy);
    if (sortOrder) query.set("sort_order", sortOrder);

    try {
      const qs = query.toString();
      const data = await apiRequest(`/projects/${projectId}/tasks${qs ? `?${qs}` : ""}`);
      setTasks(data);
    } catch (err) {
      setTasksError(err.message || "Could not load tasks.");
    } finally {
      setLoadingTasks(false);
    }
  }, [projectId, search, statusFilter, assigneeFilter, sortBy, sortOrder]);

  const loadProjectAndEmployees = useCallback(async () => {
    setLoadingPage(true);
    setPageError("");
    try {
      const projData = await apiRequest(`/projects/${projectId}`);
      const empData = await apiRequest(`/employees?company_id=${projData.company_id}`);
      setProject(projData);
      setProjName(projData.name);
      setProjDescription(projData.description);
      setEmployees(empData);
    } catch (err) {
      setPageError(err.message || "Could not load project.");
    } finally {
      setLoadingPage(false);
    }
  }, [projectId]);

  useEffect(() => {
    loadProjectAndEmployees();
  }, [loadProjectAndEmployees]);

  useEffect(() => {
    if (project) {
      loadTasks();
    }
  }, [project, loadTasks]);

  function openNewTaskForm() {
    setEditingTaskId(null);
    setTaskTitle("");
    setTaskDescription("");
    setTaskStatus("Todo");
    setTaskPriority("Medium");
    setTaskAssignedTo("");
    setTaskDueDate("");
    setTaskFormError("");
    setShowTaskForm(true);
  }

  function openEditTaskForm(task) {
    setEditingTaskId(task.id);
    setTaskTitle(task.title);
    setTaskDescription(task.description || "");
    setTaskStatus(task.status);
    setTaskPriority(task.priority);
    setTaskAssignedTo(task.assigned_to === null ? "" : String(task.assigned_to));
    setTaskDueDate(task.due_date || "");
    setTaskFormError("");
    setShowTaskForm(true);
  }

  function closeTaskForm() {
    setShowTaskForm(false);
    setEditingTaskId(null);
    setTaskFormError("");
  }

  async function handleSaveProject(event) {
    event.preventDefault();
    setProjectFormError("");

    if (!projName.trim()) {
      setProjectFormError("Project name cannot be blank.");
      return;
    }
    if (!projDescription.trim()) {
      setProjectFormError("Project description cannot be blank.");
      return;
    }

    setSavingProject(true);
    try {
      const updated = await apiRequest(`/projects/${projectId}`, {
        method: "PATCH",
        body: { name: projName.trim(), description: projDescription.trim() },
      });
      setProject(updated);
      setEditingProject(false);
    } catch (err) {
      setProjectFormError(err.message || "Could not update project.");
    } finally {
      setSavingProject(false);
    }
  }

  async function handleArchiveProject() {
    const confirmed = window.confirm(
      `Archive "${project.name}"? Its tasks will become read-only and be hidden from dashboards, progress, and alerts until restored. No data is deleted.`
    );
    if (!confirmed) return;

    setActionError("");
    setActionSuccess("");
    setTogglingArchive(true);
    try {
      const updated = await apiRequest(`/projects/${projectId}/archive`, {
        method: "POST",
      });
      setProject(updated);
      setEditingProject(false);
      setShowTaskForm(false);
      setActionSuccess("Project archived.");
    } catch (err) {
      setActionError(err.message || "Could not archive project.");
    } finally {
      setTogglingArchive(false);
    }
  }

  async function handleRestoreProject() {
    setActionError("");
    setActionSuccess("");
    setTogglingArchive(true);
    try {
      const updated = await apiRequest(`/projects/${projectId}/restore`, {
        method: "POST",
      });
      setProject(updated);
      setActionSuccess("Project restored.");
    } catch (err) {
      setActionError(err.message || "Could not restore project.");
    } finally {
      setTogglingArchive(false);
    }
  }

  async function handleDeleteProject() {
    const confirmed = window.confirm(
      `Delete project "${project.name}" and all of its tasks? This cannot be undone.`
    );
    if (!confirmed) return;

    setActionError("");
    try {
      await apiRequest(`/projects/${projectId}`, { method: "DELETE" });
      router.push("/projects");
    } catch (err) {
      setActionError(err.message || "Could not delete project.");
    }
  }

  async function handleSaveTask(event) {
    event.preventDefault();
    setTaskFormError("");

    if (!taskTitle.trim()) {
      setTaskFormError("Task title cannot be blank.");
      return;
    }

    const body = {
      title: taskTitle.trim(),
      description: taskDescription.trim(),
      status: taskStatus,
      priority: taskPriority,
      assigned_to: taskAssignedTo ? Number(taskAssignedTo) : null,
      due_date: taskDueDate || null,
    };

    setSavingTask(true);
    try {
      if (editingTaskId === null) {
        await apiRequest("/tasks", {
          method: "POST",
          body: { ...body, project_id: Number(projectId) },
        });
      } else {
        await apiRequest(`/tasks/${editingTaskId}`, {
          method: "PATCH",
          body,
        });
      }
      closeTaskForm();
      await loadTasks();
    } catch (err) {
      setTaskFormError(err.message || "Could not save task.");
    } finally {
      setSavingTask(false);
    }
  }

  async function handleQuickUpdate(taskId, patch) {
    setActionError("");
    try {
      const updated = await apiRequest(`/tasks/${taskId}`, {
        method: "PATCH",
        body: patch,
      });
      setTasks((prev) => prev.map((t) => (t.id === taskId ? updated : t)));
    } catch (err) {
      setActionError(err.message || "Could not update task.");
    }
  }

  async function handleDeleteTask(task) {
    const confirmed = window.confirm(`Delete task "${task.title}"?`);
    if (!confirmed) return;

    setActionError("");
    setActionSuccess("");
    try {
      await apiRequest(`/tasks/${task.id}`, { method: "DELETE" });
      await loadTasks();
    } catch (err) {
      setActionError(err.message || "Could not delete task.");
    }
  }

  async function handleSendReminder(task) {
    const assignee = assignableEmployees.find((emp) => emp.id === task.assigned_to);
    const recipientLabel = assignee ? assignee.name : "the assigned employee";
    const confirmed = window.confirm(
      `Send an overdue reminder email to ${recipientLabel} for "${task.title}"?`
    );
    if (!confirmed) return;

    setActionError("");
    setActionSuccess("");
    setRemindingTaskId(task.id);
    try {
      const result = await apiRequest(`/tasks/${task.id}/remind`, { method: "POST" });
      setActionSuccess(result?.detail || "Reminder email sent.");
    } catch (err) {
      setActionError(err.message || "Could not send reminder email.");
    } finally {
      setRemindingTaskId(null);
    }
  }

  function clearFilters() {
    setSearch("");
    setStatusFilter("");
    setAssigneeFilter("");
    setSortBy("created_at");
    setSortOrder("desc");
  }

  const hasActiveFilters = Boolean(search.trim() || statusFilter || assigneeFilter);
  const isArchived = Boolean(project?.is_archived);
  const isMember = members.some((m) => m.employee_id === currentUser?.id);
  const assignableEmployees = [
    ...employees,
    ...members
      .filter((m) => m.is_external && !employees.some((e) => e.id === m.employee_id))
      .map((m) => ({
        id: m.employee_id,
        name: m.company_name ? `${m.name} (${m.company_name})` : m.name,
        role: m.role,
        is_external: true,
      })),
  ];

  if (loadingPage) {
    return (
      <section>
        <p className={styles.backLink}>
          <Link href="/projects">&larr; Back to projects</Link>
        </p>
        <StateMessage kind="loading" message="Loading project..." />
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
          title="Unable to open project"
          message={pageError || "Project not found."}
          onRetry={loadProjectAndEmployees}
        />
      </section>
    );
  }

  return (
    <section>
      <p className={styles.backLink}>
        <Link href="/projects">&larr; Back to projects</Link>
      </p>

      <div className={`card ${styles.projectCard}`}>
        {editingProject ? (
          <form onSubmit={handleSaveProject} noValidate>
            <h2 className="sectionTitle">Edit Project</h2>
            {projectFormError && <p className="formError" role="alert">{projectFormError}</p>}
            <div className="field">
              <label htmlFor="edit-project-name">Name</label>
              <input
                id="edit-project-name"
                className="input"
                type="text"
                maxLength={150}
                value={projName}
                onChange={(e) => setProjName(e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="edit-project-desc">Description</label>
              <textarea
                id="edit-project-desc"
                className="textarea"
                value={projDescription}
                onChange={(e) => setProjDescription(e.target.value)}
              />
            </div>
            <div className="formActions">
              <button type="submit" className="btn btnPrimary" disabled={savingProject}>
                {savingProject ? "Saving..." : "Save project"}
              </button>
              <button
                type="button"
                className="btn"
                onClick={() => {
                  setEditingProject(false);
                  setProjName(project.name);
                  setProjDescription(project.description);
                  setProjectFormError("");
                }}
              >
                Cancel
              </button>
            </div>
          </form>
        ) : (
          <div className={styles.projectHeader}>
            <div>
              <h1 className="pageTitle">{project.name}</h1>
              <p className={styles.projectDesc}>{project.description}</p>
              <p className={styles.meta}>Last updated: {formatDate(project.updated_at)}</p>
            </div>
            {isAdmin && (
              <div className={styles.headerActions}>
                {isArchived ? (
                  <button
                    type="button"
                    className="btn btnPrimary"
                    disabled={togglingArchive}
                    onClick={handleRestoreProject}
                  >
                    {togglingArchive ? "Restoring..." : "Restore project"}
                  </button>
                ) : (
                  <>
                    <button type="button" className="btn" onClick={() => setEditingProject(true)}>
                      Edit project
                    </button>
                    <button
                      type="button"
                      className="btn"
                      disabled={togglingArchive}
                      onClick={handleArchiveProject}
                    >
                      {togglingArchive ? "Archiving..." : "Archive project"}
                    </button>
                    <button type="button" className="btn btnDanger" onClick={handleDeleteProject}>
                      Delete project
                    </button>
                  </>
                )}
              </div>
            )}
          </div>
        )}
      </div>

      {isArchived && (
        <div className={styles.archivedBanner} role="status">
          <span>
            <strong>Archived</strong> on {formatDateTimeIst(project.archived_at)}
            {project.archived_by_name ? ` by ${project.archived_by_name}` : ""}. Existing tasks are
            read-only and excluded from dashboards, progress, alerts, and employee task lists until
            restored.
          </span>
        </div>
      )}

      {actionSuccess && (
        <p className={styles.formSuccess} role="status">
          {actionSuccess}
        </p>
      )}
      {actionError && <p className="formError" role="alert">{actionError}</p>}

      <div className={styles.tasksHeader}>
        <div className={styles.tasksHeaderLeft}>
          <h2 className="sectionTitle">Tasks</h2>
          <div className={styles.viewTabs} role="tablist" aria-label="Task view">
            <Link
              href={`/projects/${projectId}`}
              className={`${styles.viewTab} ${styles.viewTabActive}`}
              aria-current="page"
            >
              List
            </Link>
            <Link href={`/projects/${projectId}/board`} className={styles.viewTab}>
              Board
            </Link>
            <Link href={`/projects/${projectId}/issues`} className={styles.viewTab}>
              Issues
            </Link>
          </div>
        </div>
        {isAdmin && !isArchived && !showTaskForm && (
          <button type="button" className="btn btnPrimary" onClick={openNewTaskForm}>
            Add task
          </button>
        )}
      </div>

      {isAdmin && !isArchived && showTaskForm && (
        <div className={`card ${styles.taskFormCard}`}>
          <h3 className="sectionTitle">{editingTaskId === null ? "New Task" : "Edit Task"}</h3>
          <form onSubmit={handleSaveTask} noValidate>
            {taskFormError && <p className="formError" role="alert">{taskFormError}</p>}
            <div className={styles.taskFormGrid}>
              <div className="field">
                <label htmlFor="task-title">Title</label>
                <input
                  id="task-title"
                  type="text"
                  className="input"
                  maxLength={200}
                  value={taskTitle}
                  onChange={(e) => setTaskTitle(e.target.value)}
                  placeholder="Short task title"
                />
              </div>
              <div className="field">
                <label htmlFor="task-assignee">Assignee</label>
                <select
                  id="task-assignee"
                  className="select"
                  value={taskAssignedTo}
                  onChange={(e) => setTaskAssignedTo(e.target.value)}
                >
                  <option value="">Unassigned</option>
                  {assignableEmployees.map((emp) => (
                    <option key={emp.id} value={String(emp.id)}>
                      {emp.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label htmlFor="task-status">Status</label>
                <select
                  id="task-status"
                  className="select"
                  value={taskStatus}
                  onChange={(e) => setTaskStatus(e.target.value)}
                >
                  {STATUS_OPTIONS.map((opt) => (
                    <option key={opt} value={opt}>
                      {formatStatus(opt)}
                    </option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label htmlFor="task-priority">Priority</label>
                <select
                  id="task-priority"
                  className="select"
                  value={taskPriority}
                  onChange={(e) => setTaskPriority(e.target.value)}
                >
                  {PRIORITY_OPTIONS.map((opt) => (
                    <option key={opt} value={opt}>
                      {opt}
                    </option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label htmlFor="task-due-date">Due date (optional)</label>
                <input
                  id="task-due-date"
                  type="date"
                  className="input"
                  value={taskDueDate}
                  onChange={(e) => setTaskDueDate(e.target.value)}
                />
              </div>
            </div>
            <div className="field">
              <label htmlFor="task-description">Description (optional)</label>
              <textarea
                id="task-description"
                className="textarea"
                value={taskDescription}
                onChange={(e) => setTaskDescription(e.target.value)}
                placeholder="Additional notes for this task"
              />
            </div>
            <div className="formActions">
              <button type="submit" className="btn btnPrimary" disabled={savingTask}>
                {savingTask ? "Saving..." : editingTaskId === null ? "Create task" : "Save task"}
              </button>
              <button type="button" className="btn" onClick={closeTaskForm}>
                Cancel
              </button>
            </div>
          </form>
        </div>
      )}

      <div className={`card ${styles.filterBar}`}>
        <div className={styles.filterGroup}>
          <label htmlFor="filter-search">Search</label>
          <input
            id="filter-search"
            type="search"
            className="input"
            placeholder="Title or description"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <div className={styles.filterGroup}>
          <label htmlFor="filter-status">Status</label>
          <select
            id="filter-status"
            className="select"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
          >
            <option value="">All statuses</option>
            {STATUS_OPTIONS.map((opt) => (
              <option key={opt} value={opt}>
                {formatStatus(opt)}
              </option>
            ))}
          </select>
        </div>
        <div className={styles.filterGroup}>
          <label htmlFor="filter-assignee">Assignee</label>
          <select
            id="filter-assignee"
            className="select"
            value={assigneeFilter}
            onChange={(e) => setAssigneeFilter(e.target.value)}
          >
            <option value="">All assignees</option>
            <option value="unassigned">Unassigned</option>
            {assignableEmployees.map((emp) => (
              <option key={emp.id} value={String(emp.id)}>
                {emp.name}
              </option>
            ))}
          </select>
        </div>
        <div className={styles.filterGroup}>
          <label htmlFor="filter-sort">Sort by</label>
          <select
            id="filter-sort"
            className="select"
            value={sortBy}
            onChange={(e) => {
              const nextSort = e.target.value;
              setSortBy(nextSort);
              setSortOrder(nextSort === "due_date" ? "asc" : "desc");
            }}
          >
            <option value="created_at">Created date</option>
            <option value="priority">Priority</option>
            <option value="due_date">Due date</option>
          </select>
        </div>
        <div className={styles.filterGroup}>
          <label htmlFor="filter-order">Order</label>
          <select
            id="filter-order"
            className="select"
            value={sortOrder}
            onChange={(e) => setSortOrder(e.target.value)}
          >
            <option value="desc">Descending</option>
            <option value="asc">Ascending</option>
          </select>
        </div>
        {hasActiveFilters && (
          <div className={styles.clearWrap}>
            <button type="button" className="btn btnSmall" onClick={clearFilters}>
              Clear filters
            </button>
          </div>
        )}
      </div>

      {loadingTasks ? (
        <StateMessage kind="loading" message="Loading tasks..." />
      ) : tasksError ? (
        <StateMessage
          kind="error"
          title="Unable to load tasks"
          message={tasksError}
          onRetry={loadTasks}
        />
      ) : tasks.length === 0 ? (
        <StateMessage
          title={hasActiveFilters ? "No matching tasks" : "No tasks yet"}
          message={
            hasActiveFilters
              ? "Try changing or clearing your search and filters."
              : "Click Add task to create the first task in this project."
          }
        />
      ) : (
        <div className="tableWrap">
          <table className={`table ${styles.taskTable}`}>
            <thead>
              <tr>
                <th>Task</th>
                <th>Status</th>
                <th>Priority</th>
                <th>Assignee</th>
                <th>Due Date</th>
                {isAdmin && !isArchived && <th className={styles.actionsCol}>Actions</th>}
              </tr>
            </thead>
            <tbody>
              {tasks.map((task) => {
                const assignee = assignableEmployees.find((emp) => emp.id === task.assigned_to);
                const canChangeStatus =
                  !isArchived && (isAdmin || task.assigned_to === currentUser?.id);
                return (
                <tr key={task.id}>
                  <td>
                    <div className={styles.taskTitle}>{task.title}</div>
                    {task.description && (
                      <div className={styles.taskDesc}>{task.description}</div>
                    )}
                  </td>
                  <td>
                    {canChangeStatus ? (
                      <select
                        aria-label={`Status for ${task.title}`}
                        className={`select ${styles.inlineSelect}`}
                        value={task.status}
                        onChange={(e) =>
                          handleQuickUpdate(task.id, { status: e.target.value })
                        }
                      >
                        {STATUS_OPTIONS.map((opt) => (
                          <option key={opt} value={opt}>
                            {formatStatus(opt)}
                          </option>
                        ))}
                      </select>
                    ) : (
                      <span>{formatStatus(task.status)}</span>
                    )}
                  </td>
                  <td>
                    <Badge label={task.priority} tone={priorityTone(task.priority)} />
                  </td>
                  <td>
                    {isAdmin && !isArchived ? (
                      <select
                        aria-label={`Assignee for ${task.title}`}
                        className={`select ${styles.inlineSelect}`}
                        value={task.assigned_to === null ? "" : String(task.assigned_to)}
                        onChange={(e) =>
                          handleQuickUpdate(task.id, {
                            assigned_to: e.target.value ? Number(e.target.value) : null,
                          })
                        }
                      >
                        <option value="">Unassigned</option>
                        {assignableEmployees.map((emp) => (
                          <option key={emp.id} value={String(emp.id)}>
                            {emp.name}
                          </option>
                        ))}
                      </select>
                    ) : (
                      <span>{assignee ? assignee.name : "Unassigned"}</span>
                    )}
                  </td>
                  <td className={styles.dueCol}>
                    <div>{formatDate(task.due_date)}</div>
                    {task.is_overdue && (
                      <div className={styles.overdueWrap}>
                        <Badge label="Overdue" tone="red" />
                      </div>
                    )}
                  </td>
                  {isAdmin && !isArchived && (
                    <td className={styles.actionsCol}>
                      <div className={styles.rowActions}>
                        {task.is_overdue && task.assigned_to !== null && (
                          <button
                            type="button"
                            className="btn btnSmall"
                            disabled={remindingTaskId === task.id}
                            onClick={() => handleSendReminder(task)}
                          >
                            {remindingTaskId === task.id ? "Sending..." : "Send reminder"}
                          </button>
                        )}
                        <button
                          type="button"
                          className="btn btnSmall"
                          onClick={() => openEditTaskForm(task)}
                        >
                          Edit
                        </button>
                        <button
                          type="button"
                          className="btn btnSmall btnDanger"
                          onClick={() => handleDeleteTask(task)}
                        >
                          Delete
                        </button>
                      </div>
                    </td>
                  )}
                </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      <ProjectMembers
        projectId={projectId}
        employees={employees}
        isAdmin={isAdmin}
        isArchived={isArchived}
        onMembersChange={setMembers}
      />

      <ProjectAttachments
        projectId={projectId}
        tasks={tasks}
        currentUser={currentUser}
        isAdmin={isAdmin}
        isMember={isMember}
        isArchived={isArchived}
      />
    </section>
  );
}
