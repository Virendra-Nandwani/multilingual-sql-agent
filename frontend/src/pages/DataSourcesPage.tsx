import { useRef, useState, type DragEvent } from 'react';
import {
  ChevronDown,
  ChevronRight,
  Database,
  FileSpreadsheet,
  KeyRound,
  RotateCcw,
  Trash2,
  UploadCloud,
} from 'lucide-react';
import { useHealth, useResetDataset, useSchema, useUploadDatasets } from '../hooks/useApi';
import { useAppContext } from '../context/AppContext';
import { extractApiError } from '../api/client';
import { cn, formatBytes, formatNumber } from '../utils/format';
import {
  Badge,
  Banner,
  Button,
  Card,
  ConfirmDialog,
  EmptyState,
  PageHeader,
  SkeletonBlock,
} from '../components/common/ui';
import { DataTable } from '../components/tables/DataTable';

const ALLOWED_EXTENSIONS = ['.csv', '.xlsx', '.xlsm'];
const MAX_FILES = 12;
const MAX_FILE_SIZE_BYTES = 20 * 1024 * 1024;

function isAllowedFile(file: File): boolean {
  const lower = file.name.toLowerCase();
  return ALLOWED_EXTENSIONS.some((ext) => lower.endsWith(ext));
}

export function DataSourcesPage() {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const { data: health } = useHealth();
  const { data: schema, isLoading: schemaLoading, isError: schemaError, error: schemaErr, refetch } =
    useSchema(3);
  const { pushToast, clearSessionQueries } = useAppContext();

  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [combineCompatible, setCombineCompatible] = useState(true);
  const [dragActive, setDragActive] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [clientError, setClientError] = useState<string | null>(null);
  const [expandedTables, setExpandedTables] = useState<Record<string, boolean>>({});
  const [resetDialogOpen, setResetDialogOpen] = useState(false);

  const uploadMutation = useUploadDatasets((pct) => setUploadProgress(pct));
  const resetMutation = useResetDataset();

  const addFiles = (incoming: FileList | File[]) => {
    setClientError(null);
    const arr = Array.from(incoming);
    const valid: File[] = [];
    const rejected: string[] = [];

    for (const file of arr) {
      if (!isAllowedFile(file)) {
        rejected.push(`${file.name} (unsupported format)`);
      } else if (file.size === 0) {
        rejected.push(`${file.name} (empty file)`);
      } else if (file.size > MAX_FILE_SIZE_BYTES) {
        rejected.push(`${file.name} (exceeds 20 MB limit)`);
      } else {
        valid.push(file);
      }
    }

    if (rejected.length > 0) {
      setClientError(`Skipped invalid file(s): ${rejected.join(', ')}`);
    }

    setSelectedFiles((prev) => {
      const merged = [...prev, ...valid];
      if (merged.length > MAX_FILES) {
        setClientError(`Maximum ${MAX_FILES} files per upload. Extra files were trimmed.`);
        return merged.slice(0, MAX_FILES);
      }
      return merged;
    });
  };

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragActive(false);
    if (e.dataTransfer.files?.length) {
      addFiles(e.dataTransfer.files);
    }
  };

  const handleUpload = () => {
    if (selectedFiles.length === 0) return;
    setClientError(null);
    setUploadProgress(0);

    uploadMutation.mutate(
      { files: selectedFiles, combineCompatible },
      {
        onSuccess: (res) => {
          setSelectedFiles([]);
          setUploadProgress(100);
          clearSessionQueries();
          pushToast({
            title: 'Dataset uploaded and activated',
            description: res.message,
            variant: 'success',
          });
          void refetch();
        },
        onError: (err) => {
          const info = extractApiError(err);
          setClientError(info.message);
          setUploadProgress(0);
          pushToast({
            title: 'Upload failed',
            description: info.message,
            variant: 'error',
          });
        },
      }
    );
  };

  const handleReset = () => {
    resetMutation.mutate(undefined, {
      onSuccess: (res) => {
        setResetDialogOpen(false);
        clearSessionQueries();
        pushToast({
          title: 'Reset to default sample database',
          description: res.message,
          variant: 'info',
        });
        void refetch();
      },
      onError: (err) => {
        const info = extractApiError(err);
        setResetDialogOpen(false);
        pushToast({
          title: 'Reset failed',
          description: info.message,
          variant: 'error',
        });
      },
    });
  };

  const toggleTable = (name: string) => {
    setExpandedTables((prev) => ({ ...prev, [name]: !prev[name] }));
  };

  const schemaErrInfo = schemaError ? extractApiError(schemaErr) : null;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Data Sources"
        description="Upload CSV or Excel reports into an isolated SQLite workspace and inspect active database schemas."
        actions={
          health?.active_dataset_type === 'uploaded' && (
            <Button
              variant="secondary"
              size="sm"
              onClick={() => setResetDialogOpen(true)}
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Reset to Sample DB
            </Button>
          )
        }
      />

      {/* Upload Dropzone */}
      <Card className="p-5">
        <div className="mb-4 flex flex-wrap items-start justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">Upload CSV / Excel Reports</h2>
            <p className="mt-0.5 text-xs text-slate-500">
              Supports <code>.csv</code>, <code>.xlsx</code>, and <code>.xlsm</code> (up to{' '}
              {MAX_FILES} files, 20 MB each). Files are stored in an isolated database and never
              overwrite <code>retail_india.db</code>.
            </p>
          </div>
          {health?.database_name && (
            <Badge variant={health.active_dataset_type === 'uploaded' ? 'teal' : 'primary'}>
              Active: {health.database_name}
            </Badge>
          )}
        </div>

        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragActive(true);
          }}
          onDragLeave={() => setDragActive(false)}
          onDrop={handleDrop}
          onClick={() => fileInputRef.current?.click()}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') fileInputRef.current?.click();
          }}
          className={cn(
            'flex cursor-pointer flex-col items-center justify-center rounded-lg border-2 border-dashed px-6 py-8 text-center transition-colors',
            dragActive
              ? 'border-navy-700 bg-navy-50'
              : 'border-border-strong bg-slate-50/70 hover:border-navy-700 hover:bg-slate-50'
          )}
        >
          <UploadCloud className="mb-2 h-8 w-8 text-navy-700" />
          <p className="text-sm font-medium text-slate-800">
            Drop CSV or Excel files here, or click to browse
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Multi-sheet Excel workbooks and monthly reports are detected automatically.
          </p>
          <input
            ref={fileInputRef}
            type="file"
            multiple
            accept=".csv,.xlsx,.xlsm"
            className="hidden"
            onChange={(e) => {
              if (e.target.files?.length) {
                addFiles(e.target.files);
                e.target.value = '';
              }
            }}
          />
        </div>

        {clientError && (
          <Banner variant="error" title="Upload validation issue" description={clientError} className="mt-4" />
        )}

        {selectedFiles.length > 0 && (
          <div className="mt-4 space-y-3">
            <ul className="divide-y divide-border-subtle rounded-lg border border-border-subtle bg-white">
              {selectedFiles.map((file, idx) => (
                <li
                  key={`${file.name}-${idx}`}
                  className="flex items-center justify-between gap-3 px-3.5 py-2 text-xs"
                >
                  <div className="flex min-w-0 items-center gap-2">
                    <FileSpreadsheet className="h-4 w-4 shrink-0 text-teal-muted" />
                    <span className="truncate font-medium text-slate-800">{file.name}</span>
                    <span className="shrink-0 text-slate-400">{formatBytes(file.size)}</span>
                  </div>
                  <button
                    type="button"
                    onClick={() =>
                      setSelectedFiles((prev) => prev.filter((_, i) => i !== idx))
                    }
                    aria-label={`Remove ${file.name}`}
                    className="rounded p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </li>
              ))}
            </ul>

            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <label className="flex cursor-pointer items-center gap-2 text-xs font-medium text-slate-700">
                <input
                  type="checkbox"
                  checked={combineCompatible}
                  onChange={(e) => setCombineCompatible(e.target.checked)}
                  className="h-3.5 w-3.5 rounded border-slate-300 text-navy-700"
                />
                Consolidate compatible files/sheets into <code>combined_reports</code>
              </label>

              <div className="flex items-center gap-2">
                <Button
                  size="sm"
                  variant="ghost"
                  disabled={uploadMutation.isPending}
                  onClick={() => setSelectedFiles([])}
                >
                  Clear All
                </Button>
                <Button
                  size="sm"
                  variant="primary"
                  loading={uploadMutation.isPending}
                  onClick={handleUpload}
                >
                  Upload &amp; Activate ({selectedFiles.length})
                </Button>
              </div>
            </div>

            {uploadMutation.isPending && (
              <div className="space-y-1">
                <div className="flex justify-between text-[11px] text-slate-500">
                  <span>Uploading to backend...</span>
                  <span>{uploadProgress}%</span>
                </div>
                <div className="h-2 w-full overflow-hidden rounded-full bg-slate-200">
                  <div
                    className="h-full bg-navy-700 transition-all"
                    style={{ width: `${uploadProgress}%` }}
                  />
                </div>
              </div>
            )}
          </div>
        )}
      </Card>

      {/* Schema Explorer */}
      <section className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            Active Database Schema Explorer
          </h2>
          {schema && (
            <span className="text-xs text-slate-500">
              {schema.table_count} table{schema.table_count === 1 ? '' : 's'} in{' '}
              <span className="font-medium text-slate-700">{schema.database_name}</span>
            </span>
          )}
        </div>

        {schemaErrInfo && (
          <Banner
            variant="error"
            title="Could not load schema"
            description={schemaErrInfo.message}
            action={
              <Button size="sm" variant="secondary" onClick={() => void refetch()}>
                Retry
              </Button>
            }
          />
        )}

        {schemaLoading ? (
          <div className="space-y-3">
            {[1, 2].map((i) => (
              <Card key={i} className="p-4">
                <SkeletonBlock className="h-4 w-40" />
                <SkeletonBlock className="mt-3 h-20 w-full" />
              </Card>
            ))}
          </div>
        ) : schema && schema.tables.length > 0 ? (
          <div className="space-y-3">
            {schema.date_ranges.length > 0 && (
              <div className="flex flex-wrap gap-2">
                {schema.date_ranges.map((dr) => (
                  <Badge key={`${dr.table}-${dr.column}`} variant="teal">
                    {dr.table}.{dr.column}: {dr.min_date ?? '—'} → {dr.max_date ?? '—'}
                  </Badge>
                ))}
              </div>
            )}

            {schema.tables.map((table) => {
              const isOpen = expandedTables[table.name] ?? false;
              const colNames = table.columns.map((c) => c.name);
              return (
                <Card key={table.name} className="overflow-hidden">
                  <button
                    type="button"
                    onClick={() => toggleTable(table.name)}
                    className="flex w-full items-center justify-between gap-3 bg-white px-4 py-3 text-left transition-colors hover:bg-slate-50"
                  >
                    <div className="flex items-center gap-2.5">
                      {isOpen ? (
                        <ChevronDown className="h-4 w-4 text-slate-400" />
                      ) : (
                        <ChevronRight className="h-4 w-4 text-slate-400" />
                      )}
                      <Database className="h-4 w-4 text-navy-700" />
                      <span className="font-mono text-sm font-semibold text-slate-900">
                        {table.name}
                      </span>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge variant="neutral">
                        {formatNumber(table.row_count, 0)} rows
                      </Badge>
                      <Badge variant="neutral">{table.columns.length} columns</Badge>
                    </div>
                  </button>

                  {isOpen && (
                    <div className="space-y-4 border-t border-border-subtle bg-slate-50/60 p-4">
                      <div className="overflow-x-auto rounded-lg border border-border-subtle bg-white">
                        <table className="min-w-full divide-y divide-border-subtle text-left text-xs">
                          <thead className="bg-slate-50 uppercase tracking-wide text-slate-500">
                            <tr>
                              <th className="px-3.5 py-2">Column</th>
                              <th className="px-3.5 py-2">Type</th>
                              <th className="px-3.5 py-2">Nullable</th>
                              <th className="px-3.5 py-2">Key / Hints</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-border-subtle">
                            {table.columns.map((col) => {
                              const fk = table.foreign_keys.find((f) => f.column === col.name);
                              const catVals = table.categorical_values[col.name];
                              return (
                                <tr key={col.name}>
                                  <td className="px-3.5 py-2 font-mono font-medium text-slate-800">
                                    {col.name}
                                  </td>
                                  <td className="px-3.5 py-2 font-mono text-slate-600">
                                    {col.type}
                                  </td>
                                  <td className="px-3.5 py-2 text-slate-500">
                                    {col.nullable ? 'Yes' : 'No'}
                                  </td>
                                  <td className="px-3.5 py-2">
                                    <div className="flex flex-wrap gap-1">
                                      {col.primary_key && (
                                        <Badge variant="warning">
                                          <KeyRound className="h-3 w-3" />
                                          PK
                                        </Badge>
                                      )}
                                      {fk && (
                                        <Badge variant="primary">
                                          FK → {fk.referenced_table}.{fk.referenced_column}
                                        </Badge>
                                      )}
                                      {catVals && catVals.length > 0 && (
                                        <span className="text-[11px] text-slate-500">
                                          Values: {catVals.slice(0, 6).map(String).join(', ')}
                                          {catVals.length > 6 ? '…' : ''}
                                        </span>
                                      )}
                                    </div>
                                  </td>
                                </tr>
                              );
                            })}
                          </tbody>
                        </table>
                      </div>

                      {table.sample_rows.length > 0 && (
                        <div>
                          <p className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                            Sample Rows ({table.sample_rows.length})
                          </p>
                          <DataTable
                            columns={colNames}
                            rows={table.sample_rows}
                            searchable={false}
                            pageSize={5}
                            compact
                            exportFilename={`${table.name}_sample.csv`}
                          />
                        </div>
                      )}
                    </div>
                  )}
                </Card>
              );
            })}
          </div>
        ) : (
          <EmptyState
            icon={<Database className="h-5 w-5" />}
            title="No tables available"
            description="Upload a CSV or Excel file above to create queryable tables."
          />
        )}
      </section>

      <ConfirmDialog
        open={resetDialogOpen}
        title="Reset to sample database?"
        description="This switches the active backend workspace back to retail_india.db and clears your current session query history."
        confirmLabel="Reset Dataset"
        loading={resetMutation.isPending}
        onConfirm={handleReset}
        onCancel={() => setResetDialogOpen(false)}
      />
    </div>
  );
}
