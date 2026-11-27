import { Calendar, Download, Filter } from "lucide-react";
import type { CategoryOption } from "@/shared/types/analytics";

interface AnalyticsFilterBarProps {
  startDate: string;
  endDate: string;
  onStartDateChange: (val: string) => void;
  onEndDateChange: (val: string) => void;
  onPresetSelect: (days: number) => void;
  categories?: CategoryOption[];
  selectedCategoryId?: string;
  onCategoryChange?: (val: string) => void;
  onExportCsv?: () => void;
}

export function AnalyticsFilterBar({
  startDate,
  endDate,
  onStartDateChange,
  onEndDateChange,
  onPresetSelect,
  categories,
  selectedCategoryId = "",
  onCategoryChange,
  onExportCsv,
}: AnalyticsFilterBarProps) {
  return (
    <div className="nexus-card flex flex-wrap items-center justify-between gap-3 p-4">
      <div className="flex flex-wrap items-center gap-2.5">
        <div className="flex items-center gap-1.5 text-xs text-zinc-400">
          <Calendar className="h-4 w-4 text-nexus-emerald" />
          <span>Período:</span>
        </div>

        <input
          type="date"
          value={startDate}
          onChange={(e) => onStartDateChange(e.target.value)}
          className="nexus-input w-auto py-1.5 font-mono text-xs"
        />
        <span className="text-xs text-zinc-500">até</span>
        <input
          type="date"
          value={endDate}
          onChange={(e) => onEndDateChange(e.target.value)}
          className="nexus-input w-auto py-1.5 font-mono text-xs"
        />

        <div className="flex items-center gap-1">
          {[
            { label: "30D", days: 30 },
            { label: "90D", days: 90 },
            { label: "12M", days: 365 },
          ].map((preset) => (
            <button
              key={preset.label}
              type="button"
              onClick={() => onPresetSelect(preset.days)}
              className="rounded-md border border-nexus-border bg-nexus-graphite px-2.5 py-1 font-mono text-[11px] text-zinc-300 transition hover:border-nexus-emerald/50 hover:text-nexus-emeraldBright"
            >
              {preset.label}
            </button>
          ))}
        </div>

        {categories && onCategoryChange && (
          <div className="flex items-center gap-1.5 pl-1">
            <Filter className="h-3.5 w-3.5 text-zinc-500" />
            <select
              value={selectedCategoryId}
              onChange={(e) => onCategoryChange(e.target.value)}
              className="nexus-input w-auto py-1.5 text-xs"
            >
              <option value="">Todas as categorias</option>
              {categories.map((cat) => (
                <option key={cat.id} value={cat.id}>
                  {cat.name}
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      {onExportCsv && (
        <button type="button" onClick={onExportCsv} className="nexus-btn-secondary py-1.5 text-xs">
          <Download className="h-3.5 w-3.5 text-nexus-emerald" />
          Exportar CSV
        </button>
      )}
    </div>
  );
}
