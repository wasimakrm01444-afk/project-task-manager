"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useCurrentUser } from "../../components/AuthShell";
import StateMessage from "../../components/StateMessage";
import { apiRequest } from "../../lib/api";
import styles from "./page.module.css";

function polarToCartesian(cx, cy, radius, angleDeg) {
  const rad = ((angleDeg - 90) * Math.PI) / 180;
  return {
    x: cx + radius * Math.cos(rad),
    y: cy + radius * Math.sin(rad),
  };
}

function describeSlice(cx, cy, radius, startAngle, endAngle) {
  const start = polarToCartesian(cx, cy, radius, endAngle);
  const end = polarToCartesian(cx, cy, radius, startAngle);
  const largeArcFlag = endAngle - startAngle > 180 ? 1 : 0;
  return [
    `M ${cx} ${cy}`,
    `L ${start.x} ${start.y}`,
    `A ${radius} ${radius} 0 ${largeArcFlag} 0 ${end.x} ${end.y}`,
    "Z",
  ].join(" ");
}

function StatusPieChart({ statusCounts }) {
  const items = [
    { key: "todo", label: "To Do", statusParam: "Todo", count: statusCounts?.todo || 0, color: "#64748b" },
    {
      key: "in_progress",
      label: "In Progress",
      statusParam: "In Progress",
      count: statusCounts?.in_progress || 0,
      color: "#d97706",
    },
    {
      key: "review",
      label: "Review",
      statusParam: "Review",
      count: statusCounts?.review || 0,
      color: "#7c3aed",
    },
    {
      key: "completed",
      label: "Completed",
      statusParam: "Completed",
      count: statusCounts?.completed || 0,
      color: "#16a34a",
    },
  ];

  const total = items.reduce((sum, item) => sum + item.count, 0);
  const nonZero = items.filter((item) => item.count > 0);
  const cx = 100;
  const cy = 100;
  const radius = 84;

  let currentAngle = 0;
  const slices = nonZero.map((item) => {
    const sliceAngle = (item.count / total) * 360;
    const startAngle = currentAngle;
    const endAngle = currentAngle + sliceAngle;
    currentAngle = endAngle;
    return { ...item, startAngle, endAngle };
  });

  return (
    <div className={styles.pieLayout}>
      <div className={styles.pieSvgWrap}>
        <svg
          viewBox="0 0 200 200"
          className={styles.pieSvg}
          role="img"
          aria-label={
            total === 0
              ? "Task status pie chart: no tasks"
              : `Task status pie chart: ${items.map((i) => `${i.label} ${i.count}`).join(", ")}`
          }
        >
          {total === 0 ? (
            <>
              <circle cx={cx} cy={cy} r={radius} fill="var(--bg-subtle)" stroke="var(--border-strong)" strokeWidth="2" />
              <text x={cx} y={cy + 5} textAnchor="middle" className={styles.pieEmptyText}>
                0 tasks
              </text>
            </>
          ) : nonZero.length === 1 ? (
            <circle cx={cx} cy={cy} r={radius} fill={nonZero[0].color} />
          ) : (
            slices.map((slice) => (
              <path
                key={slice.key}
                d={describeSlice(cx, cy, radius, slice.startAngle, slice.endAngle)}
                fill={slice.color}
                stroke="var(--bg-surface)"
                strokeWidth="2"
              />
            ))
          )}
        </svg>
      </div>

      <div className={styles.pieLegend}>
        <div className={styles.pieTotal}>Total tasks: {total}</div>
        {items.map((item) => {
          const pct = total > 0 ? Math.round((item.count / total) * 100) : 0;
          return (
            <Link
              key={item.key}
              href={`/tasks?status=${encodeURIComponent(item.statusParam)}`}
              className={styles.pieLegendRow}
              style={{ textDecoration: "none" }}
            >
              <span className={styles.pieLegendLeft}>
                <span className={styles.swatch} style={{ backgroundColor: item.color }} />
                <span>{item.label}</span>
              </span>
              <span className={styles.pieLegendRight}>
                <strong>{item.count}</strong> ({pct}%)
              </span>
            </Link>
          );
        })}
      </div>
    </div>
  );
}

