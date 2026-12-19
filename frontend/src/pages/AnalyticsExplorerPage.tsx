import { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { BarChart3, MessageSquareCode } from 'lucide-react';
import { useDashboardSummary } from '../hooks/useApi';
import { useAppContext } from '../context/AppContext';
import type { ChartTypeOption } from '../types/api';
import {
  Badge,
  Button,
  Card,
  EmptyState,
  PageHeader,
} from '../components/common/ui';
import { ResultChart } from '../components/charts/ResultChart';
import { DataTable } from '../components/tables/DataTable';

interface DataSourceOption {
  id: string;
  label: string;
  origin: 'query' | 'dashboard';
  columns: string[];
  rows: Record<string, unknown>[];
  defaultChart: ChartTypeOption;
}

function getNumericColumns(columns: string[], rows: Record<string, unknown>[]): string[] {
  return columns.filter((col) =>
    rows.some((row) => {
      const val = row[col];
      return typeof val === 'number' && !Number.isNaN(val);
    })
  );
}

export function AnalyticsExplorerPage() {
  const navigate = useNavigate();
  const { data: summary } = useDashboardSummary();
  const { sessionQueries, preferences } = useAppContext();

  const sources = useMemo<DataSourceOption[]>(() => {
    const list: DataSourceOption[] = [];

    sessionQueries.forEach((entry, idx) => {
      if (entry.response.success && entry.response.results.length > 0 && entry.response.columns.length >= 2) {
        const rec = entry.response.chart_recommendation?.recommended_type?.toLowerCase();
        const mapped: ChartTypeOption =
          rec === 'line' || rec === 'area' || rec === 'pie' || rec === 'horizontal_bar'
            ? rec
            : 'bar';
        list.push({
          id: `query-${entry.id}`,
          label: `Query #${sessionQueries.length - idx}: ${entry.response.question.slice(0, 52)}${
            entry.response.question.length > 52 ? '…' : ''
          }`,
          origin: 'query',
          columns: entry.response.columns,
          rows: entry.response.results,
          defaultChart: mapped,
        });
      }
    });

    if (summary) {
      const bd = summary.breakdowns;
      if (Array.isArray(bd.monthly_trend) && bd.monthly_trend.length > 0) {
        list.push({
          id: 'dash-monthly',
          label: 'Dashboard: Monthly Trend',
          origin: 'dashboard',
          columns: ['month_label', 'revenue', 'profit', 'orders'],
          rows: bd.monthly_trend as unknown as Record<string, unknown>[],
          defaultChart: 'line',
        });
      }
      if (Array.isArray(bd.by_category) && bd.by_category.length > 0) {
        const sample = bd.by_category[0] as Record<string, unknown>;
        list.push({
          id: 'dash-category',
          label: 'Dashboard: By Category',
          origin: 'dashboard',
          columns: Object.keys(sample),
          rows: bd.by_category as Record<string, unknown>[],
          defaultChart: 'bar',
        });
      }
      if (Array.isArray(bd.by_city) && bd.by_city.length > 0) {
        list.push({
          id: 'dash-city',
          label: 'Dashboard: By City',
          origin: 'dashboard',
          columns: ['city', 'state', 'revenue', 'profit', 'orders', 'customers'],
          rows: bd.by_city as unknown as Record<string, unknown>[],
          defaultChart: 'horizontal_bar',
        });
      }
      if (Array.isArray(bd.by_payment_method) && bd.by_payment_method.length > 0) {
        list.push({
          id: 'dash-payment',
          label: 'Dashboard: Payment Methods',
          origin: 'dashboard',
          columns: ['payment_method', 'revenue', 'orders'],
          rows: bd.by_payment_method as unknown as Record<string, unknown>[],
          defaultChart: 'pie',
        });
      }
      if (Array.isArray(bd.by_status) && bd.by_status.length > 0) {
        list.push({
          id: 'dash-status',
          label: 'Dashboard: Order Status',
          origin: 'dashboard',
          columns: ['status', 'orders', 'revenue'],
          rows: bd.by_status as unknown as Record<string, unknown>[],
          defaultChart: 'bar',
        });
      }
      if (Array.isArray(bd.period_summary) && bd.period_summary.length > 0) {
        list.push({
          id: 'dash-periods',
          label: 'Dashboard: Consolidated Period Summary',
          origin: 'dashboard',
          columns: Object.keys(bd.period_summary[0] as unknown as Record<string, unknown>),
          rows: bd.period_summary as unknown as Record<string, unknown>[],
          defaultChart: 'bar',
        });
      }
    }

    return list;
  }, [sessionQueries, summary]);

  const [selectedSourceId, setSelectedSourceId] = useState<string>('');
  const [chartType, setChartType] = useState<ChartTypeOption>(preferences.defaultChartType);
  const [xAxis, setXAxis] = useState<string>('');
  const [yAxis, setYAxis] = useState<string>('');

  const activeSource = useMemo(
    () => sources.find((s) => s.id === selectedSourceId) ?? sources[0] ?? null,
    [sources, selectedSourceId]
  );

  useEffect(() => {
    if (!activeSource) return;
    if (selectedSourceId !== activeSource.id) {
      setSelectedSourceId(activeSource.id);
    }
    const numCols = getNumericColumns(activeSource.columns, activeSource.rows);
    setChartType(activeSource.defaultChart);
    setXAxis(activeSource.columns[0] ?? '');
    setYAxis(numCols[0] ?? activeSource.columns[1] ?? activeSource.columns[0] ?? '');
  }, [activeSource?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  const numericColumns = useMemo(
    () => (activeSource ? getNumericColumns(activeSource.columns, activeSource.rows) : []),
    [activeSource]
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title="Analytics Explorer"
        description="Build interactive charts directly from live query results and dashboard breakdowns."
        actions={
          <Button variant="primary" size="sm" onClick={() => navigate('/analyst')}>
            <MessageSquareCode className="h-3.5 w-3.5" />
            Run New Query
          </Button>
        }
      />

      {!activeSource ? (
        <EmptyState
          icon={<BarChart3 className="h-5 w-5" />}
          title="No compatible data available to chart"
          description="Execute a query in AI Analyst or ensure the backend dashboard summary endpoint is reachable."
          action={
            <Button variant="primary" size="sm" onClick={() => navigate('/analyst')}>
              Open AI Analyst
            </Button>
          }
        />
      ) : (
        <>
          <Card className="p-4">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <div>
                <label
                  htmlFor="explorer-source"
                  className="mb-1 block text-xs font-medium text-slate-600"
                >
                  Data Series
                </label>
                <select
                  id="explorer-source"
                  value={activeSource.id}
                  onChange={(e) => setSelectedSourceId(e.target.value)}
                  className="w-full rounded-md border border-border-subtle bg-white px-2.5 py-2 text-xs text-slate-800 focus:border-navy-700 focus:outline-none"
                >
                  {sources.map((src) => (
                    <option key={src.id} value={src.id}>
                      {src.label}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label
                  htmlFor="explorer-chart-type"
                  className="mb-1 block text-xs font-medium text-slate-600"
                >
                  Chart Type
                </label>
                <select
                  id="explorer-chart-type"
                  value={chartType}
                  onChange={(e) => setChartType(e.target.value as ChartTypeOption)}
                  className="w-full rounded-md border border-border-subtle bg-white px-2.5 py-2 text-xs text-slate-800 focus:border-navy-700 focus:outline-none"
                >
                  <option value="bar">Bar Chart</option>
                  <option value="horizontal_bar">Horizontal Bar</option>
                  <option value="line">Line Chart</option>
                  <option value="area">Area Chart</option>
                  <option value="pie">Pie / Donut</option>
                </select>
              </div>

              <div>
                <label
                  htmlFor="explorer-x"
                  className="mb-1 block text-xs font-medium text-slate-600"
                >
                  X / Dimension Axis
                </label>
                <select
                  id="explorer-x"
                  value={xAxis}
                  onChange={(e) => setXAxis(e.target.value)}
                  className="w-full rounded-md border border-border-subtle bg-white px-2.5 py-2 text-xs text-slate-800 focus:border-navy-700 focus:outline-none"
                >
                  {activeSource.columns.map((col) => (
                    <option key={col} value={col}>
                      {col}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label
                  htmlFor="explorer-y"
                  className="mb-1 block text-xs font-medium text-slate-600"
                >
                  Y / Metric Axis
                </label>
                <select
                  id="explorer-y"
                  value={yAxis}
                  onChange={(e) => setYAxis(e.target.value)}
                  className="w-full rounded-md border border-border-subtle bg-white px-2.5 py-2 text-xs text-slate-800 focus:border-navy-700 focus:outline-none"
                >
                  {(numericColumns.length > 0 ? numericColumns : activeSource.columns).map(
                    (col) => (
                      <option key={col} value={col}>
                        {col}
                      </option>
                    )
                  )}
                </select>
              </div>
            </div>
          </Card>

          <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
            <Card className="p-5 xl:col-span-7">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-sm font-semibold text-slate-900">{activeSource.label}</h2>
                  <p className="text-xs text-slate-500">
                    Plotting <span className="font-mono text-slate-700">{yAxis}</span> by{' '}
                    <span className="font-mono text-slate-700">{xAxis}</span>
                  </p>
                </div>
                <Badge variant={activeSource.origin === 'query' ? 'teal' : 'primary'}>
                  {activeSource.origin === 'query' ? 'Query Result' : 'Backend Summary'}
                </Badge>
              </div>

              {numericColumns.length > 0 ? (
                <ResultChart
                  data={activeSource.rows}
                  chartType={chartType}
                  xAxis={xAxis}
                  yAxis={yAxis}
                  height={360}
                />
              ) : (
                <EmptyState
                  icon={<BarChart3 className="h-4 w-4" />}
                  title="No numeric columns found"
                  description="This result set contains only non-numeric fields and cannot be charted."
                />
              )}
            </Card>

            <Card className="p-5 xl:col-span-5">
              <h2 className="mb-3 text-sm font-semibold text-slate-900">Underlying Data</h2>
              <DataTable
                columns={activeSource.columns}
                rows={activeSource.rows}
                pageSize={10}
                exportFilename="analytics_explorer.csv"
                compact
              />
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
