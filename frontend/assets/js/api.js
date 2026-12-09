/* Thin client for the Atelier Tasks REST API. */
(function () {
  "use strict";

  const TOKEN_KEY = "atelier.token";
  const USER_KEY = "atelier.user";

  class ApiError extends Error {
    constructor(message, status, payload) {
      super(message);
      this.name = "ApiError";
      this.status = status;
      this.payload = payload || null;
      this.fieldErrors = extractFieldErrors(payload);
    }
  }

  function extractFieldErrors(payload) {
    const map = {};
    if (!payload || !Array.isArray(payload.errors)) return map;
    payload.errors.forEach((item) => {
      const loc = Array.isArray(item.field) ? item.field.filter((p) => p !== "body") : [];
      const key = loc[loc.length - 1];
      if (key && !map[key]) {
        map[key] = String(item.message || "").replace("Value error, ", "");
      }
    });
    return map;
  }

  function readError(payload) {
    if (!payload) return "Something went wrong. Please try again.";
    if (typeof payload.detail === "string") return payload.detail;
    if (Array.isArray(payload.detail) && payload.detail.length) {
      return String(payload.detail[0].msg || "").replace("Value error, ", "") || "Invalid input.";
    }
    return "Something went wrong. Please try again.";
  }

  const session = {
    get token() {
      return window.localStorage.getItem(TOKEN_KEY) || "";
    },
    get user() {
      try {
        return JSON.parse(window.localStorage.getItem(USER_KEY) || "null");
      } catch (error) {
        return null;
      }
    },
    save(token, user) {
      window.localStorage.setItem(TOKEN_KEY, token);
      window.localStorage.setItem(USER_KEY, JSON.stringify(user));
    },
    clear() {
      window.localStorage.removeItem(TOKEN_KEY);
      window.localStorage.removeItem(USER_KEY);
    },
  };

  async function request(path, options = {}) {
    const { method = "GET", body, auth = true } = options;
    const headers = { Accept: "application/json" };
    if (body !== undefined) headers["Content-Type"] = "application/json";
    if (auth && session.token) headers.Authorization = `Bearer ${session.token}`;

    let response;
    try {
      response = await fetch(path, {
        method,
        headers,
        body: body === undefined ? undefined : JSON.stringify(body),
      });
    } catch (error) {
      throw new ApiError("Cannot reach the server. Check that it is running.", 0, null);
    }

    if (response.status === 401 && auth) {
      session.clear();
      if (!window.location.pathname.startsWith("/dashboard")) {
        window.location.replace("/?expired=1");
      }
      throw new ApiError("Your session has expired. Please sign in again.", 401, null);
    }

    if (response.status === 204) return null;

    const text = await response.text();
    let payload = null;
    if (text) {
      try {
        payload = JSON.parse(text);
      } catch (error) {
        payload = null;
      }
    }

    if (!response.ok) throw new ApiError(readError(payload), response.status, payload);
    return payload;
  }

  function queryString(params) {
    const search = new URLSearchParams();
    Object.entries(params).forEach(([key, value]) => {
      if (value !== undefined && value !== null && value !== "") search.set(key, value);
    });
    const encoded = search.toString();
    return encoded ? `?${encoded}` : "";
  }

  window.Api = {
    ApiError,
    session,
    request,
    register: (payload) => request("/api/auth/register", { method: "POST", body: payload, auth: false }),
    login: (payload) => request("/api/auth/login", { method: "POST", body: payload, auth: false }),
    me: () => request("/api/auth/me"),
    logout: () => request("/api/auth/logout", { method: "POST" }),
    listTasks: (params = {}) => request(`/api/tasks${queryString(params)}`),
    createTask: (payload) => request("/api/tasks", { method: "POST", body: payload }),
    updateTask: (id, payload) => request(`/api/tasks/${id}`, { method: "PATCH", body: payload }),
    deleteTask: (id) => request(`/api/tasks/${id}`, { method: "DELETE" }),
    stats: () => request("/api/stats"),
  };
})();
