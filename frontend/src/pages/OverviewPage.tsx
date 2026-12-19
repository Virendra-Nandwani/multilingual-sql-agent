import { useMemo } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Activity,
  ArrowRight,
  CheckCircle2,
  Clock,
  Database,
  IndianRupee,
  MessageSquareCode,
  RefreshCw,
  ShoppingBag,
  TrendingUp,
  Users,
  XCircle,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { useDashboardSummary, useHealth } from '../hooks/useApi';
import { useAppContext } from '../context/AppContext';
import { extractApiError } from '../api/client';
import {
  formatCompactInr,
  formatLatency,
  formatNumber,
  formatTimestamp,
} from '../utils/format';
import {
  Badge,
  Banner,
  Button,
  Card,
  EmptyState,
  PageHeader,
  SkeletonBlock,
} from '../components/common/ui';
import { KpiCard } from '../components/dashboard/KpiCard';
import { CHART_COLORS } from '../components/charts/ResultChart';

export function OverviewPage() {
  const navigate = useNavigate();
  const { data: health } = useHealth();
  const {
    data: summary,
    isLoading,
    isError,
    error,
    refetch,
  } = useDashboardSummary();
  const { sessionQueries, setLatestQuery } = useAppContext();

  const sessionStats = useMemo(() => {
    const total = sessionQueries.length;
    const succeeded = sessionQueries.filter((q) => q.response.success).length;
    const failed = total - succeeded;
    const avgLatency =
      total > 0
        ? sessionQueries.reduce((acc, q) => acc + q.response.latency_ms, 0) / total
        : null;

    const langCounts: Record<string, number> = { English: 0, Hinglish: 0, Hindi: 0 };
    for (const q of sessionQueries) {
      const lang = q.response.detected_language;
      if (lang in langCounts) langCounts[lang] += 1;
      else langCounts[lang] = (langCounts[lang] ?? 0) + 1;
    }
    const langSeries = Object.entries(langCounts)
      .filter(([, count]) => count > 0)
      .map(([name, value]) => ({ name, value }));

    const activityBuckets = new Map<string, { label: string; success: number; failed: number }>();
    for (const q of [...sessionQueries].reverse()) {
      const d = new Date(q.timestamp);
      const label = d.toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' });
      const prev = activityBuckets.get(label) ?? { label, success: 0, failed: 0 };
      if (q.response.success) prev.success += 1;
      else prev.failed += 1;
      activityBuckets.set(label, prev);
    }
    const activitySeries = Array.from(activityBuckets.values());

    return { total, succeeded, failed, avgLatency, langSeries, activitySeries };
  }, [sessionQueries]);

  const totalDatasetRows = useMemo(() => {
    if (!summary?.table_row_counts) return null;
    return Object.values(summary.table_row_counts).reduce((a, b) => a + b, 0);
  }, [summary]);

  const apiErr = isError ? extractApiError(error) : null;
  const kpis = summary?.kpis ?? {};
  const monthlyTrend = summary?.breakdowns.monthly_trend ?? [];
  const categoryBreakdown = (summary?.breakdowns.by_category ?? []) as Array<
    Record<string, unknown>
  >;
  const paymentBreakdown = summary?.breakdowns.by_payment_method ?? [];
  const cityBreakdown = summary?.breakdowns.by_city ?? [];
  const periodSummary = summary?.breakdowns.period_summary ?? [];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Overview"
        description="Live dataset metrics from the FastAPI backend and query telemetry from your current session."
        actions={
          <>
            <Button variant="secondary" size="sm" onClick={() => void refetch()}>
              <RefreshCw className="h-3.5 w-3.5" />
              Refresh
            </Button>
            <Button variant="primary" size="sm" onClick={() => navigate('/analyst')}>
              <MessageSquareCode className="h-3.5 w-3.5" />
              Open AI Analyst
            </Button>
          </>
        }
      />

      {apiErr && (
        <Banner
          variant="error"
          title="Could not load dashboard summary"
          description={apiErr.message}
          action={
            <Button size="sm" variant="secondary" onClick={() => void refetch()}>
              Retry
            </Button>
          }
        />
      )}

      {/* Session Query Telemetry KPIs */}
      <section aria-labelledby="session-kpis-heading" className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2
            id="session-kpis-heading"
            className="text-xs font-semibold uppercase tracking-wide text-slate-500"
          >
            Query Execution Telemetry (Current Session)
          </h2>
          <Badge variant="neutral">
            Persistent history API unavailable — tracking live session only
          </Badge>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <KpiCard
            label="Total Queries Executed"
            value={formatNumber(sessionStats.total, 0)}
            subtitle="In this browser session"
            icon={<Activity className="h-4 w-4" />}
          />
          <KpiCard
            label="Successful Queries"
            value={formatNumber(sessionStats.succeeded, 0)}
            subtitle={
              sessionStats.total > 0
                ? `${Math.round((sessionStats.succeeded / sessionStats.total) * 100)}% success rate`
                : 'Run a query in AI Analyst'
            }
            icon={<CheckCircle2 className="h-4 w-4 text-emerald-600" />}
          />
          <KpiCard
            label="Failed Queries"
            value={formatNumber(sessionStats.failed, 0)}
            subtitle={
              sessionStats.failed > 0
                ? 'Inspect traces in Query History'
                : 'No failed executions'
            }
            icon={<XCircle className="h-4 w-4 text-rose-500" />}
          />
          <KpiCard
            label="Avg. Execution Time"
            value={sessionStats.avgLatency !== null ? formatLatency(sessionStats.avgLatency) : '—'}
            subtitle={
              sessionStats.total > 0 ? 'End-to-end backend latency' : 'Unavailable until first query'
            }
            icon={<Clock className="h-4 w-4" />}
          />
        </div>
      </section>

      {/* Active Dataset Summary */}
      <section aria-labelledby="dataset-summary-heading" className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2
            id="dataset-summary-heading"
            className="text-xs font-semibold uppercase tracking-wide text-slate-500"
          >
            Active Dataset Summary
          </h2>
          <Link
            to="/data-sources"
            className="inline-flex items-center gap-1 text-xs font-medium text-navy-700 hover:underline"
          >
            Manage data sources
            <ArrowRight className="h-3 w-3" />
          </Link>
        </div>

        {isLoading ? (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {[1, 2, 3, 4].map((i) => (
              <Card key={i} className="p-4">
                <SkeletonBlock className="h-3 w-28" />
                <SkeletonBlock className="mt-3 h-7 w-24" />
                <SkeletonBlock className="mt-2 h-3 w-36" />
              </Card>
            ))}
          </div>
        ) : summary ? (
          <>
            <Card className="p-4">
              <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                <div className="flex items-center gap-3">
                  <div className="flex h-10 w-10 items-center justify-center rounded-md bg-navy-50 text-navy-700">
                    <Database className="h-5 w-5" />
                  </div>
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="text-sm font-semibold text-slate-900">
                        {summary.database_name}
                      </p>
                      <Badge variant="primary">{summary.dataset_type}</Badge>
                      <Badge variant={health?.llm_configured ? 'success' : 'warning'}>
                        {health?.llm_configured ? 'Groq LLM Configured' : 'Groq API Key Missing'}
                      </Badge>
                    </div>
                    <p className="mt-0.5 text-xs text-slate-500">
                      {summary.tables.length} table{summary.tables.length === 1 ? '' : 's'}:{' '}
                      {summary.tables.join(', ') || 'None'}
                      {summary.date_range?.min_date && summary.date_range?.max_date
                        ? ` · ${summary.date_range.min_date} to ${summary.date_range.max_date}`
                        : ''}
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-4 text-right">
                  <div>
                    <p className="text-[11px] uppercase tracking-wide text-slate-400">
                      Total Records
                    </p>
                    <p className="text-lg font-semibold tabular-nums text-slate-900">
                      {totalDatasetRows !== null ? formatNumber(totalDatasetRows, 0) : '—'}
                    </p>
                  </div>
                  <div>
                    <p className="text-[11px] uppercase tracking-wide text-slate-400">Tables</p>
                    <p className="text-lg font-semibold tabular-nums text-slate-900">
                      {summary.tables.length}
                    </p>
                  </div>
                </div>
              </div>
            </Card>

            {/* Retail India Business KPIs & Charts */}
            {summary.is_retail_schema && (
              <>
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
                  <KpiCard
                    label="Total Revenue"
                    value={String(kpis.revenue_formatted ?? formatCompactInr(Number(kpis.revenue)))}
                    subtitle={`Completed: ${String(kpis.completed_revenue_formatted ?? '—')}`}
                    deltaPct={typeof kpis.rev_delta_pct === 'number' ? kpis.rev_delta_pct : null}
                    icon={<IndianRupee className="h-4 w-4" />}
                  />
                  <KpiCard
                    label="Gross Profit"
                    value={String(kpis.profit_formatted ?? formatCompactInr(Number(kpis.profit)))}
                    subtitle={`Margin: ${formatNumber(Number(kpis.margin_pct))}%`}
                    deltaPct={
                      typeof kpis.profit_delta_pct === 'number' ? kpis.profit_delta_pct : null
                    }
                    icon={<TrendingUp className="h-4 w-4" />}
                  />
                  <KpiCard
                    label="Total Orders"
                    value={formatNumber(Number(kpis.total_orders), 0)}
                    subtitle={`Completion rate: ${formatNumber(Number(kpis.completion_rate))}%`}
                    deltaPct={
                      typeof kpis.orders_delta_pct === 'number' ? kpis.orders_delta_pct : null
                    }
                    icon={<ShoppingBag className="h-4 w-4" />}
                  />
                  <KpiCard
                    label="Active Customers"
                    value={formatNumber(Number(kpis.active_customers), 0)}
                    subtitle={`AOV: ${String(kpis.aov_formatted ?? '—')}`}
                    icon={<Users className="h-4 w-4" />}
                  />
                </div>

                <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
                  <Card className="p-4 lg:col-span-2">
                    <div className="mb-3 flex items-center justify-between">
                      <div>
                        <h3 className="text-sm font-semibold text-slate-900">
                          Monthly Revenue &amp; Profit Trend
                        </h3>
                        <p className="text-xs text-slate-500">
                          Live aggregation from `GET /api/dashboard/summary`
                        </p>
                      </div>
                    </div>
                    {monthlyTrend.length > 0 ? (
                      <ResponsiveContainer width="100%" height={270}>
                        <LineChart data={monthlyTrend}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" />
                          <XAxis dataKey="month_label" tick={{ fontSize: 11, fill: '#64748B' }} />
                          <YAxis tick={{ fontSize: 11, fill: '#64748B' }} />
                          <Tooltip
                            contentStyle={{
                              backgroundColor: '#0F172A',
                              border: 'none',
                              borderRadius: '8px',
                              color: '#F8FAFC',
                              fontSize: '12px',
                            }}
                            formatter={(val: unknown, name: string) => [
                              formatCompactInr(Number(val)),
                              name,
                            ]}
                          />
                          <Legend wrapperStyle={{ fontSize: '12px' }} />
                          <Line
                            type="monotone"
                            dataKey="revenue"
                            name="Revenue"
                            stroke="#1E3A8A"
                            strokeWidth={2}
                            dot={{ r: 3 }}
                          />
                          <Line
                            type="monotone"
                            dataKey="profit"
                            name="Profit"
                            stroke="#0F766E"
                            strokeWidth={2}
                            dot={{ r: 3 }}
                          />
                        </LineChart>
                      </ResponsiveContainer>
                    ) : (
                      <p className="py-12 text-center text-xs text-slate-500">
                        No monthly trend data returned.
                      </p>
                    )}
                  </Card>

                  <Card className="p-4">
                    <div className="mb-3">
                      <h3 className="text-sm font-semibold text-slate-900">Payment Methods</h3>
                      <p className="text-xs text-slate-500">Revenue distribution by channel</p>
                    </div>
                    {paymentBreakdown.length > 0 ? (
                      <ResponsiveContainer width="100%" height={270}>
                        <PieChart>
                          <Pie
                            data={paymentBreakdown}
                            dataKey="revenue"
                            nameKey="payment_method"
                            cx="50%"
                            cy="50%"
                            innerRadius={52}
                            outerRadius={88}
                            paddingAngle={2}
                          >
                            {paymentBreakdown.map((entry, idx) => (
                              <Cell
                                key={entry.payment_method}
                                fill={CHART_COLORS[idx % CHART_COLORS.length]}
                              />
                            ))}
                          </Pie>
                          <Tooltip
                            contentStyle={{
                              backgroundColor: '#0F172A',
                              border: 'none',
                              borderRadius: '8px',
                              color: '#F8FAFC',
                              fontSize: '12px',
                            }}
                            formatter={(val: unknown) => [formatCompactInr(Number(val)), 'Revenue']}
                          />
                          <Legend wrapperStyle={{ fontSize: '11px' }} />
                        </PieChart>
                      </ResponsiveContainer>
                    ) : (
                      <p className="py-12 text-center text-xs text-slate-500">
                        No payment breakdown returned.
                      </p>
                    )}
                  </Card>
                </div>

                <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                  <Card className="p-4">
                    <h3 className="mb-1 text-sm font-semibold text-slate-900">
                      Revenue by Category
                    </h3>
                    <p className="mb-3 text-xs text-slate-500">
                      Product category performance across all orders
                    </p>
                    <ResponsiveContainer width="100%" height={240}>
                      <BarChart data={categoryBreakdown}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" vertical={false} />
                        <XAxis dataKey="category" tick={{ fontSize: 11, fill: '#64748B' }} />
                        <YAxis tick={{ fontSize: 11, fill: '#64748B' }} />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: '#0F172A',
                            border: 'none',
                            borderRadius: '8px',
                            color: '#F8FAFC',
                            fontSize: '12px',
                          }}
                          formatter={(val: unknown, name: string) => [
                            formatCompactInr(Number(val)),
                            name,
                          ]}
                        />
                        <Legend wrapperStyle={{ fontSize: '12px' }} />
                        <Bar dataKey="revenue" name="Revenue" fill="#1E3A8A" radius={[4, 4, 0, 0]} />
                        <Bar dataKey="profit" name="Profit" fill="#0F766E" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </Card>

                  <Card className="p-4">
                    <h3 className="mb-1 text-sm font-semibold text-slate-900">
                      Top Cities by Revenue
                    </h3>
                    <p className="mb-3 text-xs text-slate-500">Geographic revenue contribution</p>
                    <ResponsiveContainer width="100%" height={240}>
                      <BarChart data={cityBreakdown.slice(0, 8)} layout="vertical">
                        <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" horizontal={false} />
                        <XAxis type="number" tick={{ fontSize: 11, fill: '#64748B' }} />
                        <YAxis
                          type="category"
                          dataKey="city"
                          width={95}
                          tick={{ fontSize: 11, fill: '#334155' }}
                        />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: '#0F172A',
                            border: 'none',
                            borderRadius: '8px',
                            color: '#F8FAFC',
                            fontSize: '12px',
                          }}
                          formatter={(val: unknown) => [formatCompactInr(Number(val)), 'Revenue']}
                        />
                        <Bar dataKey="revenue" name="Revenue" fill="#1E3A8A" radius={[0, 4, 4, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </Card>
                </div>
              </>
            )}

            {/* Uploaded Multi-Period Summary */}
            {!summary.is_retail_schema && summary.is_multi_period && periodSummary.length > 0 && (
              <Card className="p-4">
                <h3 className="mb-1 text-sm font-semibold text-slate-900">
                  Consolidated Period Trend ({String(kpis.primary_metric ?? 'Metric')})
                </h3>
                <p className="mb-3 text-xs text-slate-500">
                  {formatNumber(Number(kpis.period_count), 0)} uploaded periods consolidated
                </p>
                <ResponsiveContainer width="100%" height={260}>
                  <BarChart data={periodSummary}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" vertical={false} />
                    <XAxis dataKey="report_period" tick={{ fontSize: 11, fill: '#64748B' }} />
                    <YAxis tick={{ fontSize: 11, fill: '#64748B' }} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#0F172A',
                        border: 'none',
                        borderRadius: '8px',
                        color: '#F8FAFC',
                        fontSize: '12px',
                      }}
                    />
                    <Bar
                      dataKey="primary_total"
                      name={String(kpis.primary_metric ?? 'Total')}
                      fill="#1E3A8A"
                      radius={[4, 4, 0, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </Card>
            )}

            {/* Uploaded Generic Dataset KPIs */}
            {!summary.is_retail_schema && !summary.is_multi_period && (
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
                <KpiCard
                  label="Primary Table"
                  value={String(kpis.primary_table ?? '—')}
                  subtitle="Active uploaded table"
                />
                <KpiCard
                  label="Total Rows"
                  value={formatNumber(Number(kpis.total_rows ?? 0), 0)}
                />
                <KpiCard
                  label="Columns (Num / Cat)"
                  value={`${String(kpis.numeric_columns ?? 0)} / ${String(
                    kpis.categorical_columns ?? 0
                  )}`}
                  subtitle={`${String(kpis.total_columns ?? 0)} total columns`}
                />
                <KpiCard
                  label="Missing Values"
                  value={formatNumber(Number(kpis.missing_values ?? 0), 0)}
                />
              </div>
            )}
          </>
        ) : null}
      </section>

      {/* Session Query Activity & Language Distribution */}
      <section className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Card className="p-4 lg:col-span-2">
          <div className="mb-3">
            <h3 className="text-sm font-semibold text-slate-900">Query Activity Over Time</h3>
            <p className="text-xs text-slate-500">
              Successful vs failed executions in this browser session
            </p>
          </div>
          {sessionStats.activitySeries.length > 0 ? (
            <ResponsiveContainer width="100%" height={220}>
              <BarChart data={sessionStats.activitySeries}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" vertical={false} />
                <XAxis dataKey="label" tick={{ fontSize: 11, fill: '#64748B' }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#64748B' }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0F172A',
                    border: 'none',
                    borderRadius: '8px',
                    color: '#F8FAFC',
                    fontSize: '12px',
                  }}
                />
                <Legend wrapperStyle={{ fontSize: '12px' }} />
                <Bar dataKey="success" name="Succeeded" fill="#059669" radius={[4, 4, 0, 0]} />
                <Bar dataKey="failed" name="Failed" fill="#DC2626" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <EmptyState
              className="py-8"
              icon={<Activity className="h-4 w-4" />}
              title="No query activity recorded yet"
              description="Persistent query logs are not exposed by the backend. Execute questions in AI Analyst to populate live session activity."
              action={
                <Button size="sm" variant="secondary" onClick={() => navigate('/analyst')}>
                  Ask a Question
                </Button>
              }
            />
          )}
        </Card>

        <Card className="p-4">
          <div className="mb-3">
            <h3 className="text-sm font-semibold text-slate-900">Language Distribution</h3>
            <p className="text-xs text-slate-500">Detected languages (current session)</p>
          </div>
          {sessionStats.langSeries.length > 0 ? (
            <ResponsiveContainer width="100%" height={220}>
              <PieChart>
                <Pie
                  data={sessionStats.langSeries}
                  dataKey="value"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  innerRadius={45}
                  outerRadius={75}
                >
                  {sessionStats.langSeries.map((entry, idx) => (
                    <Cell key={entry.name} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0F172A',
                    border: 'none',
                    borderRadius: '8px',
                    color: '#F8FAFC',
                    fontSize: '12px',
                  }}
                />
                <Legend wrapperStyle={{ fontSize: '12px' }} />
              </PieChart>
            </ResponsiveContainer>
          ) : (
            <EmptyState
              className="py-8"
              icon={<MessageSquareCode className="h-4 w-4" />}
              title="No language data yet"
              description="Supports English, Hinglish, and Hindi (Devanagari). Run queries to view breakdown."
            />
          )}
        </Card>
      </section>

      {/* Recent Queries Table */}
      <Card className="p-4">
        <div className="mb-3 flex items-center justify-between">
          <div>
            <h3 className="text-sm font-semibold text-slate-900">Recent Queries</h3>
            <p className="text-xs text-slate-500">Most recent executions in your current session</p>
          </div>
          <Link
            to="/history"
            className="inline-flex items-center gap-1 text-xs font-medium text-navy-700 hover:underline"
          >
            View all history
            <ArrowRight className="h-3 w-3" />
          </Link>
        </div>

        {sessionQueries.length === 0 ? (
          <EmptyState
            className="py-8"
            icon={<Clock className="h-4 w-4" />}
            title="No queries executed in this session"
            description="Submit a question in English, Hinglish, or Hindi via AI Analyst to see live execution records here."
          />
        ) : (
          <div className="overflow-x-auto rounded-lg border border-border-subtle">
            <table className="min-w-full divide-y divide-border-subtle text-left text-sm">
              <thead className="bg-slate-50 text-[11px] font-semibold uppercase tracking-wide text-slate-600">
                <tr>
                  <th className="px-4 py-2.5">Query</th>
                  <th className="px-4 py-2.5">Language</th>
                  <th className="px-4 py-2.5">Status</th>
                  <th className="px-4 py-2.5">Duration</th>
                  <th className="px-4 py-2.5">Timestamp</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border-subtle bg-white">
                {sessionQueries.slice(0, 6).map((item) => (
                  <tr
                    key={item.id}
                    onClick={() => {
                      setLatestQuery(item.response);
                      navigate('/analyst');
                    }}
                    className="cursor-pointer transition-colors hover:bg-slate-50"
                  >
                    <td className="max-w-md truncate px-4 py-2.5 font-medium text-slate-900">
                      {item.response.question}
                    </td>
                    <td className="px-4 py-2.5">
                      <Badge variant="primary">{item.response.detected_language}</Badge>
                    </td>
                    <td className="px-4 py-2.5">
                      <Badge variant={item.response.success ? 'success' : 'error'}>
                        {item.response.success
                          ? item.response.self_corrected
                            ? 'Recovered'
                            : 'Success'
                          : 'Failed'}
                      </Badge>
                    </td>
                    <td className="px-4 py-2.5 tabular-nums text-xs text-slate-600">
                      {formatLatency(item.response.latency_ms)}
                    </td>
                    <td className="px-4 py-2.5 text-xs text-slate-500">
                      {formatTimestamp(item.timestamp)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
