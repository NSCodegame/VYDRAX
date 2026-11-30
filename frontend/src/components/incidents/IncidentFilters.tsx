import React, { useEffect, useCallback } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { Search, X, SlidersHorizontal } from 'lucide-react';
import { Input } from '../ui/Input';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';
import { camerasApi } from '../../services/camerasApi';
import {
  IncidentCategory,
  IncidentSeverity,
  VerificationStatus,
} from '../../types';

// ---- Types ----

export interface IncidentFilters {
  severity: string[];
  category: string[];
  status: string[];
  verificationStatus: string[];
  cameraId: string[];
  search: string;
  dateFrom: string;
  dateTo: string;
}

export interface IncidentFiltersProps {
  onFiltersChange: (filters: IncidentFilters) => void;
}

// ---- Constants ----

const SEVERITY_OPTIONS = Object.values(IncidentSeverity);
const CATEGORY_OPTIONS = Object.values(IncidentCategory);
const STATUS_OPTIONS = ['ACTIVE', 'INVESTIGATING', 'RESOLVED', 'ESCALATED'];
const VERIFICATION_OPTIONS = Object.values(VerificationStatus);

// ---- URL param helpers ----

function readMulti(params: URLSearchParams, key: string): string[] {
  const val = params.get(key);
  return val ? val.split(',').filter(Boolean) : [];
}

function writeMulti(
  params: URLSearchParams,
  key: string,
  values: string[],
): void {
  if (values.length > 0) {
    params.set(key, values.join(','));
  } else {
    params.delete(key);
  }
}

function readString(params: URLSearchParams, key: string): string {
  return params.get(key) ?? '';
}

function paramsToFilters(params: URLSearchParams): IncidentFilters {
  return {
    severity: readMulti(params, 'severity'),
    category: readMulti(params, 'category'),
    status: readMulti(params, 'status'),
    verificationStatus: readMulti(params, 'verificationStatus'),
    cameraId: readMulti(params, 'cameraId'),
    search: readString(params, 'search'),
    dateFrom: readString(params, 'dateFrom'),
    dateTo: readString(params, 'dateTo'),
  };
}

function countActiveFilters(filters: IncidentFilters): number {
  return (
    filters.severity.length +
    filters.category.length +
    filters.status.length +
    filters.verificationStatus.length +
    filters.cameraId.length +
    (filters.search ? 1 : 0) +
    (filters.dateFrom ? 1 : 0) +
    (filters.dateTo ? 1 : 0)
  );
}

// ---- Sub-components ----

interface MultiSelectProps {
  label: string;
  options: string[];
  selected: string[];
  onChange: (values: string[]) => void;
  renderLabel?: (val: string) => string;
}

function MultiSelectFilter({
  label,
  options,
  selected,
  onChange,
  renderLabel,
}: MultiSelectProps) {
  const toggle = (value: string) => {
    if (selected.includes(value)) {
      onChange(selected.filter((v) => v !== value));
    } else {
      onChange([...selected, value]);
    }
  };

  return (
    <div className="flex flex-col gap-1.5 min-w-[140px]">
      <span className="text-xs font-medium uppercase tracking-widest text-text-muted">
        {label}
      </span>
      <div className="flex flex-wrap gap-1">
        {options.map((opt) => {
          const active = selected.includes(opt);
          return (
            <button
              key={opt}
              type="button"
              onClick={() => toggle(opt)}
              className={[
                'px-2 py-0.5 rounded text-xs font-medium border transition-colors duration-100',
                active
                  ? 'bg-accent-green/15 text-accent-green border-accent-green/40'
                  : 'bg-bg-secondary text-text-muted border-border hover:border-border-hover hover:text-text-secondary',
              ].join(' ')}
            >
              {renderLabel ? renderLabel(opt) : opt.replace(/_/g, ' ')}
            </button>
          );
        })}
      </div>
    </div>
  );
}

// ---- Main component ----

