import { CheckCircle2, RefreshCw, RotateCcw, Server, XCircle } from 'lucide-react';
import { API_BASE_URL, extractApiError } from '../api/client';
import { useHealth } from '../hooks/useApi';
import { useAppContext } from '../context/AppContext';
import type { ChartTypeOption, LanguageOption } from '../types/api';
import { Badge, Banner, Button, Card, PageHeader } from '../components/common/ui';

export function SettingsPage() {
  const { preferences, updatePreferences, resetPreferences, pushToast } = useAppContext();
  const { data: health, isError, error, isFetching, refetch } = useHealth();

  const errInfo = isError ? extractApiError(error) : null;

  const handleTestConnection = async () => {
    const result = await refetch();
    if (result.isSuccess && result.data.database_connected) {
      pushToast({
        title: 'Backend connected',
        description: `Connected to ${result.data.database_name} (${result.data.table_count} tables).`,
        variant: 'success',
      });
    } else {
      pushToast({
        title: 'Backend connectivity issue',
        description: result.error ? extractApiError(result.error).message : 'Database disconnected.',
        variant: 'error',
      });
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Settings"
        description="Configure local UI preferences and inspect live FastAPI backend connectivity."
      />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Local UI Preferences */}
        <Card className="space-y-5 p-5">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">Workspace Preferences</h2>
              <p className="text-xs text-slate-500">
                Stored locally in your browser (no credentials or API keys are ever stored).
              </p>
            </div>
            <Button
              size="sm"
              variant="ghost"
              onClick={() => {
                resetPreferences();
                pushToast({ title: 'Preferences reset to defaults', variant: 'info' });
              }}
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Reset
            </Button>
          </div>

          <div className="space-y-4">
            <div>
              <label
                htmlFor="pref-language"
                className="mb-1 block text-xs font-medium text-slate-700"
              >
                Default Query Language
              </label>
              <select
                id="pref-language"
                value={preferences.defaultLanguage}
                onChange={(e) => {
                  updatePreferences({ defaultLanguage: e.target.value as LanguageOption });
                  pushToast({ title: 'Default language updated', variant: 'success' });
                }}
                className="w-full rounded-md border border-border-subtle bg-white px-3 py-2 text-sm text-slate-800 focus:border-navy-700 focus:outline-none"
              >
                <option value="auto">Auto-detect (recommended)</option>
                <option value="English">English</option>
                <option value="Hinglish">Hinglish</option>
                <option value="Hindi">Hindi (Devanagari)</option>
              </select>
            </div>

            <div>
              <label
                htmlFor="pref-chart"
                className="mb-1 block text-xs font-medium text-slate-700"
              >
                Default Visualization Type
              </label>
              <select
                id="pref-chart"
                value={preferences.defaultChartType}
                onChange={(e) => {
                  updatePreferences({ defaultChartType: e.target.value as ChartTypeOption });
                  pushToast({ title: 'Default chart type updated', variant: 'success' });
                }}
                className="w-full rounded-md border border-border-subtle bg-white px-3 py-2 text-sm text-slate-800 focus:border-navy-700 focus:outline-none"
              >
                <option value="bar">Bar Chart</option>
                <option value="horizontal_bar">Horizontal Bar</option>
                <option value="line">Line Chart</option>
                <option value="area">Area Chart</option>
                <option value="pie">Pie / Donut</option>
                <option value="table">Table Only</option>
              </select>
            </div>

            <div>
              <label
                htmlFor="pref-retries"
                className="mb-1 block text-xs font-medium text-slate-700"
              >
                Default Self-Correction Max Retries
              </label>
              <select
                id="pref-retries"
                value={preferences.defaultMaxRetries}
                onChange={(e) => {
                  updatePreferences({ defaultMaxRetries: Number(e.target.value) });
                  pushToast({ title: 'Retry preference updated', variant: 'success' });
                }}
                className="w-full rounded-md border border-border-subtle bg-white px-3 py-2 text-sm text-slate-800 focus:border-navy-700 focus:outline-none"
              >
                {[0, 1, 2, 3, 4, 5].map((n) => (
                  <option key={n} value={n}>
                    {n} {n === 1 ? 'retry' : 'retries'}
                  </option>
                ))}
              </select>
            </div>

            <label className="flex cursor-pointer items-center justify-between rounded-lg border border-border-subtle bg-slate-50 px-3.5 py-2.5">
              <div>
                <p className="text-xs font-medium text-slate-800">
                  Generate Natural-Language Answer Summary
                </p>
                <p className="text-[11px] text-slate-500">
                  Sent as <code>summarize</code> in <code>POST /api/query</code>
                </p>
              </div>
              <input
                type="checkbox"
                checked={preferences.defaultSummarize}
                onChange={(e) =>
                  updatePreferences({ defaultSummarize: e.target.checked })
                }
                className="h-4 w-4 rounded border-slate-300 text-navy-700"
              />
            </label>
          </div>
        </Card>

        {/* Backend Connection Info */}
        <Card className="space-y-4 p-5">
          <div className="flex items-start justify-between gap-2">
            <div className="flex items-center gap-2">
              <Server className="h-4 w-4 text-navy-700" />
              <div>
                <h2 className="text-sm font-semibold text-slate-900">Backend API Connection</h2>
                <p className="text-xs text-slate-500">Live diagnostics from `GET /api/health`</p>
              </div>
            </div>
            <Button
              size="sm"
              variant="secondary"
              loading={isFetching}
              onClick={() => void handleTestConnection()}
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Test Connection
            </Button>
          </div>

          {errInfo && (
            <Banner
              variant="error"
              title="Backend unreachable"
              description={errInfo.message}
            />
          )}

          <dl className="divide-y divide-border-subtle rounded-lg border border-border-subtle bg-slate-50 text-xs">
            <div className="flex items-center justify-between px-3.5 py-2.5">
              <dt className="text-slate-500">API Base URL</dt>
              <dd className="font-mono font-medium text-slate-800">{API_BASE_URL}</dd>
            </div>
            <div className="flex items-center justify-between px-3.5 py-2.5">
              <dt className="text-slate-500">Service Status</dt>
              <dd>
                {health ? (
                  <Badge variant={health.status === 'ok' ? 'success' : 'error'}>
                    {health.status === 'ok' ? (
                      <CheckCircle2 className="h-3 w-3" />
                    ) : (
                      <XCircle className="h-3 w-3" />
                    )}
                    {health.status}
                  </Badge>
                ) : (
                  <Badge variant="error">Offline</Badge>
                )}
              </dd>
            </div>
            <div className="flex items-center justify-between px-3.5 py-2.5">
              <dt className="text-slate-500">Application</dt>
              <dd className="font-medium text-slate-800">
                {health ? `${health.app_name} (v${health.version})` : '—'}
              </dd>
            </div>
            <div className="flex items-center justify-between px-3.5 py-2.5">
              <dt className="text-slate-500">Environment</dt>
              <dd className="font-medium text-slate-800">{health?.environment ?? '—'}</dd>
            </div>
            <div className="flex items-center justify-between px-3.5 py-2.5">
              <dt className="text-slate-500">Active Database</dt>
              <dd className="font-mono font-medium text-slate-800">
                {health ? `${health.database_name} (${health.table_count} tables)` : '—'}
              </dd>
            </div>
            <div className="flex items-center justify-between px-3.5 py-2.5">
              <dt className="text-slate-500">Groq LLM Configured</dt>
              <dd>
                {health ? (
                  <Badge variant={health.llm_configured ? 'success' : 'warning'}>
                    {health.llm_configured ? 'Yes (key hidden)' : 'No'}
                  </Badge>
                ) : (
                  '—'
                )}
              </dd>
            </div>
          </dl>

          <p className="text-[11px] leading-relaxed text-slate-500">
            API keys such as <code>GROQ_API_KEY</code> are configured solely on the backend server
            and are never transmitted to or stored in the frontend.
          </p>
        </Card>
      </div>

      {/* Supported Backend Capabilities Matrix */}
      <Card className="p-5">
        <h2 className="mb-3 text-sm font-semibold text-slate-900">
          Backend API Capability Summary
        </h2>
        <div className="grid grid-cols-1 gap-3 text-xs sm:grid-cols-2 lg:grid-cols-3">
          {[
            { name: 'GET /api/health', status: 'Available', note: 'DB connectivity & LLM readiness' },
            { name: 'GET /api/schema', status: 'Available', note: 'Tables, columns, FKs & sample rows' },
            { name: 'POST /api/query', status: 'Available', note: 'Multilingual NL-to-SQL + self-correction' },
            { name: 'POST /api/upload', status: 'Available', note: 'CSV/Excel upload to isolated SQLite' },
            { name: 'GET /api/dashboard/summary', status: 'Available', note: 'KPIs & breakdowns' },
            { name: 'Raw SQL / Persistent History', status: 'Not in backend', note: 'Handled transparently in UI' },
          ].map((cap) => (
            <div
              key={cap.name}
              className="rounded-lg border border-border-subtle bg-slate-50 p-3"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono font-medium text-slate-800">{cap.name}</span>
                <Badge variant={cap.status === 'Available' ? 'success' : 'neutral'}>
                  {cap.status}
                </Badge>
              </div>
              <p className="mt-1 text-[11px] text-slate-500">{cap.note}</p>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
