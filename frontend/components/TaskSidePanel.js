"use client";

import { useCallback, useEffect, useState } from "react";
import Badge from "./Badge";
import { apiRequest, formatDate } from "../lib/api";
import {
  PRIORITY_OPTIONS,
  STATUS_OPTIONS,
  formatStatus,
  priorityTone,
} from "../lib/status";
import styles from "./TaskSidePanel.module.css";

function formatBytes(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export default function TaskSidePanel({
  task,
  employees,
  currentUser,
  isAdmin,
  isArchived = false,
  onClose,
  onTaskUpdated,
}) {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [status, setStatus] = useState("Todo");
  const [priority, setPriority] = useState("Medium");
  const [assignedTo, setAssignedTo] = useState("");
  const [dueDate, setDueDate] = useState("");
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState("");
  const [saveSuccess, setSaveSuccess] = useState("");

  const [files, setFiles] = useState([]);
  const [members, setMembers] = useState([]);
  const [fileError, setFileError] = useState("");
  const [uploading, setUploading] = useState(false);

  const canEditAll = !isArchived && isAdmin;
  const canEditStatus =
    !isArchived && (isAdmin || (task && task.assigned_to === currentUser?.id));
  const isMember = members.some((m) => m.employee_id === currentUser?.id);
  const canUpload = !isArchived && (isAdmin || isMember);
  const canDownload = isAdmin || isMember;

  useEffect(() => {
    if (!task) return;
    setTitle(task.title || "");
    setDescription(task.description || "");
    setStatus(task.status || "Todo");
    setPriority(task.priority || "Medium");
    setAssignedTo(task.assigned_to === null ? "" : String(task.assigned_to));
    setDueDate(task.due_date || "");
    setSaveError("");
    setSaveSuccess("");
    setFileError("");
  }, [task]);

  const loadFilesAndMembers = useCallback(async () => {
    if (!task) return;
    try {
      const [attData, memData] = await Promise.all([
        apiRequest(`/projects/${task.project_id}/attachments?task_id=${task.id}`),
        apiRequest(`/projects/${task.project_id}/members`),
      ]);
      setFiles(attData);
      setMembers(memData);
    } catch (err) {
      setFileError(err.message || "Could not load task files.");
    }
  }, [task]);

  useEffect(() => {
    loadFilesAndMembers();
  }, [loadFilesAndMembers]);

  useEffect(() => {
    if (!task) return undefined;
    function onKey(e) {
      if (e.key === "Escape") onClose();
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [task, onClose]);

  if (!task) return null;

  async function handleSave(event) {
    event.preventDefault();
    setSaveError("");
    setSaveSuccess("");

    const body = canEditAll
      ? {
          title: title.trim(),
          description: description.trim(),
          status,
          priority,
          assigned_to: assignedTo ? Number(assignedTo) : null,
          due_date: dueDate || null,
        }
      : { status };

    if (canEditAll && !body.title) {
      setSaveError("Title cannot be blank.");
      return;
    }

    setSaving(true);
    try {
      const updated = await apiRequest(`/tasks/${task.id}`, {
        method: "PATCH",
        body,
      });
      setSaveSuccess("Saved.");
      window.dispatchEvent(new CustomEvent("notifications:refresh"));
      if (onTaskUpdated) onTaskUpdated(updated);
    } catch (err) {
      setSaveError(err.message || "Could not save task.");
    } finally {
      setSaving(false);
    }
  }

  async function handleFileUpload(file) {
    if (!file) return;
    setFileError("");
    if (file.size > 10 * 1024 * 1024) {
      setFileError("File exceeds the 10 MB limit.");
      return;
    }
    const fd = new FormData();
    fd.append("file", file);
    fd.append("task_id", String(task.id));
    setUploading(true);
    try {
      await apiRequest(`/projects/${task.project_id}/attachments`, {
        method: "POST",
        body: fd,
      });
      await loadFilesAndMembers();
    } catch (err) {
      setFileError(err.message || "Upload failed.");
    } finally {
      setUploading(false);
    }
  }

  async function handleDeleteFile(att) {
    if (!window.confirm(`Delete "${att.original_filename}"?`)) return;
    setFileError("");
    try {
      await apiRequest(`/attachments/${att.id}`, { method: "DELETE" });
      await loadFilesAndMembers();
    } catch (err) {
      setFileError(err.message || "Could not delete file.");
    }
  }

  return (
    <div
      className={styles.backdrop}
      role="dialog"
      aria-modal="true"
      aria-label={`Task details: ${task.title}`}
      onClick={onClose}
    >
      <div className={styles.panel} onClick={(e) => e.stopPropagation()}>
        <div className={styles.header}>
          <div>
            <h2 className={styles.title}>Task Details</h2>
            <div className={styles.badges}>
              <Badge label={task.priority} tone={priorityTone(task.priority)} />
              {task.is_overdue && <Badge label="Overdue" tone="red" />}
              {isArchived && <Badge label="Archived" tone="neutral" />}
            </div>
          </div>
          <button type="button" className="btn btnSmall" onClick={onClose}>
            Close
          </button>
        </div>

        <div className={styles.body}>
          <form onSubmit={handleSave} noValidate>
            {saveError && (
              <p className="formError" role="alert">
                {saveError}
              </p>
            )}
            {saveSuccess && <p className={styles.success}>{saveSuccess}</p>}

            <div className="field">
              <label htmlFor="panel-task-title">Title</label>
              <input
                id="panel-task-title"
                className="input"
                type="text"
                maxLength={200}
                value={title}
                disabled={!canEditAll}
                onChange={(e) => setTitle(e.target.value)}
              />
            </div>

            <div className="field">
              <label htmlFor="panel-task-desc">Description</label>
              <textarea
                id="panel-task-desc"
                className="textarea"
                value={description}
                disabled={!canEditAll}
                onChange={(e) => setDescription(e.target.value)}
              />
            </div>

            <div className={styles.row2}>
              <div className="field">
                <label htmlFor="panel-task-status">Status</label>
                <select
                  id="panel-task-status"
                  className="select"
                  value={status}
                  disabled={!canEditStatus}
                  onChange={(e) => setStatus(e.target.value)}
                >
                  {STATUS_OPTIONS.map((opt) => (
                    <option key={opt} value={opt}>
                      {formatStatus(opt)}
                    </option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label htmlFor="panel-task-priority">Priority</label>
                <select
                  id="panel-task-priority"
                  className="select"
                  value={priority}
                  disabled={!canEditAll}
                  onChange={(e) => setPriority(e.target.value)}
                >
                  {PRIORITY_OPTIONS.map((opt) => (
                    <option key={opt} value={opt}>
                      {opt}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className={styles.row2}>
              <div className="field">
                <label htmlFor="panel-task-assignee">Assignee</label>
                <select
                  id="panel-task-assignee"
                  className="select"
                  value={assignedTo}
                  disabled={!canEditAll}
                  onChange={(e) => setAssignedTo(e.target.value)}
                >
                  <option value="">Unassigned</option>
                  {employees.map((emp) => (
                    <option key={emp.id} value={String(emp.id)}>
                      {emp.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label htmlFor="panel-task-due">Due date</label>
                <input
                  id="panel-task-due"
                  type="date"
                  className="input"
                  value={dueDate}
                  disabled={!canEditAll}
                  onChange={(e) => setDueDate(e.target.value)}
                />
              </div>
            </div>

            <div className={styles.timestamps}>
              <span>Created: {formatDate(task.created_at)}</span>
              <span>Updated: {formatDate(task.updated_at)}</span>
              {task.completed_at && <span>Completed: {formatDate(task.completed_at)}</span>}
            </div>

            {(canEditAll || canEditStatus) && (
              <div className="formActions" style={{ marginTop: 12 }}>
                <button type="submit" className="btn btnPrimary btnSmall" disabled={saving}>
                  {saving ? "Saving..." : "Save changes"}
                </button>
              </div>
            )}
          </form>

          <div className={styles.filesSection}>
            <h3 className="sectionTitle">Task Files ({files.length})</h3>
            {fileError && (
              <p className="formError" role="alert">
                {fileError}
              </p>
            )}
            {canUpload && (
              <div className={styles.uploadRow}>
                <input
                  type="file"
                  accept=".png,.jpg,.jpeg,.gif,.webp,.pdf,image/png,image/jpeg,image/gif,image/webp,application/pdf"
                  disabled={uploading}
                  onChange={(e) => {
                    handleFileUpload(e.target.files?.[0]);
                    e.target.value = "";
                  }}
                />
                {uploading && <span className={styles.muted}>Uploading...</span>}
              </div>
            )}
            {files.length === 0 ? (
              <p className={styles.muted}>No files attached to this task.</p>
            ) : (
              <ul className={styles.fileList}>
                {files.map((att) => (
                  <li key={att.id} className={styles.fileItem}>
                    <div className={styles.fileInfo}>
                      <span className={styles.fileName}>{att.original_filename}</span>
                      <span className={styles.muted}>
                        {formatBytes(att.size_bytes)} &middot; {att.uploader_name || "-"}
                      </span>
                    </div>
                    <div className={styles.fileActions}>
                      {canDownload && (
                        <a
                          href={`/api/attachments/${att.id}/download`}
                          className="btn btnSmall"
                        >
                          Download
                        </a>
                      )}
                      {!isArchived && (isAdmin || att.uploaded_by === currentUser?.id) && (
                        <button
                          type="button"
                          className="btn btnSmall btnDanger"
                          onClick={() => handleDeleteFile(att)}
                        >
                          Delete
                        </button>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
