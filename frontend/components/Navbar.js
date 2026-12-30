"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { apiRequest } from "../lib/api";
import { getReadableTextColor, isValidHexColor } from "../lib/color";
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
  if (name === "workload") {
    return (
      <svg {...common}>
        <rect x="3" y="4" width="5" height="16" rx="1" />
        <rect x="10" y="4" width="5" height="11" rx="1" />
        <rect x="17" y="4" width="4" height="14" rx="1" />
      </svg>
    );
  }
  if (name === "calendar") {
    return (
      <svg {...common}>
        <rect x="3" y="5" width="18" height="16" rx="2" />
        <path d="M16 3v4" />
        <path d="M8 3v4" />
        <path d="M3 10h18" />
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
  { href: "/calendar", label: "Calendar", icon: "calendar", adminOnly: false, superAdminOnly: false },
  { href: "/workload", label: "Workload", icon: "workload", adminOnly: true, superAdminOnly: false },
  { href: "/progress", label: "Progress", icon: "progress", adminOnly: true, superAdminOnly: false },
  { href: "/employees", label: "Employees", icon: "employees", adminOnly: true, superAdminOnly: false },
  { href: "/companies", label: "Companies", icon: "companies", adminOnly: true, superAdminOnly: false },
];

export default function Navbar({ user }) {
  const pathname = usePathname();
  const router = useRouter();
  const [loggingOut, setLoggingOut] = useState(false);
  const [unreadCount, setUnreadCount] = useState(0);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [theme, setTheme] = useState("light");
  const [logoVersion, setLogoVersion] = useState(0);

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
    if (typeof window !== "undefined") {
      const saved = window.localStorage.getItem("ptm-theme");
      const next = saved === "dark" ? "dark" : "light";
      setTheme(next);
      document.documentElement.dataset.theme = next;
    }
  }, []);

  useEffect(() => {
    const handleBrandRefresh = () => setLogoVersion((v) => v + 1);
    window.addEventListener("branding:refresh", handleBrandRefresh);
    return () => window.removeEventListener("branding:refresh", handleBrandRefresh);
  }, []);

  function toggleTheme() {
    const next = theme === "dark" ? "light" : "dark";
    setTheme(next);
    if (typeof window !== "undefined") {
      window.localStorage.setItem("ptm-theme", next);
      document.documentElement.dataset.theme = next;
    }
  }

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

  const brandBg = isValidHexColor(user?.company_brand_color)
    ? user.company_brand_color
    : null;
  const brandFg = brandBg ? getReadableTextColor(brandBg) : null;
  const brandHeaderStyle = brandBg
    ? { backgroundColor: brandBg, color: brandFg, borderBottomColor: "rgba(0,0,0,0.12)" }
    : undefined;
  const activeStyle = brandBg
    ? { backgroundColor: brandBg, color: brandFg, borderLeftColor: brandFg }
    : undefined;

  return (
    <>
      <div className={styles.mobileBar} style={brandHeaderStyle}>
        <button
          type="button"
          className={styles.menuBtn}
          style={brandFg ? { color: brandFg, borderColor: brandFg } : undefined}
          onClick={() => setMobileOpen((v) => !v)}
          aria-expanded={mobileOpen}
          aria-label="Toggle navigation menu"
        >
          <NavIcon name="menu" />
        </button>
        <Link
          href="/"
          className={styles.mobileBrand}
          style={brandFg ? { color: brandFg } : undefined}
        >
          {user?.company_name || "Project & Task Manager"}
        </Link>
        {!mustChange && (
          <Link
            href="/notifications"
            className={styles.mobileBell}
            style={brandFg ? { color: brandFg } : undefined}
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
        <div className={styles.brandBlock} style={brandHeaderStyle}>
          {user?.company_has_logo && (
            <img
              src={`/api/companies/${user.company_id}/logo?v=${logoVersion}`}
              alt={`${user.company_name || "Company"} logo`}
              className={styles.brandLogo}
            />
          )}
          <div className={styles.brandTextWrap}>
            <Link
              href="/"
              className={styles.brand}
              style={brandFg ? { color: brandFg } : undefined}
            >
              Project &amp; Task Manager
            </Link>
            {user?.company_name && (
              <div
                className={styles.companyLabel}
                style={brandFg ? { color: brandFg, opacity: 0.85 } : undefined}
              >
                {user.company_name}
              </div>
            )}
          </div>
        </div>

        <nav className={styles.nav} aria-label="Main navigation">
          {!mustChange && (
            <button
              type="button"
              className={styles.searchBtn}
              onClick={() => window.dispatchEvent(new CustomEvent("search:open"))}
            >
              <span>Search...</span>
              <kbd className={styles.kbd}>Ctrl K</kbd>
            </button>
          )}
          <div className={styles.navSectionLabel}>Workspace</div>
          {visibleItems.map((item) => {
            const active = isActive(item.href);
            const label = item.href === "/companies" && !user?.is_super_admin ? "Branding" : item.label;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`${styles.link} ${active ? styles.active : ""}`}
                style={active ? activeStyle : undefined}
              >
                <span className={styles.icon}>
                  <NavIcon name={item.icon} />
                </span>
                <span>{label}</span>
              </Link>
            );
          })}

          {!mustChange && (
            <Link
              href="/notifications"
              className={`${styles.link} ${isActive("/notifications") ? styles.active : ""}`}
              style={isActive("/notifications") ? activeStyle : undefined}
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
            <button
              type="button"
              className={styles.themeBtn}
              onClick={toggleTheme}
              aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
            >
              {theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
            </button>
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
