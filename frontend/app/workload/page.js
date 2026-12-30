"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useCurrentUser } from "../../components/AuthShell";
import Badge from "../../components/Badge";
import StateMessage from "../../components/StateMessage";
import { apiRequest, formatDate } from "../../lib/api";
import { formatStatus, priorityTone } from "../../lib/status";
import styles from "./page.module.css";

export default function WorkloadPage() {
  const currentUser = useCurrentUser();
  const isAdmin = Boolean(currentUser?.is_admin);
  const isSuperAdmin = Boolean(currentUser?.is_super_admin);

  const [lanes, setLanes] = useState([]);
  const [companies, setCompanies] = useState([]);
  const [filterCompanyId, setFilterCompanyId] = useState("");
  const [benchFilter, setBenchFilter] = useState("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [actionError, setActionError] = useState("");
  const [draggedTask, setDraggedTask] = useState(null);
  const [dropKey, setDropKey] = useState(null);
  const draggedRef = useRef(null);

  useEffect(() => {
    if (!isSuperAdmin) return;
    apiRequest("/companies")
      .then((list) => setCompanies(list))
      .catch(() => setCompanies([]));
  }, [isSuperAdmin]);

  const loadWorkload = useCallback(async () => {
    if (!isAdmin) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError("");
    try {
      const q = isSuperAdmin && filterCompanyId ? `?company_id=${filterCompanyId}` : "";
      const data = await apiRequest(`/workload${q}`);
      setLanes(data.lanes || []);
    } catch (err) {
      setError(err.message || "Could not load workload board.");
    } finally {
      setLoading(false);
    }
  }, [isAdmin, isSuperAdmin, filterCompanyId]);

  useEffect(() => {
    loadWorkload();
  }, [loadWorkload]);

  async function reassignTask(taskId, fromEmployeeId, toEmployeeId) {
    if (fromEmployeeId === toEmployeeId) return;
    setActionError("");
    try {
      await apiRequest(`/tasks/${taskId}`, {
        method: "PATCH",
        body: { assigned_to: toEmployeeId },
      });
      window.dispatchEvent(new CustomEvent("notifications:refresh"));
      await loadWorkload();
    } catch (err) {
      setActionError(err.message || "Could not reassign task.");
    }
  }

  function laneKey(empId) {
    return empId === null ? "unassigned" : String(empId);
  }

  function handleDragStart(e, task, fromEmployeeId) {
    const payload = { id: task.id, fromEmployeeId };
    draggedRef.current = payload;
    setDraggedTask(payload);
    e.dataTransfer.effectAllowed = "move";
    e.dataTransfer.setData("text/plain", String(task.id));
  }

  function clearDrag() {
    draggedRef.current = null;
    setDraggedTask(null);
    setDropKey(null);
  }

  async function handleDrop(e, targetEmployeeId) {
    e.preventDefault();
    const info = draggedRef.current;
    clearDrag();
    if (!info) return;
    await reassignTask(info.id, info.fromEmployeeId, targetEmployeeId);
  }

  const employeeLanes = lanes.filter((l) => l.employee_id !== null);
  const unassignedLane = lanes.find((l) => l.employee_id === null);
  const benchCount = employeeLanes.filter((l) => l.tasks.length === 0).length;
  const assignedCount = employeeLanes.filter((l) => l.tasks.length > 0).length;
  const unassignedCount = unassignedLane ? unassignedLane.tasks.length : 0;

  const visibleLanes = lanes.filter((lane) => {
    if (benchFilter === "all") return true;
    if (benchFilter === "bench") {
      return lane.employee_id === null || lane.tasks.length === 0;
    }
    return lane.employee_id !== null && lane.tasks.length > 0;
  });

  if (!isAdmin) {
    return (
      <section>
        <div className="pageHeader">
          <h1 className="pageTitle">Workload &amp; Bench</h1>
        </div>
        <StateMessage
          kind="error"
          title="Admin access required"
          message="Only administrators can view and manage team workload."
          actionLabel="Back to dashboard"
          actionHref="/"
        />
      </section>
    );
  }

  return (
    <section>
      <div className="pageHeader">
        <div>
          <h1 className="pageTitle">Workload &amp; Bench</h1>
          <p className="pageSubtitle">
            Employees with 0 open tasks are automatically marked On Bench. Drag a card to assign or
            reassign.
          </p>
        </div>
        {isSuperAdmin && (
          <select
            aria-label="Filter workload by company"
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
      </div>

      {!loading && !error && employeeLanes.length > 0 && (
        <div className={styles.toolbar}>
          <div className={styles.summaryRow}>
            <div className={styles.summaryPill}>
              <span className={styles.summaryLabel}>Employees</span>
              <strong className={styles.summaryValue}>{employeeLanes.length}</strong>
            </div>
            <div className={`${styles.summaryPill} ${styles.summaryBench}`}>
              <span className={styles.summaryLabel}>On Bench</span>
              <strong className={styles.summaryValue}>{benchCount}</strong>
            </div>
            <div className={styles.summaryPill}>
              <span className={styles.summaryLabel}>Assigned</span>
              <strong className={styles.summaryValue}>{assignedCount}</strong>
            </div>
            <div className={styles.summaryPill}>
              <span className={styles.summaryLabel}>Unassigned Tasks</span>
              <strong className={styles.summaryValue}>{unassignedCount}</strong>
            </div>
          </div>

          <div className={styles.filterTabs} role="tablist" aria-label="Filter workload lanes">
            <button
              type="button"
              role="tab"
              aria-selected={benchFilter === "all"}
              className={`${styles.filterTab} ${benchFilter === "all" ? styles.filterTabActive : ""}`}
              onClick={() => setBenchFilter("all")}
            >
              All ({employeeLanes.length})
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={benchFilter === "bench"}
              className={`${styles.filterTab} ${benchFilter === "bench" ? styles.filterTabActive : ""}`}
              onClick={() => setBenchFilter("bench")}
            >
              On Bench ({benchCount})
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={benchFilter === "assigned"}
              className={`${styles.filterTab} ${
                benchFilter === "assigned" ? styles.filterTabActive : ""
              }`}
              onClick={() => setBenchFilter("assigned")}
            >
              Assigned ({assignedCount})
            </button>
          </div>
        </div>
      )}

      {actionError && (
        <p className="formError" role="alert">
          {actionError}
        </p>
      )}

      {loading ? (
        <StateMessage kind="loading" message="Loading team workload..." />
      ) : error ? (
        <StateMessage kind="error" title="Unable to load workload" message={error} onRetry={loadWorkload} />
      ) : lanes.length === 0 ? (
        <StateMessage
          title="No employees found"
          message="Add employees to organize team workload."
          actionLabel="Go to Employees"
          actionHref="/employees"
        />
      ) : visibleLanes.length === 0 ? (
        <StateMessage
          title={benchFilter === "bench" ? "No employees on bench" : "No assigned employees"}
          message={
            benchFilter === "bench"
              ? "Every employee currently has at least one open task."
              : "No employees currently have open tasks assigned."
          }
          actionLabel="Show all"
          onAction={() => setBenchFilter("all")}
        />
      ) : (
        <div className={styles.boardScroll}>
          <div className={styles.board}>
            {visibleLanes.map((lane) => {
              const key = laneKey(lane.employee_id);
              const isOver = dropKey === key && draggedTask !== null;
              const isOnBench = lane.employee_id !== null && lane.tasks.length === 0;
              return (
                <div
                  key={key}
                  className={`${styles.lane} ${isOnBench ? styles.laneBench : ""} ${
                    isOver ? styles.laneOver : ""
                  }`}
                  onDragOver={(e) => {
                    if (!draggedRef.current) return;
                    e.preventDefault();
                    e.dataTransfer.dropEffect = "move";
                    if (dropKey !== key) setDropKey(key);
                  }}
                  onDrop={(e) => handleDrop(e, lane.employee_id)}
                >
                  <div className={styles.laneHeader}>
                    <div>
                      <h2 className={styles.laneTitle}>{lane.name}</h2>
                      {lane.role && <div className={styles.laneRole}>{lane.role}</div>}
                    </div>
                    <div className={styles.laneMeta}>
                      {isOnBench && <Badge label="On Bench" tone="green" />}
                      <span className={styles.count}>{lane.tasks.length}</span>
                    </div>
                  </div>
                  <div className={styles.laneBody}>
                    {lane.tasks.length === 0 ? (
                      <div className={styles.emptyLane}>
                        {isOnBench
                          ? "Available — drag a task here to assign"
                          : "No open tasks"}
                      </div>
                    ) : (
                      lane.tasks.map((task) => (
                        <article
                          key={task.id}
                          draggable
                          onDragStart={(e) => handleDragStart(e, task, lane.employee_id)}
                          onDragEnd={clearDrag}
                          className={`${styles.card} ${
                            draggedTask?.id === task.id ? styles.cardDragging : ""
                          }`}
                        >
                          <div className={styles.cardTitle}>{task.title}</div>
                          <Link href={`/projects/${task.project_id}/board`} className={styles.cardProject}>
                            {task.project_name}
                          </Link>
                          <div className={styles.cardMeta}>
                            <Badge label={task.priority} tone={priorityTone(task.priority)} />
                            <Badge label={formatStatus(task.status)} tone="neutral" />
                            {task.is_overdue && <Badge label="Overdue" tone="red" />}
                          </div>
                          {task.due_date && (
                            <div className={`${styles.due} ${task.is_overdue ? styles.dueOverdue : ""}`}>
                              Due: {formatDate(task.due_date)}
                            </div>
                          )}
                          <select
                            aria-label={`Reassign ${task.title}`}
                            className={`select ${styles.reassignSelect}`}
                            value={lane.employee_id === null ? "" : String(lane.employee_id)}
                            onMouseDown={(e) => e.stopPropagation()}
                            onChange={(e) =>
                              reassignTask(
                                task.id,
                                lane.employee_id,
                                e.target.value ? Number(e.target.value) : null
                              )
                            }
                          >
                            <option value="">Unassigned</option>
                            {lanes
                              .filter((l) => l.employee_id !== null)
                              .map((l) => (
                                <option key={l.employee_id} value={String(l.employee_id)}>
                                  {l.name}
                                </option>
                              ))}
                          </select>
                        </article>
                      ))
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </section>
  );
}
