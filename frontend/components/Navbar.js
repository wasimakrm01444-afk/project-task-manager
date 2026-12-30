"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { apiRequest } from "../lib/api";
import styles from "./Navbar.module.css";

const POLL_INTERVAL_MS = 30000;

function BellIcon() {
  return (
    <svg
      width="18"
      height="18"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9" />
      <path d="M13.73 21a2 2 0 0 1-3.46 0" />
    </svg>
  );
}

const NAV_ITEMS = [
  { href: "/", label: "Dashboard", adminOnly: false, superAdminOnly: false },
  { href: "/projects", label: "Projects", adminOnly: false, superAdminOnly: false },
  { href: "/progress", label: "Progress", adminOnly: true, superAdminOnly: false },
  { href: "/employees", label: "Employees", adminOnly: true, superAdminOnly: false },
  { href: "/companies", label: "Companies", adminOnly: true, superAdminOnly: true },
];

export default function Navbar({ user }) {
  const pathname = usePathname();
  const router = useRouter();
  const [loggingOut, setLoggingOut] = useState(false);
  const [unreadCount, setUnreadCount] = useState(0);

  const mustChange = Boolean(user?.must_change_password);
  const userId = user?.id;

  const loadUnreadCount = useCallback(async () => {
    if (!userId || mustChange) {
      setUnreadCount(0);
      return;
    }
    try {
      const data = await apiRequest("/notifications/unread-count", {
        redirectOn401: false,
      });
      setUnreadCount(Number(data?.unread_count || 0));
    } catch (_err) {
      // Keep the previous badge value if a background refresh fails.
    }
  }, [userId, mustChange]);

  useEffect(() => {
    loadUnreadCount();
  }, [loadUnreadCount, pathname]);

  useEffect(() => {
    if (!userId || mustChange) {
      return undefined;
    }
    const timer = window.setInterval(loadUnreadCount, POLL_INTERVAL_MS);
    const handleRefresh = () => loadUnreadCount();
    window.addEventListener("notifications:refresh", handleRefresh);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener("notifications:refresh", handleRefresh);
    };
  }, [userId, mustChange, loadUnreadCount]);

  const visibleItems = mustChange
    ? []
    : NAV_ITEMS.filter((item) => {
        if (item.superAdminOnly) return Boolean(user?.is_super_admin);
        if (item.adminOnly) return Boolean(user?.is_admin);
        return true;
      });

  function isActive(href) {
    if (href === "/") {
      return pathname === "/";
    }
    return pathname === href || pathname.startsWith(`${href}/`);
  }

  async function handleLogout() {
    setLoggingOut(true);
    try {
      await apiRequest("/auth/logout", { method: "POST", redirectOn401: false });
    } catch (_err) {
      // Clear client view and send user to login even if cookie was already gone.
    } finally {
      router.replace("/login");
      router.refresh();
    }
  }

  return (
    <header className={styles.header}>
      <div className={styles.inner}>
        <div className={styles.left}>
          <Link href="/" className={styles.brand}>
            Project &amp; Task Manager
          </Link>
          <nav className={styles.nav} aria-label="Main navigation">
            {visibleItems.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                className={`${styles.link} ${isActive(item.href) ? styles.active : ""}`}
              >
                {item.label}
              </Link>
            ))}
          </nav>
        </div>
        {user && (
          <div className={styles.userArea}>
            {!mustChange && (
              <Link
                href="/notifications"
                className={`${styles.bellLink} ${isActive("/notifications") ? styles.active : ""}`}
                aria-label={
                  unreadCount > 0
                    ? `Notifications (${unreadCount} unread)`
                    : "Notifications"
                }
                title="Notifications"
              >
                <BellIcon />
                {unreadCount > 0 && (
                  <span className={styles.unreadBadge}>
                    {unreadCount > 99 ? "99+" : unreadCount}
                  </span>
                )}
              </Link>
            )}
            <span className={styles.userName}>
              {user.name}
              {user.is_super_admin
                ? " (Super Admin)"
                : user.is_admin
                ? " (Admin)"
                : ""}
            </span>
            <Link
              href="/change-password"
              className={`${styles.link} ${isActive("/change-password") ? styles.active : ""}`}
            >
              Change password
            </Link>
            <button
              type="button"
              className="btn btnSmall"
              onClick={handleLogout}
              disabled={loggingOut}
            >
              {loggingOut ? "Signing out..." : "Logout"}
            </button>
          </div>
        )}
      </div>
    </header>
  );
}
