"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useCurrentUser } from "../components/AuthShell";
import Badge from "../components/Badge";
import StateMessage from "../components/StateMessage";
import { apiRequest, formatDate } from "../lib/api";
import { STATUS_OPTIONS, formatStatus, priorityTone } from "../lib/status";
import styles from "./page.module.css";

function columnAccentClass(status) {
  if (status === "Todo") return styles.colTodo;
  if (status === "In Progress") return styles.colInProgress;
  if (status === "Review") return styles.colReview;
  return styles.colCompleted;
}

function notifyBellRefresh() {
  if (typeof window !== "undefined") {
    window.dispatchEvent(new CustomEvent("notifications:refresh"));
  }
}

function recomputeCounts(tasks) {
  let todo = 0;
  let inProgress = 0;
  let review = 0;
  let completed = 0;
  let overdue = 0;
  let dueSoon = 0;
  for (const t of tasks) {
    if (t.status === "Completed") completed += 1;
    else if (t.status === "Review") review += 1;
    else if (t.status === "In Progress") inProgress += 1;
    else todo += 1;
    if (t.is_overdue && t.status !== "Completed") overdue += 1;
    if (t.is_due_soon && t.status !== "Completed") dueSoon += 1;
  }
  return {
    total_tasks: tasks.length,
    status_counts: { todo, in_progress: inProgress, review, completed },
    overdue_tasks: overdue,
    due_soon_tasks: dueSoon,
  };
}

