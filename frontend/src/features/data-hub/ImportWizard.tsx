import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  FileSpreadsheet,
  RotateCcw,
  UploadCloud,
} from "lucide-react";
import { ApiError, apiRequest } from "@/shared/lib/api";
import type {
  DataSource,
  DomainSchemasResponse,
  ImportJob,
  TargetDomain,
  UploadImportResponse,
} from "@/shared/types/dataHub";
import { DataQualityCard } from "@/features/data-hub/DataQualityCard";

interface ImportWizardProps {
  sources: DataSource[];
  schemas: DomainSchemasResponse;
  onNeedCreateSource: () => void;
}

const DOMAIN_LABELS: Record<TargetDomain, string> = {
  TRANSACTIONS: "Transações Financeiras (Receitas & Despesas)",
  SALES: "Vendas & Pedidos",
  CUSTOMERS: "Cadastro de Clientes",
};

export function ImportWizard({
  sources,
  schemas,
  onNeedCreateSource,
}: ImportWizardProps) {
  const queryClient = useQueryClient();

  const [step, setStep] = useState<1 | 2 | 3 | 4>(1);
  const [selectedSourceId, setSelectedSourceId] = useState<string>(sources[0]?.id ?? "");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [activeJob, setActiveJob] = useState<ImportJob | null>(null);
  const [columnMap, setColumnMap] = useState<Record<string, string>>({});
  const [saveAsDefault, setSaveAsDefault] = useState<boolean>(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const effectiveSourceId = selectedSourceId || sources[0]?.id || "";
  const activeSource = sources.find((s) => s.id === effectiveSourceId);

  // Etapa 1 -> 2: Upload & Pré-visualização
  const uploadMutation = useMutation({
    mutationFn: async () => {
      if (!effectiveSourceId || !selectedFile) {
        throw new Error("Selecione uma fonte de dados e um arquivo CSV ou XLSX.");
      }
      const formData = new FormData();
      formData.append("data_source_id", effectiveSourceId);
      formData.append("file", selectedFile);

      return apiRequest<UploadImportResponse>("/imports/upload/", {
        method: "POST",
        body: formData,
      });
    },
    onSuccess: (data) => {
      setErrorMsg(null);
      setActiveJob(data.import_job);
      setColumnMap(data.suggested_mapping || {});
      setStep(2);
      queryClient.invalidateQueries({ queryKey: ["import-jobs"] });
    },
    onError: (err) => {
      setErrorMsg(err instanceof ApiError ? err.message : (err as Error).message);
    },
  });

  // Etapa 2 -> 3: Mapeamento, Validação & Data Quality Score
  const validateMutation = useMutation({
    mutationFn: () => {
      if (!activeJob) throw new Error("Job de importação não encontrado.");
      return apiRequest<ImportJob>(`/imports/${activeJob.id}/map-and-validate/`, {
        method: "POST",
        body: JSON.stringify({
          column_map: columnMap,
          save_as_default: saveAsDefault,
        }),
      });
    },
    onSuccess: (updatedJob) => {
      setErrorMsg(null);
      setActiveJob(updatedJob);
      setStep(3);
      queryClient.invalidateQueries({ queryKey: ["import-jobs"] });
    },
    onError: (err) => {
      setErrorMsg(err instanceof ApiError ? err.message : "Erro ao validar dados.");
    },
  });

  // Etapa 3 -> 4: Confirmação e Processamento Atômico
  const confirmMutation = useMutation({
    mutationFn: (commitValidOnly: boolean) => {
      if (!activeJob) throw new Error("Job de importação não encontrado.");
      return apiRequest<ImportJob>(`/imports/${activeJob.id}/confirm/`, {
        method: "POST",
        body: JSON.stringify({ commit_valid_only: commitValidOnly }),
      });
    },
    onSuccess: (completedJob) => {
      setErrorMsg(null);
      setActiveJob(completedJob);
      setStep(4);
      queryClient.invalidateQueries({ queryKey: ["import-jobs"] });
      queryClient.invalidateQueries({ queryKey: ["data-sources"] });
    },
    onError: (err) => {
      setErrorMsg(err instanceof ApiError ? err.message : "Erro ao confirmar importação.");
    },
  });

  const resetWizard = () => {
    setStep(1);
    setSelectedFile(null);
    setActiveJob(null);
    setColumnMap({});
    setErrorMsg(null);
  };

  if (sources.length === 0) {
    return (
      <div className="nexus-card border-dashed p-10 text-center">
        <FileSpreadsheet className="mx-auto h-10 w-10 text-nexus-emerald" />
        <h3 className="mt-4 text-lg font-semibold text-white">
          Crie uma Fonte de Dados antes de importar
        </h3>
        <p className="mx-auto mt-2 max-w-lg text-sm text-zinc-400">
          As fontes de dados organizam a origem (ex.: ERP Financeiro, Planilha de Vendas) e
          garantem controle de idempotência para evitar importações duplicadas.
        </p>
        <button type="button" onClick={onNeedCreateSource} className="nexus-btn-primary mt-6">
          Criar Primeira Fonte de Dados
        </button>
      </div>
    );
  }

  const domainSpecs = activeJob ? schemas[activeJob.target_domain] ?? [] : [];
  const mappedTargets = new Set(Object.values(columnMap).filter(Boolean));
  const missingRequiredSpecs = domainSpecs.filter((s) => s.required && !mappedTargets.has(s.key));
  const netEligibleRows = activeJob
    ? Math.max(0, activeJob.valid_rows - activeJob.duplicate_rows)
    : 0;

  return (
    <div className="space-y-6">
      {/* Indicador de Etapas */}
      <div className="nexus-card grid grid-cols-2 gap-2 p-3 sm:grid-cols-4">
        {[
          { num: 1, title: "1. Upload & Formato" },
          { num: 2, title: "2. Preview & Mapeamento" },
          { num: 3, title: "3. Validação & Qualidade" },
          { num: 4, title: "4. Relatório Final" },
        ].map((item) => {
          const isCurrent = step === item.num;
          const isDone = step > item.num;
          return (
            <div
              key={item.num}
              className={`rounded-lg px-3 py-2 text-center font-mono text-xs transition ${
                isCurrent
                  ? "border border-nexus-emerald/40 bg-nexus-emerald/15 font-semibold text-nexus-emeraldBright"
                  : isDone
                  ? "bg-nexus-graphite text-zinc-300"
                  : "text-zinc-500"
              }`}
            >
              {item.title}
            </div>
          );
        })}
      </div>

      {errorMsg && (
        <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-300">
          {errorMsg}
        </div>
      )}

      {/* STEP 1: UPLOAD */}
      {step === 1 && (
        <div className="nexus-card space-y-6 p-6">
          <div>
            <h2 className="text-lg font-semibold text-white">Enviar Arquivo CSV ou XLSX</h2>
            <p className="mt-1 text-xs text-zinc-400">
              Limite máximo de 25 MB. O arquivo será analisado e pré-visualizado antes de
              qualquer gravação operacional.
            </p>
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            <div>
              <label className="mb-1.5 block text-xs font-medium text-zinc-300">
                Fonte de Dados
              </label>
              <select
                value={effectiveSourceId}
                onChange={(e) => setSelectedSourceId(e.target.value)}
                className="nexus-input"
              >
                {sources.map((src) => (
                  <option key={src.id} value={src.id}>
                    {src.name} — {DOMAIN_LABELS[src.target_domain]}
                  </option>
                ))}
              </select>
              {activeSource && (
                <p className="mt-1.5 font-mono text-[11px] text-zinc-500">
                  Domínio alvo: {activeSource.target_domain} · Tipo: {activeSource.source_type}
                </p>
              )}
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-medium text-zinc-300">
                Arquivo (.csv ou .xlsx)
              </label>
              <label className="flex cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed border-nexus-border bg-nexus-graphite/60 px-4 py-6 text-center transition hover:border-nexus-emerald/60">
                <UploadCloud className="h-7 w-7 text-nexus-emerald" />
                <span className="mt-2 text-xs font-medium text-zinc-200">
                  {selectedFile ? selectedFile.name : "Clique para selecionar planilha"}
                </span>
                <span className="mt-1 font-mono text-[11px] text-zinc-500">
                  {selectedFile
                    ? `${(selectedFile.size / 1024).toFixed(1)} KB`
                    : "UTF-8, Latin-1 ou Excel OpenXML"}
                </span>
                <input
                  type="file"
                  accept=".csv,.xlsx"
                  className="hidden"
                  onChange={(e) => setSelectedFile(e.target.files?.[0] ?? null)}
                />
              </label>
            </div>
          </div>

          <div className="flex justify-end">
            <button
              type="button"
              disabled={!selectedFile || uploadMutation.isPending}
              onClick={() => uploadMutation.mutate()}
              className="nexus-btn-primary"
            >
              {uploadMutation.isPending ? "Analisando colunas..." : "Analisar e Pré-visualizar"}
              <ArrowRight className="h-4 w-4" />
            </button>
          </div>
        </div>
      )}

      {/* STEP 2: PREVIEW & MAPPING */}
      {step === 2 && activeJob && (
        <div className="space-y-6">
          {/* Pré-visualização */}
          <div className="nexus-card p-6">
            <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-base font-semibold text-white">
                  Pré-visualização ({activeJob.original_filename})
                </h2>
                <p className="text-xs text-zinc-400">
                  {activeJob.total_rows} linhas detectadas · Formato {activeJob.file_format} ·
                  Exibindo até 20 primeiras linhas
                </p>
              </div>
              <span className="rounded border border-nexus-border bg-nexus-graphite px-2.5 py-1 font-mono text-[11px] text-zinc-400">
                SHA-256: {activeJob.file_hash.slice(0, 12)}...
              </span>
            </div>

            <div className="max-h-64 overflow-auto rounded-lg border border-nexus-border">
              <table className="w-full text-left font-mono text-xs">
                <thead className="sticky top-0 bg-nexus-graphite text-zinc-300">
                  <tr>
                    {activeJob.detected_columns.map((col) => (
                      <th key={col} className="whitespace-nowrap border-b border-nexus-border px-3 py-2">
                        {col}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-nexus-border">
                  {activeJob.preview_rows.slice(0, 8).map((row, idx) => (
                    <tr key={idx} className="hover:bg-nexus-graphite/40">
                      {activeJob.detected_columns.map((col) => (
                        <td key={col} className="whitespace-nowrap px-3 py-2 text-zinc-400">
                          {row[col] || <span className="text-zinc-600">—</span>}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Mapeamento de Campos */}
          <div className="nexus-card space-y-4 p-6">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="text-base font-semibold text-white">Mapeamento de Colunas</h3>
                <p className="text-xs text-zinc-400">
                  Associe cada coluna da planilha ao esquema canônico ou deixe como "Ignorar".
                </p>
              </div>
              {missingRequiredSpecs.length > 0 && (
                <div className="rounded-lg border border-amber-500/40 bg-amber-500/10 px-3 py-1.5 text-xs text-amber-300">
                  Obrigatórios pendentes:{" "}
                  <strong>{missingRequiredSpecs.map((s) => s.label).join(", ")}</strong>
                </div>
              )}
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-nexus-border uppercase text-zinc-500">
                    <th className="pb-2.5">Coluna no Arquivo</th>
                    <th className="pb-2.5">Tipo Inferido / Preenchimento</th>
                    <th className="pb-2.5">Amostra</th>
                    <th className="pb-2.5">Campo Canônico NEXUS</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-nexus-border">
                  {activeJob.detected_columns.map((col) => {
                    const stat = activeJob.column_stats[col];
                    return (
                      <tr key={col}>
                        <td className="py-3 font-mono font-medium text-zinc-200">{col}</td>
                        <td className="py-3 font-mono text-zinc-400">
                          {stat?.inferred_type ?? "text"} · {stat?.completeness_pct ?? 0}%
                        </td>
                        <td className="py-3 font-mono text-zinc-500">
                          {(stat?.sample_values ?? []).join(" | ") || "—"}
                        </td>
                        <td className="py-3">
                          <select
                            value={columnMap[col] ?? ""}
                            onChange={(e) =>
                              setColumnMap((prev) => ({ ...prev, [col]: e.target.value }))
                            }
                            className="nexus-input py-1.5 text-xs"
                          >
                            <option value="">-- Ignorar coluna --</option>
                            {domainSpecs.map((spec) => (
                              <option key={spec.key} value={spec.key}>
                                {spec.label} {spec.required ? "(Obrigatório)" : ""}
                              </option>
                            ))}
                          </select>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-4 border-t border-nexus-border pt-4">
              <label className="flex items-center gap-2 text-xs text-zinc-300">
                <input
                  type="checkbox"
                  checked={saveAsDefault}
                  onChange={(e) => setSaveAsDefault(e.target.checked)}
                  className="rounded border-nexus-border bg-nexus-graphite text-nexus-emerald"
                />
                Salvar este mapeamento como padrão para esta fonte de dados
              </label>

              <div className="flex items-center gap-3">
                <button type="button" onClick={resetWizard} className="nexus-btn-secondary">
                  <ArrowLeft className="h-4 w-4" />
                  Trocar Arquivo
                </button>
                <button
                  type="button"
                  disabled={validateMutation.isPending}
                  onClick={() => validateMutation.mutate()}
                  className="nexus-btn-primary"
                >
                  {validateMutation.isPending
                    ? "Validando linhas..."
                    : "Validar e Calcular Qualidade"}
                  <ArrowRight className="h-4 w-4" />
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* STEP 3: VALIDATION, QUALITY REPORT & CONFIRMATION */}
      {step === 3 && activeJob && (
        <div className="space-y-6">
          {/* Contadores */}
          <div className="grid gap-4 sm:grid-cols-4">
            <div className="nexus-card p-4">
              <p className="text-xs text-zinc-400">Total Analisado</p>
              <p className="mt-1 font-mono text-2xl font-bold text-white">
                {activeJob.total_rows}
              </p>
            </div>
            <div className="nexus-card p-4">
              <p className="text-xs text-zinc-400">Linhas Válidas</p>
              <p className="mt-1 font-mono text-2xl font-bold text-nexus-emeraldBright">
                {activeJob.valid_rows}
              </p>
            </div>
            <div className="nexus-card p-4">
              <p className="text-xs text-zinc-400">Linhas Inválidas</p>
              <p className="mt-1 font-mono text-2xl font-bold text-rose-400">
                {activeJob.invalid_rows}
              </p>
            </div>
            <div className="nexus-card p-4">
              <p className="text-xs text-zinc-400">Duplicidades Detectadas</p>
              <p className="mt-1 font-mono text-2xl font-bold text-amber-300">
                {activeJob.duplicate_rows}
              </p>
            </div>
          </div>

          {activeJob.quality_report && <DataQualityCard report={activeJob.quality_report} />}

          {/* Lista de Inconsistências (nunca importa silenciosamente) */}
          {activeJob.error_summary.length > 0 && (
            <div className="nexus-card border-amber-500/40 p-6">
              <div className="flex items-center gap-2 text-amber-300">
                <AlertTriangle className="h-5 w-5" />
                <h3 className="text-base font-semibold">
                  Inconsistências e Duplicidades Encontradas
                </h3>
              </div>
              <p className="mt-1 text-xs text-zinc-400">
                O NEXUS bloqueia importações silenciosas. Revise as ocorrências abaixo antes de
                confirmar.
              </p>

              <div className="mt-4 max-h-60 space-y-2 overflow-y-auto">
                {activeJob.error_summary.map((item) => (
                  <div
                    key={item.row_number}
                    className="rounded-lg border border-nexus-border bg-nexus-graphite/70 px-4 py-2.5 text-xs"
                  >
                    <span className="font-mono font-semibold text-zinc-200">
                      Linha #{item.row_number}:
                    </span>{" "}
                    {item.duplicate_reason && (
                      <span className="text-amber-300">{item.duplicate_reason} </span>
                    )}
                    {item.errors.map((e, i) => (
                      <span key={i} className="text-rose-300">
                        [{e.field}] {e.message}{" "}
                      </span>
                    ))}
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Barra de Confirmação */}
          <div className="nexus-card flex flex-wrap items-center justify-between gap-4 p-6">
            <button
              type="button"
              onClick={() => setStep(2)}
              className="nexus-btn-secondary"
            >
              <ArrowLeft className="h-4 w-4" />
              Ajustar Mapeamento
            </button>

            <div className="flex flex-wrap items-center gap-3">
              {activeJob.status === "VALIDATED" ? (
                <button
                  type="button"
                  disabled={confirmMutation.isPending}
                  onClick={() => confirmMutation.mutate(false)}
                  className="nexus-btn-primary"
                >
                  {confirmMutation.isPending
                    ? "Processando..."
                    : `Confirmar Importação (${activeJob.valid_rows} registros)`}
                </button>
              ) : (
                <button
                  type="button"
                  disabled={confirmMutation.isPending || netEligibleRows === 0}
                  onClick={() => confirmMutation.mutate(true)}
                  className="nexus-btn-primary"
                >
                  {confirmMutation.isPending
                    ? "Processando..."
                    : netEligibleRows > 0
                    ? `Importar Somente Válidas e Inéditas (${netEligibleRows})`
                    : "Nenhum registro inédito válido para importar"}
                </button>
              )}
            </div>
          </div>
        </div>
      )}

      {/* STEP 4: COMPLETED */}
      {step === 4 && activeJob && (
        <div className="nexus-card space-y-6 p-8 text-center">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full border border-nexus-emerald/40 bg-nexus-emerald/15 text-nexus-emerald">
            <CheckCircle2 className="h-6 w-6" />
          </div>
          <div>
            <h2 className="text-xl font-bold text-white">Importação Concluída com Sucesso</h2>
            <p className="mt-1 text-sm text-zinc-400">
              <strong className="text-nexus-emeraldBright">
                {activeJob.imported_rows} registros
              </strong>{" "}
              foram normalizados e persistidos no ambiente isolado da organização.
            </p>
          </div>

          <div className="mx-auto grid max-w-xl grid-cols-3 gap-3 rounded-xl border border-nexus-border bg-nexus-graphite/60 p-4 text-xs">
            <div>
              <p className="text-zinc-500">Importados</p>
              <p className="mt-1 font-mono text-base font-bold text-nexus-emeraldBright">
                {activeJob.imported_rows}
              </p>
            </div>
            <div>
              <p className="text-zinc-500">Ignorados (Duplicados)</p>
              <p className="mt-1 font-mono text-base font-bold text-amber-300">
                {activeJob.duplicate_rows}
              </p>
            </div>
            <div>
              <p className="text-zinc-500">Rejeitados (Inválidos)</p>
              <p className="mt-1 font-mono text-base font-bold text-rose-400">
                {activeJob.invalid_rows}
              </p>
            </div>
          </div>

          <div>
            <button type="button" onClick={resetWizard} className="nexus-btn-primary">
              <RotateCcw className="h-4 w-4" />
              Realizar Nova Importação
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
