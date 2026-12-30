"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useCurrentUser } from "../../../../components/AuthShell";
import Badge from "../../../../components/Badge";
import StateMessage from "../../../../components/StateMessage";
import TaskSidePanel from "../../../../components/TaskSidePanel";
import { apiRequest, formatDate } from "../../../../lib/api";
import {
  PRIORITY_OPTIONS,
  STATUS_OPTIONS,
  formatStatus,
  priorityTone,
} from "../../../../lib/status";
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

function columnHeaderClass(status) {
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

function sortByPosition(list) {
  return [...list].sort((a, b) => {
    if (a.position !== b.position) return a.position - b.position;
    return a.id - b.id;
  });
}

function buildOptimisticTasks(allTasks, movedTaskId, targetStatus, payload) {
  const movedTask = allTasks.find((t) => t.id === movedTaskId);
  if (!movedTask) return allTasks;

  const sourceStatus = movedTask.status;
  const sourceOthers = sortByPosition(
    allTasks.filter((t) => t.status === sourceStatus && t.id !== movedTaskId)
  );
  const targetOthers =
    sourceStatus === targetStatus
      ? sourceOthers
      : sortByPosition(allTasks.filter((t) => t.status === targetStatus && t.id !== movedTaskId));

  let insertIndex = targetOthers.length;
  if (payload.before_task_id !== undefined) {
    const idx = targetOthers.findIndex((t) => t.id === payload.before_task_id);
    if (idx >= 0) insertIndex = idx;
  } else if (payload.after_task_id !== undefined) {
    const idx = targetOthers.findIndex((t) => t.id === payload.after_task_id);
    if (idx >= 0) insertIndex = idx + 1;
  } else if (payload.position !== undefined) {
    insertIndex = Math.min(payload.position, targetOthers.length);
  }

  const updatedMoved = {
    ...movedTask,
    status: targetStatus,
  };
  const nextTarget = [...targetOthers];
  nextTarget.splice(insertIndex, 0, updatedMoved);

  const updates = new Map();
  if (sourceStatus !== targetStatus) {
    sourceOthers.forEach((item, idx) => {
      updates.set(item.id, { ...item, position: idx });
    });
  }
  nextTarget.forEach((item, idx) => {
    updates.set(item.id, { ...item, status: targetStatus, position: idx });
  });

  return allTasks.map((item) => updates.get(item.id) || item);
}

export default function ProjectBoardPage() {
  const params = useParams();
  const currentUser = useCurrentUser();
  const isAdmin = Boolean(currentUser?.is_admin);
  const projectId = params.id;

  const [project, setProject] = useState(null);
  const [employees, setEmployees] = useState([]);
  const [tasks, setTasks] = useState([]);

  const [loadingPage, setLoadingPage] = useState(true);
  const [pageError, setPageError] = useState("");
  const [loadingTasks, setLoadingTasks] = useState(false);
  const [tasksError, setTasksError] = useState("");
  const [moveError, setMoveError] = useState("");
  const [restoring, setRestoring] = useState(false);

  // Filters
  const [assigneeFilter, setAssigneeFilter] = useState("");
  const [priorityFilter, setPriorityFilter] = useState("");

  // Drag & drop UI state
  const [draggedTaskId, setDraggedTaskId] = useState(null);
  const [dropTarget, setDropTarget] = useState(null);
  const [movingIds, setMovingIds] = useState(() => new Set());
  const [selectedTask, setSelectedTask] = useState(null);
  const [undoInfo, setUndoInfo] = useState(null);
  const draggedTaskIdRef = useRef(null);
  const inFlightCountRef = useRef(0);
  const undoTimerRef = useRef(null);

  const isArchived = Boolean(project?.is_archived);

  const canMoveTask = useCallback(
    (task) => !isArchived && (isAdmin || (currentUser != null && task.assigned_to === currentUser.id)),
    [isArchived, isAdmin, currentUser]
  );

  const employeeMap = useMemo(() => {
    const map = new Map();
    employees.forEach((emp) => map.set(emp.id, emp));
    return map;
  }, [employees]);

  const loadTasks = useCallback(
    async ({ showLoading = true } = {}) => {
      if (showLoading) {
        setLoadingTasks(true);
      }
      setTasksError("");

      const query = new URLSearchParams();
      query.set("sort_by", "position");
      query.set("sort_order", "asc");
      if (assigneeFilter === "unassigned") {
        query.set("unassigned", "true");
      } else if (assigneeFilter) {
        query.set("assigned_to", assigneeFilter);
      }
      if (priorityFilter) {
        query.set("priority", priorityFilter);
      }

      try {
        const data = await apiRequest(`/projects/${projectId}/tasks?${query.toString()}`);
        setTasks(data);
      } catch (err) {
        setTasksError(err.message || "Could not load board tasks.");
      } finally {
        if (showLoading) {
          setLoadingTasks(false);
        }
      }
    },
    [projectId, assigneeFilter, priorityFilter]
  );

  const loadProjectAndEmployees = useCallback(async () => {
    setLoadingPage(true);
    setPageError("");
    try {
      const projData = await apiRequest(`/projects/${projectId}`);
      const [empData, memberData] = await Promise.all([
        apiRequest(`/employees?company_id=${projData.company_id}`),
        apiRequest(`/projects/${projectId}/members`),
      ]);
      const merged = [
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
      setEmployees(merged);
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
      loadTasks({ showLoading: true });
    }
  }, [project, loadTasks]);

  const columns = useMemo(() => {
    const grouped = {};
    STATUS_OPTIONS.forEach((status) => {
      grouped[status] = [];
    });
    tasks.forEach((task) => {
      if (grouped[task.status]) {
        grouped[task.status].push(task);
      }
    });
    STATUS_OPTIONS.forEach((status) => {
      grouped[status] = sortByPosition(grouped[status]);
    });
    return grouped;
  }, [tasks]);

  const commitMove = useCallback(
    async (task, targetStatus, payload) => {
      const snapshot = tasks;
      const statusChanged = task.status !== targetStatus;

      setMoveError("");
      setTasks((prev) => buildOptimisticTasks(prev, task.id, targetStatus, payload));
      setMovingIds((prev) => {
        const next = new Set(prev);
        next.add(task.id);
        return next;
      });
      inFlightCountRef.current += 1;

      try {
        await apiRequest(`/tasks/${task.id}/move`, {
          method: "PATCH",
          body: payload,
        });
        if (statusChanged) {
          notifyBellRefresh();
        }
        if (undoTimerRef.current) window.clearTimeout(undoTimerRef.current);
        setUndoInfo({
          taskId: task.id,
          title: task.title,
          prevStatus: task.status,
          prevPosition: task.position,
          nextStatus: targetStatus,
        });
        undoTimerRef.current = window.setTimeout(() => setUndoInfo(null), 8000);
      } catch (err) {
        setTasks(snapshot);
        setMoveError(err.message || "Could not move task. The card has been returned.");
        return;
      } finally {
        inFlightCountRef.current = Math.max(0, inFlightCountRef.current - 1);
        setMovingIds((prev) => {
          const next = new Set(prev);
          next.delete(task.id);
          return next;
        });
      }

      // Sync exact server positions, completed_at, and overdue flags once no move is in flight.
      if (inFlightCountRef.current === 0) {
        await loadTasks({ showLoading: false });
      }
    },
    [tasks, loadTasks]
  );

  async function handleUndoMove() {
    if (!undoInfo) return;
    const info = undoInfo;
    setUndoInfo(null);
    if (undoTimerRef.current) window.clearTimeout(undoTimerRef.current);
    setMoveError("");
    try {
      await apiRequest(`/tasks/${info.taskId}/move`, {
        method: "PATCH",
        body: { status: info.prevStatus, position: info.prevPosition },
      });
      notifyBellRefresh();
      await loadTasks({ showLoading: false });
    } catch (err) {
      setMoveError(err.message || "Could not undo move.");
    }
  }

  function clearDragState() {
    draggedTaskIdRef.current = null;
    setDraggedTaskId(null);
    setDropTarget(null);
  }

  function handleDragStart(event, task) {
    if (!canMoveTask(task) || movingIds.has(task.id)) {
      event.preventDefault();
      return;
    }
    draggedTaskIdRef.current = task.id;
    setDraggedTaskId(task.id);
    event.dataTransfer.effectAllowed = "move";
    event.dataTransfer.setData("text/plain", String(task.id));
  }

  function handleCardDragOver(event, status, targetTask) {
    if (draggedTaskIdRef.current === null) return;
    event.preventDefault();
    event.stopPropagation();
    event.dataTransfer.dropEffect = "move";

    const rect = event.currentTarget.getBoundingClientRect();
    const placement = event.clientY - rect.top < rect.height / 2 ? "before" : "after";

    setDropTarget((prev) => {
      if (
        prev &&
        prev.status === status &&
        prev.taskId === targetTask.id &&
        prev.placement === placement
      ) {
        return prev;
      }
      return { status, taskId: targetTask.id, placement };
    });
  }

  function handleColumnDragOver(event, status) {
    if (draggedTaskIdRef.current === null) return;
    event.preventDefault();
    event.dataTransfer.dropEffect = "move";

    setDropTarget((prev) => {
      if (prev && prev.status === status && prev.taskId === null && prev.placement === "end") {
        return prev;
      }
      return { status, taskId: null, placement: "end" };
    });
  }

  function resolveDraggedTask(event) {
    let taskId = draggedTaskIdRef.current;
    if (taskId === null) {
      const raw = event.dataTransfer.getData("text/plain");
      const parsed = Number(raw);
      if (Number.isFinite(parsed) && parsed > 0) {
        taskId = parsed;
      }
    }
    if (taskId === null) return null;
    return tasks.find((t) => t.id === taskId) || null;
  }

  async function handleCardDrop(event, status, targetTask) {
    event.preventDefault();
    event.stopPropagation();

    const task = resolveDraggedTask(event);
    const rect = event.currentTarget.getBoundingClientRect();
    const placement = event.clientY - rect.top < rect.height / 2 ? "before" : "after";
    clearDragState();

    if (!task || !canMoveTask(task) || movingIds.has(task.id)) return;
    if (task.id === targetTask.id) return;

    // Skip if dropped back into its exact current spot in the same column.
    if (task.status === status) {
      const col = columns[status];
      const draggedIndex = col.findIndex((t) => t.id === task.id);
      const targetIndex = col.findIndex((t) => t.id === targetTask.id);
      if (
        (placement === "before" && draggedIndex === targetIndex - 1) ||
        (placement === "after" && draggedIndex === targetIndex + 1)
      ) {
        return;
      }
    }

    const payload =
      placement === "before"
        ? { status, before_task_id: targetTask.id }
        : { status, after_task_id: targetTask.id };

    await commitMove(task, status, payload);
  }

  async function handleColumnDrop(event, status) {
    event.preventDefault();
    event.stopPropagation();

    const task = resolveDraggedTask(event);
    clearDragState();

    if (!task || !canMoveTask(task) || movingIds.has(task.id)) return;

    const col = columns[status];
    const otherCards = col.filter((t) => t.id !== task.id);

    if (otherCards.length === 0) {
      if (task.status === status) return;
      await commitMove(task, status, { status });
      return;
    }

    if (task.status === status && col[col.length - 1]?.id === task.id) {
      return;
    }

    const lastCard = otherCards[otherCards.length - 1];
    await commitMove(task, status, { status, after_task_id: lastCard.id });
  }

  async function handleDropdownStatusChange(task, nextStatus) {
    if (!canMoveTask(task) || movingIds.has(task.id)) return;
    if (nextStatus === task.status) return;
    await commitMove(task, nextStatus, { status: nextStatus });
  }

  async function handleRestoreProject() {
    setMoveError("");
    setRestoring(true);
    try {
      const updated = await apiRequest(`/projects/${projectId}/restore`, { method: "POST" });
      setProject(updated);
    } catch (err) {
      setMoveError(err.message || "Could not restore project.");
    } finally {
      setRestoring(false);
    }
  }

  function clearFilters() {
    setAssigneeFilter("");
    setPriorityFilter("");
  }

  const hasActiveFilters = Boolean(assigneeFilter || priorityFilter);

  if (loadingPage) {
    return (
      <section>
        <p className={styles.backLink}>
          <Link href="/projects">&larr; Back to projects</Link>
        </p>
        <StateMessage kind="loading" message="Loading Kanban board..." />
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
          title="Unable to open board"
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

      <div className="pageHeader">
        <div>
          <h1 className="pageTitle">{project.name}</h1>
          <p className="pageSubtitle">
            Kanban board &mdash; drag cards between columns or reorder within a column.
          </p>
        </div>
        <div className={styles.headerRight}>
          <div className={styles.viewTabs} role="tablist" aria-label="Task view">
            <Link href={`/projects/${projectId}`} className={styles.viewTab}>
              List
            </Link>
            <Link
              href={`/projects/${projectId}/board`}
              className={`${styles.viewTab} ${styles.viewTabActive}`}
              aria-current="page"
            >
              Board
            </Link>
            <Link href={`/projects/${projectId}/issues`} className={styles.viewTab}>
              Issues
            </Link>
          </div>
        </div>
      </div>

      {isArchived && (
        <div className={styles.archivedBanner} role="status">
          <span>
            <strong>Archived</strong> on {formatDateTimeIst(project.archived_at)}
            {project.archived_by_name ? ` by ${project.archived_by_name}` : ""}. Board is read-only
            until restored.
          </span>
          {isAdmin && (
            <button
              type="button"
              className="btn btnSmall btnPrimary"
              disabled={restoring}
              onClick={handleRestoreProject}
            >
              {restoring ? "Restoring..." : "Restore project"}
            </button>
          )}
        </div>
      )}

      {!isAdmin && !isArchived && (
        <p className={styles.permissionNote}>
          You can move or change the status of tasks assigned to you. Other cards are read-only.
        </p>
      )}

      <div className={`card ${styles.filterBar}`}>
        <div className={styles.filterGroup}>
          <label htmlFor="board-filter-assignee">Assignee</label>
          <select
            id="board-filter-assignee"
            className="select"
            value={assigneeFilter}
            onChange={(e) => setAssigneeFilter(e.target.value)}
          >
            <option value="">All assignees</option>
            <option value="unassigned">Unassigned</option>
            {employees.map((emp) => (
              <option key={emp.id} value={String(emp.id)}>
                {emp.name}
              </option>
            ))}
          </select>
        </div>
        <div className={styles.filterGroup}>
          <label htmlFor="board-filter-priority">Priority</label>
          <select
            id="board-filter-priority"
            className="select"
            value={priorityFilter}
            onChange={(e) => setPriorityFilter(e.target.value)}
          >
            <option value="">All priorities</option>
            {PRIORITY_OPTIONS.map((opt) => (
              <option key={opt} value={opt}>
                {opt}
              </option>
            ))}
          </select>
        </div>
        {hasActiveFilters && (
          <div className={styles.clearWrap}>
            <button type="button" className="btn btnSmall" onClick={clearFilters}>
              Clear filters
            </button>
          </div>
        )}
        <div className={styles.filterCount}>
          {tasks.length} task{tasks.length === 1 ? "" : "s"} shown
        </div>
      </div>

      {moveError && (
        <div className={styles.errorBanner} role="alert">
          <span>{moveError}</span>
          <button
            type="button"
            className="btn btnSmall"
            onClick={() => setMoveError("")}
            aria-label="Dismiss error"
          >
            Dismiss
          </button>
        </div>
      )}

      {loadingTasks ? (
        <StateMessage kind="loading" message="Loading board tasks..." />
      ) : tasksError ? (
        <StateMessage
          kind="error"
          title="Unable to load board"
          message={tasksError}
          onRetry={() => loadTasks({ showLoading: true })}
        />
      ) : (
        <div className={styles.boardScroll}>
          <div className={styles.board}>
            {STATUS_OPTIONS.map((status) => {
              const colTasks = columns[status] || [];
              const isColDragOver =
                dropTarget?.status === status && draggedTaskId !== null;
              const isColEndTarget =
                dropTarget?.status === status &&
                dropTarget?.taskId === null &&
                dropTarget?.placement === "end";

              return (
                <div
                  key={status}
                  role="region"
                  aria-label={`${formatStatus(status)} column`}
                  data-column-status={status}
                  className={`${styles.column} ${columnHeaderClass(status)} ${
                    isColDragOver ? styles.columnDragOver : ""
                  }`}
                  onDragOver={(e) => handleColumnDragOver(e, status)}
                  onDrop={(e) => handleColumnDrop(e, status)}
                >
                  <div className={styles.columnHeader}>
                    <h2 className={styles.columnTitle}>{formatStatus(status)}</h2>
                    <span className={styles.columnCount}>{colTasks.length}</span>
                  </div>

                  <div className={styles.columnBody}>
                    {colTasks.length === 0 ? (
                      <div
                        className={`${styles.emptyColumn} ${
                          isColEndTarget ? styles.emptyColumnOver : ""
                        }`}
                      >
                        {hasActiveFilters ? "No matching tasks" : "Drop a task here"}
                      </div>
                    ) : (
                      colTasks.map((task) => {
                        const assignee = employeeMap.get(task.assigned_to);
                        const movable = canMoveTask(task);
                        const isDragging = draggedTaskId === task.id;
                        const isMoving = movingIds.has(task.id);
                        const showDropBefore =
                          dropTarget?.status === status &&
                          dropTarget?.taskId === task.id &&
                          dropTarget?.placement === "before" &&
                          draggedTaskId !== task.id;
                        const showDropAfter =
                          dropTarget?.status === status &&
                          dropTarget?.taskId === task.id &&
                          dropTarget?.placement === "after" &&
                          draggedTaskId !== task.id;

                        return (
                          <article
                            key={task.id}
                            data-task-id={task.id}
                            draggable={movable && !isMoving}
                            onDragStart={(e) => handleDragStart(e, task)}
                            onDragEnd={clearDragState}
                            onDragOver={(e) => handleCardDragOver(e, status, task)}
                            onDrop={(e) => handleCardDrop(e, status, task)}
                            className={`${styles.card} ${
                              movable ? styles.cardMovable : styles.cardReadOnly
                            } ${isDragging ? styles.cardDragging : ""} ${
                              isMoving ? styles.cardSaving : ""
                            } ${showDropBefore ? styles.dropBefore : ""} ${
                              showDropAfter ? styles.dropAfter : ""
                            }`}
                          >
                            <div className={styles.cardTop}>
                              <button
                                type="button"
                                className={styles.cardTitleBtn}
                                onClick={(e) => {
                                  e.stopPropagation();
                                  setSelectedTask(task);
                                }}
                              >
                                {task.title}
                              </button>
                              {movable ? (
                                <span
                                  className={styles.dragGrip}
                                  aria-hidden="true"
                                  title="Drag to move"
                                >
                                  &#8942;&#8942;
                                </span>
                              ) : (
                                <span className={styles.readOnlyTag}>Read-only</span>
                              )}
                            </div>

                            {task.description && (
                              <p className={styles.cardDesc}>{task.description}</p>
                            )}

                            <div className={styles.cardMeta}>
                              <Badge label={task.priority} tone={priorityTone(task.priority)} />
                              {task.is_overdue && <Badge label="Overdue" tone="red" />}
                            </div>

                            <div className={styles.cardInfo}>
                              <span className={styles.assignee}>
                                {assignee ? assignee.name : "Unassigned"}
                              </span>
                              {task.due_date && (
                                <span
                                  className={`${styles.dueDate} ${
                                    task.is_overdue ? styles.dueOverdue : ""
                                  }`}
                                >
                                  {formatDate(task.due_date)}
                                </span>
                              )}
                            </div>

                            {movable && (
                              <div
                                className={styles.cardStatusWrap}
                                onMouseDown={(e) => e.stopPropagation()}
                                onPointerDown={(e) => e.stopPropagation()}
                              >
                                <label
                                  htmlFor={`card-status-${task.id}`}
                                  className={styles.cardStatusLabel}
                                >
                                  Status
                                </label>
                                <select
                                  id={`card-status-${task.id}`}
                                  aria-label={`Status for ${task.title}`}
                                  className={`select ${styles.cardStatusSelect}`}
                                  value={task.status}
                                  disabled={isMoving}
                                  onChange={(e) =>
                                    handleDropdownStatusChange(task, e.target.value)
                                  }
                                >
                                  {STATUS_OPTIONS.map((opt) => (
                                    <option key={opt} value={opt}>
                                      {formatStatus(opt)}
                                    </option>
                                  ))}
                                </select>
                              </div>
                            )}
                          </article>
                        );
                      })
                    )}
                    {colTasks.length > 0 && isColEndTarget && (
                      <div className={styles.dropEndLine} aria-hidden="true" />
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      <TaskSidePanel
        task={selectedTask}
        employees={employees}
        currentUser={currentUser}
        isAdmin={isAdmin}
        isArchived={isArchived}
        onClose={() => setSelectedTask(null)}
        onTaskUpdated={async (updated) => {
          setSelectedTask(updated);
          await loadTasks({ showLoading: false });
        }}
      />

      {undoInfo && (
        <div className={styles.undoToast} role="status">
          <span>
            Moved &ldquo;{undoInfo.title}&rdquo; to {formatStatus(undoInfo.nextStatus)}.
          </span>
          <button type="button" className="btn btnSmall btnPrimary" onClick={handleUndoMove}>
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
