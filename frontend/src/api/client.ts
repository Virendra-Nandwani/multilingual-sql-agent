import axios, { AxiosError } from 'axios';
import type { ApiErrorInfo, ValidationErrorDetail } from '../types/api';

const rawBaseUrl = (import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000').trim();
export const API_BASE_URL = rawBaseUrl.replace(/\/+$/, '');

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 60000,
  headers: {
    Accept: 'application/json',
  },
});

interface BackendErrorShape {
  error_code?: string;
  detail?: string;
  errors?: ValidationErrorDetail[];
  status_code?: number;
}

export function extractApiError(err: unknown): ApiErrorInfo {
  if (axios.isCancel(err)) {
    return {
      statusCode: null,
      errorCode: 'request_cancelled',
      message: 'The request was cancelled.',
      isNetworkError: false,
    };
  }

  if (axios.isAxiosError(err)) {
    const axiosErr = err as AxiosError<BackendErrorShape>;
    if (!axiosErr.response) {
      return {
        statusCode: null,
        errorCode: 'network_error',
        message: `Unable to reach the backend at ${API_BASE_URL}. Confirm FastAPI is running and CORS is enabled.`,
        isNetworkError: true,
      };
    }

    const { status, data } = axiosErr.response;
    const message =
      (typeof data?.detail === 'string' && data.detail.trim()) ||
      axiosErr.message ||
      `Request failed with status ${status}.`;

    return {
      statusCode: status,
      errorCode: data?.error_code || 'api_error',
      message,
      fieldErrors: Array.isArray(data?.errors) ? data.errors : undefined,
      isNetworkError: false,
    };
  }

  if (err instanceof Error) {
    return {
      statusCode: null,
      errorCode: 'client_error',
      message: err.message,
      isNetworkError: false,
    };
  }

  return {
    statusCode: null,
    errorCode: 'unknown_error',
    message: 'An unexpected error occurred.',
    isNetworkError: false,
  };
}
