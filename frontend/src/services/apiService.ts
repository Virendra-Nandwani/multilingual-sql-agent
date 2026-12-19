import { apiClient } from '../api/client';
import type {
  DashboardSummaryResponse,
  DatasetResetResponse,
  HealthResponse,
  QueryRequest,
  QueryResponse,
  SchemaResponse,
  UploadResponse,
} from '../types/api';

export async function getHealth(signal?: AbortSignal): Promise<HealthResponse> {
  const { data } = await apiClient.get<HealthResponse>('/api/health', { signal });
  return data;
}

export async function getSchema(
  sampleRows = 3,
  signal?: AbortSignal
): Promise<SchemaResponse> {
  const { data } = await apiClient.get<SchemaResponse>('/api/schema', {
    params: { sample_rows: sampleRows },
    signal,
  });
  return data;
}

export async function getDashboardSummary(
  signal?: AbortSignal
): Promise<DashboardSummaryResponse> {
  const { data } = await apiClient.get<DashboardSummaryResponse>('/api/dashboard/summary', {
    signal,
  });
  return data;
}

export async function runQuery(
  payload: QueryRequest,
  signal?: AbortSignal
): Promise<QueryResponse> {
  const { data } = await apiClient.post<QueryResponse>('/api/query', payload, { signal });
  return data;
}

export async function uploadDatasets(
  files: File[],
  combineCompatible: boolean,
  onUploadProgress?: (percent: number) => void,
  signal?: AbortSignal
): Promise<UploadResponse> {
  const formData = new FormData();
  for (const file of files) {
    formData.append('files', file);
  }
  formData.append('combine_compatible', String(combineCompatible));

  const { data } = await apiClient.post<UploadResponse>('/api/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    signal,
    onUploadProgress: (evt) => {
      if (evt.total && onUploadProgress) {
        onUploadProgress(Math.min(100, Math.round((evt.loaded / evt.total) * 100)));
      }
    },
  });
  return data;
}

export async function resetDataset(signal?: AbortSignal): Promise<DatasetResetResponse> {
  const { data } = await apiClient.post<DatasetResetResponse>('/api/upload/reset', null, {
    signal,
  });
  return data;
}
