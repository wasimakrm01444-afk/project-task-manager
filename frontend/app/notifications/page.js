"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import Badge from "../../components/Badge";
import StateMessage from "../../components/StateMessage";
import { apiRequest } from "../../lib/api";
import styles from "./page.module.css";

const POLL_INTERVAL_MS = 30000;
const PAGE_SIZE = 20;

const TYPE_META = {
  TASK_ASSIGNED: { label: "Task assigned", tone: "neutral" },
  TASK_REASSIGNED: { label: "Task reassigned", tone: "neutral" },
  TASK_STATUS_CHANGED: { label: "Status changed", tone: "blue" },
  ISSUE_RAISED: { label: "Issue raised", tone: "red" },
  ISSUE_ASSIGNED: { label: "Issue assigned", tone: "red" },
  ISSUE_STATUS_CHANGED: { label: "Issue status", tone: "blue" },
  COMMENT_MENTION: { label: "Mention", tone: "green" },
};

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

export default function NotificationsPage() {
  const [data, setData] = useState(null);
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [actionError, setActionError] = useState("");
  const [markingId, setMarkingId] = useState(null);
  const [markingAll, setMarkingAll] = useState(false);

  const loadNotifications = useCallback(
    async ({ showLoading = false } = {}) => {
      if (showLoading) {
        setLoading(true);
      }
      setError("");
      try {
        const params = new URLSearchParams({
          page: String(page),
          page_size: String(PAGE_SIZE),
        });
        if (unreadOnly) {
          params.set("unread_only", "true");
        }
        const result = await apiRequest(`/notifications?${params.toString()}`);
        setData(result);
      } catch (err) {
        setError(err.message || "Could not load notifications.");
      } finally {
        setLoading(false);
      }
    },
    [page, unreadOnly]
  );

  useEffect(() => {
    loadNotifications({ showLoading: true });
  }, [loadNotifications]);

  // Keep notification history and unread count updated every 30 seconds.
  useEffect(() => {
    const timer = window.setInterval(() => {
      loadNotifications({ showLoading: false });
    }, POLL_INTERVAL_MS);
    return () => window.clearInterval(timer);
  }, [loadNotifications]);

  async function handleMarkRead(notificationId) {
    setActionError("");
    setMarkingId(notificationId);
    try {
      await apiRequest(`/notifications/${notificationId}/read`, { method: "PATCH" });
      await loadNotifications({ showLoading: false });
      notifyBellRefresh();
    } catch (err) {
      setActionError(err.message || "Could not mark notification as read.");
    } finally {
      setMarkingId(null);
    }
  }

  async function handleMarkAllRead() {
    setActionError("");
    setMarkingAll(true);
    try {
      await apiRequest("/notifications/read-all", { method: "POST" });
      await loadNotifications({ showLoading: false });
      notifyBellRefresh();
    } catch (err) {
      setActionError(err.message || "Could not mark all notifications as read.");
    } finally {
      setMarkingAll(false);
    }
  }

  function handleToggleUnread(nextValue) {
    setUnreadOnly(nextValue);
    setPage(1);
  }

  const items = data?.items || [];
  const unreadCount = data?.unread_count || 0;
  const total = data?.total || 0;
  const totalPages = data?.total_pages || 0;

  return (
    <section>
      <div className="pageHeader">
        <div>
          <h1 className="pageTitle">Notifications</h1>
          <p className="pageSubtitle">
            {unreadCount} unread notification{unreadCount === 1 ? "" : "s"}. Refreshes every 30 seconds.
          </p>
        </div>
        <div className={styles.headerActions}>
          <div className={styles.filterGroup} role="group" aria-label="Filter notifications">
            <button
              type="button"
              className={`btn btnSmall ${!unreadOnly ? "btnPrimary" : ""}`}
              onClick={() => handleToggleUnread(false)}
            >
              All
            </button>
            <button
              type="button"
              className={`btn btnSmall ${unreadOnly ? "btnPrimary" : ""}`}
              onClick={() => handleToggleUnread(true)}
            >
              Unread ({unreadCount})
            </button>
          </div>
          <button
            type="button"
            className="btn btnSmall"
            onClick={handleMarkAllRead}
            disabled={markingAll || unreadCount === 0}
          >
            {markingAll ? "Marking..." : "Mark all read"}
          </button>
        </div>
      </div>

      {actionError && (
        <p className="formError" role="alert">
          {actionError}
        </p>
      )}

      {loading ? (
        <StateMessage kind="loading" message="Loading notifications..." />
      ) : error ? (
        <StateMessage
          kind="error"
          title="Unable to load notifications"
          message={error}
          onRetry={() => loadNotifications({ showLoading: true })}
        />
      ) : items.length === 0 ? (
        <StateMessage
          title={unreadOnly ? "No unread notifications" : "No notifications yet"}
          message={
            unreadOnly
              ? "You are all caught up."
              : "Task assignments, reassignments, and status changes will appear here."
          }
        />
      ) : (
        <>
          <div className={styles.list}>
            {items.map((item) => {
              const meta = TYPE_META[item.type] || { label: item.type, tone: "neutral" };
              return (
                <article
                  key={item.id}
                  className={`card ${styles.itemCard} ${!item.is_read ? styles.unreadCard : ""}`}
                >
                  <div className={styles.itemMain}>
                    <div className={styles.metaRow}>
                      <Badge label={meta.label} tone={meta.tone} />
                      {!item.is_read && <span className={styles.unreadDot}>Unread</span>}
                      <span className={styles.timestamp}>{formatDateTimeIst(item.created_at)}</span>
                    </div>
                    <p className={styles.message}>{item.message}</p>
                    <div className={styles.linkRow}>
                      {item.project_id && (
                        <Link href={`/projects/${item.project_id}`} className={styles.taskLink}>
                          {item.task_title
                            ? `Open task: ${item.task_title}`
                            : `Open project: ${item.project_name || `#${item.project_id}`}`}
                        </Link>
                      )}
                      {item.actor_name && (
                        <span className={styles.actor}>By {item.actor_name}</span>
                      )}
                    </div>
                  </div>
                  <div className={styles.itemAction}>
                    {!item.is_read ? (
                      <button
                        type="button"
                        className="btn btnSmall"
                        onClick={() => handleMarkRead(item.id)}
                        disabled={markingId === item.id}
                      >
                        {markingId === item.id ? "Saving..." : "Mark read"}
                      </button>
                    ) : (
                      <span className={styles.readText}>Read</span>
                    )}
                  </div>
                </article>
              );
            })}
          </div>

          {totalPages > 1 && (
            <div className={styles.pagination}>
              <button
                type="button"
                className="btn btnSmall"
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                disabled={page <= 1}
              >
                Previous
              </button>
              <span className={styles.pageInfo}>
                Page {page} of {totalPages} ({total} total)
              </span>
              <button
                type="button"
                className="btn btnSmall"
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                disabled={page >= totalPages}
              >
                Next
              </button>
            </div>
          )}
        </>
      )}
    </section>
  );
}
