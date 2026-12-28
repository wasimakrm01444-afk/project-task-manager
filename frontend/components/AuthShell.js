"use client";

import { useCallback, useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { apiRequest } from "../lib/api";
import Navbar from "./Navbar";
import StateMessage from "./StateMessage";

export default function AuthShell({ children }) {
  const pathname = usePathname();
  const router = useRouter();
  const isLoginPage = pathname === "/login";

  const [user, setUser] = useState(null);
  const [checking, setChecking] = useState(!isLoginPage);
  const [error, setError] = useState("");

  const checkSession = useCallback(async () => {
    setChecking(true);
    setError("");
    try {
      const me = await apiRequest("/auth/me", { redirectOn401: false });
      setUser(me);
    } catch (err) {
      if (err.status === 401) {
        setUser(null);
        router.replace("/login");
      } else {
        setError(err.message || "Could not verify your session.");
      }
    } finally {
      setChecking(false);
    }
  }, [router]);

  useEffect(() => {
    if (isLoginPage) {
      setChecking(false);
      setError("");
      return;
    }
    checkSession();
  }, [isLoginPage, checkSession]);

  if (isLoginPage) {
    return <main className="pageContainer">{children}</main>;
  }

  if (checking) {
    return (
      <main className="pageContainer">
        <StateMessage kind="loading" message="Checking session..." />
      </main>
    );
  }

  if (error) {
    return (
      <main className="pageContainer">
        <StateMessage
          kind="error"
          title="Unable to verify session"
          message={error}
          onRetry={checkSession}
        />
      </main>
    );
  }

  if (!user) {
    return (
      <main className="pageContainer">
        <StateMessage kind="loading" message="Redirecting to sign in..." />
      </main>
    );
  }

  return (
    <>
      <Navbar user={user} />
      <main className="pageContainer">{children}</main>
    </>
  );
}
