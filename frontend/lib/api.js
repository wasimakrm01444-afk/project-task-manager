function formatApiError(data, status) {
  if (!data) {
    return `Request failed with status ${status}.`;
  }

  if (typeof data.detail === "string") {
    return data.detail;
  }

  if (Array.isArray(data.detail) && data.detail.length > 0) {
    return data.detail
      .map((item) => {
        const msg = item.msg || "Invalid value";
        return msg.replace(/^Value error,\s*/i, "");
      })
      .join(" ");
  }

  return `Request failed with status ${status}.`;
}

export async function apiRequest(path, options = {}) {
  const { method = "GET", body, redirectOn401 = true } = options;
  const headers = {};
  const fetchOptions = {
    method,
    headers,
    cache: "no-store",
    credentials: "include",
  };

  if (body !== undefined) {
    if (typeof FormData !== "undefined" && body instanceof FormData) {
      fetchOptions.body = body;
    } else {
      headers["Content-Type"] = "application/json";
      fetchOptions.body = JSON.stringify(body);
    }
  }

  const response = await fetch(`/api${path}`, fetchOptions);

  if (response.status === 204) {
    return null;
  }

  let data = null;
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    data = await response.json();
  }

  if (!response.ok) {
    if (
      response.status === 401 &&
      redirectOn401 &&
      typeof window !== "undefined" &&
      !path.startsWith("/auth/login") &&
      window.location.pathname !== "/login"
    ) {
      window.location.assign("/login");
    }
    if (
      response.status === 403 &&
      typeof window !== "undefined" &&
      !path.startsWith("/auth/login")
    ) {
      window.dispatchEvent(new CustomEvent("auth:refresh"));
    }
    const err = new Error(formatApiError(data, response.status));
    err.status = response.status;
    throw err;
  }

  return data;
}

export function formatDate(value) {
  if (!value) {
    return "-";
  }
  const date = new Date(value.length === 10 ? `${value}T00:00:00` : value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }
  return date.toLocaleDateString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}
