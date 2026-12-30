// Stored enum values must match backend TaskStatus / TaskPriority exactly.
export const STATUS_OPTIONS = ["Todo", "In Progress", "Review", "Completed"];
export const PRIORITY_OPTIONS = ["Low", "Medium", "High"];

export const STATUS_LABELS = {
  Todo: "To Do",
  "In Progress": "In Progress",
  Review: "Review",
  Completed: "Completed",
};

export function formatStatus(status) {
  return STATUS_LABELS[status] || status;
}

export function priorityTone(priority) {
  if (priority === "High") return "red";
  if (priority === "Medium") return "blue";
  return "neutral";
}
