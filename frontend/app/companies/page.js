"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useCurrentUser } from "../../components/AuthShell";
import StateMessage from "../../components/StateMessage";
import { apiRequest, formatDate } from "../../lib/api";
import { getReadableTextColor, isValidHexColor } from "../../lib/color";
import styles from "./page.module.css";

export default function CompaniesPage() {
  const currentUser = useCurrentUser();
  const isAdmin = Boolean(currentUser?.is_admin);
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

  const [brandColorDraft, setBrandColorDraft] = useState({});
  const [logoBusyId, setLogoBusyId] = useState(null);
  const [brandMessage, setBrandMessage] = useState("");
  const [logoCacheBust, setLogoCacheBust] = useState(0);

  const loadCompanies = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await apiRequest("/companies");
      setCompanies(data);
      const drafts = {};
      data.forEach((c) => {
        drafts[c.id] = c.brand_color || "#2a0f5e";
      });
      setBrandColorDraft(drafts);
    } catch (err) {
      setError(err.message || "Could not load companies.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (isAdmin) {
      loadCompanies();
    } else {
      setCompanies([]);
      setLoading(false);
    }
  }, [isAdmin, loadCompanies]);

  function notifyBrandingRefresh() {
    setLogoCacheBust((v) => v + 1);
    window.dispatchEvent(new CustomEvent("auth:refresh"));
    window.dispatchEvent(new CustomEvent("branding:refresh"));
  }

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
      setEditingId(null);
      setEditingName("");
      await loadCompanies();
    } catch (err) {
      setEditError(err.message || "Could not rename company.");
    } finally {
      setSavingId(null);
    }
  }

  async function saveBrandColor(companyId, colorValue) {
    setEditError("");
    setBrandMessage("");
    if (colorValue !== null && !isValidHexColor(colorValue)) {
      setEditError("Brand color must be a valid hex code like #1d4ed8.");
      return;
    }
    setSavingId(companyId);
    try {
      await apiRequest(`/companies/${companyId}/branding`, {
        method: "PATCH",
        body: { brand_color: colorValue },
      });
      setBrandMessage("Branding updated.");
      await loadCompanies();
      notifyBrandingRefresh();
    } catch (err) {
      setEditError(err.message || "Could not update brand color.");
    } finally {
      setSavingId(null);
    }
  }

  async function handleLogoUpload(companyId, file) {
    if (!file) return;
    setEditError("");
    setBrandMessage("");
    if (file.size > 2 * 1024 * 1024) {
      setEditError("Logo exceeds the 2 MB upload limit.");
      return;
    }
    const fd = new FormData();
    fd.append("file", file);
    setLogoBusyId(companyId);
    try {
      await apiRequest(`/companies/${companyId}/logo`, {
        method: "POST",
        body: fd,
      });
      setBrandMessage("Logo uploaded.");
      await loadCompanies();
      notifyBrandingRefresh();
    } catch (err) {
      setEditError(err.message || "Could not upload logo.");
    } finally {
      setLogoBusyId(null);
    }
  }

  async function handleLogoDelete(companyId) {
    setEditError("");
    setBrandMessage("");
    setLogoBusyId(companyId);
    try {
      await apiRequest(`/companies/${companyId}/logo`, { method: "DELETE" });
      setBrandMessage("Logo removed.");
      await loadCompanies();
      notifyBrandingRefresh();
    } catch (err) {
      setEditError(err.message || "Could not remove logo.");
    } finally {
      setLogoBusyId(null);
    }
  }

  if (!isAdmin) {
    return (
      <section>
        <div className="pageHeader">
          <div>
            <h1 className="pageTitle">Company Branding</h1>
          </div>
        </div>
        <StateMessage
          kind="error"
          title="Admin access required"
          message="Only administrators can manage company branding."
          actionLabel="Back to dashboard"
          actionHref="/"
        />
      </section>
    );
  }

  return (
    <section>
      <div className="pageHeader">
        <div>
          <h1 className="pageTitle">{isSuperAdmin ? "Companies & Branding" : "Company Branding"}</h1>
          <p className="pageSubtitle">
            {isSuperAdmin
              ? "Manage companies, brand colors, and logos."
              : "Configure your company's sidebar logo and brand color (PNG, JPEG, WEBP up to 2 MB)."}
          </p>
        </div>
      </div>

      {isSuperAdmin && (
        <div className={`card ${styles.formCard}`}>
          <h2 className="sectionTitle">Add Company</h2>
          <form onSubmit={handleCreate} noValidate>
            {formError && (
              <p className="formError" role="alert">
                {formError}
              </p>
            )}
            <div className={styles.formRow}>
              <div className="field" style={{ flex: 1, marginBottom: 0 }}>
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
      )}

      {editError && (
        <p className="formError" role="alert">
          {editError}
        </p>
      )}
      {brandMessage && (
        <p className={styles.successBanner} role="status">
          {brandMessage}
        </p>
      )}

      <h2 className="sectionTitle">{isSuperAdmin ? "All Companies" : "Your Company"}</h2>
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
        <div className={styles.brandList}>
          {companies.map((company) => {
            const draftColor = brandColorDraft[company.id] || "#2a0f5e";
            const previewBg = isValidHexColor(draftColor) ? draftColor : "#2a0f5e";
            const previewFg = getReadableTextColor(previewBg);
            return (
              <div key={company.id} className="card">
                <div className={styles.companyHeader}>
                  <div className={styles.companyTitleRow}>
                    <div
                      className={styles.brandPreview}
                      style={{ backgroundColor: previewBg, color: previewFg }}
                    >
                      {company.has_logo && (
                        <img
                          src={`/api/companies/${company.id}/logo?v=${logoCacheBust}`}
                          alt={`${company.name} logo`}
                          className={styles.previewLogo}
                        />
                      )}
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
                    </div>
                    <span className={styles.dateMeta}>Created {formatDate(company.created_at)}</span>
                  </div>

                  {isSuperAdmin && (
                    <div className={styles.btnGroup}>
                      {editingId === company.id ? (
                        <>
                          <button
                            type="button"
                            className="btn btnSmall btnPrimary"
                            onClick={() => saveEdit(company.id)}
                            disabled={savingId === company.id}
                          >
                            Save
                          </button>
                          <button
                            type="button"
                            className="btn btnSmall"
                            onClick={() => {
                              setEditingId(null);
                              setEditingName("");
                            }}
                          >
                            Cancel
                          </button>
                        </>
                      ) : (
                        <button
                          type="button"
                          className="btn btnSmall"
                          onClick={() => {
                            setEditingId(company.id);
                            setEditingName(company.name);
                          }}
                        >
                          Rename
                        </button>
                      )}
                    </div>
                  )}
                </div>

                <div className={styles.brandingControls}>
                  <div className={styles.controlGroup}>
                    <label htmlFor={`brand-color-${company.id}`}>Brand color</label>
                    <div className={styles.colorRow}>
                      <input
                        id={`brand-color-${company.id}`}
                        type="color"
                        className={styles.colorPicker}
                        value={isValidHexColor(draftColor) ? draftColor : "#2a0f5e"}
                        onChange={(e) =>
                          setBrandColorDraft((prev) => ({
                            ...prev,
                            [company.id]: e.target.value,
                          }))
                        }
                      />
                      <input
                        type="text"
                        aria-label={`Hex color for ${company.name}`}
                        className={`input ${styles.hexInput}`}
                        value={draftColor}
                        maxLength={7}
                        onChange={(e) =>
                          setBrandColorDraft((prev) => ({
                            ...prev,
                            [company.id]: e.target.value,
                          }))
                        }
                      />
                      <button
                        type="button"
                        className="btn btnSmall btnPrimary"
                        disabled={savingId === company.id}
                        onClick={() => saveBrandColor(company.id, draftColor)}
                      >
                        Save color
                      </button>
                      <button
                        type="button"
                        className="btn btnSmall"
                        disabled={savingId === company.id || !company.brand_color}
                        onClick={() => saveBrandColor(company.id, null)}
                      >
                        Reset
                      </button>
                    </div>
                  </div>

                  <div className={styles.controlGroup}>
                    <label htmlFor={`logo-upload-${company.id}`}>
                      Logo (PNG, JPEG, WEBP &mdash; max 2 MB)
                    </label>
                    <div className={styles.colorRow}>
                      <input
                        id={`logo-upload-${company.id}`}
                        type="file"
                        accept=".png,.jpg,.jpeg,.webp,image/png,image/jpeg,image/webp"
                        disabled={logoBusyId === company.id}
                        onChange={(e) => handleLogoUpload(company.id, e.target.files?.[0])}
                      />
                      {company.has_logo && (
                        <button
                          type="button"
                          className="btn btnSmall btnDanger"
                          disabled={logoBusyId === company.id}
                          onClick={() => handleLogoDelete(company.id)}
                        >
                          Remove logo
                        </button>
                      )}
                    </div>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