export default function ProgressPage() {
  const currentUser = useCurrentUser();
  const isAdmin = Boolean(currentUser?.is_admin);
  const isSuperAdmin = Boolean(currentUser?.is_super_admin);

  const [data, setData] = useState(null);
  const [companies, setCompanies] = useState([]);
  const [filterCompanyId, setFilterCompanyId] = useState("");
  const [mode, setMode] = useState("weekly");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!isSuperAdmin) return;
    apiRequest("/companies")
      .then((list) => setCompanies(list))
      .catch(() => setCompanies([]));
  }, [isSuperAdmin]);

  const loadProgress = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const query = isSuperAdmin && filterCompanyId ? `?company_id=${filterCompanyId}` : "";
      const result = await apiRequest(`/progress${query}`);
      setData(result);
    } catch (err) {
      setError(err.message || "Could not load progress data.");
    } finally {
      setLoading(false);
    }
  }, [isSuperAdmin, filterCompanyId]);

  useEffect(() => {
    if (isAdmin) {
      loadProgress();
    } else {
      setData(null);
      setLoading(false);
    }
  }, [isAdmin, loadProgress]);

  if (!isAdmin) {
    return (
      <section>
        <div className="pageHeader">
          <div>
            <h1 className="pageTitle">Progress</h1>
          </div>
        </div>
        <StateMessage
          kind="error"
          title="Admin access required"
          message="Only administrators can view team progress reports."
        />
        <p style={{ marginTop: "12px" }}>
          <Link href="/" className="btn">
            Back to dashboard
          </Link>
        </p>
      </section>
    );
  }

  if (loading) {
    return (
      <section>
        <div className="pageHeader">
          <div>
            <h1 className="pageTitle">Progress</h1>
          </div>
        </div>
        <StateMessage kind="loading" message="Loading progress data..." />
      </section>
    );
  }

  if (error) {
    return (
      <section>
        <div className="pageHeader">
          <div>
            <h1 className="pageTitle">Progress</h1>
          </div>
        </div>
        <StateMessage
          kind="error"
          title="Unable to load progress"
          message={error}
          onRetry={loadProgress}
        />
      </section>
    );
  }

  const buckets = mode === "weekly" ? data?.weekly || [] : data?.monthly || [];
  const people = data?.per_employee || [];
  const statusCounts = data?.status_counts || {
    todo: 0,
    in_progress: 0,
    review: 0,
    completed: 0,
  };
  const maxBucketValue = Math.max(
    1,
    ...buckets.map((b) => Math.max(b.created, b.completed))
  );
  const hasAnyChartActivity = buckets.some((b) => b.created > 0 || b.completed > 0);
  const hasAnyTasks = people.some((p) => p.total > 0);

  return (
    <section>
      <div className="pageHeader">
        <div>
          <h1 className="pageTitle">Progress</h1>
          <p className="pageSubtitle">
            Tasks created and completed over time (Asia/Kolkata), status split, and completion per
            person.
          </p>
        </div>
        {isSuperAdmin && (
          <div className="field" style={{ margin: 0, minWidth: "200px" }}>
            <label htmlFor="filter-progress-company">Filter by company</label>
            <select
              id="filter-progress-company"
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

      <div className={styles.topGrid}>
        <div className={`card ${styles.chartCard}`}>
          <div className={styles.chartHeader}>
            <div>
              <h2 className="sectionTitle">
                {mode === "weekly" ? "Last 8 Weeks" : "Last 6 Months"}
              </h2>
              <div className={styles.legend}>
                <span className={styles.legendItem}>
                  <span className={`${styles.swatch} ${styles.createdSwatch}`} />
                  Created
                </span>
                <span className={styles.legendItem}>
                  <span className={`${styles.swatch} ${styles.completedSwatch}`} />
                  Completed
                </span>
              </div>
            </div>

            <div className={styles.toggleGroup} role="group" aria-label="Chart period">
              <button
                type="button"
                className={`${styles.toggleBtn} ${mode === "weekly" ? styles.toggleActive : ""}`}
                onClick={() => setMode("weekly")}
              >
                Weekly
              </button>
              <button
                type="button"
                className={`${styles.toggleBtn} ${mode === "monthly" ? styles.toggleActive : ""}`}
                onClick={() => setMode("monthly")}
              >
                Monthly
              </button>
            </div>
          </div>

          {!hasAnyChartActivity ? (
            <p className={styles.emptyInline}>
              No tasks were created or completed during this period.
            </p>
          ) : (
            <div className={styles.chartScroll}>
              <div className={styles.chart}>
                {buckets.map((bucket) => {
                  const createdHeight = Math.round((bucket.created / maxBucketValue) * 160);
                  const completedHeight = Math.round((bucket.completed / maxBucketValue) * 160);
                  return (
                    <div
                      key={bucket.period_start}
                      className={styles.bucket}
                      title={`${bucket.period_start} to ${bucket.period_end}`}
                    >
                      <div className={styles.barsArea}>
                        <div className={styles.barColumn}>
                          <span className={styles.barValue}>{bucket.created}</span>
                          <div
                            className={`${styles.bar} ${styles.createdBar}`}
                            style={{
                              height: `${bucket.created > 0 ? Math.max(createdHeight, 6) : 2}px`,
                            }}
                          />
                        </div>
                        <div className={styles.barColumn}>
                          <span className={styles.barValue}>{bucket.completed}</span>
                          <div
                            className={`${styles.bar} ${styles.completedBar}`}
                            style={{
                              height: `${
                                bucket.completed > 0 ? Math.max(completedHeight, 6) : 2
                              }px`,
                            }}
                          />
                        </div>
                      </div>
                      <span className={styles.bucketLabel}>{bucket.label}</span>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </div>

        <div className={`card ${styles.pieCard}`}>
          <h2 className="sectionTitle">Tasks by Status</h2>
          <StatusPieChart statusCounts={statusCounts} />
        </div>
      </div>

      <h2 className="sectionTitle">Progress per Person</h2>
      {!hasAnyTasks && people.length === 0 ? (
        <StateMessage message="No employees or tasks found." />
      ) : (
        <div className="tableWrap">
          <table className={`table ${styles.personTable}`}>
            <thead>
              <tr>
                <th>Person</th>
                <th className={styles.progressCol}>Completion</th>
                <th className={styles.numCol}>Total</th>
                <th className={styles.numCol}>Completed</th>
                <th className={styles.numCol}>Review</th>
                <th className={styles.numCol}>In Progress</th>
                <th className={styles.numCol}>To Do</th>
                <th className={styles.numCol}>Overdue</th>
              </tr>
            </thead>
            <tbody>
              {people.map((person) => {
                const percent =
                  person.total > 0 ? Math.round((person.completed / person.total) * 100) : 0;
                return (
                  <tr key={person.employee_id === null ? "unassigned" : person.employee_id}>
                    <td>
                      {person.employee_id === null ? (
                        <span className={styles.unassigned}>{person.name}</span>
                      ) : (
                        <span className={styles.personName}>{person.name}</span>
                      )}
                    </td>
                    <td className={styles.progressCol}>
                      <div className={styles.progressWrap}>
                        <div
                          className={styles.progressTrack}
                          role="progressbar"
                          aria-valuenow={percent}
                          aria-valuemin={0}
                          aria-valuemax={100}
                          aria-label={`${person.name} completion`}
                        >
                          <div
                            className={styles.progressFill}
                            style={{ width: `${percent}%` }}
                          />
                        </div>
                        <span className={styles.progressText}>
                          {person.total > 0 ? `${percent}%` : "0%"}
                        </span>
                      </div>
                    </td>
                    <td className={styles.numCol}>{person.total}</td>
                    <td className={styles.numCol}>{person.completed}</td>
                    <td className={styles.numCol}>{person.review || 0}</td>
                    <td className={styles.numCol}>{person.in_progress}</td>
                    <td className={styles.numCol}>{person.todo}</td>
                    <td className={`${styles.numCol} ${person.overdue > 0 ? styles.overdueNum : ""}`}>
                      {person.overdue}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
