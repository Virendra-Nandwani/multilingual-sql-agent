import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useState,
  type ReactNode,
} from 'react';
import type {
  QueryResponse,
  SessionQueryRecord,
  UserPreferences,
} from '../types/api';

export type ToastVariant = 'success' | 'error' | 'warning' | 'info';

export interface ToastMessage {
  id: string;
  title: string;
  description?: string;
  variant: ToastVariant;
}

const PREFS_STORAGE_KEY = 'retailpulse_ui_preferences_v1';

const DEFAULT_PREFERENCES: UserPreferences = {
  defaultLanguage: 'auto',
  defaultSummarize: true,
  defaultMaxRetries: 3,
  defaultChartType: 'bar',
};

function loadPreferences(): UserPreferences {
  try {
    const raw = window.localStorage.getItem(PREFS_STORAGE_KEY);
    if (!raw) return DEFAULT_PREFERENCES;
    const parsed = JSON.parse(raw) as Partial<UserPreferences>;
    return {
      defaultLanguage:
        parsed.defaultLanguage && ['auto', 'English', 'Hinglish', 'Hindi'].includes(parsed.defaultLanguage)
          ? parsed.defaultLanguage
          : DEFAULT_PREFERENCES.defaultLanguage,
      defaultSummarize:
        typeof parsed.defaultSummarize === 'boolean'
          ? parsed.defaultSummarize
          : DEFAULT_PREFERENCES.defaultSummarize,
      defaultMaxRetries:
        typeof parsed.defaultMaxRetries === 'number' &&
        parsed.defaultMaxRetries >= 0 &&
        parsed.defaultMaxRetries <= 5
          ? parsed.defaultMaxRetries
          : DEFAULT_PREFERENCES.defaultMaxRetries,
      defaultChartType:
        parsed.defaultChartType &&
        ['bar', 'horizontal_bar', 'line', 'area', 'pie', 'table'].includes(parsed.defaultChartType)
          ? parsed.defaultChartType
          : DEFAULT_PREFERENCES.defaultChartType,
    };
  } catch {
    return DEFAULT_PREFERENCES;
  }
}

interface AppContextValue {
  preferences: UserPreferences;
  updatePreferences: (patch: Partial<UserPreferences>) => void;
  resetPreferences: () => void;
  sessionQueries: SessionQueryRecord[];
  latestQuery: QueryResponse | null;
  recordQueryResult: (response: QueryResponse) => void;
  clearSessionQueries: () => void;
  setLatestQuery: (response: QueryResponse | null) => void;
  toasts: ToastMessage[];
  pushToast: (toast: Omit<ToastMessage, 'id'>) => void;
  dismissToast: (id: string) => void;
}

const AppContext = createContext<AppContextValue | null>(null);

export function AppProvider({ children }: { children: ReactNode }) {
  const [preferences, setPreferences] = useState<UserPreferences>(loadPreferences);
  const [sessionQueries, setSessionQueries] = useState<SessionQueryRecord[]>([]);
  const [latestQuery, setLatestQuery] = useState<QueryResponse | null>(null);
  const [toasts, setToasts] = useState<ToastMessage[]>([]);

  const updatePreferences = useCallback((patch: Partial<UserPreferences>) => {
    setPreferences((prev) => {
      const next = { ...prev, ...patch };
      try {
        window.localStorage.setItem(PREFS_STORAGE_KEY, JSON.stringify(next));
      } catch {
        // Ignore storage quota errors
      }
      return next;
    });
  }, []);

  const resetPreferences = useCallback(() => {
    setPreferences(DEFAULT_PREFERENCES);
    try {
      window.localStorage.removeItem(PREFS_STORAGE_KEY);
    } catch {
      // Ignore storage errors
    }
  }, []);

  const recordQueryResult = useCallback((response: QueryResponse) => {
    const record: SessionQueryRecord = {
      id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
      timestamp: new Date().toISOString(),
      response,
    };
    setLatestQuery(response);
    setSessionQueries((prev) => [record, ...prev].slice(0, 100));
  }, []);

  const clearSessionQueries = useCallback(() => {
    setSessionQueries([]);
    setLatestQuery(null);
  }, []);

  const dismissToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((item) => item.id !== id));
  }, []);

  const pushToast = useCallback(
    (toast: Omit<ToastMessage, 'id'>) => {
      const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
      setToasts((prev) => [...prev, { ...toast, id }].slice(-4));
      window.setTimeout(() => {
        setToasts((prev) => prev.filter((item) => item.id !== id));
      }, 4500);
    },
    []
  );

  const value = useMemo<AppContextValue>(
    () => ({
      preferences,
      updatePreferences,
      resetPreferences,
      sessionQueries,
      latestQuery,
      recordQueryResult,
      clearSessionQueries,
      setLatestQuery,
      toasts,
      pushToast,
      dismissToast,
    }),
    [
      preferences,
      updatePreferences,
      resetPreferences,
      sessionQueries,
      latestQuery,
      recordQueryResult,
      clearSessionQueries,
      toasts,
      pushToast,
      dismissToast,
    ]
  );

  return <AppContext.Provider value={value}>{children}</AppContext.Provider>;
}

export function useAppContext(): AppContextValue {
  const ctx = useContext(AppContext);
  if (!ctx) {
    throw new Error('useAppContext must be used inside AppProvider.');
  }
  return ctx;
}
