"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { apiRequest } from "../lib/api";
import { formatStatus } from "../lib/status";
import styles from "./CommandSearch.module.css";

export default function CommandSearch() {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [results, setResults] = useState({ projects: [], tasks: [], issues: [] });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const inputRef = useRef(null);

  useEffect(() => {
    function onKeyDown(e) {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setOpen((prev) => !prev);
      } else if (e.key === "Escape") {
        setOpen(false);
      }
    }
    function onOpenEvent() {
      setOpen(true);
    }
    window.addEventListener("keydown", onKeyDown);
    window.addEventListener("search:open", onOpenEvent);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      window.removeEventListener("search:open", onOpenEvent);
    };
  }, []);

  useEffect(() => {
    if (open) {
      setTimeout(() => inputRef.current?.focus(), 0);
    } else {
      setQuery("");
      setResults({ projects: [], tasks: [], issues: [] });
      setError("");
    }
  }, [open]);

  useEffect(() => {
    if (!open) return undefined;
    const trimmed = query.trim();
    if (!trimmed) {
      setResults({ projects: [], tasks: [], issues: [] });
      setLoading(false);
      return undefined;
    }

    const timer = window.setTimeout(async () => {
      setLoading(true);
      setError("");
      try {
        const data = await apiRequest(`/search?q=${encodeURIComponent(trimmed)}`);
        setResults(data);
      } catch (err) {
        setError(err.message || "Search failed.");
      } finally {
        setLoading(false);
      }
    }, 180);

    return () => window.clearTimeout(timer);
  }, [open, query]);

  function go(href) {
    setOpen(false);
    router.push(href);
  }

  if (!open) return null;

  const hasAny =
    results.projects.length > 0 || results.tasks.length > 0 || results.issues.length > 0;

  return (
    <div
      className={styles.backdrop}
      role="dialog"
      aria-modal="true"
      aria-label="Global search"
      onClick={() => setOpen(false)}
    >
      <div className={styles.dialog} onClick={(e) => e.stopPropagation()}>
        <div className={styles.inputRow}>
          <input
            ref={inputRef}
            type="search"
            className={styles.input}
            placeholder="Search projects, tasks, and issues..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            aria-label="Search query"
          />
          <button type="button" className="btn btnSmall" onClick={() => setOpen(false)}>
            Esc
          </button>
        </div>

        <div className={styles.results}>
          {error && <p className={styles.errorText}>{error}</p>}
          {loading && <p className={styles.hint}>Searching...</p>}
          {!loading && !query.trim() && (
            <p className={styles.hint}>Type a keyword to search across projects, tasks, and issues.</p>
          )}
          {!loading && query.trim() && !hasAny && !error && (
            <p className={styles.hint}>No matching results found.</p>
          )}

          {results.projects.length > 0 && (
            <div className={styles.group}>
              <div className={styles.groupTitle}>Projects</div>
              {results.projects.map((p) => (
                <button
                  key={`p-${p.id}`}
                  type="button"
                  className={styles.resultBtn}
                  onClick={() => go(`/projects/${p.id}`)}
                >
                  <span className={styles.resultTitle}>{p.name}</span>
                  {p.is_archived && <span className={styles.resultMeta}>Archived</span>}
                </button>
              ))}
            </div>
          )}

          {results.tasks.length > 0 && (
            <div className={styles.group}>
              <div className={styles.groupTitle}>Tasks</div>
              {results.tasks.map((t) => (
                <button
                  key={`t-${t.id}`}
                  type="button"
                  className={styles.resultBtn}
                  onClick={() => go(`/projects/${t.project_id}/board`)}
                >
                  <span className={styles.resultTitle}>{t.title}</span>
                  <span className={styles.resultMeta}>
                    {t.project_name} &middot; {formatStatus(t.status)}
                  </span>
                </button>
              ))}
            </div>
          )}

          {results.issues.length > 0 && (
            <div className={styles.group}>
              <div className={styles.groupTitle}>Issues</div>
              {results.issues.map((i) => (
                <button
                  key={`i-${i.id}`}
                  type="button"
                  className={styles.resultBtn}
                  onClick={() => go(`/projects/${i.project_id}/issues`)}
                >
                  <span className={styles.resultTitle}>{i.title}</span>
                  <span className={styles.resultMeta}>
                    {i.project_name} &middot; {i.severity} &middot; {i.status}
                  </span>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
