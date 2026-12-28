"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import StateMessage from "../components/StateMessage";
import { apiRequest } from "../lib/api";
import styles from "./page.module.css";

export default function DashboardPage() {
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await apiRequest("/dashboard");
      setSummary(data);
    } catch (err) {
      setError(err.message || "Could not load dashboard summary.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  if (loading) {
    return (
      <section>
        <div className="pageHeader">
          <div>
            <h1 className="pageTitle">Dashboard</h1>
          </div>
        </div>
        <StateMessage kind="loading" message="Loading dashboard summary..." />
      </section>
    );
  }

  if (error) {
    return (
      <section>
        <div className="pageHeader">
          <div>
            <h1 className="pageTitle">Dashboard</h1>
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
          <h1 className="pageTitle">Dashboard</h1>
          <p className="pageSubtitle">Summary of projects, tasks, and workload.</p>
        </div>
        <Link href="/projects" className="btn btnPrimary">
          View projects
        </Link>
      </div>

      {isEmpty ? (
        <StateMessage
          title="No data yet"
          message="Add an employee and a project to start tracking tasks."
        />
      ) : (
        <>
          <div className={styles.grid}>
            <div className={styles.statCard}>
              <span className={styles.statLabel}>Total Projects</span>
              <span className={styles.statValue}>{summary.total_projects}</span>
            </div>
            <div className={styles.statCard}>
              <span className={styles.statLabel}>Total Tasks</span>
              <span className={styles.statValue}>{summary.total_tasks}</span>
            </div>
            <div className={styles.statCard}>
              <span className={styles.statLabel}>Todo (Pending)</span>
              <span className={styles.statValue}>{summary.status_counts.todo}</span>
            </div>
            <div className={styles.statCard}>
              <span className={styles.statLabel}>In Progress</span>
              <span className={styles.statValue}>{summary.status_counts.in_progress}</span>
            </div>
            <div className={styles.statCard}>
              <span className={styles.statLabel}>Completed</span>
              <span className={styles.statValue}>{summary.status_counts.completed}</span>
            </div>
            <div
              className={`${styles.statCard} ${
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
