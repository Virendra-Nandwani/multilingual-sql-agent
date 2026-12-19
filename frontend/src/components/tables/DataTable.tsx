import { useMemo, useState } from 'react';
import { ArrowDown, ArrowUp, ArrowUpDown, Download, Search } from 'lucide-react';
import { cn, exportRowsToCsv, formatCellValue } from '../../utils/format';
import { Button } from '../common/ui';

interface DataTableProps {
  columns: string[];
  rows: Record<string, unknown>[];
  pageSize?: number;
  exportFilename?: string;
  searchable?: boolean;
  emptyMessage?: string;
  compact?: boolean;
}

export function DataTable({
  columns,
  rows,
  pageSize = 15,
  exportFilename = 'query_results.csv',
  searchable = true,
  emptyMessage = 'No records to display.',
  compact = false,
}: DataTableProps) {
  const [search, setSearch] = useState('');
  const [sortCol, setSortCol] = useState<string | null>(null);
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('asc');
  const [page, setPage] = useState(1);

  const filteredRows = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return rows;
    return rows.filter((row) =>
      columns.some((col) => {
        const val = row[col];
        return val !== null && val !== undefined && String(val).toLowerCase().includes(q);
      })
    );
  }, [rows, columns, search]);

  const sortedRows = useMemo(() => {
    if (!sortCol) return filteredRows;
    return [...filteredRows].sort((a, b) => {
      const av = a[sortCol];
      const bv = b[sortCol];
      if (av === bv) return 0;
      if (av === null || av === undefined) return 1;
      if (bv === null || bv === undefined) return -1;
      if (typeof av === 'number' && typeof bv === 'number') {
        return sortDir === 'asc' ? av - bv : bv - av;
      }
      const cmp = String(av).localeCompare(String(bv));
      return sortDir === 'asc' ? cmp : -cmp;
    });
  }, [filteredRows, sortCol, sortDir]);

  const totalPages = Math.max(1, Math.ceil(sortedRows.length / pageSize));
  const safePage = Math.min(page, totalPages);
  const pageRows = sortedRows.slice((safePage - 1) * pageSize, safePage * pageSize);

  const toggleSort = (col: string) => {
    if (sortCol !== col) {
      setSortCol(col);
      setSortDir('asc');
    } else if (sortDir === 'asc') {
      setSortDir('desc');
    } else {
      setSortCol(null);
    }
    setPage(1);
  };

  if (columns.length === 0 || rows.length === 0) {
    return (
      <div className="rounded-lg border border-border-subtle bg-slate-50 px-4 py-8 text-center text-sm text-slate-500">
        {emptyMessage}
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        {searchable ? (
          <div className="relative w-full sm:max-w-xs">
            <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              placeholder="Filter results..."
              aria-label="Filter table rows"
              className="w-full rounded-md border border-border-subtle bg-white py-1.5 pl-8 pr-3 text-xs text-slate-800 placeholder:text-slate-400 focus:border-navy-700 focus:outline-none"
            />
          </div>
        ) : (
          <span className="text-xs text-slate-500">
            {sortedRows.length.toLocaleString('en-IN')} row{sortedRows.length === 1 ? '' : 's'}
          </span>
        )}
        <div className="flex items-center gap-2">
          <span className="text-xs text-slate-500">
            {sortedRows.length.toLocaleString('en-IN')} row{sortedRows.length === 1 ? '' : 's'}
            {search.trim() && ` (filtered from ${rows.length})`}
          </span>
          <Button
            size="sm"
            variant="secondary"
            onClick={() => exportRowsToCsv(columns, sortedRows, exportFilename)}
          >
            <Download className="h-3.5 w-3.5" />
            Export CSV
          </Button>
        </div>
      </div>

      <div className="overflow-x-auto rounded-lg border border-border-subtle bg-white">
        <table className="min-w-full divide-y divide-border-subtle text-left">
          <thead className="bg-slate-50">
            <tr>
              {columns.map((col) => {
                const isSorted = sortCol === col;
                return (
                  <th
                    key={col}
                    scope="col"
                    className={cn(
                      'whitespace-nowrap font-semibold uppercase tracking-wide text-slate-600',
                      compact ? 'px-3 py-2 text-[11px]' : 'px-4 py-2.5 text-[11px]'
                    )}
                  >
                    <button
                      type="button"
                      onClick={() => toggleSort(col)}
                      className="inline-flex items-center gap-1 hover:text-slate-900"
                    >
                      <span>{col}</span>
                      {isSorted ? (
                        sortDir === 'asc' ? (
                          <ArrowUp className="h-3 w-3 text-navy-700" />
                        ) : (
                          <ArrowDown className="h-3 w-3 text-navy-700" />
                        )
                      ) : (
                        <ArrowUpDown className="h-3 w-3 text-slate-400" />
                      )}
                    </button>
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody className="divide-y divide-border-subtle bg-white">
            {pageRows.length === 0 ? (
              <tr>
                <td
                  colSpan={columns.length}
                  className="px-4 py-6 text-center text-xs text-slate-500"
                >
                  No rows match your filter.
                </td>
              </tr>
            ) : (
              pageRows.map((row, rIdx) => (
                <tr key={rIdx} className="transition-colors hover:bg-slate-50/80">
                  {columns.map((col) => {
                    const raw = row[col];
                    const isNull = raw === null || raw === undefined;
                    const isNum = typeof raw === 'number';
                    return (
                      <td
                        key={col}
                        className={cn(
                          'whitespace-nowrap',
                          compact ? 'px-3 py-2 text-xs' : 'px-4 py-2.5 text-sm',
                          isNull ? 'font-mono italic text-slate-400' : 'text-slate-700',
                          isNum && 'tabular-nums'
                        )}
                      >
                        {formatCellValue(raw)}
                      </td>
                    );
                  })}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {totalPages > 1 && (
        <div className="flex items-center justify-between text-xs text-slate-500">
          <span>
            Page {safePage} of {totalPages}
          </span>
          <div className="flex items-center gap-1.5">
            <Button
              size="sm"
              variant="secondary"
              disabled={safePage <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
            >
              Previous
            </Button>
            <Button
              size="sm"
              variant="secondary"
              disabled={safePage >= totalPages}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
            >
              Next
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
