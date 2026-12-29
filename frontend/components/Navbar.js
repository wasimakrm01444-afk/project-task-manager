"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState } from "react";
import { apiRequest } from "../lib/api";
import styles from "./Navbar.module.css";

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

  const mustChange = Boolean(user?.must_change_password);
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
