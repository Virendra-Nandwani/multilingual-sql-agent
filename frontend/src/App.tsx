import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AppProvider } from './context/AppContext';
import { AppShell } from './components/layout/AppShell';
import { OverviewPage } from './pages/OverviewPage';
import { AiAnalystPage } from './pages/AiAnalystPage';
import { SqlWorkspacePage } from './pages/SqlWorkspacePage';
import { AnalyticsExplorerPage } from './pages/AnalyticsExplorerPage';
import { DataSourcesPage } from './pages/DataSourcesPage';
import { QueryHistoryPage } from './pages/QueryHistoryPage';
import { SettingsPage } from './pages/SettingsPage';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      refetchOnWindowFocus: false,
    },
  },
});

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AppProvider>
        <BrowserRouter>
          <AppShell>
            <Routes>
              <Route path="/" element={<Navigate to="/dashboard" replace />} />
              <Route path="/dashboard" element={<OverviewPage />} />
              <Route path="/analyst" element={<AiAnalystPage />} />
              <Route path="/sql-workspace" element={<SqlWorkspacePage />} />
              <Route path="/analytics" element={<AnalyticsExplorerPage />} />
              <Route path="/data-sources" element={<DataSourcesPage />} />
              <Route path="/history" element={<QueryHistoryPage />} />
              <Route path="/settings" element={<SettingsPage />} />
              <Route path="*" element={<Navigate to="/dashboard" replace />} />
            </Routes>
          </AppShell>
        </BrowserRouter>
      </AppProvider>
    </QueryClientProvider>
  );
}

export default App;
