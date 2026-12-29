"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useCurrentUser } from "../../components/AuthShell";
import StateMessage from "../../components/StateMessage";
import { apiRequest, formatDate } from "../../lib/api";
import styles from "./page.module.css";

export default function CompaniesPage() {
  const currentUser = useCurrentUser();
  const isSuperAdmin = Boolean(currentUser?.is_super_admin);

  const [companies, setCompanies] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [name, setName] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState("");

  const [editingId, setEditingId] = useState(null);
  const [editingName, setEditingName] = useState("");
  const [savingId, setSavingId] = useState(null);
  const [editError, setEditError] = useState("");

  const loadCompanies = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await apiRequest("/companies");
      setCompanies(data);
    } catch (err) {
      setError(err.message || "Could not load companies.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (isSuperAdmin) {
      loadCompanies();
    } else {
      setCompanies([]);
      setLoading(false);
    }
  }, [isSuperAdmin, loadCompanies]);

  async function handleCreate(event) {
    event.preventDefault();
    setFormError("");
    if (!name.trim()) {
      setFormError("Company name cannot be blank.");
      return;
    }

    setSubmitting(true);
    try {
      await apiRequest("/companies", {
        method: "POST",
        body: { name: name.trim() },
      });
      setName("");
      await loadCompanies();
    } catch (err) {
      setFormError(err.message || "Could not create company.");
    } finally {
      setSubmitting(false);
    }
  }

  function startEdit(company) {
    setEditingId(company.id);
    setEditingName(company.name);
    setEditError("");
  }

  function cancelEdit() {
    setEditingId(null);
    setEditingName("");
    setEditError("");
  }

  async function saveEdit(companyId) {
    setEditError("");
    if (!editingName.trim()) {
      setEditError("Company name cannot be blank.");
      return;
    }

    setSavingId(companyId);
    try {
      await apiRequest(`/companies/${companyId}`, {
        method: "PATCH",
        body: { name: editingName.trim() },
      });
      cancelEdit();
      await loadCompanies();
    } catch (err) {
      setEditError(err.message || "Could not rename company.");
    } finally {
      setSavingId(null);
    }
  }

  if (!isSuperAdmin) {
    return (
      <section>
        <div className="pageHeader">
          <div>
            <h1 className="pageTitle">Companies</h1>
          </div>
        </div>
        <StateMessage
          kind="error"
          title="Super Admin access required"
          message="Only Super Administrators can manage companies."
        />
        <p style={{ marginTop: "12px" }}>
          <Link href="/" className="btn">
            Back to dashboard
          </Link>
        </p>
      </section>
    );
  }

  return (
    <section>
      <div className="pageHeader">
        <div>
          <h1 className="pageTitle">Companies</h1>
          <p className="pageSubtitle">Create and rename companies to separate team data.</p>
        </div>
      </div>

      <div className={`card ${styles.formCard}`}>
        <h2 className="sectionTitle">Add Company</h2>
        <form onSubmit={handleCreate} noValidate>
          {formError && (
            <p className="formError" role="alert">
              {formError}
            </p>
          )}
          <div className={styles.formRow}>
            <div className="field" style={{ flex: 1 }}>
              <label htmlFor="company-name">Company name</label>
              <input
                id="company-name"
                type="text"
                className="input"
                maxLength={150}
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g. Acme Labs"
              />
            </div>
            <button type="submit" className="btn btnPrimary" disabled={submitting}>
              {submitting ? "Adding..." : "Add company"}
            </button>
          </div>
        </form>
      </div>

      {editError && (
        <p className="formError" role="alert">
          {editError}
        </p>
      )}

      <h2 className="sectionTitle">All Companies</h2>
      {loading ? (
        <StateMessage kind="loading" message="Loading companies..." />
      ) : error ? (
        <StateMessage
          kind="error"
          title="Unable to load companies"
          message={error}
          onRetry={loadCompanies}
        />
      ) : companies.length === 0 ? (
        <StateMessage title="No companies yet" message="Add a company using the form above." />
      ) : (
        <div className="tableWrap">
          <table className="table">
            <thead>
              <tr>
                <th>Company</th>
                <th className={styles.dateCol}>Created</th>
                <th className={styles.actionCol}>Action</th>
              </tr>
            </thead>
            <tbody>
              {companies.map((company) => (
                <tr key={company.id}>
                  <td>
                    {editingId === company.id ? (
                      <input
                        type="text"
                        className="input"
                        maxLength={150}
                        aria-label="Edit company name"
                        value={editingName}
                        onChange={(e) => setEditingName(e.target.value)}
                      />
                    ) : (
                      <span className={styles.companyName}>{company.name}</span>
                    )}
                  </td>
                  <td className={styles.dateCol}>{formatDate(company.created_at)}</td>
                  <td className={styles.actionCol}>
                    {editingId === company.id ? (
                      <div className={styles.btnGroup}>
                        <button
                          type="button"
                          className="btn btnSmall btnPrimary"
                          onClick={() => saveEdit(company.id)}
                          disabled={savingId === company.id}
                        >
                          {savingId === company.id ? "Saving..." : "Save"}
                        </button>
                        <button
                          type="button"
                          className="btn btnSmall"
                          onClick={cancelEdit}
                          disabled={savingId === company.id}
                        >
                          Cancel
                        </button>
                      </div>
                    ) : (
                      <button
                        type="button"
                        className="btn btnSmall"
                        onClick={() => startEdit(company)}
                      >
                        Rename
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
