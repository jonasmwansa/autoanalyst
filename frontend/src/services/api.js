/**
 * services/api.js
 * Axios instance with:
 * - JWT Bearer token injection
 * - Automatic token refresh on 401
 * - Tenant subdomain routing
 */

import axios from "axios";
import { useAuthStore } from "../store/authStore";

const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

export const api = axios.create({
  baseURL: `${API_BASE}/api/v1`,
  headers: { "Content-Type": "application/json" },
  withCredentials: true,
});

// ── Request interceptor: attach JWT ─────────────────────────────────────────
api.interceptors.request.use(
  (config) => {
    const token = useAuthStore.getState().accessToken;
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// ── Response interceptor: auto-refresh on 401 ───────────────────────────────
let isRefreshing = false;
let failedQueue = [];

const processQueue = (error, token = null) => {
  failedQueue.forEach((prom) => {
    if (error) prom.reject(error);
    else prom.resolve(token);
  });
  failedQueue = [];
};

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;

    if (error.response?.status === 401 && !originalRequest._retry) {
      if (isRefreshing) {
        return new Promise((resolve, reject) => {
          failedQueue.push({ resolve, reject });
        })
          .then((token) => {
            originalRequest.headers.Authorization = `Bearer ${token}`;
            return api(originalRequest);
          })
          .catch((err) => Promise.reject(err));
      }

      originalRequest._retry = true;
      isRefreshing = true;

      const refreshToken = useAuthStore.getState().refreshToken;
      if (!refreshToken) {
        useAuthStore.getState().logout();
        return Promise.reject(error);
      }

      try {
        const { data } = await axios.post(`${API_BASE}/api/v1/auth/token/refresh/`, {
          refresh: refreshToken,
        });
        useAuthStore.getState().setTokens(data.access, refreshToken);
        processQueue(null, data.access);
        originalRequest.headers.Authorization = `Bearer ${data.access}`;
        return api(originalRequest);
      } catch (refreshError) {
        processQueue(refreshError, null);
        useAuthStore.getState().logout();
        return Promise.reject(refreshError);
      } finally {
        isRefreshing = false;
      }
    }

    return Promise.reject(error);
  }
);

// ── Resource helpers ─────────────────────────────────────────────────────────

export const authAPI = {
  login: (email, password) =>
    api.post("/auth/login/", { email, password }),
  refreshToken: (refresh) =>
    api.post("/auth/token/refresh/", { refresh }),
  verify: (token) =>
    api.post("/auth/token/verify/", { token }),
};

export const tenantAPI = {
  register: (data) => api.post("/tenants/register/", data),
  getMe: () => api.get("/tenants/me/"),
  updateMe: (data) => api.patch("/tenants/me/", data),
  getSettings: () => api.get("/tenants/settings/"),
  updateSettings: (data) => api.patch("/tenants/settings/", data),
};

export const usersAPI = {
  getMe: () => api.get("/users/me/"),
  updateMe: (data) => api.patch("/users/me/", data),
  changePassword: (data) => api.post("/users/me/change-password/", data),
  list: (params) => api.get("/users/", { params }),
  invite: (data) => api.post("/users/invite/", data),
  listInvitations: () => api.get("/users/invitations/"),
  acceptInvitation: (data) => api.post("/auth/accept-invitation/", data),
};

export const connectorsAPI = {
  list: (params) => api.get("/connectors/", { params }),
  get: (id) => api.get(`/connectors/${id}/`),
  create: (data) => {
    // FormData for file uploads
    if (data.source_type === "csv_excel") {
      const form = new FormData();
      form.append("name", data.name);
      form.append("source_type", data.source_type);
      if (data.description) form.append("description", data.description);
      if (data.file) form.append("file", data.file);
      Object.entries(data.config || {}).forEach(([k, v]) => {
        if (k !== "file") form.append(`config[${k}]`, v);
      });
      return api.post("/connectors/", form, {
        headers: { "Content-Type": "multipart/form-data" },
      });
    }
    return api.post("/connectors/", data);
  },
  update: (id, data) => api.patch(`/connectors/${id}/`, data),
  delete: (id) => api.delete(`/connectors/${id}/`),
  test: (id) => api.post(`/connectors/${id}/test/`),
  preview: (id, rows = 20) => api.get(`/connectors/${id}/preview/`, { params: { rows } }),
};

export const pipelineAPI = {
  // Datasets
  listDatasets: (params) => api.get("/pipeline/datasets/", { params }),
  getDataset: (id) => api.get(`/pipeline/datasets/${id}/`),
  createDataset: (data) => api.post("/pipeline/datasets/", data),
  updateDataset: (id, data) => api.patch(`/pipeline/datasets/${id}/`, data),
  deleteDataset: (id) => api.delete(`/pipeline/datasets/${id}/`),
  reingestDataset: (id) => api.post(`/pipeline/datasets/${id}/ingest/`),

  // Runs
  listRuns: (params) => api.get("/pipeline/runs/", { params }),
  getRun: (id) => api.get(`/pipeline/runs/${id}/`),
  createRun: (data) => api.post("/pipeline/runs/", data),
  cancelRun: (id) => api.post(`/pipeline/runs/${id}/cancel/`),
  retryRun: (id) => api.post(`/pipeline/runs/${id}/retry/`),

  // Stages
  getStageResult: (runId, stage) =>
    api.get(`/pipeline/runs/${runId}/stages/${stage}/`),

  // Summary
  getExecutiveSummary: (runId) =>
    api.get(`/pipeline/runs/${runId}/summary/`),

  // Findings
  listFindings: (params) => api.get("/pipeline/findings/", { params }),

  // Schedules
  listSchedules: () => api.get("/pipeline/schedules/"),
  createSchedule: (data) => api.post("/pipeline/schedules/", data),
  updateSchedule: (id, data) => api.patch(`/pipeline/schedules/${id}/`, data),
  deleteSchedule: (id) => api.delete(`/pipeline/schedules/${id}/`),
};
