import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  getDashboardSummary,
  getHealth,
  getSchema,
  resetDataset,
  runQuery,
  uploadDatasets,
} from '../services/apiService';
import type { QueryRequest } from '../types/api';

export const queryKeys = {
  health: ['health'] as const,
  schema: (sampleRows: number) => ['schema', sampleRows] as const,
  dashboard: ['dashboard-summary'] as const,
};

export function useHealth() {
  return useQuery({
    queryKey: queryKeys.health,
    queryFn: ({ signal }) => getHealth(signal),
    refetchInterval: 30000,
    retry: 1,
  });
}

export function useSchema(sampleRows = 3) {
  return useQuery({
    queryKey: queryKeys.schema(sampleRows),
    queryFn: ({ signal }) => getSchema(sampleRows, signal),
    retry: 1,
  });
}

export function useDashboardSummary() {
  return useQuery({
    queryKey: queryKeys.dashboard,
    queryFn: ({ signal }) => getDashboardSummary(signal),
    retry: 1,
  });
}

export function useRunQuery() {
  return useMutation({
    mutationFn: (payload: QueryRequest) => runQuery(payload),
  });
}

export function useUploadDatasets(onProgress?: (pct: number) => void) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      files,
      combineCompatible,
    }: {
      files: File[];
      combineCompatible: boolean;
    }) => uploadDatasets(files, combineCompatible, onProgress),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: queryKeys.health });
      void qc.invalidateQueries({ queryKey: ['schema'] });
      void qc.invalidateQueries({ queryKey: queryKeys.dashboard });
    },
  });
}

export function useResetDataset() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => resetDataset(),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: queryKeys.health });
      void qc.invalidateQueries({ queryKey: ['schema'] });
      void qc.invalidateQueries({ queryKey: queryKeys.dashboard });
    },
  });
}