export function IncidentFilters({ onFiltersChange }: IncidentFiltersProps) {
  const [searchParams, setSearchParams] = useSearchParams();

  const filters = paramsToFilters(searchParams);
  const activeCount = countActiveFilters(filters);

  // Fetch cameras for the camera multi-select
  const { data: camerasData } = useQuery({
    queryKey: ['cameras-list-filters'],
    queryFn: () => camerasApi.list({ page_size: 200 }),
    staleTime: 60_000,
  });
  const cameras = camerasData?.cameras ?? [];

  // Notify parent whenever URL params change
  useEffect(() => {
    onFiltersChange(paramsToFilters(searchParams));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchParams.toString()]);

  const updateMulti = useCallback(
    (key: keyof IncidentFilters, values: string[]) => {
      setSearchParams((prev) => {
        const next = new URLSearchParams(prev);
        writeMulti(next, key, values);
        return next;
      });
    },
    [setSearchParams],
  );

  const updateString = useCallback(
    (key: keyof IncidentFilters, value: string) => {
      setSearchParams((prev) => {
        const next = new URLSearchParams(prev);
        if (value) {
          next.set(key, value);
        } else {
          next.delete(key);
        }
        return next;
      });
    },
    [setSearchParams],
  );

  const clearAll = () => {
    setSearchParams(new URLSearchParams());
  };

  return (
    <div className="rounded-lg bg-bg-secondary border border-border p-4">
      {/* Header row */}
      <div className="flex items-center justify-between gap-3 mb-4">
        <div className="flex items-center gap-2 text-text-secondary text-sm font-medium">
          <SlidersHorizontal size={15} className="text-accent-green" />
          Filters
          {activeCount > 0 && (
            <Badge className="bg-accent-green/15 text-accent-green border-accent-green/30 font-semibold">
              {activeCount}
            </Badge>
          )}
        </div>
        {activeCount > 0 && (
          <button
            type="button"
            onClick={clearAll}
            className="flex items-center gap-1 text-xs text-text-muted hover:text-accent-red transition-colors"
          >
            <X size={12} />
            Clear all
          </button>
        )}
      </div>

      {/* Filter rows — wrap on smaller screens */}
      <div className="flex flex-wrap gap-x-6 gap-y-4">
        {/* Search */}
        <div className="min-w-[200px] flex-1">
          <Input
            label="Search"
            placeholder="Title, ID, camera…"
            value={filters.search}
            onChange={(e) => updateString('search', e.target.value)}
            startAdornment={<Search size={14} />}
          />
        </div>

        {/* Date From */}
        <div className="min-w-[160px]">
          <Input
            label="From"
            type="date"
            value={filters.dateFrom}
            onChange={(e) => updateString('dateFrom', e.target.value)}
          />
        </div>

        {/* Date To */}
        <div className="min-w-[160px]">
          <Input
            label="To"
            type="date"
            value={filters.dateTo}
            onChange={(e) => updateString('dateTo', e.target.value)}
          />
        </div>

        {/* Severity */}
        <MultiSelectFilter
          label="Severity"
          options={SEVERITY_OPTIONS}
          selected={filters.severity}
          onChange={(vals) => updateMulti('severity', vals)}
        />

        {/* Status */}
        <MultiSelectFilter
          label="Status"
          options={STATUS_OPTIONS}
          selected={filters.status}
          onChange={(vals) => updateMulti('status', vals)}
        />

        {/* Verification */}
        <MultiSelectFilter
          label="Verification"
          options={VERIFICATION_OPTIONS}
          selected={filters.verificationStatus}
          onChange={(vals) => updateMulti('verificationStatus', vals)}
          renderLabel={(val) => val.replace(/_/g, ' ')}
        />

        {/* Category */}
        <MultiSelectFilter
          label="Category"
          options={CATEGORY_OPTIONS}
          selected={filters.category}
          onChange={(vals) => updateMulti('category', vals)}
          renderLabel={(val) => val.replace(/_/g, ' ')}
        />

        {/* Camera */}
        {cameras.length > 0 && (
          <div className="flex flex-col gap-1.5 min-w-[180px] max-w-[260px]">
            <span className="text-xs font-medium uppercase tracking-widest text-text-muted">
              Camera
            </span>
            <div
              className="flex flex-wrap gap-1 max-h-[72px] overflow-y-auto scrollbar-vydrax"
              role="group"
              aria-label="Camera filter"
            >
              {cameras.map((cam) => {
                const active = filters.cameraId.includes(cam.id);
                return (
                  <button
                    key={cam.id}
                    type="button"
                    onClick={() => {
                      updateMulti(
                        'cameraId',
                        active
                          ? filters.cameraId.filter((id) => id !== cam.id)
                          : [...filters.cameraId, cam.id],
                      );
                    }}
                    className={[
                      'px-2 py-0.5 rounded text-xs font-medium border transition-colors duration-100',
                      active
                        ? 'bg-accent-green/15 text-accent-green border-accent-green/40'
                        : 'bg-bg-secondary text-text-muted border-border hover:border-border-hover hover:text-text-secondary',
                    ].join(' ')}
                    title={cam.name}
                  >
                    {cam.name.length > 20 ? `${cam.name.slice(0, 20)}…` : cam.name}
                  </button>
                );
              })}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
