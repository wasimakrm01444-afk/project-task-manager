"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { apiRequest } from "../lib/api";
import styles from "./Navbar.module.css";

const POLL_INTERVAL_MS = 30000;

function NavIcon({ name }) {
  const common = {
    width: 16,
    height: 16,
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 2,
    strokeLinecap: "round",
    strokeLinejoin: "round",
    "aria-hidden": true,
  };
  if (name === "dashboard") {
    return (
      <svg {...common}>
        <rect x="3" y="3" width="7" height="7" rx="1" />
        <rect x="14" y="3" width="7" height="7" rx="1" />
        <rect x="3" y="14" width="7" height="7" rx="1" />
        <rect x="14" y="14" width="7" height="7" rx="1" />
      </svg>
    );
  }
  if (name === "projects") {
    return (
      <svg {...common}>
        <path d="M3 7a2 2 0 0 1 2-2h5l2 2h7a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" />
      </svg>
    );
  }
  if (name === "progress") {
    return (
      <svg {...common}>
        <path d="M4 19h16" />
        <path d="M7 15V9" />
        <path d="M12 15V5" />
        <path d="M17 15v-4" />
      </svg>
    );
  }
  if (name === "employees") {
    return (
      <svg {...common}>
        <circle cx="9" cy="8" r="3" />
        <path d="M3 19a6 6 0 0 1 12 0" />
        <circle cx="17" cy="9" r="2.5" />
        <path d="M16.5 14a4.5 4.5 0 0 1 4.5 4.5" />
      </svg>
    );
  }
  if (name === "companies") {
    return (
      <svg {...common}>
        <rect x="4" y="3" width="16" height="18" rx="1" />
        <path d="M9 8h1" />
        <path d="M14 8h1" />
        <path d="M9 12h1" />
        <path d="M14 12h1" />
        <path d="M10 21v-5h4v5" />
      </svg>
    );
  }
  if (name === "bell") {
    return (
      <svg {...common}>
        <path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9" />
        <path d="M13.73 21a2 2 0 0 1-3.46 0" />
      </svg>
    );
  }
  if (name === "lock") {
    return (
      <svg {...common}>
        <rect x="5" y="11" width="14" height="10" rx="2" />
        <path d="M8 11V7a4 4 0 0 1 8 0v4" />
      </svg>
    );
  }
  return (
    <svg {...common}>
      <path d="M4 6h16" />
      <path d="M4 12h16" />
      <path d="M4 18h16" />
    </svg>
  );
}

const NAV_ITEMS = [
  { href: "/", label: "Dashboard", icon: "dashboard", adminOnly: false, superAdminOnly: false },
  { href: "/projects", label: "Projects", icon: "projects", adminOnly: false, superAdminOnly: false },
  { href: "/progress", label: "Progress", icon: "progress", adminOnly: true, superAdminOnly: false },
  { href: "/employees", label: "Employees", icon: "employees", adminOnly: true, superAdminOnly: false },
  { href: "/companies", label: "Companies", icon: "companies", adminOnly: true, superAdminOnly: true },
];

export default function Navbar({ user }) {
  const pathname = usePathname();
  const router = useRouter();
  const [loggingOut, setLoggingOut] = useState(false);
  const [unreadCount, setUnreadCount] = useState(0);
  const [mobileOpen, setMobileOpen] = useState(false);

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
    setMobileOpen(false);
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

  const roleLabel = user?.is_super_admin
    ? "Super Admin"
    : user?.is_admin
    ? "Admin"
    : user?.role || "Employee";

  return (
    <>
      <div className={styles.mobileBar}>
        <button
          type="button"
          className={styles.menuBtn}
          onClick={() => setMobileOpen((v) => !v)}
          aria-expanded={mobileOpen}
          aria-label="Toggle navigation menu"
        >
          <NavIcon name="menu" />
        </button>
        <Link href="/" className={styles.mobileBrand}>
          Project &amp; Task Manager
        </Link>
        {!mustChange && (
          <Link
            href="/notifications"
            className={styles.mobileBell}
            aria-label={
              unreadCount > 0
                ? `Notifications (${unreadCount} unread)`
                : "Notifications"
            }
          >
            <NavIcon name="bell" />
            {unreadCount > 0 && (
              <span className={styles.mobileBadge}>
                {unreadCount > 99 ? "99+" : unreadCount}
              </span>
            )}
          </Link>
        )}
      </div>

      {mobileOpen && (
        <div
          className={styles.backdrop}
          aria-hidden="true"
          onClick={() => setMobileOpen(false)}
        />
      )}

      <aside className={`${styles.sidebar} ${mobileOpen ? styles.sidebarOpen : ""}`}>
        <div className={styles.brandBlock}>
          <Link href="/" className={styles.brand}>
            Project &amp; Task Manager
          </Link>
          {user?.company_name && (
            <div className={styles.companyLabel}>{user.company_name}</div>
          )}
        </div>

        <nav className={styles.nav} aria-label="Main navigation">
          <div className={styles.navSectionLabel}>Workspace</div>
          {visibleItems.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className={`${styles.link} ${isActive(item.href) ? styles.active : ""}`}
            >
              <span className={styles.icon}>
                <NavIcon name={item.icon} />
              </span>
              <span>{item.label}</span>
            </Link>
          ))}

          {!mustChange && (
            <Link
              href="/notifications"
              className={`${styles.link} ${isActive("/notifications") ? styles.active : ""}`}
            >
              <span className={styles.icon}>
                <NavIcon name="bell" />
              </span>
              <span className={styles.linkText}>Notifications</span>
              {unreadCount > 0 && (
                <span className={styles.unreadBadge}>
                  {unreadCount > 99 ? "99+" : unreadCount}
                </span>
              )}
            </Link>
          )}
        </nav>

        {user && (
          <div className={styles.footer}>
            <div className={styles.userBox}>
              <div className={styles.userName}>{user.name}</div>
              <div className={styles.userRole}>{roleLabel}</div>
            </div>
            <Link
              href="/change-password"
              className={`${styles.footerLink} ${isActive("/change-password") ? styles.footerLinkActive : ""}`}
            >
              <span className={styles.icon}>
                <NavIcon name="lock" />
              </span>
              <span>Change password</span>
            </Link>
            <button
              type="button"
              className={styles.logoutBtn}
              onClick={handleLogout}
              disabled={loggingOut}
            >
              {loggingOut ? "Signing out..." : "Logout"}
            </button>
          </div>
        )}
      </aside>
    </>
  );
}
