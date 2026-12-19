import { CheckCircle2, RefreshCw, XCircle } from 'lucide-react';
import type { QueryResponse } from '../../types/api';
import { formatLatency } from '../../utils/format';
import { Badge } from '../common/ui';
import { SqlCodeBlock } from './SqlCodeBlock';

/**
 * Renders the exact execution lifecycle and retry attempts reported by the backend.
 * Never fabricates intermediate stages or synthetic correction traces.
 */
export function SelfCorrectionTimeline({ response }: { response: QueryResponse }) {
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant={response.success ? 'success' : 'error'}>
            {response.success ? 'Completed' : 'Failed'}
          </Badge>
          {response.self_corrected && (
            <Badge variant="warning">
              <RefreshCw className="h-3 w-3" />
              Self-Corrected on Attempt {response.succeeded_on_attempt}
            </Badge>
          )}
          <Badge variant="neutral">
            {response.attempts_count} attempt{response.attempts_count === 1 ? '' : 's'}
          </Badge>
          <Badge variant="neutral">{formatLatency(response.latency_ms)}</Badge>
          <Badge variant="neutral">{response.total_tokens.toLocaleString('en-IN')} tokens</Badge>
        </div>
      </div>

      {/* High-level factual summary of actual backend lifecycle */}
      <div className="grid grid-cols-1 gap-2 rounded-lg border border-border-subtle bg-slate-50 p-3 text-xs sm:grid-cols-4">
        <div>
          <span className="font-medium text-slate-500">1. Question Received</span>
          <p className="mt-0.5 font-medium text-slate-900">
            Language: {response.detected_language}
            {response.requested_language !== 'auto' && ` (hint: ${response.requested_language})`}
          </p>
        </div>
        <div>
          <span className="font-medium text-slate-500">2. SQL Generation</span>
          <p className="mt-0.5 font-medium text-slate-900">
            {response.attempts_count > 0
              ? `${response.attempts_count} generation pass${response.attempts_count === 1 ? '' : 'es'}`
              : 'No generation recorded'}
          </p>
        </div>
        <div>
          <span className="font-medium text-slate-500">3. Guard &amp; Execution</span>
          <p className="mt-0.5 font-medium text-slate-900">
            {response.success
              ? `Passed${response.self_corrected ? ' after repair' : ' on first attempt'}`
              : 'Rejected / Failed'}
          </p>
        </div>
        <div>
          <span className="font-medium text-slate-500">4. Final Outcome</span>
          <p className="mt-0.5 font-medium text-slate-900">
            {response.success
              ? `${response.row_count.toLocaleString('en-IN')} row${response.row_count === 1 ? '' : 's'} returned`
              : 'No rows returned'}
          </p>
        </div>
      </div>

      {/* Actual per-attempt trace entries */}
      {response.attempts.length > 0 ? (
        <ol className="relative space-y-3 border-l border-border-subtle pl-5">
          {response.attempts.map((trace) => {
            const isRecovery = trace.success && trace.attempt > 1;
            return (
              <li key={trace.attempt} className="relative">
                <span className="absolute -left-[29px] top-1 flex h-4 w-4 items-center justify-center rounded-full bg-white">
                  {trace.success ? (
                    <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                  ) : (
                    <XCircle className="h-4 w-4 text-rose-500" />
                  )}
                </span>
                <div className="rounded-lg border border-border-subtle bg-white p-3.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-semibold text-slate-900">
                        Attempt {trace.attempt}
                      </span>
                      <Badge variant={trace.success ? 'success' : 'error'}>
                        {trace.success ? (isRecovery ? 'Recovered' : 'Succeeded') : 'Failed / Retried'}
                      </Badge>
                      {trace.success && (
                        <span className="text-xs text-slate-500">
                          {trace.row_count.toLocaleString('en-IN')} row
                          {trace.row_count === 1 ? '' : 's'}
                        </span>
                      )}
                    </div>
                    <span className="text-xs tabular-nums text-slate-500">
                      {formatLatency(trace.latency_ms)}
                    </span>
                  </div>

                  {trace.intent_mapping && (
                    <p className="mt-2 text-xs text-slate-600">
                      <span className="font-medium text-slate-700">Mapping / Fix:</span>{' '}
                      {trace.intent_mapping}
                    </p>
                  )}

                  <div className="mt-2.5">
                    <SqlCodeBlock sql={trace.sql} title={`Attempt ${trace.attempt} SQL`} />
                  </div>

                  {trace.error && (
                    <div className="mt-2.5 rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
                      <span className="font-medium">Issue detected:</span> {trace.error}
                    </div>
                  )}
                </div>
              </li>
            );
          })}
        </ol>
      ) : (
        <p className="text-xs text-slate-500">No attempt traces were returned by the backend.</p>
      )}
    </div>
  );
}
