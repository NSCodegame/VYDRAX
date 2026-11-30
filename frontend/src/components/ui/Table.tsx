import React from 'react';
import { clsx } from 'clsx';
import { ChevronUp, ChevronDown, ChevronsUpDown } from 'lucide-react';
import { Skeleton } from './Skeleton';

// ---- Column definition ----

export interface TableColumn<T = Record<string, unknown>> {
  key: string;
  header: React.ReactNode;
  /** Accessor: key path string or render function */
  render?: (row: T, index: number) => React.ReactNode;
  /** Allow sorting on this column */
  sortable?: boolean;
  /** Additional classes for the th */
  headerClassName?: string;
  /** Additional classes for every td in this column */
  cellClassName?: string;
  /** Width hint, e.g. 'w-24', 'min-w-[120px]' */
  width?: string;
}

export type SortDirection = 'asc' | 'desc';

export interface SortState {
  key: string;
  direction: SortDirection;
}

export interface TableProps<T = Record<string, unknown>> {
  columns: TableColumn<T>[];
  data: T[];
  /** Row key extractor */
  rowKey?: (row: T, index: number) => string | number;
  loading?: boolean;
  /** Number of skeleton rows shown while loading */
  loadingRows?: number;
  /** Node shown when data is empty and not loading */
  emptyState?: React.ReactNode;
  sort?: SortState | null;
  onSort?: (key: string) => void;
  /** Called when a row is clicked */
  onRowClick?: (row: T, index: number) => void;
  className?: string;
  tableClassName?: string;
}

function SortIcon({ columnKey, sort }: { columnKey: string; sort?: SortState | null }) {
  if (!sort || sort.key !== columnKey) {
    return <ChevronsUpDown size={12} className="ml-1 shrink-0 text-text-muted opacity-50" />;
  }
  return sort.direction === 'asc'
    ? <ChevronUp size={12} className="ml-1 shrink-0 text-accent-green" />
    : <ChevronDown size={12} className="ml-1 shrink-0 text-accent-green" />;
}

export function Table<T = Record<string, unknown>>({
  columns,
  data,
  rowKey,
  loading = false,
  loadingRows = 5,
  emptyState,
  sort,
  onSort,
  onRowClick,
  className,
  tableClassName,
}: TableProps<T>) {
  const isClickable = !!onRowClick;

  return (
    <div className={clsx('overflow-x-auto scrollbar-vydrax', className)}>
      <table className={clsx('w-full text-sm border-collapse', tableClassName)}>
        {/* Head */}
        <thead>
          <tr className="border-b border-border">
            {columns.map((col) => (
              <th
                key={col.key}
                className={clsx(
                  'py-2.5 px-3 text-left text-xs font-semibold uppercase tracking-wider text-text-muted',
                  col.sortable && onSort && 'cursor-pointer select-none hover:text-text-secondary',
                  col.width,
                  col.headerClassName,
                )}
                onClick={col.sortable && onSort ? () => onSort(col.key) : undefined}
                aria-sort={
                  sort?.key === col.key
                    ? sort.direction === 'asc'
                      ? 'ascending'
                      : 'descending'
                    : undefined
                }
              >
                <span className="inline-flex items-center">
                  {col.header}
                  {col.sortable && onSort && (
                    <SortIcon columnKey={col.key} sort={sort} />
                  )}
                </span>
              </th>
            ))}
          </tr>
        </thead>

        {/* Body */}
        <tbody>
          {loading ? (
            Array.from({ length: loadingRows }).map((_, i) => (
              <tr key={`skeleton-${i}`} className="border-b border-border/40">
                {columns.map((col) => (
                  <td key={col.key} className="py-2.5 px-3">
                    <Skeleton className="h-4 w-full" />
                  </td>
                ))}
              </tr>
            ))
          ) : data.length === 0 ? (
            <tr>
              <td colSpan={columns.length} className="py-12 px-3 text-center text-text-muted">
                {emptyState ?? 'No data available.'}
              </td>
            </tr>
          ) : (
            data.map((row, rowIndex) => (
              <tr
                key={rowKey ? rowKey(row, rowIndex) : rowIndex}
                className={clsx(
                  'border-b border-border/40',
                  'transition-colors duration-100',
                  isClickable
                    ? 'cursor-pointer hover:bg-bg-hover'
                    : 'hover:bg-bg-tertiary/50',
                )}
                onClick={isClickable ? () => onRowClick!(row, rowIndex) : undefined}
              >
                {columns.map((col) => (
                  <td
                    key={col.key}
                    className={clsx('py-2.5 px-3 text-text-primary', col.cellClassName)}
                  >
                    {col.render
                      ? col.render(row, rowIndex)
                      : String((row as Record<string, unknown>)[col.key] ?? '')}
                  </td>
                ))}
              </tr>
            ))
          )}
        </tbody>
      </table>
    </div>
  );
}