function AdminDashboard({ isSuperAdmin }) {
  const [summary, setSummary] = useState(null);
  const [companies, setCompanies] = useState([]);
  const [filterCompanyId, setFilterCompanyId] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!isSuperAdmin) return;
    apiRequest("/companies")
      .then((list) => setCompanies(list))
      .catch(() => setCompanies([]));
  }, [isSuperAdmin]);

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const query = isSuperAdmin && filterCompanyId ? `?company_id=${filterCompanyId}` : "";
      const data = await apiRequest(`/dashboard${query}`);
      setSummary(data);
    } catch (err) {
      setError(err.message || "Could not load dashboard summary.");
    } finally {
      setLoading(false);
    }
  }, [isSuperAdmin, filterCompanyId]);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  if (loading) {
    return (
      <section>
        <div className="pageHeader">
          <div>
            <h1 className="pageTitle">Admin dashboard</h1>
          </div>
        </div>
        <StateMessage kind="loading" message="Loading admin dashboard..." />
      </section>
    );
  }

  if (error) {
    return (
      <section>
        <div className="pageHeader">
          <div>
            <h1 className="pageTitle">Admin dashboard</h1>
          </div>
        </div>
        <StateMessage
          kind="error"
          title="Unable to load dashboard"
          message={error}
          onRetry={loadDashboard}
        />
      </section>
    );
  }

  const companySuffix = filterCompanyId ? `&company_id=${filterCompanyId}` : "";
  const companyQuery = filterCompanyId ? `?company_id=${filterCompanyId}` : "";
  const employeeRows = summary?.tasks_per_employee || [];
  const isEmpty =
    summary &&
    summary.total_projects === 0 &&
    summary.total_tasks === 0 &&
    employeeRows.length === 1 &&
    employeeRows[0].employee_id === null;

  return (
    <section>
      <div className="pageHeader">
        <div>
          <h1 className="pageTitle">Admin dashboard</h1>
          <p className="pageSubtitle">Click any card or employee row to view matching tasks.</p>
        </div>
        <div className={styles.quickLinks}>
          {isSuperAdmin && (
            <select
              aria-label="Filter dashboard by company"
              className="select"
              style={{ width: "auto", minWidth: 180 }}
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
          )}
          <Link href="/projects" className="btn btnPrimary">
            Projects
          </Link>
          <Link href="/employees" className="btn">
            Employees
          </Link>
          <Link href="/progress" className="btn">
            Progress
          </Link>
        </div>
      </div>

      {isEmpty ? (
        <StateMessage
          title="No data yet"
          message="Add an employee and a project to start tracking tasks."
          actionLabel="Go to Projects"
          actionHref="/projects"
        />
      ) : (
        <>
          <div className={styles.grid}>
            <Link href="/projects" className={`${styles.statCard} ${styles.totalCard} ${styles.statLink}`}>
              <span className={styles.statLabel}>Total Projects</span>
              <span className={styles.statValue}>{summary.total_projects}</span>
            </Link>
            <Link href={`/tasks${companyQuery}`} className={`${styles.statCard} ${styles.totalCard} ${styles.statLink}`}>
              <span className={styles.statLabel}>Total Tasks</span>
              <span className={styles.statValue}>{summary.total_tasks}</span>
            </Link>
            <Link href={`/tasks?status=Todo${companySuffix}`} className={`${styles.statCard} ${styles.todoCard} ${styles.statLink}`}>
              <span className={styles.statLabel}>To Do</span>
              <span className={styles.statValue}>{summary.status_counts.todo}</span>
            </Link>
            <Link href={`/tasks?status=${encodeURIComponent("In Progress")}${companySuffix}`} className={`${styles.statCard} ${styles.progressCard} ${styles.statLink}`}>
              <span className={styles.statLabel}>In Progress</span>
              <span className={styles.statValue}>{summary.status_counts.in_progress}</span>
            </Link>
            <Link href={`/tasks?status=Review${companySuffix}`} className={`${styles.statCard} ${styles.reviewCard} ${styles.statLink}`}>
              <span className={styles.statLabel}>Review</span>
              <span className={styles.statValue}>{summary.status_counts.review || 0}</span>
            </Link>
            <Link href={`/tasks?status=Completed${companySuffix}`} className={`${styles.statCard} ${styles.completedCard} ${styles.statLink}`}>
              <span className={styles.statLabel}>Completed</span>
              <span className={styles.statValue}>{summary.status_counts.completed}</span>
            </Link>
            <Link
              href={`/tasks?overdue=true${companySuffix}`}
              className={`${styles.statCard} ${styles.overdueBorder} ${styles.statLink} ${
                summary.overdue_tasks > 0 ? styles.overdueCard : ""
              }`}
            >
              <span className={styles.statLabel}>Overdue</span>
              <span
                className={`${styles.statValue} ${
                  summary.overdue_tasks > 0 ? styles.overdueValue : ""
                }`}
              >
                {summary.overdue_tasks}
              </span>
            </Link>
          </div>

          <h2 className="sectionTitle">Tasks per Employee</h2>
          {employeeRows.length === 0 ? (
            <StateMessage
              message="No employees found."
              actionLabel="Add employees"
              actionHref="/employees"
            />
          ) : (
            <div className="tableWrap">
              <table className="table">
                <thead>
                  <tr>
                    <th>Employee</th>
                    <th className={styles.countCol}>Tasks</th>
                  </tr>
                </thead>
                <tbody>
                  {employeeRows.map((row) => {
                    const href =
                      row.employee_id === null
                        ? `/tasks?unassigned=true${companySuffix}`
                        : `/tasks?assigned_to=${row.employee_id}${companySuffix}`;
                    return (
                      <tr key={row.employee_id === null ? "unassigned" : row.employee_id}>
                        <td>
                          <Link
                            href={href}
                            className={row.employee_id === null ? styles.unassigned : undefined}
                          >
                            {row.name}
                          </Link>
                        </td>
                        <td className={styles.countCol}>
                          <Link href={href}>{row.task_count}</Link>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </section>
  );
}

function EmployeeDashboard() {
  const currentUser = useCurrentUser();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [actionError, setActionError] = useState("");
  const [viewMode, setViewMode] = useState("board");

  const [draggedTaskId, setDraggedTaskId] = useState(null);
  const [dropColumn, setDropColumn] = useState(null);
  const [movingIds, setMovingIds] = useState(() => new Set());
  const [undoInfo, setUndoInfo] = useState(null);
  const draggedTaskIdRef = useRef(null);
  const undoTimerRef = useRef(null);

  const loadMyDashboard = useCallback(async ({ showLoading = true } = {}) => {
    if (showLoading) {
      setLoading(true);
    }
    setError("");
    try {
      const result = await apiRequest("/dashboard/me");
      setData(result);
    } catch (err) {
      setError(err.message || "Could not load your dashboard.");
    } finally {
      if (showLoading) {
        setLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    loadMyDashboard({ showLoading: true });
    return () => {
      if (undoTimerRef.current) window.clearTimeout(undoTimerRef.current);
    };
  }, [loadMyDashboard]);

  const tasks = data?.tasks || [];

  const columns = useMemo(() => {
    const grouped = {};
    STATUS_OPTIONS.forEach((s) => {
      grouped[s] = [];
    });
    tasks.forEach((task) => {
      if (grouped[task.status]) {
        grouped[task.status].push(task);
      }
    });
    return grouped;
  }, [tasks]);

  const moveMyTask = useCallback(
    async (task, nextStatus) => {
      if (!task || task.status === nextStatus || movingIds.has(task.id)) return;
      const snapshot = data;
      const nextTasks = tasks.map((t) =>
        t.id === task.id ? { ...t, status: nextStatus } : t
      );

      setActionError("");
      setData((prev) =>
        prev
          ? {
              ...prev,
              ...recomputeCounts(nextTasks),
              tasks: nextTasks,
            }
          : prev
      );
      setMovingIds((prev) => {
        const next = new Set(prev);
        next.add(task.id);
        return next;
      });

      try {
        await apiRequest(`/tasks/${task.id}/move`, {
          method: "PATCH",
          body: { status: nextStatus },
        });
        notifyBellRefresh();
        if (undoTimerRef.current) window.clearTimeout(undoTimerRef.current);
        setUndoInfo({
          taskId: task.id,
          title: task.title,
          prevStatus: task.status,
          nextStatus,
        });
        undoTimerRef.current = window.setTimeout(() => setUndoInfo(null), 8000);
        await loadMyDashboard({ showLoading: false });
      } catch (err) {
        setData(snapshot);
        setActionError(err.message || "Could not move task. The card has been returned.");
      } finally {
        setMovingIds((prev) => {
          const next = new Set(prev);
          next.delete(task.id);
          return next;
        });
      }
    },
    [data, tasks, movingIds, loadMyDashboard]
  );

  async function handleUndo() {
    if (!undoInfo) return;
    const info = undoInfo;
    setUndoInfo(null);
    if (undoTimerRef.current) window.clearTimeout(undoTimerRef.current);
    try {
      await apiRequest(`/tasks/${info.taskId}/move`, {
        method: "PATCH",
        body: { status: info.prevStatus },
      });
      notifyBellRefresh();
      await loadMyDashboard({ showLoading: false });
    } catch (err) {
      setActionError(err.message || "Could not undo move.");
    }
  }

  function clearDragState() {
    draggedTaskIdRef.current = null;
    setDraggedTaskId(null);
    setDropColumn(null);
  }

  function handleDragStart(event, task) {
    if (movingIds.has(task.id)) {
      event.preventDefault();
      return;
    }
    draggedTaskIdRef.current = task.id;
    setDraggedTaskId(task.id);
    event.dataTransfer.effectAllowed = "move";
    event.dataTransfer.setData("text/plain", String(task.id));
  }

  function handleColumnDragOver(event, status) {
    if (draggedTaskIdRef.current === null) return;
    event.preventDefault();
    event.dataTransfer.dropEffect = "move";
    if (dropColumn !== status) {
      setDropColumn(status);
    }
  }

  async function handleColumnDrop(event, status) {
    event.preventDefault();
    let taskId = draggedTaskIdRef.current;
    if (taskId === null) {
      const parsed = Number(event.dataTransfer.getData("text/plain"));
      if (Number.isFinite(parsed) && parsed > 0) {
        taskId = parsed;
      }
    }
    clearDragState();
    if (taskId === null) return;
    const task = tasks.find((t) => t.id === taskId);
    if (task) {
      await moveMyTask(task, status);
    }
  }

  if (loading) {
    return (
      <section>
        <div className="pageHeader">
          <div>
            <h1 className="pageTitle">My dashboard</h1>
          </div>
        </div>
        <StateMessage kind="loading" message="Loading your tasks..." />
      </section>
    );
  }

  if (error) {
    return (
      <section>
        <div className="pageHeader">
          <div>
            <h1 className="pageTitle">My dashboard</h1>
          </div>
        </div>
        <StateMessage
          kind="error"
          title="Unable to load your dashboard"
          message={error}
          onRetry={() => loadMyDashboard({ showLoading: true })}
        />
      </section>
    );
  }

  const meId = currentUser?.id ? `&assigned_to=${currentUser.id}` : "";

  return (
    <section>
      <div className="pageHeader">
        <div>
          <h1 className="pageTitle">My dashboard</h1>
          <p className="pageSubtitle">Only tasks assigned to you. Drag cards between columns or use the status menu.</p>
        </div>
        <div className={styles.quickLinks}>
          <div className={styles.viewTabs} role="tablist" aria-label="My tasks view">
            <button
              type="button"
              className={`${styles.viewTab} ${viewMode === "board" ? styles.viewTabActive : ""}`}
              onClick={() => setViewMode("board")}
            >
              Board
            </button>
            <button
              type="button"
              className={`${styles.viewTab} ${viewMode === "list" ? styles.viewTabActive : ""}`}
              onClick={() => setViewMode("list")}
            >
              List
            </button>
          </div>
          <Link href="/projects" className="btn">
            Browse projects
          </Link>
        </div>
      </div>

      <div className={styles.grid}>
        <Link href={`/tasks?assigned_to=${currentUser?.id || ""}`} className={`${styles.statCard} ${styles.totalCard} ${styles.statLink}`}>
          <span className={styles.statLabel}>My Tasks</span>
          <span className={styles.statValue}>{data.total_tasks}</span>
        </Link>
        <Link href={`/tasks?status=Todo${meId}`} className={`${styles.statCard} ${styles.todoCard} ${styles.statLink}`}>
          <span className={styles.statLabel}>To Do</span>
          <span className={styles.statValue}>{data.status_counts.todo}</span>
        </Link>
        <Link href={`/tasks?status=${encodeURIComponent("In Progress")}${meId}`} className={`${styles.statCard} ${styles.progressCard} ${styles.statLink}`}>
          <span className={styles.statLabel}>In Progress</span>
          <span className={styles.statValue}>{data.status_counts.in_progress}</span>
        </Link>
        <Link href={`/tasks?status=Review${meId}`} className={`${styles.statCard} ${styles.reviewCard} ${styles.statLink}`}>
          <span className={styles.statLabel}>Review</span>
          <span className={styles.statValue}>{data.status_counts.review || 0}</span>
        </Link>
        <Link href={`/tasks?status=Completed${meId}`} className={`${styles.statCard} ${styles.completedCard} ${styles.statLink}`}>
          <span className={styles.statLabel}>Completed</span>
          <span className={styles.statValue}>{data.status_counts.completed}</span>
        </Link>
        <Link
          href={`/tasks?overdue=true${meId}`}
          className={`${styles.statCard} ${styles.overdueBorder} ${styles.statLink} ${
            data.overdue_tasks > 0 ? styles.overdueCard : ""
          }`}
        >
          <span className={styles.statLabel}>Overdue</span>
          <span
            className={`${styles.statValue} ${
              data.overdue_tasks > 0 ? styles.overdueValue : ""
            }`}
          >
            {data.overdue_tasks}
          </span>
        </Link>
        <div className={`${styles.statCard} ${styles.dueSoonCard}`}>
          <span className={styles.statLabel}>Due in 2 days</span>
          <span
            className={`${styles.statValue} ${
              data.due_soon_tasks > 0 ? styles.dueSoonValue : ""
            }`}
          >
            {data.due_soon_tasks}
          </span>
        </div>
      </div>

      {actionError && (
        <div className={styles.errorBanner} role="alert">
          <span>{actionError}</span>
          <button
            type="button"
            className="btn btnSmall"
            onClick={() => setActionError("")}
          >
            Dismiss
          </button>
        </div>
      )}

      <h2 className="sectionTitle">My Tasks</h2>
      {tasks.length === 0 ? (
        <StateMessage
          title="No tasks assigned"
          message="Tasks assigned to you will appear here."
          actionLabel="Browse projects"
          actionHref="/projects"
        />
      ) : viewMode === "board" ? (
        <div className={styles.boardScroll}>
          <div className={styles.board}>
            {STATUS_OPTIONS.map((status) => {
              const colTasks = columns[status] || [];
              const isOver = dropColumn === status && draggedTaskId !== null;
              return (
                <div
                  key={status}
                  role="region"
                  aria-label={`${formatStatus(status)} column`}
                  data-column-status={status}
                  className={`${styles.column} ${columnAccentClass(status)} ${
                    isOver ? styles.columnDragOver : ""
                  }`}
                  onDragOver={(e) => handleColumnDragOver(e, status)}
                  onDrop={(e) => handleColumnDrop(e, status)}
                >
                  <div className={styles.columnHeader}>
                    <h3 className={styles.columnTitle}>{formatStatus(status)}</h3>
                    <span className={styles.columnCount}>{colTasks.length}</span>
                  </div>
                  <div className={styles.columnBody}>
                    {colTasks.length === 0 ? (
                      <div className={styles.emptyColumn}>Drop a task here</div>
                    ) : (
                      colTasks.map((task) => {
                        const isDragging = draggedTaskId === task.id;
                        const isMoving = movingIds.has(task.id);
                        return (
                          <article
                            key={task.id}
                            data-task-id={task.id}
                            draggable={!isMoving}
                            onDragStart={(e) => handleDragStart(e, task)}
                            onDragEnd={clearDragState}
                            className={`${styles.boardCard} ${
                              isDragging ? styles.boardCardDragging : ""
                            } ${isMoving ? styles.boardCardSaving : ""}`}
                          >
                            <div className={styles.cardTop}>
                              <span className={styles.cardTitle}>{task.title}</span>
                              <span className={styles.dragGrip} aria-hidden="true">
                                &#8942;&#8942;
                              </span>
                            </div>
                            <Link
                              href={`/projects/${task.project_id}/board`}
                              className={styles.cardProject}
                            >
                              {task.project_name}
                            </Link>
                            <div className={styles.cardMeta}>
                              <Badge label={task.priority} tone={priorityTone(task.priority)} />
                              {task.is_overdue && <Badge label="Overdue" tone="red" />}
                              {!task.is_overdue && task.is_due_soon && (
                                <Badge label="Due soon" tone="blue" />
                              )}
                            </div>
                            {task.due_date && (
                              <div
                                className={`${styles.cardDue} ${
                                  task.is_overdue ? styles.dueOverdue : ""
                                }`}
                              >
                                Due: {formatDate(task.due_date)}
                              </div>
                            )}
                            <div
                              className={styles.cardStatusWrap}
                              onMouseDown={(e) => e.stopPropagation()}
                              onPointerDown={(e) => e.stopPropagation()}
                            >
                              <label
                                htmlFor={`my-card-status-${task.id}`}
                                className={styles.cardStatusLabel}
                              >
                                Status
                              </label>
                              <select
                                id={`my-card-status-${task.id}`}
                                aria-label={`Status for ${task.title}`}
                                className={`select ${styles.cardStatusSelect}`}
                                value={task.status}
                                disabled={isMoving}
                                onChange={(e) => moveMyTask(task, e.target.value)}
                              >
                                {STATUS_OPTIONS.map((opt) => (
                                  <option key={opt} value={opt}>
                                    {formatStatus(opt)}
                                  </option>
                                ))}
                              </select>
                            </div>
                          </article>
                        );
                      })
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      ) : (
        <div className="tableWrap">
          <table className={`table ${styles.myTasksTable}`}>
            <thead>
              <tr>
                <th>Task</th>
                <th>Project</th>
                <th>Priority</th>
                <th>Due Date</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {tasks.map((task) => (
                <tr key={task.id}>
                  <td className={styles.taskTitle}>{task.title}</td>
                  <td>
                    <Link href={`/projects/${task.project_id}`}>{task.project_name}</Link>
                  </td>
                  <td>
                    <Badge label={task.priority} tone={priorityTone(task.priority)} />
                  </td>
                  <td className={styles.dueCol}>
                    <div>{formatDate(task.due_date)}</div>
                    {task.is_overdue && (
                      <div className={styles.badgeWrap}>
                        <Badge label="Overdue" tone="red" />
                      </div>
                    )}
                    {!task.is_overdue && task.is_due_soon && (
                      <div className={styles.badgeWrap}>
                        <Badge label="Due soon" tone="blue" />
                      </div>
                    )}
                  </td>
                  <td>
                    <select
                      aria-label={`Status for ${task.title}`}
                      className={`select ${styles.inlineSelect}`}
                      value={task.status}
                      disabled={movingIds.has(task.id)}
                      onChange={(e) => moveMyTask(task, e.target.value)}
                    >
                      {STATUS_OPTIONS.map((opt) => (
                        <option key={opt} value={opt}>
                          {formatStatus(opt)}
                        </option>
                      ))}
                    </select>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {undoInfo && (
        <div className={styles.undoToast} role="status">
          <span>
            Moved &ldquo;{undoInfo.title}&rdquo; to {formatStatus(undoInfo.nextStatus)}.
          </span>
          <button type="button" className="btn btnSmall btnPrimary" onClick={handleUndo}>
            Undo
          </button>
          <button
            type="button"
            className="btn btnSmall"
            onClick={() => setUndoInfo(null)}
            aria-label="Dismiss"
          >
            &times;
          </button>
        </div>
      )}
    </section>
  );
}

export default function DashboardPage() {
  const currentUser = useCurrentUser();
  if (currentUser?.is_admin) {
    return <AdminDashboard isSuperAdmin={Boolean(currentUser?.is_super_admin)} />;
  }
  return <EmployeeDashboard />;
}
