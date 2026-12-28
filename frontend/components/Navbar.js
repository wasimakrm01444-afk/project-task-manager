"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState } from "react";
import { apiRequest } from "../lib/api";
import styles from "./Navbar.module.css";

const NAV_ITEMS = [
  { href: "/", label: "Dashboard" },
  { href: "/projects", label: "Projects" },
  { href: "/progress", label: "Progress" },
  { href: "/employees", label: "Employees" },
];

export default function Navbar({ user }) {
  const pathname = usePathname();
  const router = useRouter();
  const [loggingOut, setLoggingOut] = useState(false);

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
            {NAV_ITEMS.map((item) => (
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
            <span className={styles.userName}>{user.name}</span>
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
