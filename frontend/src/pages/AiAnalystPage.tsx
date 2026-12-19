import { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import {
  BarChart3,
  CheckCircle2,
  Code2,
  GitBranch,
  Languages,
  Play,
  RefreshCw,
  Table2,
  TerminalSquare,
} from 'lucide-react';
import { useHealth, useRunQuery, useSchema } from '../hooks/useApi';
import { useAppContext } from '../context/AppContext';
import { extractApiError } from '../api/client';
import type { ChartTypeOption, LanguageOption } from '../types/api';
import { cn, formatLatency } from '../utils/format';
import {
  Badge,
  Banner,
  Button,
  Card,
  EmptyState,
  PageHeader,
} from '../components/common/ui';
import { DataTable } from '../components/tables/DataTable';
import { SqlCodeBlock } from '../components/query/SqlCodeBlock';
import { SelfCorrectionTimeline } from '../components/query/SelfCorrectionTimeline';
import { ResultChart } from '../components/charts/ResultChart';

const querySchema = z.object({
  question: z
    .string()
    .trim()
    .min(1, 'Enter a business question to analyze.')
    .max(1000, 'Question must be 1,000 characters or fewer.'),
  language: z.enum(['auto', 'English', 'Hinglish', 'Hindi']),
  summarize: z.boolean(),
  maxRetries: z.number().int().min(0).max(5),
});

type QueryFormValues = z.infer<typeof querySchema>;

type ResultTab = 'table' | 'chart' | 'sql' | 'trace';

const RETAIL_PROMPTS: Array<{ lang: string; text: string }> = [
  { lang: 'English', text: 'Show me the top 10 products by revenue.' },
  { lang: 'Hinglish', text: 'Top 10 products revenue ke according dikhao.' },
  { lang: 'Hindi', text: 'सबसे ज्यादा राजस्व वाले 10 उत्पाद दिखाओ।' },
  { lang: 'English', text: 'Which city generated the highest completed sales revenue?' },
  { lang: 'Hinglish', text: 'Pichle 3 mahine me sabse zyada bikri kis category me hui?' },
  { lang: 'Hindi', text: 'हर प्रोडक्ट कैटेगरी की कुल पूरी हुई बिक्री दिखाओ।' },
];

const GENERIC_PROMPTS: Array<{ lang: string; text: string }> = [
  { lang: 'English', text: 'Show the top 10 rows and key summary metrics from the dataset.' },
  { lang: 'Hinglish', text: 'Dataset mein sabse zyada values kis category mein hain?' },
  { lang: 'Hindi', text: 'पूरे डेटासेट में कुल रिकॉर्ड और मुख्य संख्याओं का सारांश दिखाओ।' },
];

function normalizeChartType(raw: string): ChartTypeOption {
  const lower = raw.toLowerCase();
  if (lower === 'bar') return 'bar';
  if (lower === 'horizontal_bar') return 'horizontal_bar';
  if (lower === 'line') return 'line';
  if (lower === 'area') return 'area';
  if (lower === 'pie') return 'pie';
  return 'table';
}

export function AiAnalystPage() {
  const navigate = useNavigate();
  const { data: health } = useHealth();
  const { data: schema } = useSchema(1);
  const {
    preferences,
    latestQuery,
    recordQueryResult,
    pushToast,
  } = useAppContext();

  const runMutation = useRunQuery();
  const [activeTab, setActiveTab] = useState<ResultTab>('table');
  const [chartType, setChartType] = useState<ChartTypeOption>(preferences.defaultChartType);
  const [xAxis, setXAxis] = useState<string>('');
  const [yAxis, setYAxis] = useState<string>('');

  const {
    register,
    handleSubmit,
    setValue,
    getValues,
    formState: { errors },
  } = useForm<QueryFormValues>({
    resolver: zodResolver(querySchema),
    defaultValues: {
      question: '',
      language: preferences.defaultLanguage,
      summarize: preferences.defaultSummarize,
      maxRetries: preferences.defaultMaxRetries,
    },
  });

  useEffect(() => {
    if (!latestQuery) return;
    const rec = latestQuery.chart_recommendation;
    setChartType(normalizeChartType(rec?.recommended_type || latestQuery.chart_type));
    setXAxis(rec?.x_axis || latestQuery.columns[0] || '');
    setYAxis(
      rec?.y_axis ||
        rec?.numeric_columns?.[0] ||
        latestQuery.columns[1] ||
        latestQuery.columns[0] ||
        ''
    );
  }, [latestQuery]);

  const suggestedPrompts = schema?.is_retail_schema === false ? GENERIC_PROMPTS : RETAIL_PROMPTS;
  const mutationError =
    runMutation.isError && !runMutation.isPending && !runMutation.isSuccess
      ? extractApiError(runMutation.error)
      : null;

  const canRenderChart = useMemo(() => {
    if (!latestQuery || !latestQuery.success) return false;
    return (
      latestQuery.results.length > 0 &&
      latestQuery.columns.length >= 2 &&
      (latestQuery.chart_recommendation?.numeric_columns?.length ?? 0) > 0
    );
  }, [latestQuery]);

  const onSubmit = (values: QueryFormValues) => {
    if (runMutation.isPending) return;
    runMutation.reset();

    runMutation.mutate(
      {
        question: values.question,
        language: values.language as LanguageOption,
        summarize: values.summarize,
        max_retries: values.maxRetries,
      },
      {
        onSuccess: (res) => {
          recordQueryResult(res);
          setActiveTab(res.success ? 'table' : 'trace');
          if (res.success) {
            pushToast({
              title: res.self_corrected
                ? 'Query succeeded after self-correction'
                : 'Query executed successfully',
              description: `${res.row_count.toLocaleString('en-IN')} row(s) in ${formatLatency(
                res.latency_ms
              )}`,
              variant: res.self_corrected ? 'warning' : 'success',
            });
          } else {
            pushToast({
              title: 'Query could not be completed',
              description: res.error || 'Inspect the execution trace for details.',
              variant: 'error',
            });
          }
        },
        onError: (err) => {
          const info = extractApiError(err);
          pushToast({
            title: 'Query request failed',
            description: info.message,
            variant: 'error',
          });
        },
      }
    );
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="AI Analyst"
        description="Translate English, Hinglish, or Hindi questions into validated, self-correcting SQLite queries."
        actions={
          latestQuery && (
            <>
              <Button variant="secondary" size="sm" onClick={() => navigate('/sql-workspace')}>
                <TerminalSquare className="h-3.5 w-3.5" />
                SQL Workspace
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => navigate('/analytics')}
                disabled={!canRenderChart}
              >
                <BarChart3 className="h-3.5 w-3.5" />
                Open in Analytics
              </Button>
            </>
          )
        }
      />

      {health && !health.llm_configured && (
        <Banner
          variant="warning"
          title="GROQ_API_KEY is not configured on the backend"
          description="Set GROQ_API_KEY in backend/.env and restart FastAPI to execute live natural-language queries."
        />
      )}

      {/* Query Composer */}
      <Card className="p-5">
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div>
            <label
              htmlFor="analyst-question"
              className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600"
            >
              Analytical Question
            </label>
            <textarea
              id="analyst-question"
              rows={3}
              {...register('question')}
              placeholder='e.g., "Show me the top 10 products by revenue." or "Pichle 3 mahine me sabse zyada bikri kis city me hui?"'
              className="w-full resize-y rounded-lg border border-border-subtle bg-white px-3.5 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-navy-700 focus:outline-none"
            />
            {errors.question && (
              <p className="mt-1 text-xs text-rose-600">{errors.question.message}</p>
            )}
          </div>

          <div className="flex flex-col gap-3 lg:flex-row lg:items-end lg:justify-between">
            <div className="flex flex-wrap items-end gap-3">
              <div>
                <label
                  htmlFor="analyst-language"
                  className="mb-1 block text-xs font-medium text-slate-600"
                >
                  <span className="inline-flex items-center gap-1">
                    <Languages className="h-3.5 w-3.5 text-slate-400" />
                    Language
                  </span>
                </label>
                <select
                  id="analyst-language"
                  {...register('language')}
                  className="rounded-md border border-border-subtle bg-white px-3 py-2 text-sm text-slate-800 focus:border-navy-700 focus:outline-none"
                >
                  <option value="auto">Auto-detect</option>
                  <option value="English">English</option>
                  <option value="Hinglish">Hinglish</option>
                  <option value="Hindi">Hindi (Devanagari)</option>
                </select>
              </div>

              <div>
                <label
                  htmlFor="analyst-retries"
                  className="mb-1 block text-xs font-medium text-slate-600"
                >
                  Max Self-Correction Retries
                </label>
                <select
                  id="analyst-retries"
                  {...register('maxRetries', { valueAsNumber: true })}
                  className="rounded-md border border-border-subtle bg-white px-3 py-2 text-sm text-slate-800 focus:border-navy-700 focus:outline-none"
                >
                  {[0, 1, 2, 3, 4, 5].map((n) => (
                    <option key={n} value={n}>
                      {n} {n === 1 ? 'retry' : 'retries'}
                    </option>
                  ))}
                </select>
              </div>

              <label className="flex cursor-pointer items-center gap-2 rounded-md border border-border-subtle bg-slate-50 px-3 py-2 text-xs font-medium text-slate-700">
                <input
                  type="checkbox"
                  {...register('summarize')}
                  className="h-3.5 w-3.5 rounded border-slate-300 text-navy-700 focus:ring-navy-700"
                />
                Generate summary answer
              </label>
            </div>

            <Button type="submit" variant="primary" loading={runMutation.isPending}>
              <Play className="h-4 w-4" />
              {runMutation.isPending ? 'Analyzing...' : 'Run Query'}
            </Button>
          </div>
        </form>

        {/* Suggested prompts */}
        <div className="mt-4 border-t border-border-subtle pt-3.5">
          <p className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-slate-400">
            Suggested Questions
          </p>
          <div className="flex flex-wrap gap-2">
            {suggestedPrompts.map((item) => (
              <button
                key={item.text}
                type="button"
                disabled={runMutation.isPending}
                onClick={() => setValue('question', item.text, { shouldValidate: true })}
                className="inline-flex items-center gap-1.5 rounded-md border border-border-subtle bg-slate-50 px-2.5 py-1.5 text-left text-xs text-slate-700 transition-colors hover:border-navy-100 hover:bg-navy-50 hover:text-navy-800 disabled:cursor-not-allowed disabled:opacity-60"
              >
                <span className="rounded bg-white px-1.5 py-0.5 text-[10px] font-semibold text-slate-500">
                  {item.lang}
                </span>
                <span className="line-clamp-1">{item.text}</span>
              </button>
            ))}
          </div>
        </div>
      </Card>

      {mutationError && (
        <Banner
          variant="error"
          title={`Request failed (${mutationError.errorCode}${
            mutationError.statusCode ? ` · HTTP ${mutationError.statusCode}` : ''
          })`}
          description={`${mutationError.message} Your question has been kept in the input above so you can retry.`}
          action={
            <Button
              size="sm"
              variant="secondary"
              disabled={runMutation.isPending}
              onClick={() => onSubmit(getValues())}
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Retry
            </Button>
          }
        />
      )}

      {/* Results & Inspection Workspace */}
      {latestQuery ? (
        <div className="space-y-4">
          {/* Answer Summary Card */}
          <Card className="p-5">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="space-y-1">
                <p className="text-xs font-medium text-slate-500">Question</p>
                <h2 className="text-base font-semibold text-slate-900">{latestQuery.question}</h2>
              </div>
              <div className="flex flex-wrap items-center gap-1.5">
                <Badge variant="primary">{latestQuery.detected_language}</Badge>
                <Badge variant={latestQuery.success ? 'success' : 'error'}>
                  {latestQuery.success ? (
                    <>
                      <CheckCircle2 className="h-3 w-3" />
                      Success
                    </>
                  ) : (
                    'Failed'
                  )}
                </Badge>
                {latestQuery.self_corrected && (
                  <Badge variant="warning">
                    <RefreshCw className="h-3 w-3" />
                    Self-Corrected
                  </Badge>
                )}
                <Badge variant="neutral">
                  {latestQuery.attempts_count} attempt
                  {latestQuery.attempts_count === 1 ? '' : 's'}
                </Badge>
                <Badge variant="neutral">{formatLatency(latestQuery.latency_ms)}</Badge>
                <Badge variant="neutral">
                  {latestQuery.total_tokens.toLocaleString('en-IN')} tokens
                </Badge>
              </div>
            </div>

            {latestQuery.answer && (
              <div
                className={cn(
                  'mt-4 rounded-lg border px-4 py-3 text-sm leading-relaxed',
                  latestQuery.success
                    ? 'border-emerald-200 bg-emerald-50/70 text-emerald-950'
                    : 'border-rose-200 bg-rose-50/70 text-rose-950'
                )}
              >
                {latestQuery.answer}
              </div>
            )}

            {latestQuery.error && (
              <div className="mt-3 rounded-lg border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs text-rose-800">
                <span className="font-semibold">Error:</span> {latestQuery.error}
              </div>
            )}
          </Card>

          {/* Tabbed Inspection Panel */}
          <Card className="overflow-hidden">
            <div className="flex flex-wrap items-center gap-1 border-b border-border-subtle bg-slate-50 px-3 pt-2">
              {(
                [
                  { id: 'table', label: 'Results Table', icon: Table2 },
                  { id: 'chart', label: 'Visualization', icon: BarChart3 },
                  { id: 'sql', label: 'Generated SQL', icon: Code2 },
                  {
                    id: 'trace',
                    label: `Execution Trace (${latestQuery.attempts_count})`,
                    icon: GitBranch,
                  },
                ] as const
              ).map(({ id, label, icon: Icon }) => (
                <button
                  key={id}
                  type="button"
                  onClick={() => setActiveTab(id)}
                  className={cn(
                    'inline-flex items-center gap-1.5 rounded-t-md border-b-2 px-3 py-2 text-xs font-semibold transition-colors',
                    activeTab === id
                      ? 'border-navy-700 bg-white text-navy-700'
                      : 'border-transparent text-slate-500 hover:text-slate-800'
                  )}
                >
                  <Icon className="h-3.5 w-3.5" />
                  {label}
                </button>
              ))}
            </div>

            <div className="p-5">
              {activeTab === 'table' && (
                <>
                  {latestQuery.chart_recommendation?.is_single_metric &&
                  latestQuery.results.length === 1 &&
                  latestQuery.columns.length === 1 ? (
                    <div className="space-y-4">
                      <div className="rounded-lg border border-border-subtle bg-slate-50 p-6 text-center">
                        <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                          {latestQuery.columns[0]}
                        </p>
                        <p className="mt-2 text-3xl font-bold tabular-nums text-navy-700">
                          {String(latestQuery.results[0][latestQuery.columns[0]] ?? '—')}
                        </p>
                      </div>
                      <DataTable
                        columns={latestQuery.columns}
                        rows={latestQuery.results}
                        exportFilename="analyst_result.csv"
                      />
                    </div>
                  ) : (
                    <DataTable
                      columns={latestQuery.columns}
                      rows={latestQuery.results}
                      exportFilename="analyst_result.csv"
                      emptyMessage={
                        latestQuery.success
                          ? 'Query executed successfully and returned 0 rows.'
                          : 'No results available because the query did not succeed.'
                      }
                    />
                  )}
                </>
              )}

              {activeTab === 'chart' && (
                <>
                  {canRenderChart ? (
                    <div className="space-y-4">
                      <div className="flex flex-wrap items-end gap-3 rounded-lg border border-border-subtle bg-slate-50 p-3">
                        <div>
                          <label className="mb-1 block text-[11px] font-medium text-slate-500">
                            Chart Type
                          </label>
                          <select
                            value={chartType}
                            onChange={(e) => setChartType(e.target.value as ChartTypeOption)}
                            className="rounded-md border border-border-subtle bg-white px-2.5 py-1.5 text-xs text-slate-800"
                          >
                            <option value="bar">Bar Chart</option>
                            <option value="horizontal_bar">Horizontal Bar</option>
                            <option value="line">Line Chart</option>
                            <option value="area">Area Chart</option>
                            <option value="pie">Pie / Donut</option>
                          </select>
                        </div>
                        <div>
                          <label className="mb-1 block text-[11px] font-medium text-slate-500">
                            X / Category Axis
                          </label>
                          <select
                            value={xAxis}
                            onChange={(e) => setXAxis(e.target.value)}
                            className="rounded-md border border-border-subtle bg-white px-2.5 py-1.5 text-xs text-slate-800"
                          >
                            {latestQuery.columns.map((col) => (
                              <option key={col} value={col}>
                                {col}
                              </option>
                            ))}
                          </select>
                        </div>
                        <div>
                          <label className="mb-1 block text-[11px] font-medium text-slate-500">
                            Y / Value Axis
                          </label>
                          <select
                            value={yAxis}
                            onChange={(e) => setYAxis(e.target.value)}
                            className="rounded-md border border-border-subtle bg-white px-2.5 py-1.5 text-xs text-slate-800"
                          >
                            {latestQuery.columns.map((col) => (
                              <option key={col} value={col}>
                                {col}
                              </option>
                            ))}
                          </select>
                        </div>
                        <Badge variant="teal" className="ml-auto">
                          Recommended: {latestQuery.chart_recommendation.recommended_type}
                        </Badge>
                      </div>

                      <ResultChart
                        data={latestQuery.results}
                        chartType={chartType}
                        xAxis={xAxis}
                        yAxis={yAxis}
                        height={340}
                      />
                    </div>
                  ) : (
                    <EmptyState
                      icon={<BarChart3 className="h-4 w-4" />}
                      title="Visualization not applicable for this result"
                      description="Charts require at least one numeric metric column and a second dimension column. View the tabular output instead."
                    />
                  )}
                </>
              )}

              {activeTab === 'sql' && (
                <div className="space-y-3">
                  <SqlCodeBlock sql={latestQuery.sql} title="Final Validated SQLite Query" />
                  <p className="text-xs text-slate-500">
                    All queries are validated server-side as single read-only{' '}
                    <code className="rounded bg-slate-100 px-1 py-0.5 text-slate-700">SELECT</code>{' '}
                    or <code className="rounded bg-slate-100 px-1 py-0.5 text-slate-700">WITH</code>{' '}
                    statements before execution.
                  </p>
                </div>
              )}

              {activeTab === 'trace' && <SelfCorrectionTimeline response={latestQuery} />}
            </div>
          </Card>
        </div>
      ) : (
        <EmptyState
          icon={<Code2 className="h-5 w-5" />}
          title="Ready to analyze your data"
          description="Submit a question above in English, Hinglish, or Hindi. Generated SQL, structured results, charts, and self-correction traces returned by the backend will appear here."
        />
      )}
    </div>
  );
}
