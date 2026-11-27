import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { PlusCircle, X } from "lucide-react";
import { ApiError, apiRequest } from "@/shared/lib/api";
import type {
  DataSource,
  DomainSchemasResponse,
  ImportJob,
} from "@/shared/types/dataHub";

interface ManualEntryModalProps {
  sources: DataSource[];
  schemas: DomainSchemasResponse;
  onClose: () => void;
  onSuccess: (job: ImportJob) => void;
}

export function ManualEntryModal({
  sources,
  schemas,
  onClose,
  onSuccess,
}: ManualEntryModalProps) {
  const queryClient = useQueryClient();
  const [selectedSourceId, setSelectedSourceId] = useState<string>(sources[0]?.id ?? "");
  const [values, setValues] = useState<Record<string, string>>({});
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const selectedSource = sources.find((s) => s.id === selectedSourceId);
  const fields = selectedSource ? schemas[selectedSource.target_domain] ?? [] : [];

  const submitMutation = useMutation({
    mutationFn: () =>
      apiRequest<ImportJob>(`/data-sources/${selectedSourceId}/ingest/`, {
        method: "POST",
        body: JSON.stringify({
          records: [values],
          commit_valid_only: false,
        }),
      }),
    onSuccess: (job) => {
      queryClient.invalidateQueries({ queryKey: ["import-jobs"] });
      queryClient.invalidateQueries({ queryKey: ["data-sources"] });
      onSuccess(job);
    },
    onError: (err) => {
      setErrorMsg(
        err instanceof ApiError ? err.message : "Erro ao registrar lançamento manual."
      );
    },
  });

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-xs">
      <div className="nexus-card max-h-[90vh] w-full max-w-2xl overflow-y-auto p-6">
        <div className="flex items-center justify-between border-b border-nexus-border pb-4">
          <div className="flex items-center gap-2.5">
            <PlusCircle className="h-5 w-5 text-nexus-emerald" />
            <div>
              <h2 className="text-lg font-semibold text-white">Entrada Manual Estruturada</h2>
              <p className="text-xs text-zinc-400">
                Submete o registro pelo mesmo pipeline de validação, idempotência e qualidade.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-zinc-400 hover:bg-nexus-slate hover:text-white"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {errorMsg && (
          <div className="mt-4 rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-xs text-rose-300">
            {errorMsg}
          </div>
        )}

        <form
          onSubmit={(e) => {
            e.preventDefault();
            setErrorMsg(null);
            submitMutation.mutate();
          }}
          className="mt-5 space-y-4"
        >
          <div>
            <label className="mb-1.5 block text-xs font-medium text-zinc-300">
              Fonte de Dados de Destino
            </label>
            <select
              value={selectedSourceId}
              onChange={(e) => {
                setSelectedSourceId(e.target.value);
                setValues({});
              }}
              className="nexus-input"
              required
            >
              {sources.map((src) => (
                <option key={src.id} value={src.id}>
                  {src.name} ({src.target_domain})
                </option>
              ))}
            </select>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            {fields.map((field) => (
              <div key={field.key}>
                <label className="mb-1 block text-xs font-medium text-zinc-300">
                  {field.label}{" "}
                  {field.required && <span className="text-nexus-emerald">*</span>}
                </label>

                {field.field_type === "enum" && field.allowed_values.length > 0 ? (
                  <select
                    required={field.required}
                    value={values[field.key] ?? ""}
                    onChange={(e) =>
                      setValues((prev) => ({ ...prev, [field.key]: e.target.value }))
                    }
                    className="nexus-input"
                  >
                    <option value="">Selecione...</option>
                    {field.allowed_values.map((opt) => (
                      <option key={opt} value={opt}>
                        {opt}
                      </option>
                    ))}
                  </select>
                ) : (
                  <input
                    type={field.field_type === "date" ? "date" : "text"}
                    required={field.required}
                    placeholder={field.description}
                    value={values[field.key] ?? ""}
                    onChange={(e) =>
                      setValues((prev) => ({ ...prev, [field.key]: e.target.value }))
                    }
                    className="nexus-input"
                  />
                )}
              </div>
            ))}
          </div>

          <div className="flex justify-end gap-3 border-t border-nexus-border pt-4">
            <button type="button" onClick={onClose} className="nexus-btn-secondary">
              Cancelar
            </button>
            <button
              type="submit"
              disabled={submitMutation.isPending || !selectedSourceId}
              className="nexus-btn-primary"
            >
              {submitMutation.isPending ? "Validando e Gravando..." : "Salvar Registro"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
