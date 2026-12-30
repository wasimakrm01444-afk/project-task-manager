"use client";

import { useCallback, useEffect, useState } from "react";
import { apiRequest } from "../lib/api";
import styles from "./ProjectAttachments.module.css";

function formatBytes(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function formatDateTimeIst(value) {
  if (!value) return "-";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString("en-IN", {
    timeZone: "Asia/Kolkata",
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function ProjectAttachments({
  projectId,
  tasks,
  currentUser,
  isAdmin,
  isMember,
  isArchived,
}) {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [uploadError, setUploadError] = useState("");
  const [selectedFile, setSelectedFile] = useState(null);
  const [selectedTaskId, setSelectedTaskId] = useState("");
  const [uploading, setUploading] = useState(false);
  const [deletingId, setDeletingId] = useState(null);
  const [previewItem, setPreviewItem] = useState(null);

  const canUpload = !isArchived && (isAdmin || isMember);
  const canDownload = isAdmin || isMember;

  const loadAttachments = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await apiRequest(`/projects/${projectId}/attachments`);
      setItems(data);
    } catch (err) {
      setError(err.message || "Could not load attachments.");
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  useEffect(() => {
    loadAttachments();
  }, [loadAttachments]);

  async function handleUpload(event) {
    event.preventDefault();
    setUploadError("");
    if (!selectedFile) {
      setUploadError("Choose a PNG, JPEG, GIF, WEBP image or PDF file.");
      return;
    }
    if (selectedFile.size > 10 * 1024 * 1024) {
      setUploadError("File exceeds the 10 MB upload limit.");
      return;
    }

    const formData = new FormData();
    formData.append("file", selectedFile);
    if (selectedTaskId) {
      formData.append("task_id", selectedTaskId);
    }

    setUploading(true);
    try {
      await apiRequest(`/projects/${projectId}/attachments`, {
        method: "POST",
        body: formData,
      });
      setSelectedFile(null);
      setSelectedTaskId("");
      const input = document.getElementById(`attachment-file-${projectId}`);
      if (input) input.value = "";
      await loadAttachments();
    } catch (err) {
      setUploadError(err.message || "Upload failed.");
    } finally {
      setUploading(false);
    }
  }

  async function handleDelete(item) {
    if (!window.confirm(`Delete attachment "${item.original_filename}"?`)) return;
    setError("");
    setDeletingId(item.id);
    try {
      await apiRequest(`/attachments/${item.id}`, { method: "DELETE" });
      if (previewItem?.id === item.id) setPreviewItem(null);
      await loadAttachments();
    } catch (err) {
      setError(err.message || "Could not delete attachment.");
    } finally {
      setDeletingId(null);
    }
  }

  return (
    <div className={`card ${styles.card}`}>
      <h2 className="sectionTitle">Attachments ({items.length})</h2>

      {canUpload && (
        <form onSubmit={handleUpload} className={styles.uploadForm} noValidate>
          {uploadError && (
            <p className="formError" role="alert">
              {uploadError}
            </p>
          )}
          <div className={styles.uploadRow}>
            <div className={styles.field}>
              <label htmlFor={`attachment-file-${projectId}`}>File (PNG, JPEG, GIF, WEBP, PDF &mdash; max 10 MB)</label>
              <input
                id={`attachment-file-${projectId}`}
                type="file"
                accept=".png,.jpg,.jpeg,.gif,.webp,.pdf,image/png,image/jpeg,image/gif,image/webp,application/pdf"
                onChange={(e) => setSelectedFile(e.target.files?.[0] || null)}
              />
            </div>
            <div className={styles.field}>
              <label htmlFor={`attachment-task-${projectId}`}>Link to task (optional)</label>
              <select
                id={`attachment-task-${projectId}`}
                className="select"
                value={selectedTaskId}
                onChange={(e) => setSelectedTaskId(e.target.value)}
              >
                <option value="">Project level</option>
                {tasks.map((t) => (
                  <option key={t.id} value={String(t.id)}>
                    {t.title}
                  </option>
                ))}
              </select>
            </div>
            <button type="submit" className="btn btnPrimary btnSmall" disabled={uploading}>
              {uploading ? "Uploading..." : "Upload"}
            </button>
          </div>
        </form>
      )}

      {!isAdmin && !isMember && !isArchived && (
        <p className={styles.muted}>Only project members and admins can upload or download files.</p>
      )}

      {error && (
        <p className="formError" role="alert">
          {error}
        </p>
      )}

      {loading ? (
        <p className={styles.muted}>Loading attachments...</p>
      ) : items.length === 0 ? (
        <p className={styles.muted}>No attachments uploaded yet.</p>
      ) : (
        <div className={styles.grid}>
          {items.map((item) => {
            const canDelete = !isArchived && (isAdmin || item.uploaded_by === currentUser?.id);
            const downloadUrl = `/api/attachments/${item.id}/download`;
            const inlineUrl = `/api/attachments/${item.id}/download?inline=true`;
            return (
              <div key={item.id} className={styles.item}>
                <div className={styles.thumbWrap}>
                  {item.is_image && canDownload ? (
                    <button
                      type="button"
                      className={styles.thumbBtn}
                      onClick={() => setPreviewItem(item)}
                      title="Preview image"
                    >
                      <img src={inlineUrl} alt={item.original_filename} className={styles.thumb} />
                    </button>
                  ) : (
                    <div className={styles.pdfBadge}>
                      {item.is_image ? "IMG" : "PDF"}
                    </div>
                  )}
                </div>
                <div className={styles.info}>
                  <div className={styles.filename}>{item.original_filename}</div>
                  <div className={styles.meta}>
                    <span>{item.content_type}</span>
                    <span>&middot;</span>
                    <span>{formatBytes(item.size_bytes)}</span>
                    {item.task_title && (
                      <>
                        <span>&middot;</span>
                        <span>Task: {item.task_title}</span>
                      </>
                    )}
                  </div>
                  <div className={styles.meta}>
                    <span>Uploaded by {item.uploader_name || "Unknown"}</span>
                    <span>&middot;</span>
                    <span>{formatDateTimeIst(item.created_at)}</span>
                  </div>
                  <div className={styles.actions}>
                    {canDownload && (
                      <a href={downloadUrl} className="btn btnSmall">
                        Download
                      </a>
                    )}
                    {item.is_image && canDownload && (
                      <button
                        type="button"
                        className="btn btnSmall"
                        onClick={() => setPreviewItem(item)}
                      >
                        Preview
                      </button>
                    )}
                    {canDelete && (
                      <button
                        type="button"
                        className="btn btnSmall btnDanger"
                        disabled={deletingId === item.id}
                        onClick={() => handleDelete(item)}
                      >
                        {deletingId === item.id ? "Deleting..." : "Delete"}
                      </button>
                    )}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {previewItem && (
        <div
          className={styles.modalBackdrop}
          role="dialog"
          aria-modal="true"
          aria-label={`Preview ${previewItem.original_filename}`}
          onClick={() => setPreviewItem(null)}
        >
          <div className={styles.modal} onClick={(e) => e.stopPropagation()}>
            <div className={styles.modalHeader}>
              <strong>{previewItem.original_filename}</strong>
              <button type="button" className="btn btnSmall" onClick={() => setPreviewItem(null)}>
                Close
              </button>
            </div>
            <img
              src={`/api/attachments/${previewItem.id}/download?inline=true`}
              alt={previewItem.original_filename}
              className={styles.modalImg}
            />
          </div>
        </div>
      )}
    </div>
  );
}
