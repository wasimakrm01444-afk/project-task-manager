"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useCurrentUser } from "../components/AuthShell";
import Badge from "../components/Badge";
import StateMessage from "../components/StateMessage";
import { apiRequest, formatDate } from "../lib/api";
import { STATUS_OPTIONS, formatStatus, priorityTone } from "../lib/status";
import styles from "./page.module.css";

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
          <p className="pageSubtitle">Team summary of projects, tasks, and workload.</p>
        </div>
        <div className={styles.quickLinks}>
          {isSuperAdmin && (
            <select
              aria-label="Filter dashboard by company"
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
        />
      ) : (
        <>
          <div className={styles.grid}>
            <div className={`${styles.statCard} ${styles.totalCard}`}>
              <span className={styles.statLabel}>Total Projects</span>
              <span className={styles.statValue}>{summary.total_projects}</span>
            </div>
            <div className={`${styles.statCard} ${styles.totalCard}`}>
              <span className={styles.statLabel}>Total Tasks</span>
              <span className={styles.statValue}>{summary.total_tasks}</span>
            </div>
            <div className={`${styles.statCard} ${styles.todoCard}`}>
              <span className={styles.statLabel}>To Do</span>
              <span className={styles.statValue}>{summary.status_counts.todo}</span>
            </div>
            <div className={`${styles.statCard} ${styles.progressCard}`}>
              <span className={styles.statLabel}>In Progress</span>
              <span className={styles.statValue}>{summary.status_counts.in_progress}</span>
            </div>
            <div className={`${styles.statCard} ${styles.reviewCard}`}>
              <span className={styles.statLabel}>Review</span>
              <span className={styles.statValue}>{summary.status_counts.review || 0}</span>
            </div>
            <div className={`${styles.statCard} ${styles.completedCard}`}>
              <span className={styles.statLabel}>Completed</span>
              <span className={styles.statValue}>{summary.status_counts.completed}</span>
            </div>
            <div
              className={`${styles.statCard} ${styles.overdueBorder} ${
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
            </div>
          </div>

          <h2 className="sectionTitle">Tasks per Employee</h2>
          {employeeRows.length === 0 ? (
            <StateMessage message="No employees found." />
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
                  {employeeRows.map((row) => (
                    <tr key={row.employee_id === null ? "unassigned" : row.employee_id}>
                      <td>
                        {row.employee_id === null ? (
                          <span className={styles.unassigned}>{row.name}</span>
                        ) : (
                          row.name
                        )}
                      </td>
                      <td className={styles.countCol}>{row.task_count}</td>
                    </tr>
                  ))}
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
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [actionError, setActionError] = useState("");

  const loadMyDashboard = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const result = await apiRequest("/dashboard/me");
      setData(result);
    } catch (err) {
      setError(err.message || "Could not load your dashboard.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadMyDashboard();
  }, [loadMyDashboard]);

  async function handleStatusChange(taskId, nextStatus) {
    setActionError("");
    try {
      await apiRequest(`/tasks/${taskId}`, {
        method: "PATCH",
        body: { status: nextStatus },
      });
      await loadMyDashboard();
    } catch (err) {
      setActionError(err.message || "Could not update task status.");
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
          onRetry={loadMyDashboard}
        />
      </section>
    );
  }

  const tasks = data?.tasks || [];

  return (
    <section>
      <div className="pageHeader">
        <div>
          <h1 className="pageTitle">My dashboard</h1>
          <p className="pageSubtitle">Summary of tasks assigned to you.</p>
        </div>
        <Link href="/projects" className="btn">
          Browse projects
        </Link>
      </div>

      <div className={styles.grid}>
        <div className={`${styles.statCard} ${styles.totalCard}`}>
          <span className={styles.statLabel}>My Tasks</span>
          <span className={styles.statValue}>{data.total_tasks}</span>
        </div>
        <div className={`${styles.statCard} ${styles.todoCard}`}>
          <span className={styles.statLabel}>To Do</span>
          <span className={styles.statValue}>{data.status_counts.todo}</span>
        </div>
        <div className={`${styles.statCard} ${styles.progressCard}`}>
          <span className={styles.statLabel}>In Progress</span>
          <span className={styles.statValue}>{data.status_counts.in_progress}</span>
        </div>
        <div className={`${styles.statCard} ${styles.reviewCard}`}>
          <span className={styles.statLabel}>Review</span>
          <span className={styles.statValue}>{data.status_counts.review || 0}</span>
        </div>
        <div className={`${styles.statCard} ${styles.completedCard}`}>
          <span className={styles.statLabel}>Completed</span>
          <span className={styles.statValue}>{data.status_counts.completed}</span>
        </div>
        <div
          className={`${styles.statCard} ${styles.overdueBorder} ${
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
        </div>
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

      {actionError && <p className="formError" role="alert">{actionError}</p>}

      <h2 className="sectionTitle">My Tasks</h2>
      {tasks.length === 0 ? (
        <StateMessage
          title="No tasks assigned"
          message="Tasks assigned to you will appear here."
        />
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
                      onChange={(e) => handleStatusChange(task.id, e.target.value)}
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
