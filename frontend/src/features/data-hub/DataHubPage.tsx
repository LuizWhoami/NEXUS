import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Database,
  FileSpreadsheet,
  History,
  Plus,
  PlusCircle,
  Server,
} from "lucide-react";
import { ApiError, apiRequest } from "@/shared/lib/api";
import { useAuthStore } from "@/shared/stores/authStore";
import type { PaginatedResponse } from "@/shared/types/identity";
import type {
  DataSource,
  DomainSchemasResponse,
  ImportJob,
  SourceType,
  TargetDomain,
} from "@/shared/types/dataHub";
import { DataQualityCard } from "@/features/data-hub/DataQualityCard";
import { ImportWizard } from "@/features/data-hub/ImportWizard";
import { ManualEntryModal } from "@/features/data-hub/ManualEntryModal";

type ActiveTab = "wizard" | "sources" | "history";

export function DataHubPage() {
  const queryClient = useQueryClient();
  const activeOrgId = useAuthStore((s) => s.activeOrgId);

  const [tab, setTab] = useState<ActiveTab>("wizard");
  const [showNewSourceForm, setShowNewSourceForm] = useState(false);
  const [showManualModal, setShowManualModal] = useState(false);
  const [inspectedJob, setInspectedJob] = useState<ImportJob | null>(null);

  // Estado do formulário de criação de fonte
  const [sourceName, setSourceName] = useState("");
  const [sourceType, setSourceType] = useState<SourceType>("CSV");
  const [targetDomain, setTargetDomain] = useState<TargetDomain>("TRANSACTIONS");
  const [sourceDesc, setSourceDesc] = useState("");
  const [sourceError, setSourceError] = useState<string | null>(null);

  const schemasQuery = useQuery({
    queryKey: ["data-hub-schemas", activeOrgId],
    queryFn: () => apiRequest<DomainSchemasResponse>("/data-sources/schemas/"),
    enabled: Boolean(activeOrgId),
  });

  const sourcesQuery = useQuery({
    queryKey: ["data-sources", activeOrgId],
    queryFn: () => apiRequest<PaginatedResponse<DataSource>>("/data-sources/"),
    enabled: Boolean(activeOrgId),
  });

  const jobsQuery = useQuery({
    queryKey: ["import-jobs", activeOrgId],
    queryFn: () => apiRequest<PaginatedResponse<ImportJob>>("/imports/"),
    enabled: Boolean(activeOrgId),
  });

  const createSourceMutation = useMutation({
    mutationFn: () =>
      apiRequest<DataSource>("/data-sources/", {
        method: "POST",
        body: JSON.stringify({
          name: sourceName,
          source_type: sourceType,
          target_domain: targetDomain,
          description: sourceDesc,
        }),
      }),
    onSuccess: () => {
      setSourceName("");
      setSourceDesc("");
      setSourceError(null);
      setShowNewSourceForm(false);
      queryClient.invalidateQueries({ queryKey: ["data-sources"] });
    },
    onError: (err) => {
      setSourceError(err instanceof ApiError ? err.message : "Erro ao criar fonte de dados.");
    },
  });

  const sources = sourcesQuery.data?.results ?? [];
  const jobs = jobsQuery.data?.results ?? [];

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      {/* Cabeçalho */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white">Data Hub</h1>
          <p className="mt-1 text-sm text-zinc-400">
            Ingestão auditável de CSV, XLSX, entrada manual e APIs com controle de qualidade e
            idempotência.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {sources.length > 0 && schemasQuery.data && (
            <button
              type="button"
              onClick={() => setShowManualModal(true)}
              className="nexus-btn-secondary"
            >
              <PlusCircle className="h-4 w-4 text-nexus-emerald" />
              Entrada Manual
            </button>
          )}
          <button
            type="button"
            onClick={() => {
              setTab("sources");
              setShowNewSourceForm(true);
            }}
            className="nexus-btn-primary"
          >
            <Plus className="h-4 w-4" />
            Nova Fonte de Dados
          </button>
        </div>
      </div>

      {/* Abas de Navegação */}
      <div className="flex flex-wrap gap-2 border-b border-nexus-border pb-3">
        <button
          type="button"
          onClick={() => setTab("wizard")}
          className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-xs font-medium transition ${
            tab === "wizard"
              ? "border border-nexus-emerald/40 bg-nexus-emerald/15 text-nexus-emeraldBright"
              : "text-zinc-400 hover:bg-nexus-graphite hover:text-zinc-200"
          }`}
        >
          <FileSpreadsheet className="h-4 w-4" />
          Importação Guiada (CSV / XLSX)
        </button>

        <button
          type="button"
          onClick={() => setTab("sources")}
          className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-xs font-medium transition ${
            tab === "sources"
              ? "border border-nexus-emerald/40 bg-nexus-emerald/15 text-nexus-emeraldBright"
              : "text-zinc-400 hover:bg-nexus-graphite hover:text-zinc-200"
          }`}
        >
          <Server className="h-4 w-4" />
          Fontes Conectadas ({sources.length})
        </button>

        <button
          type="button"
          onClick={() => setTab("history")}
          className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-xs font-medium transition ${
            tab === "history"
              ? "border border-nexus-emerald/40 bg-nexus-emerald/15 text-nexus-emeraldBright"
              : "text-zinc-400 hover:bg-nexus-graphite hover:text-zinc-200"
          }`}
        >
          <History className="h-4 w-4" />
          Histórico & Qualidade ({jobs.length})
        </button>
      </div>

      {/* CONTEÚDO DA ABA: WIZARD */}
      {tab === "wizard" && schemasQuery.data && (
        <ImportWizard
          sources={sources}
          schemas={schemasQuery.data}
          onNeedCreateSource={() => {
            setTab("sources");
            setShowNewSourceForm(true);
          }}
        />
      )}

      {/* CONTEÚDO DA ABA: FONTES DE DADOS */}
      {tab === "sources" && (
        <div className="space-y-6">
          {showNewSourceForm && (
            <div className="nexus-card p-6">
              <h2 className="text-base font-semibold text-white">Cadastrar Nova Fonte de Dados</h2>
              <p className="mt-1 text-xs text-zinc-400">
                Defina o tipo de origem e o domínio operacional dos registros.
              </p>

              {sourceError && (
                <div className="mt-4 rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-xs text-rose-300">
                  {sourceError}
                </div>
              )}

              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  createSourceMutation.mutate();
                }}
                className="mt-4 grid gap-4 sm:grid-cols-2"
              >
                <div>
                  <label className="mb-1.5 block text-xs font-medium text-zinc-300">
                    Nome da Fonte
                  </label>
                  <input
                    type="text"
                    required
                    placeholder="Ex.: ERP Conta Azul, Planilha Comercial"
                    value={sourceName}
                    onChange={(e) => setSourceName(e.target.value)}
                    className="nexus-input"
                  />
                </div>

                <div>
                  <label className="mb-1.5 block text-xs font-medium text-zinc-300">
                    Domínio de Dados
                  </label>
                  <select
                    value={targetDomain}
                    onChange={(e) => setTargetDomain(e.target.value as TargetDomain)}
                    className="nexus-input"
                  >
                    <option value="TRANSACTIONS">Transações Financeiras (Receitas/Despesas)</option>
                    <option value="SALES">Vendas e Pedidos</option>
                    <option value="CUSTOMERS">Cadastro de Clientes</option>
                  </select>
                </div>

                <div>
                  <label className="mb-1.5 block text-xs font-medium text-zinc-300">
                    Formato / Canal
                  </label>
                  <select
                    value={sourceType}
                    onChange={(e) => setSourceType(e.target.value as SourceType)}
                    className="nexus-input"
                  >
                    <option value="CSV">Arquivo CSV</option>
                    <option value="XLSX">Planilha Excel (XLSX)</option>
                    <option value="MANUAL">Entrada Manual</option>
                    <option value="API">API REST Externa</option>
                  </select>
                </div>

                <div>
                  <label className="mb-1.5 block text-xs font-medium text-zinc-300">
                    Descrição (opcional)
                  </label>
                  <input
                    type="text"
                    placeholder="Observações sobre periodicidade ou origem"
                    value={sourceDesc}
                    onChange={(e) => setSourceDesc(e.target.value)}
                    className="nexus-input"
                  />
                </div>

                <div className="flex justify-end gap-3 sm:col-span-2">
                  <button
                    type="button"
                    onClick={() => setShowNewSourceForm(false)}
                    className="nexus-btn-secondary"
                  >
                    Cancelar
                  </button>
                  <button
                    type="submit"
                    disabled={createSourceMutation.isPending}
                    className="nexus-btn-primary"
                  >
                    {createSourceMutation.isPending ? "Salvando..." : "Salvar Fonte"}
                  </button>
                </div>
              </form>
            </div>
          )}

          <div className="grid gap-4 md:grid-cols-2">
            {sources.map((src) => (
              <div key={src.id} className="nexus-card flex flex-col justify-between p-5">
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Database className="h-4 w-4 text-nexus-emerald" />
                      <h3 className="font-semibold text-white">{src.name}</h3>
                    </div>
                    <span className="rounded border border-nexus-border bg-nexus-graphite px-2 py-0.5 font-mono text-[11px] text-zinc-300">
                      {src.source_type}
                    </span>
                  </div>
                  <p className="mt-2 font-mono text-xs text-nexus-emeraldBright">
                    Domínio: {src.target_domain}
                  </p>
                  {src.description && (
                    <p className="mt-1.5 text-xs text-zinc-400">{src.description}</p>
                  )}
                </div>

                <div className="mt-4 flex items-center justify-between border-t border-nexus-border pt-3 text-xs text-zinc-500">
                  <span>{src.imports_count} importações registradas</span>
                  <span className="font-mono">
                    ID: {src.id.slice(0, 8)}
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* CONTEÚDO DA ABA: HISTÓRICO & QUALIDADE */}
      {tab === "history" && (
        <div className="space-y-6">
          <div className="nexus-card overflow-x-auto p-6">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-nexus-border uppercase text-zinc-500">
                  <th className="pb-3">Arquivo / Origem</th>
                  <th className="pb-3">Fonte</th>
                  <th className="pb-3">Status</th>
                  <th className="pb-3">Importados / Total</th>
                  <th className="pb-3">DQS</th>
                  <th className="pb-3">Data</th>
                  <th className="pb-3 text-right">Auditoria</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-nexus-border">
                {jobs.map((job) => (
                  <tr key={job.id} className="hover:bg-nexus-graphite/40">
                    <td className="py-3 font-medium text-zinc-200">{job.original_filename}</td>
                    <td className="py-3 text-zinc-400">{job.data_source_name}</td>
                    <td className="py-3">
                      <span
                        className={`rounded px-2 py-0.5 font-mono text-[11px] ${
                          job.status === "COMPLETED"
                            ? "bg-nexus-emerald/15 text-nexus-emeraldBright"
                            : job.status === "NEEDS_REVIEW"
                            ? "bg-amber-500/15 text-amber-300"
                            : "bg-nexus-graphite text-zinc-300"
                        }`}
                      >
                        {job.status}
                      </span>
                    </td>
                    <td className="py-3 font-mono text-zinc-300">
                      {job.imported_rows} / {job.total_rows}
                    </td>
                    <td className="py-3 font-mono font-semibold text-nexus-emeraldBright">
                      {job.quality_report ? `${job.quality_report.overall_score}%` : "—"}
                    </td>
                    <td className="py-3 font-mono text-zinc-500">
                      {new Date(job.created_at).toLocaleString("pt-BR")}
                    </td>
                    <td className="py-3 text-right">
                      {job.quality_report && (
                        <button
                          type="button"
                          onClick={() =>
                            setInspectedJob((prev) => (prev?.id === job.id ? null : job))
                          }
                          className="font-medium text-nexus-emerald hover:underline"
                        >
                          {inspectedJob?.id === job.id ? "Ocultar" : "Relatório DQS"}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>

            {jobs.length === 0 && (
              <p className="py-8 text-center text-sm text-zinc-500">
                Nenhuma importação registrada ainda nesta organização.
              </p>
            )}
          </div>

          {inspectedJob?.quality_report && (
            <DataQualityCard report={inspectedJob.quality_report} />
          )}
        </div>
      )}

      {/* Modal de Entrada Manual */}
      {showManualModal && schemasQuery.data && (
        <ManualEntryModal
          sources={sources}
          schemas={schemasQuery.data}
          onClose={() => setShowManualModal(false)}
          onSuccess={(job) => {
            setShowManualModal(false);
            setInspectedJob(job);
            setTab("history");
          }}
        />
      )}
    </div>
  );
}
