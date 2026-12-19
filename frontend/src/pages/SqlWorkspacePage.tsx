import { useEffect, useState } from 'react';
import {
  Check,
  Copy,
  Database,
  Play,
  RotateCcw,
  Sparkles,
  Trash2,
} from 'lucide-react';
import { useRunQuery, useSchema } from '../hooks/useApi';
import { useAppContext } from '../context/AppContext';
import { extractApiError } from '../api/client';
import { copyToClipboard, formatLatency } from '../utils/format';
import { formatSqlBasic } from '../utils/sqlHighlight';
import {
  Badge,
  Banner,
  Button,
  Card,
  EmptyState,
  PageHeader,
} from '../components/common/ui';
import { SqlCodeBlock } from '../components/query/SqlCodeBlock';
import { SelfCorrectionTimeline } from '../components/query/SelfCorrectionTimeline';
import { DataTable } from '../components/tables/DataTable';

export function SqlWorkspacePage() {
  const { data: schema, isLoading: schemaLoading } = useSchema(1);
  const { latestQuery, preferences, recordQueryResult, pushToast } = useAppContext();
  const runMutation = useRunQuery();

  const [sqlDraft, setSqlDraft] = useState<string>(latestQuery?.sql ?? '');
  const [nlPrompt, setNlPrompt] = useState<string>('');
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (latestQuery?.sql && !sqlDraft) {
      setSqlDraft(latestQuery.sql);
    }
  }, [latestQuery?.sql, sqlDraft]);

  const handleCopy = async () => {
    const ok = await copyToClipboard(sqlDraft);
    if (ok) {
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    }
  };

  const handleGenerateFromPrompt = () => {
    const trimmed = nlPrompt.trim();
    if (!trimmed) {
      pushToast({
        title: 'Enter a natural-language question',
        variant: 'warning',
      });
      return;
    }

    runMutation.mutate(
      {
        question: trimmed,
        language: preferences.defaultLanguage,
        summarize: preferences.defaultSummarize,
        max_retries: preferences.defaultMaxRetries,
      },
      {
        onSuccess: (res) => {
          recordQueryResult(res);
          setSqlDraft(res.sql);
          pushToast({
            title: res.success ? 'SQL generated and executed' : 'SQL generation failed',
            description: res.success
              ? `${res.row_count} row(s) in ${formatLatency(res.latency_ms)}`
              : res.error || undefined,
            variant: res.success ? (res.self_corrected ? 'warning' : 'success') : 'error',
          });
        },
        onError: (err) => {
          const info = extractApiError(err);
          pushToast({
            title: 'Request failed',
            description: info.message,
            variant: 'error',
          });
        },
      }
    );
  };

  const insertSnippet = (text: string) => {
    setSqlDraft((prev) => (prev ? `${prev} ${text}` : text));
  };

  const lineCount = Math.max(8, sqlDraft.split('\n').length);

  return (
    <div className="space-y-6">
      <PageHeader
        title="SQL Workspace"
        description="Inspect, edit, format, and copy SQL queries alongside live schema references and backend execution traces."
      />

      <Banner
        variant="info"
        title="Direct raw SQL execution endpoint is not implemented in the backend"
        description="The FastAPI backend exposes natural-language SQL generation and execution via POST /api/query (read-only SQLite guard). Use the generator bar below to run validated queries against the active database; manual edits in the editor are for inspection, formatting, and copying only."
      />

      {/* Generate & Execute via POST /api/query */}
      <Card className="p-4">
        <label
          htmlFor="workspace-nl-prompt"
          className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600"
        >
          Generate &amp; Execute via Backend (`POST /api/query`)
        </label>
        <div className="flex flex-col gap-2 sm:flex-row">
          <input
            id="workspace-nl-prompt"
            type="text"
            value={nlPrompt}
            onChange={(e) => setNlPrompt(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') handleGenerateFromPrompt();
            }}
            placeholder="Ask in English, Hinglish, or Hindi to generate and execute validated SQL..."
            className="flex-1 rounded-md border border-border-subtle bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-navy-700 focus:outline-none"
          />
          <Button
            variant="primary"
            onClick={handleGenerateFromPrompt}
            loading={runMutation.isPending}
          >
            <Play className="h-4 w-4" />
            Generate &amp; Run
          </Button>
        </div>
      </Card>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-4">
        {/* Schema Reference Rail */}
        <Card className="p-4 lg:col-span-1">
          <div className="mb-3 flex items-center gap-2">
            <Database className="h-4 w-4 text-navy-700" />
            <h2 className="text-sm font-semibold text-slate-900">Schema Reference</h2>
          </div>
          {schemaLoading ? (
            <p className="text-xs text-slate-500">Loading schema...</p>
          ) : schema?.tables.length ? (
            <div className="max-h-[420px] space-y-3 overflow-y-auto pr-1">
              {schema.tables.map((table) => (
                <div key={table.name} className="rounded-md border border-border-subtle bg-slate-50 p-2.5">
                  <button
                    type="button"
                    onClick={() => insertSnippet(table.name)}
                    className="flex w-full items-center justify-between text-left text-xs font-semibold text-navy-700 hover:underline"
                    title="Click to insert table name into editor"
                  >
                    <span className="truncate">{table.name}</span>
                    <span className="font-normal text-slate-400">{table.row_count}</span>
                  </button>
                  <ul className="mt-1.5 space-y-1">
                    {table.columns.map((col) => (
                      <li key={col.name}>
                        <button
                          type="button"
                          onClick={() => insertSnippet(col.name)}
                          className="flex w-full items-center justify-between rounded px-1 py-0.5 text-left text-[11px] hover:bg-white"
                          title="Click to insert column name"
                        >
                          <span className="truncate font-mono text-slate-700">
                            {col.name}
                            {col.primary_key && (
                              <span className="ml-1 text-[9px] font-sans font-semibold text-amber-600">
                                PK
                              </span>
                            )}
                          </span>
                          <span className="ml-2 shrink-0 text-[10px] uppercase text-slate-400">
                            {col.type}
                          </span>
                        </button>
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-slate-500">No tables found.</p>
          )}
        </Card>

        {/* Editable SQL Editor + Highlighted Preview */}
        <div className="space-y-4 lg:col-span-3">
          <Card className="overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border-subtle bg-slate-50 px-3.5 py-2.5">
              <div className="flex items-center gap-2">
                <span className="text-xs font-semibold text-slate-800">SQL Scratchpad</span>
                <Badge variant="neutral">Read-Only Preview</Badge>
              </div>
              <div className="flex flex-wrap items-center gap-1.5">
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={!sqlDraft.trim()}
                  onClick={() => setSqlDraft(formatSqlBasic(sqlDraft))}
                >
                  <Sparkles className="h-3.5 w-3.5" />
                  Format
                </Button>
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={!sqlDraft.trim()}
                  onClick={() => void handleCopy()}
                >
                  {copied ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5" />}
                  {copied ? 'Copied' : 'Copy'}
                </Button>
                {latestQuery?.sql && (
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => setSqlDraft(latestQuery.sql)}
                  >
                    <RotateCcw className="h-3.5 w-3.5" />
                    Load Latest
                  </Button>
                )}
                <Button
                  size="sm"
                  variant="ghost"
                  disabled={!sqlDraft}
                  onClick={() => setSqlDraft('')}
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  Clear
                </Button>
              </div>
            </div>

            <div className="flex bg-slate-900 text-xs">
              <div
                aria-hidden="true"
                className="select-none border-r border-slate-800 bg-slate-950/60 px-3 py-3 text-right font-mono leading-6 text-slate-500"
              >
                {Array.from({ length: lineCount }).map((_, idx) => (
                  <div key={idx}>{idx + 1}</div>
                ))}
              </div>
              <textarea
                value={sqlDraft}
                onChange={(e) => setSqlDraft(e.target.value)}
                spellCheck={false}
                aria-label="SQL Editor"
                placeholder="-- Run a natural-language query above to load validated SQLite SQL, or draft SQL here to format and copy."
                className="min-h-[210px] w-full resize-y bg-transparent p-3 font-mono leading-6 text-slate-100 placeholder:text-slate-500 focus:outline-none"
              />
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border-subtle bg-slate-50 px-3.5 py-2 text-[11px] text-slate-500">
              <span>
                Draft edits are local to the editor and are not executed against the backend.
              </span>
              {latestQuery && (
                <span>
                  Last backend execution: {formatLatency(latestQuery.latency_ms)} ·{' '}
                  {latestQuery.row_count} row(s)
                </span>
              )}
            </div>
          </Card>

          {/* Highlighted Read-Only Copy of Last Validated SQL */}
          {latestQuery ? (
            <div className="space-y-4">
              <SqlCodeBlock
                sql={latestQuery.sql}
                title={`Last Backend-Executed SQL (${latestQuery.success ? 'Validated' : 'Rejected'})`}
              />

              <Card className="p-4">
                <h3 className="mb-3 text-sm font-semibold text-slate-900">
                  Last Backend Execution Results
                </h3>
                <DataTable
                  columns={latestQuery.columns}
                  rows={latestQuery.results}
                  exportFilename="sql_workspace_results.csv"
                  compact
                />
              </Card>

              <Card className="p-4">
                <h3 className="mb-3 text-sm font-semibold text-slate-900">
                  Validation &amp; Self-Correction Trace
                </h3>
                <SelfCorrectionTimeline response={latestQuery} />
              </Card>
            </div>
          ) : (
            <EmptyState
              icon={<Play className="h-4 w-4" />}
              title="No backend query executed yet"
              description="Enter a question in the bar above (or run one in AI Analyst) to inspect validated SQL, execution latency, rows, and self-correction attempts."
            />
          )}
        </div>
      </div>
    </div>
  );
}
