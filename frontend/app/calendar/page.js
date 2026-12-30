"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useCurrentUser } from "../../components/AuthShell";
import Badge from "../../components/Badge";
import StateMessage from "../../components/StateMessage";
import { apiRequest } from "../../lib/api";
import { formatStatus } from "../../lib/status";
import styles from "./page.module.css";

const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

function currentMonthStr() {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
}

function shiftMonth(ym, delta) {
  const [y, m] = ym.split("-").map(Number);
  const d = new Date(y, m - 1 + delta, 1);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
}

function formatMonthLabel(ym) {
  const [y, m] = ym.split("-").map(Number);
  return new Date(y, m - 1, 1).toLocaleString("en-IN", {
    month: "long",
    year: "numeric",
  });
}

export default function CalendarPage() {
  const currentUser = useCurrentUser();
  const isAdmin = Boolean(currentUser?.is_admin);
  const isSuperAdmin = Boolean(currentUser?.is_super_admin);

  const [month, setMonth] = useState(currentMonthStr);
  const [tasks, setTasks] = useState([]);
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

  const loadCalendar = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const q = new URLSearchParams({ month });
      if (isSuperAdmin && filterCompanyId) q.set("company_id", filterCompanyId);
      const data = await apiRequest(`/calendar?${q.toString()}`);
      setTasks(data.tasks || []);
    } catch (err) {
      setError(err.message || "Could not load calendar.");
    } finally {
      setLoading(false);
    }
  }, [month, isSuperAdmin, filterCompanyId]);

  useEffect(() => {
    loadCalendar();
  }, [loadCalendar]);

  const tasksByDate = useMemo(() => {
    const map = {};
    tasks.forEach((t) => {
      if (!map[t.due_date]) map[t.due_date] = [];
      map[t.due_date].push(t);
    });
    return map;
  }, [tasks]);

  const cells = useMemo(() => {
    const [y, m] = month.split("-").map(Number);
    const first = new Date(y, m - 1, 1);
    const offset = (first.getDay() + 6) % 7; // Monday = 0
    const daysInMonth = new Date(y, m, 0).getDate();
    const result = [];
    for (let i = 0; i < offset; i++) result.push(null);
    for (let d = 1; d <= daysInMonth; d++) {
      result.push(`${y}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}`);
    }
    return result;
  }, [month]);

  return (
    <section>
      <div className="pageHeader">
        <div>
          <h1 className="pageTitle">Calendar</h1>
          <p className="pageSubtitle">
            {isAdmin
              ? "Active project tasks by due date."
              : "Your assigned tasks by due date."}
          </p>
        </div>
        <div className={styles.controls}>
          {isSuperAdmin && (
            <select
              aria-label="Filter calendar by company"
              className="select"
              style={{ width: "auto", minWidth: 160 }}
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
          <button type="button" className="btn btnSmall" onClick={() => setMonth((m) => shiftMonth(m, -1))}>
            Prev
          </button>
          <span className={styles.monthLabel}>{formatMonthLabel(month)}</span>
          <button type="button" className="btn btnSmall" onClick={() => setMonth(currentMonthStr())}>
            Today
          </button>
          <button type="button" className="btn btnSmall" onClick={() => setMonth((m) => shiftMonth(m, 1))}>
            Next
          </button>
        </div>
      </div>

      {loading ? (
        <StateMessage kind="loading" message="Loading calendar..." />
      ) : error ? (
        <StateMessage kind="error" title="Unable to load calendar" message={error} onRetry={loadCalendar} />
      ) : (
        <>
          <div className={styles.desktopGrid}>
            {WEEKDAYS.map((day) => (
              <div key={day} className={styles.weekday}>
                {day}
              </div>
            ))}
            {cells.map((dateStr, idx) => {
              if (!dateStr) {
                return <div key={`empty-${idx}`} className={styles.emptyCell} />;
              }
              const dayTasks = tasksByDate[dateStr] || [];
              const dayNum = Number(dateStr.slice(-2));
              return (
                <div key={dateStr} className={styles.cell}>
                  <div className={styles.dayNum}>{dayNum}</div>
                  <div className={styles.dayTasks}>
                    {dayTasks.map((t) => (
                      <Link
                        key={t.id}
                        href={`/projects/${t.project_id}/board`}
                        className={`${styles.pill} ${
                          t.is_overdue
                            ? styles.pillOverdue
                            : t.status === "Completed"
                            ? styles.pillDone
                            : styles.pillOpen
                        }`}
                        title={`${t.title} (${t.project_name} - ${formatStatus(t.status)})`}
                      >
                        {t.title}
                      </Link>
                    ))}
                  </div>
                </div>
              );
            })}
          </div>

          <div className={styles.mobileList}>
            {tasks.length === 0 ? (
              <StateMessage
                title="No tasks due this month"
                message="Use Prev/Next to browse other months."
                actionLabel="Browse projects"
                actionHref="/projects"
              />
            ) : (
              tasks.map((t) => (
                <Link key={t.id} href={`/projects/${t.project_id}/board`} className={`card ${styles.agendaCard}`}>
                  <div className={styles.agendaTop}>
                    <strong>{t.title}</strong>
                    <Badge
                      label={t.is_overdue ? "Overdue" : formatStatus(t.status)}
                      tone={t.is_overdue ? "red" : t.status === "Completed" ? "green" : "neutral"}
                    />
                  </div>
                  <div className={styles.agendaMeta}>
                    <span>{t.due_date}</span>
                    <span>&middot;</span>
                    <span>{t.project_name}</span>
                    {t.assignee_name && (
                      <>
                        <span>&middot;</span>
                        <span>{t.assignee_name}</span>
                      </>
                    )}
                  </div>
                </Link>
              ))
            )}
          </div>
        </>
      )}
    </section>
  );
}
