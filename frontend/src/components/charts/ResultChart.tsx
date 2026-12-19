import {
  Area,
  AreaChart,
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
import type { ChartTypeOption } from '../../types/api';
import { formatNumber } from '../../utils/format';

export const CHART_COLORS = [
  '#1E3A8A', // Deep Navy
  '#0F766E', // Muted Teal
  '#2563EB', // Royal Blue
  '#059669', // Emerald
  '#D97706', // Amber
  '#475569', // Slate
  '#6366F1', // Indigo
  '#64748B', // Muted Grey
];

interface ResultChartProps {
  data: Record<string, unknown>[];
  chartType: ChartTypeOption;
  xAxis: string;
  yAxis: string;
  height?: number;
}

function toNumeric(val: unknown): number | null {
  if (typeof val === 'number' && !Number.isNaN(val)) return val;
  if (typeof val === 'string' && val.trim() !== '') {
    const parsed = Number(val);
    return Number.isNaN(parsed) ? null : parsed;
  }
  return null;
}

export function ResultChart({
  data,
  chartType,
  xAxis,
  yAxis,
  height = 320,
}: ResultChartProps) {
  if (!data.length || !xAxis || !yAxis || chartType === 'table') {
    return null;
  }

  const normalized = data
    .map((row) => ({
      ...row,
      __x: row[xAxis] === null || row[xAxis] === undefined ? 'NULL' : String(row[xAxis]),
      __y: toNumeric(row[yAxis]),
    }))
    .filter((row) => row.__y !== null);

  if (normalized.length === 0) {
    return (
      <div className="flex h-56 items-center justify-center rounded-lg border border-dashed border-border-strong bg-slate-50 px-4 text-center text-xs text-slate-500">
        The selected Y-axis column ({yAxis}) does not contain numeric values suitable for charting.
      </div>
    );
  }

  const commonTooltip = (
    <Tooltip
      contentStyle={{
        backgroundColor: '#0F172A',
        border: 'none',
        borderRadius: '8px',
        color: '#F8FAFC',
        fontSize: '12px',
      }}
      itemStyle={{ color: '#F8FAFC' }}
      labelStyle={{ color: '#CBD5E1', marginBottom: '4px' }}
      formatter={(value: unknown) => [
        typeof value === 'number' ? formatNumber(value) : String(value ?? '—'),
        yAxis,
      ]}
    />
  );

  if (chartType === 'pie') {
    const pieData = normalized.slice(0, 10).map((item) => ({
      name: item.__x,
      value: Math.max(0, item.__y ?? 0),
    }));
    return (
      <ResponsiveContainer width="100%" height={height}>
        <PieChart>
          <Pie
            data={pieData}
            dataKey="value"
            nameKey="name"
            cx="50%"
            cy="50%"
            innerRadius={62}
            outerRadius={105}
            paddingAngle={2}
          >
            {pieData.map((entry, index) => (
              <Cell key={entry.name + index} fill={CHART_COLORS[index % CHART_COLORS.length]} />
            ))}
          </Pie>
          {commonTooltip}
          <Legend wrapperStyle={{ fontSize: '12px' }} />
        </PieChart>
      </ResponsiveContainer>
    );
  }

  if (chartType === 'horizontal_bar') {
    return (
      <ResponsiveContainer width="100%" height={Math.max(height, Math.min(520, normalized.length * 30 + 60))}>
        <BarChart
          data={normalized.slice(0, 25)}
          layout="vertical"
          margin={{ top: 8, right: 20, left: 16, bottom: 8 }}
        >
          <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" horizontal={false} />
          <XAxis type="number" tick={{ fontSize: 11, fill: '#64748B' }} />
          <YAxis
            type="category"
            dataKey="__x"
            width={130}
            tick={{ fontSize: 11, fill: '#334155' }}
          />
          {commonTooltip}
          <Legend wrapperStyle={{ fontSize: '12px' }} />
          <Bar dataKey="__y" name={yAxis} fill="#1E3A8A" radius={[0, 4, 4, 0]} />
        </BarChart>
      </ResponsiveContainer>
    );
  }

  if (chartType === 'line') {
    return (
      <ResponsiveContainer width="100%" height={height}>
        <LineChart data={normalized} margin={{ top: 8, right: 20, left: 8, bottom: 8 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" />
          <XAxis dataKey="__x" tick={{ fontSize: 11, fill: '#64748B' }} />
          <YAxis tick={{ fontSize: 11, fill: '#64748B' }} />
          {commonTooltip}
          <Legend wrapperStyle={{ fontSize: '12px' }} />
          <Line
            type="monotone"
            dataKey="__y"
            name={yAxis}
            stroke="#1E3A8A"
            strokeWidth={2}
            dot={{ r: 3, fill: '#1E3A8A' }}
            activeDot={{ r: 5 }}
          />
        </LineChart>
      </ResponsiveContainer>
    );
  }

  if (chartType === 'area') {
    return (
      <ResponsiveContainer width="100%" height={height}>
        <AreaChart data={normalized} margin={{ top: 8, right: 20, left: 8, bottom: 8 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" />
          <XAxis dataKey="__x" tick={{ fontSize: 11, fill: '#64748B' }} />
          <YAxis tick={{ fontSize: 11, fill: '#64748B' }} />
          {commonTooltip}
          <Legend wrapperStyle={{ fontSize: '12px' }} />
          <Area
            type="monotone"
            dataKey="__y"
            name={yAxis}
            stroke="#0F766E"
            fill="#CCFBF1"
            strokeWidth={2}
          />
        </AreaChart>
      </ResponsiveContainer>
    );
  }

  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={normalized.slice(0, 30)} margin={{ top: 8, right: 20, left: 8, bottom: 8 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" vertical={false} />
        <XAxis dataKey="__x" tick={{ fontSize: 11, fill: '#64748B' }} />
        <YAxis tick={{ fontSize: 11, fill: '#64748B' }} />
        {commonTooltip}
        <Legend wrapperStyle={{ fontSize: '12px' }} />
        <Bar dataKey="__y" name={yAxis} fill="#1E3A8A" radius={[4, 4, 0, 0]} />
      </BarChart>
    </ResponsiveContainer>
  );
}
