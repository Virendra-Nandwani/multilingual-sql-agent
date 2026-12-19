export type SqlTokenKind = 'keyword' | 'string' | 'number' | 'comment' | 'operator' | 'plain';

export interface SqlToken {
  kind: SqlTokenKind;
  value: string;
}

const SQL_KEYWORDS = new Set([
  'SELECT',
  'FROM',
  'WHERE',
  'JOIN',
  'INNER',
  'LEFT',
  'RIGHT',
  'FULL',
  'OUTER',
  'CROSS',
  'ON',
  'AS',
  'AND',
  'OR',
  'NOT',
  'IN',
  'IS',
  'NULL',
  'LIKE',
  'BETWEEN',
  'GROUP',
  'BY',
  'ORDER',
  'ASC',
  'DESC',
  'HAVING',
  'LIMIT',
  'OFFSET',
  'WITH',
  'UNION',
  'ALL',
  'DISTINCT',
  'CASE',
  'WHEN',
  'THEN',
  'ELSE',
  'END',
  'CAST',
  'ROUND',
  'SUM',
  'AVG',
  'COUNT',
  'MIN',
  'MAX',
  'COALESCE',
  'STRFTIME',
  'DATE',
  'EXISTS',
  'OVER',
  'PARTITION',
]);

const TOKEN_REGEX =
  /(--[^\n]*|\/\*[\s\S]*?\*\/|'(?:''|[^'])*'|\b\d+(?:\.\d+)?\b|\b[A-Za-z_][A-Za-z0-9_]*\b|[(),.;=<>!+\-*/]+|\s+)/g;

export function tokenizeSql(sql: string): SqlToken[] {
  const tokens: SqlToken[] = [];
  if (!sql) return tokens;

  TOKEN_REGEX.lastIndex = 0;
  let match: RegExpExecArray | null;
  while ((match = TOKEN_REGEX.exec(sql)) !== null) {
    const value = match[0];
    if (value.startsWith('--') || value.startsWith('/*')) {
      tokens.push({ kind: 'comment', value });
    } else if (value.startsWith("'")) {
      tokens.push({ kind: 'string', value });
    } else if (/^\d/.test(value)) {
      tokens.push({ kind: 'number', value });
    } else if (/^[A-Za-z_]/.test(value) && SQL_KEYWORDS.has(value.toUpperCase())) {
      tokens.push({ kind: 'keyword', value });
    } else if (/^[(),.;=<>!+\-*/]+$/.test(value)) {
      tokens.push({ kind: 'operator', value });
    } else {
      tokens.push({ kind: 'plain', value });
    }
  }
  return tokens;
}

export function formatSqlBasic(sql: string): string {
  const trimmed = sql.trim();
  if (!trimmed) return '';
  return trimmed
    .replace(/\s+/g, ' ')
    .replace(
      /\s+(FROM|WHERE|INNER JOIN|LEFT JOIN|RIGHT JOIN|JOIN|GROUP BY|ORDER BY|HAVING|LIMIT|UNION)\b/gi,
      '\n$1'
    )
    .replace(/\s+(AND|OR)\b/gi, '\n  $1');
}
