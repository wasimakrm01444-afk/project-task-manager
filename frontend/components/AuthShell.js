"use client";

import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { apiRequest } from "../lib/api";
import CommandSearch from "./CommandSearch";
import Navbar from "./Navbar";
import StateMessage from "./StateMessage";

const AuthContext = createContext(null);

export function useCurrentUser() {
  return useContext(AuthContext);
}

export default function AuthShell({ children }) {
  const pathname = usePathname();
  const router = useRouter();
  const isLoginPage = pathname === "/login";

  const [user, setUser] = useState(null);
  const [checking, setChecking] = useState(!isLoginPage);
  const [error, setError] = useState("");
  const userRef = useRef(null);

  useEffect(() => {
    userRef.current = user;
  }, [user]);

  const checkSession = useCallback(
    async ({ showLoading = false } = {}) => {
      if (showLoading) {
        setChecking(true);
      }
      setError("");
      try {
        const me = await apiRequest("/auth/me", { redirectOn401: false });
        setUser((prev) => {
          if (
            prev &&
            prev.id === me.id &&
            prev.company_id === me.company_id &&
            prev.company_brand_color === me.company_brand_color &&
            prev.company_has_logo === me.company_has_logo &&
            prev.is_admin === me.is_admin &&
            prev.is_super_admin === me.is_super_admin &&
            prev.must_change_password === me.must_change_password &&
            prev.name === me.name
          ) {
            return prev;
          }
          return me;
        });
      } catch (err) {
        if (err.status === 401) {
          setUser(null);
          router.replace("/login");
        } else if (!userRef.current) {
          setError(err.message || "Could not verify your session.");
        }
      } finally {
        setChecking(false);
      }
    },
    [router]
  );

  // Re-check /api/auth/me on initial load and every page change.
  useEffect(() => {
    if (isLoginPage) {
      setUser(null);
      setChecking(false);
      setError("");
      return;
    }
    checkSession({ showLoading: !userRef.current });
  }, [isLoginPage, pathname, checkSession]);

  // Re-check when the tab regains focus, becomes visible again, or any API returns 403.
  useEffect(() => {
    if (isLoginPage) {
      return undefined;
    }

    function handleFocus() {
      checkSession({ showLoading: false });
    }

    function handleVisibility() {
      if (document.visibilityState === "visible") {
        checkSession({ showLoading: false });
      }
    }

    function handleAuthRefresh() {
      checkSession({ showLoading: false });
    }

    window.addEventListener("focus", handleFocus);
    document.addEventListener("visibilitychange", handleVisibility);
    window.addEventListener("auth:refresh", handleAuthRefresh);

    return () => {
      window.removeEventListener("focus", handleFocus);
      document.removeEventListener("visibilitychange", handleVisibility);
      window.removeEventListener("auth:refresh", handleAuthRefresh);
    };
  }, [isLoginPage, checkSession]);

  // Force users whose password was reset onto /change-password until updated.
  useEffect(() => {
    if (
      !isLoginPage &&
      user?.must_change_password &&
      pathname !== "/change-password"
    ) {
      router.replace("/change-password");
    }
  }, [isLoginPage, user, pathname, router]);

  if (isLoginPage) {
    return <main className="authContainer">{children}</main>;
  }

  if (checking) {
    return (
      <main className="authContainer">
        <div style={{ width: "100%", maxWidth: 420 }}>
          <StateMessage kind="loading" message="Checking session..." />
        </div>
      </main>
    );
  }

  if (error) {
    return (
      <main className="authContainer">
        <div style={{ width: "100%", maxWidth: 460 }}>
          <StateMessage
            kind="error"
            title="Unable to verify session"
            message={error}
            onRetry={() => checkSession({ showLoading: true })}
          />
        </div>
      </main>
    );
  }

  if (!user) {
    return (
      <main className="authContainer">
        <div style={{ width: "100%", maxWidth: 420 }}>
          <StateMessage kind="loading" message="Redirecting to sign in..." />
        </div>
      </main>
    );
  }

  if (user.must_change_password && pathname !== "/change-password") {
    return (
      <main className="authContainer">
        <div style={{ width: "100%", maxWidth: 420 }}>
          <StateMessage kind="loading" message="Redirecting to change password..." />
        </div>
      </main>
    );
  }

  return (
    <AuthContext.Provider value={user}>
      <div className="appShell">
        <Navbar user={user} />
        <CommandSearch />
        <div className="appContent">
          <main className="pageContainer">{children}</main>
        </div>
      </div>
    </AuthContext.Provider>
  );
}
