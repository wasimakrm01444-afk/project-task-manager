"use client";

import { Suspense, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useCurrentUser } from "../../components/AuthShell";
import Badge from "../../components/Badge";
import StateMessage from "../../components/StateMessage";
import TaskSidePanel from "../../components/TaskSidePanel";
import { apiRequest, formatDate } from "../../lib/api";
import {
  PRIORITY_OPTIONS,
  STATUS_OPTIONS,
  formatStatus,
  priorityTone,
} from "../../lib/status";
import styles from "./page.module.css";

function TasksContent() {
  const searchParams = useSearchParams();
  const currentUser = useCurrentUser();
  const isAdmin = Boolean(currentUser?.is_admin);

  const [tasks, setTasks] = useState([]);
  const [projects, setProjects] = useState([]);
  const [employees, setEmployees] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selectedTask, setSelectedTask] = useState(null);

  const [search, setSearch] = useState(searchParams.get("search") || "");
  const [statusFilter, setStatusFilter] = useState(searchParams.get("status") || "");
  const [priorityFilter, setPriorityFilter] = useState(searchParams.get("priority") || "");
  const [assigneeFilter, setAssigneeFilter] = useState(
    searchParams.get("unassigned") === "true"
      ? "unassigned"
      : searchParams.get("assigned_to") || ""
  );
  const [overdueOnly, setOverdueOnly] = useState(searchParams.get("overdue") === "true");
  const companyIdParam = searchParams.get("company_id") || "";

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    const query = new URLSearchParams();
    if (companyIdParam) query.set("company_id", companyIdParam);
    if (search.trim()) query.set("search", search.trim());
    if (statusFilter) query.set("status", statusFilter);
    if (priorityFilter) query.set("priority", priorityFilter);
    if (assigneeFilter === "unassigned") query.set("unassigned", "true");
    else if (assigneeFilter) query.set("assigned_to", assigneeFilter);
    if (overdueOnly) query.set("overdue", "true");

    try {
      const qs = query.toString();
      const [taskData, projData, empData] = await Promise.all([
        apiRequest(`/tasks${qs ? `?${qs}` : ""}`),
        apiRequest(`/projects${companyIdParam ? `?company_id=${companyIdParam}` : ""}`),
        apiRequest(`/employees${companyIdParam ? `?company_id=${companyIdParam}` : ""}`),
      ]);
      setTasks(taskData);
      setProjects(projData);
      setEmployees(empData);
    } catch (err) {
      setError(err.message || "Could not load tasks.");
    } finally {
      setLoading(false);
    }
  }, [companyIdParam, search, statusFilter, priorityFilter, assigneeFilter, overdueOnly]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const projectMap = new Map(projects.map((p) => [p.id, p]));
  const empMap = new Map(employees.map((e) => [e.id, e]));

  function clearFilters() {
    setSearch("");
    setStatusFilter("");
    setPriorityFilter("");
    setAssigneeFilter("");
    setOverdueOnly(false);
  }

  return (
    <section>
      <div className="pageHeader">
        <div>
          <h1 className="pageTitle">Tasks</h1>
          <p className="pageSubtitle">Filtered view across active projects. Click a task to open its side panel.</p>
        </div>
        <Link href="/projects" className="btn">
          Browse projects
        </Link>
      </div>

      <div className={`card ${styles.filterBar}`}>
        <input
          type="search"
          className="input"
          placeholder="Search tasks..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        <select
          aria-label="Filter by status"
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
        <select
          aria-label="Filter by priority"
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
        <select
          aria-label="Filter by assignee"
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
        <label className={styles.checkLabel}>
          <input
            type="checkbox"
            checked={overdueOnly}
            onChange={(e) => setOverdueOnly(e.target.checked)}
          />
          <span>Overdue only</span>
        </label>
        <button type="button" className="btn btnSmall" onClick={clearFilters}>
          Clear
        </button>
      </div>

      {loading ? (
        <StateMessage kind="loading" message="Loading tasks..." />
      ) : error ? (
        <StateMessage kind="error" title="Unable to load tasks" message={error} onRetry={loadData} />
      ) : tasks.length === 0 ? (
        <StateMessage
          title="No matching tasks"
          message="Try adjusting your filters or create a task in a project."
          actionLabel="Clear filters"
          onAction={clearFilters}
        />
      ) : (
        <div className="tableWrap">
          <table className="table">
            <thead>
              <tr>
                <th>Task</th>
                <th>Project</th>
                <th>Status</th>
                <th>Priority</th>
                <th>Assignee</th>
                <th>Due Date</th>
              </tr>
            </thead>
            <tbody>
              {tasks.map((task) => (
                <tr key={task.id}>
                  <td>
                    <button
                      type="button"
                      className={styles.taskLinkBtn}
                      onClick={() => setSelectedTask(task)}
                    >
                      {task.title}
                    </button>
                  </td>
                  <td>
                    <Link href={`/projects/${task.project_id}/board`}>
                      {projectMap.get(task.project_id)?.name || `#${task.project_id}`}
                    </Link>
                  </td>
                  <td>{formatStatus(task.status)}</td>
                  <td>
                    <Badge label={task.priority} tone={priorityTone(task.priority)} />
                  </td>
                  <td>{empMap.get(task.assigned_to)?.name || "Unassigned"}</td>
                  <td className={styles.dueCol}>
                    {formatDate(task.due_date)}
                    {task.is_overdue && (
                      <span style={{ marginLeft: 6 }}>
                        <Badge label="Overdue" tone="red" />
                      </span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <TaskSidePanel
        task={selectedTask}
        employees={employees}
        currentUser={currentUser}
        isAdmin={isAdmin}
        onClose={() => setSelectedTask(null)}
        onTaskUpdated={(updated) => {
          setSelectedTask(updated);
          loadData();
        }}
      />
    </section>
  );
}

export default function TasksPage() {
  return (
    <Suspense fallback={<StateMessage kind="loading" message="Loading tasks..." />}>
      <TasksContent />
    </Suspense>
  );
}
