import { AlertCircle, CheckCircle2, Info } from "lucide-react";
import type { DataQualityReport } from "@/shared/types/dataHub";

interface DataQualityCardProps {
  report: DataQualityReport;
}

export function DataQualityCard({ report }: DataQualityCardProps) {
  const overall = Number(report.overall_score);
  const scoreColor =
    overall >= 90
      ? "text-nexus-emeraldBright border-nexus-emerald/40 bg-nexus-emerald/10"
      : overall >= 70
      ? "text-amber-300 border-amber-500/40 bg-amber-500/10"
      : "text-rose-300 border-rose-500/40 bg-rose-500/10";

  const dimensions = [
    {
      label: "Completude (30%)",
      value: Number(report.completeness_score),
      desc: "Preenchimento dos campos obrigatórios",
    },
    {
      label: "Validade (35%)",
      value: Number(report.validity_score),
      desc: "Tipagem correta de datas, valores e categorias",
    },
    {
      label: "Unicidade (20%)",
      value: Number(report.uniqueness_score),
      desc: "Ausência de duplicidades internas ou históricas",
    },
    {
      label: "Consistência (15%)",
      value: Number(report.consistency_score),
      desc: "Coerência lógica entre datas e valores",
    },
  ];

  const missingEntries = Object.entries(report.missing_fields_breakdown || {});
  const issueEntries = Object.entries(report.validation_issues_breakdown || {});

  return (
    <div className="nexus-card space-y-5 p-6">
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-nexus-border pb-4">
        <div>
          <div className="flex items-center gap-2">
            <h3 className="text-base font-semibold text-white">Data Quality Score</h3>
            <span className="rounded border border-nexus-border bg-nexus-graphite px-2 py-0.5 font-mono text-[11px] text-zinc-400">
              {report.methodology_version}
            </span>
          </div>
          <p className="mt-1 text-xs text-zinc-400">
            Índice auditável calculado antes da gravação nas tabelas analíticas.
          </p>
        </div>

        <div className={`rounded-xl border px-4 py-2 text-right ${scoreColor}`}>
          <p className="font-mono text-2xl font-bold">{overall.toFixed(1)}%</p>
          <p className="text-[11px] uppercase tracking-wider opacity-80">Score Geral</p>
        </div>
      </div>

      {/* Dimensões */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {dimensions.map((dim) => (
          <div
            key={dim.label}
            className="rounded-lg border border-nexus-border bg-nexus-graphite/70 p-3.5"
          >
            <div className="flex items-center justify-between text-xs">
              <span className="font-medium text-zinc-300">{dim.label}</span>
              <span className="font-mono font-semibold text-white">{dim.value.toFixed(1)}%</span>
            </div>
            <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-nexus-obsidian">
              <div
                className="h-full rounded-full bg-nexus-emerald transition-all"
                style={{ width: `${Math.min(100, Math.max(0, dim.value))}%` }}
              />
            </div>
            <p className="mt-2 text-[11px] text-zinc-500">{dim.desc}</p>
          </div>
        ))}
      </div>

      {/* Diagnóstico e Recomendações */}
      <div className="grid gap-4 md:grid-cols-2">
        <div className="rounded-lg border border-nexus-border bg-nexus-graphite/40 p-4">
          <h4 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-zinc-400">
            <Info className="h-3.5 w-3.5 text-nexus-emerald" />
            Recomendações Técnicas
          </h4>
          <ul className="mt-2.5 space-y-1.5 text-xs text-zinc-300">
            {report.recommendations.map((rec, idx) => (
              <li key={idx} className="flex items-start gap-2">
                <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-nexus-emerald" />
                <span>{rec}</span>
              </li>
            ))}
          </ul>
        </div>

        {(missingEntries.length > 0 || issueEntries.length > 0) && (
          <div className="rounded-lg border border-amber-500/30 bg-amber-500/5 p-4">
            <h4 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-amber-300">
              <AlertCircle className="h-3.5 w-3.5" />
              Ocorrências Detectadas
            </h4>
            <div className="mt-2.5 flex flex-wrap gap-2">
              {missingEntries.map(([field, count]) => (
                <span
                  key={field}
                  className="rounded border border-amber-500/30 bg-nexus-obsidian px-2.5 py-1 font-mono text-[11px] text-amber-200"
                >
                  ausente:{field} ({count}x)
                </span>
              ))}
              {issueEntries.map(([code, count]) => (
                <span
                  key={code}
                  className="rounded border border-rose-500/30 bg-nexus-obsidian px-2.5 py-1 font-mono text-[11px] text-rose-200"
                >
                  {code} ({count}x)
                </span>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
