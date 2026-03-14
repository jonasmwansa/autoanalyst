/**
 * hooks/useQueries.js
 * React Query hooks for every API resource.
 * Centralizes cache keys and query config.
 */

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  connectorsAPI,
  pipelineAPI,
  usersAPI,
  tenantAPI,
} from "../services/api";

// ── Query Keys ────────────────────────────────────────────────────────────────
export const QK = {
  me: ["me"],
  tenant: ["tenant"],
  connectors: (params) => ["connectors", params],
  connector: (id) => ["connector", id],
  datasets: (params) => ["datasets", params],
  dataset: (id) => ["dataset", id],
  runs: (params) => ["runs", params],
  run: (id) => ["run", id],
  stageResult: (runId, stage) => ["stageResult", runId, stage],
  summary: (runId) => ["summary", runId],
  findings: (params) => ["findings", params],
  users: (params) => ["users", params],
  invitations: ["invitations"],
};

// ── User / Auth ───────────────────────────────────────────────────────────────
export function useMe() {
  return useQuery({
    queryKey: QK.me,
    queryFn: () => usersAPI.getMe().then((r) => r.data),
    staleTime: 5 * 60 * 1000,
  });
}

export function useTenant() {
  return useQuery({
    queryKey: QK.tenant,
    queryFn: () => tenantAPI.getMe().then((r) => r.data),
    staleTime: 10 * 60 * 1000,
  });
}

// ── Connectors ────────────────────────────────────────────────────────────────
export function useConnectors(params) {
  return useQuery({
    queryKey: QK.connectors(params),
    queryFn: () => connectorsAPI.list(params).then((r) => r.data),
  });
}

export function useConnector(id) {
  return useQuery({
    queryKey: QK.connector(id),
    queryFn: () => connectorsAPI.get(id).then((r) => r.data),
    enabled: !!id,
  });
}

export function useCreateConnector() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: connectorsAPI.create,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["connectors"] }),
  });
}

export function useTestConnector() {
  return useMutation({ mutationFn: (id) => connectorsAPI.test(id) });
}

export function useDeleteConnector() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: connectorsAPI.delete,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["connectors"] }),
  });
}

// ── Datasets ──────────────────────────────────────────────────────────────────
export function useDatasets(params) {
  return useQuery({
    queryKey: QK.datasets(params),
    queryFn: () => pipelineAPI.listDatasets(params).then((r) => r.data),
  });
}

export function useDataset(id) {
  return useQuery({
    queryKey: QK.dataset(id),
    queryFn: () => pipelineAPI.getDataset(id).then((r) => r.data),
    enabled: !!id,
  });
}

export function useCreateDataset() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: pipelineAPI.createDataset,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["datasets"] }),
  });
}

// ── Pipeline Runs ─────────────────────────────────────────────────────────────
export function usePipelineRuns(params) {
  return useQuery({
    queryKey: QK.runs(params),
    queryFn: () => pipelineAPI.listRuns(params).then((r) => r.data),
  });
}

export function usePipelineRun(id) {
  return useQuery({
    queryKey: QK.run(id),
    queryFn: () => pipelineAPI.getRun(id).then((r) => r.data),
    enabled: !!id,
    // Poll every 3s while run is in progress
    refetchInterval: (data) => {
      if (!data) return false;
      const active = ["queued", "running"].includes(data?.status);
      return active ? 3000 : false;
    },
  });
}

export function useCreatePipelineRun() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: pipelineAPI.createRun,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["runs"] }),
  });
}

export function useCancelRun() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: pipelineAPI.cancelRun,
    onSuccess: (_, id) => {
      qc.invalidateQueries({ queryKey: QK.run(id) });
      qc.invalidateQueries({ queryKey: ["runs"] });
    },
  });
}

export function useRetryRun() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: pipelineAPI.retryRun,
    onSuccess: (_, id) => {
      qc.invalidateQueries({ queryKey: QK.run(id) });
    },
  });
}

// ── Stage Results & Summary ───────────────────────────────────────────────────
export function useStageResult(runId, stage) {
  return useQuery({
    queryKey: QK.stageResult(runId, stage),
    queryFn: () => pipelineAPI.getStageResult(runId, stage).then((r) => r.data),
    enabled: !!runId && !!stage,
  });
}

export function useExecutiveSummary(runId) {
  return useQuery({
    queryKey: QK.summary(runId),
    queryFn: () => pipelineAPI.getExecutiveSummary(runId).then((r) => r.data),
    enabled: !!runId,
  });
}

export function useFindings(params) {
  return useQuery({
    queryKey: QK.findings(params),
    queryFn: () => pipelineAPI.listFindings(params).then((r) => r.data),
  });
}

// ── Team ──────────────────────────────────────────────────────────────────────
export function useUsers(params) {
  return useQuery({
    queryKey: QK.users(params),
    queryFn: () => usersAPI.list(params).then((r) => r.data),
  });
}

export function useInviteUser() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: usersAPI.invite,
    onSuccess: () => qc.invalidateQueries({ queryKey: QK.invitations }),
  });
}
