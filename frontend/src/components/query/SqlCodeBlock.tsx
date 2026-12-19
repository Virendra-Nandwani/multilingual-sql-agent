import { useMemo, useState } from 'react';
import { Check, Copy } from 'lucide-react';
import { cn, copyToClipboard } from '../../utils/format';
import { tokenizeSql, type SqlTokenKind } from '../../utils/sqlHighlight';

const TOKEN_CLASSES: Record<SqlTokenKind, string> = {
  keyword: 'font-medium text-sky-300',
  string: 'text-emerald-300',
  number: 'text-amber-300',
  comment: 'italic text-slate-400',
  operator: 'text-slate-300',
  plain: 'text-slate-100',
};

export function SqlCodeBlock({
  sql,
  title = 'Generated SQL',
  showCopy = true,
  className,
}: {
  sql: string;
  title?: string;
  showCopy?: boolean;
  className?: string;
}) {
  const [copied, setCopied] = useState(false);
  const tokens = useMemo(() => tokenizeSql(sql), [sql]);

  const handleCopy = async () => {
    const ok = await copyToClipboard(sql);
    if (ok) {
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    }
  };

  return (
    <div className={cn('overflow-hidden rounded-lg border border-slate-800 bg-slate-900', className)}>
      <div className="flex items-center justify-between border-b border-slate-800 px-3.5 py-2">
        <span className="text-[11px] font-medium uppercase tracking-wide text-slate-400">
          {title}
        </span>
        {showCopy && sql && (
          <button
            type="button"
            onClick={() => void handleCopy()}
            className="inline-flex items-center gap-1 rounded px-2 py-1 text-[11px] font-medium text-slate-300 transition-colors hover:bg-slate-800 hover:text-white"
          >
            {copied ? (
              <>
                <Check className="h-3 w-3 text-emerald-400" />
                Copied
              </>
            ) : (
              <>
                <Copy className="h-3 w-3" />
                Copy SQL
              </>
            )}
          </button>
        )}
      </div>
      <pre className="overflow-x-auto p-3.5 text-xs leading-relaxed">
        <code>
          {sql ? (
            tokens.map((tok, i) => (
              <span key={i} className={TOKEN_CLASSES[tok.kind]}>
                {tok.value}
              </span>
            ))
          ) : (
            <span className="italic text-slate-500">No SQL generated.</span>
          )}
        </code>
      </pre>
    </div>
  );
}
