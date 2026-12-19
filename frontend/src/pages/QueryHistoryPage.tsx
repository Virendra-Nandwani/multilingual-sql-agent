import { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  ExternalLink,
  History,
  RefreshCw,
  Search,
  Trash2,
} from 'lucide-react';
import { useAppContext } from '../context/AppContext';
import { formatLatency, formatTimestamp } from '../utils/format';
import {
  Badge,
  Banner,
  Button,
  Card,
  ConfirmDialog,
  EmptyState,
  PageHeader,
} from '../components/common/ui';
import { SqlCodeBlock } from '../components/query/SqlCodeBlock';
import { SelfCorrectionTimeline } from '../components/query/SelfCorrectionTimeline';

export function QueryHistoryPage() {
  const navigate = useNavigate();
  const { sessionQueries, clearSessionQueries, setLatestQuery } = useAppContext();

  const [search, setSearch] = useState('');
  const [langFilter, setLangFilter] = useState<string>('all');
  const [statusFilter, setStatusFilter] = useState<string>('all');
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [confirmClear, setConfirmClear] = useState(false);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return sessionQueries.filter((entry) => {
      if (langFilter !== 'all' && entry.response.detected_language !== langFilter) {
        return false;
      }
      if (statusFilter === 'success' && !entry.response.success) return false;
      if (statusFilter === 'failed' && entry.response.success) return false;
      if (statusFilter === 'corrected' && !entry.response.self_corrected) return false;

      if (q) {
        const hay = `${entry.response.question} ${entry.response.sql}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [sessionQueries, search, langFilter, statusFilter]);

  const selectedEntry = useMemo(
    () => filtered.find((e) => e.id === selectedId) ?? filtered[0] ?? null,
    [filtered, selectedId]
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title="Query History"
        description="Inspect questions, generated SQL, latencies, and self-correction traces."
        actions={
          sessionQueries.length > 0 && (
            <Button variant="secondary" size="sm" onClick={() => setConfirmClear(true)}>
              <Trash2 className="h-3.5 w-3.5" />
              Clear Session Log
            </Button>
          )
        }
      />

      <Banner
        variant="info"
        title="Persistent backend query history is not implemented"
        description="The FastAPI backend does not currently expose a history endpoint or database table. Queries shown below reflect only real executions from your active browser session and reset on page refresh."
      />

      {/* Search & Filters */}
      <Card className="p-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search question or generated SQL..."
              aria-label="Search query history"
              className="w-full rounded-md border border-border-subtle bg-white py-2 pl-9 pr-3 text-sm text-slate-800 placeholder:text-slate-400 focus:border-navy-700 focus:outline-none"
            />
          </div>

          <select
            value={langFilter}
            onChange={(e) => setLangFilter(e.target.value)}
            aria-label="Filter by language"
            className="rounded-md border border-border-subtle bg-white px-3 py-2 text-sm text-slate-800 focus:border-navy-700 focus:outline-none"
          >
            <option value="all">All Languages</option>
            <option value="English">English</option>
            <option value="Hinglish">Hinglish</option>
            <option value="Hindi">Hindi</option>
          </select>

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            aria-label="Filter by status"
            className="rounded-md border border-border-subtle bg-white px-3 py-2 text-sm text-slate-800 focus:border-navy-700 focus:outline-none"
          >
            <option value="all">All Statuses</option>
            <option value="success">Succeeded</option>
            <option value="corrected">Self-Corrected</option>
            <option value="failed">Failed</option>
          </select>
        </div>
      </Card>

      {filtered.length === 0 ? (
        <EmptyState
          icon={<History className="h-5 w-5" />}
          title={
            sessionQueries.length === 0
              ? 'No queries executed yet in this session'
              : 'No queries match the selected filters'
          }
          description={
            sessionQueries.length === 0
              ? 'Execute a question in AI Analyst or SQL Workspace to inspect its SQL, execution duration, and retry attempts here.'
              : 'Try clearing your search text or changing the language/status filter.'
          }
          action={
            sessionQueries.length === 0 ? (
              <Button variant="primary" size="sm" onClick={() => navigate('/analyst')}>
                Open AI Analyst
              </Button>
            ) : undefined
          }
        />
      ) : (
        <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
          {/* List */}
          <Card className="divide-y divide-border-subtle overflow-hidden xl:col-span-5">
            {filtered.map((entry) => {
              const active = selectedEntry?.id === entry.id;
              return (
                <button
                  key={entry.id}
                  type="button"
                  onClick={() => setSelectedId(entry.id)}
                  className={`block w-full px-4 py-3 text-left transition-colors ${
                    active ? 'bg-navy-50/70' : 'bg-white hover:bg-slate-50'
                  }`}
                >
                  <p className="line-clamp-2 text-sm font-medium text-slate-900">
                    {entry.response.question}
                  </p>
                  <div className="mt-2 flex flex-wrap items-center gap-1.5">
                    <Badge variant="primary">{entry.response.detected_language}</Badge>
                    <Badge variant={entry.response.success ? 'success' : 'error'}>
                      {entry.response.success ? 'Success' : 'Failed'}
                    </Badge>
                    {entry.response.self_corrected && (
                      <Badge variant="warning">
                        <RefreshCw className="h-3 w-3" />
                        Recovered
                      </Badge>
                    )}
                    <span className="ml-auto text-[11px] tabular-nums text-slate-500">
                      {formatLatency(entry.response.latency_ms)}
                    </span>
                  </div>
                  <p className="mt-1 text-[11px] text-slate-400">
                    {formatTimestamp(entry.timestamp)} · {entry.response.row_count} row(s)
                  </p>
                </button>
              );
            })}
          </Card>

          {/* Detail Inspector */}
          {selectedEntry && (
            <Card className="space-y-4 p-5 xl:col-span-7">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <p className="text-[11px] font-medium uppercase tracking-wide text-slate-400">
                    {formatTimestamp(selectedEntry.timestamp)}
                  </p>
                  <h2 className="mt-0.5 text-base font-semibold text-slate-900">
                    {selectedEntry.response.question}
                  </h2>
                </div>
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => {
                    setLatestQuery(selectedEntry.response);
                    navigate('/analyst');
                  }}
                >
                  <ExternalLink className="h-3.5 w-3.5" />
                  Open in AI Analyst
                </Button>
              </div>

              {selectedEntry.response.answer && (
                <p className="rounded-lg border border-border-subtle bg-slate-50 px-3.5 py-2.5 text-sm text-slate-700">
                  {selectedEntry.response.answer}
                </p>
              )}

              <SqlCodeBlock sql={selectedEntry.response.sql} title="Final SQL" />

              <div>
                <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Execution &amp; Self-Correction Lifecycle
                </h3>
                <SelfCorrectionTimeline response={selectedEntry.response} />
              </div>
            </Card>
          )}
        </div>
      )}

      <ConfirmDialog
        open={confirmClear}
        title="Clear session query history?"
        description="This removes all queries logged in this browser session. It does not affect backend databases."
        confirmLabel="Clear History"
        danger
        onConfirm={() => {
          clearSessionQueries();
          setConfirmClear(false);
        }}
        onCancel={() => setConfirmClear(false)}
      />
    </div>
  );
}
