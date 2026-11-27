import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { Building2 } from "lucide-react";
import { ApiError, apiRequest } from "@/shared/lib/api";
import { useAuthStore } from "@/shared/stores/authStore";
import type { MeResponse, Organization } from "@/shared/types/identity";

const orgSchema = z.object({
  name: z.string().min(2, "Informe o nome da organização."),
  segment: z.string().optional(),
  currency: z.string().length(3, "Use código ISO de 3 letras (ex.: BRL, USD)."),
});

type OrgFormValues = z.infer<typeof orgSchema>;

export function OnboardingPage() {
  const navigate = useNavigate();
  const [serverError, setServerError] = useState<string | null>(null);
  const { setSessionContext, setActiveOrgId } = useAuthStore();

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<OrgFormValues>({
    resolver: zodResolver(orgSchema),
    defaultValues: { currency: "BRL", segment: "" },
  });

  const onSubmit = async (values: OrgFormValues) => {
    setServerError(null);
    try {
      const created = await apiRequest<{ organization: Organization }>("/organizations/", {
        method: "POST",
        skipOrgHeader: true,
        body: JSON.stringify(values),
      });
      const me = await apiRequest<MeResponse>("/auth/me/", { skipOrgHeader: true });
      setSessionContext(me.user, me.memberships);
      setActiveOrgId(created.organization.id);
      navigate("/app/overview");
    } catch (err) {
      setServerError(err instanceof ApiError ? err.message : "Erro ao criar organização.");
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-nexus-void px-4">
      <div className="nexus-card w-full max-w-lg p-8">
        <div className="mb-6 flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-nexus-emerald/30 bg-nexus-emerald/15 text-nexus-emerald">
            <Building2 className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-white">Nova Organização</h1>
            <p className="text-xs text-zinc-400">
              Cada organização possui armazenamento, métricas e políticas RLS isoladas.
            </p>
          </div>
        </div>

        {serverError && (
          <div className="mb-4 rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-300">
            {serverError}
          </div>
        )}

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div>
            <label className="mb-1.5 block text-xs font-medium text-zinc-300">
              Nome da Organização
            </label>
            <input
              type="text"
              placeholder="Ex.: Vértice Tecnologia Ltda"
              className="nexus-input"
              {...register("name")}
            />
            {errors.name && <p className="mt-1 text-xs text-rose-400">{errors.name.message}</p>}
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1.5 block text-xs font-medium text-zinc-300">
                Segmento (opcional)
              </label>
              <input
                type="text"
                placeholder="Ex.: Varejo, SaaS, Serviços"
                className="nexus-input"
                {...register("segment")}
              />
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-medium text-zinc-300">
                Moeda Padrão
              </label>
              <input
                type="text"
                maxLength={3}
                className="nexus-input uppercase"
                {...register("currency")}
              />
              {errors.currency && (
                <p className="mt-1 text-xs text-rose-400">{errors.currency.message}</p>
              )}
            </div>
          </div>

          <button type="submit" disabled={isSubmitting} className="nexus-btn-primary w-full">
            {isSubmitting ? "Criando..." : "Provisionar Ambiente Isolado"}
          </button>
        </form>
      </div>
    </div>
  );
}
