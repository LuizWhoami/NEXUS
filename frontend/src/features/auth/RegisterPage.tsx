import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { ApiError, apiRequest } from "@/shared/lib/api";
import { useAuthStore } from "@/shared/stores/authStore";
import type { MeResponse } from "@/shared/types/identity";

const registerSchema = z.object({
  full_name: z.string().min(2, "Informe seu nome completo."),
  email: z.string().email("Informe um e-mail válido."),
  organization_name: z.string().min(2, "Informe o nome da sua organização."),
  password: z.string().min(10, "A senha deve ter no mínimo 10 caracteres."),
});

type RegisterFormValues = z.infer<typeof registerSchema>;

export function RegisterPage() {
  const navigate = useNavigate();
  const [serverError, setServerError] = useState<string | null>(null);
  const { setTokens, setSessionContext } = useAuthStore();

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<RegisterFormValues>({
    resolver: zodResolver(registerSchema),
  });

  const onSubmit = async (values: RegisterFormValues) => {
    setServerError(null);
    try {
      const res = await apiRequest<{
        tokens: { access: string; refresh: string };
      }>("/auth/register/", {
        method: "POST",
        skipAuth: true,
        skipOrgHeader: true,
        body: JSON.stringify(values),
      });

      setTokens(res.tokens.access, res.tokens.refresh);
      const me = await apiRequest<MeResponse>("/auth/me/", { skipOrgHeader: true });
      setSessionContext(me.user, me.memberships);
      navigate("/app/overview");
    } catch (err) {
      if (err instanceof ApiError) {
        setServerError(err.message);
      } else {
        setServerError("Não foi possível concluir o cadastro.");
      }
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-nexus-void px-4 py-10">
      <div className="nexus-card w-full max-w-md p-8">
        <div className="mb-6">
          <span className="font-mono text-xs font-semibold uppercase tracking-widest text-nexus-emerald">
            NEXUS Intelligence
          </span>
          <h1 className="mt-2 text-2xl font-bold text-white">Criar Conta e Organização</h1>
          <p className="mt-1 text-sm text-zinc-400">
            Provisione um ambiente isolado para os dados da sua empresa.
          </p>
        </div>

        {serverError && (
          <div className="mb-4 rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-300">
            {serverError}
          </div>
        )}

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div>
            <label className="mb-1.5 block text-xs font-medium text-zinc-300" htmlFor="full_name">
              Nome completo
            </label>
            <input
              id="full_name"
              type="text"
              placeholder="Ex.: Mariana Costa"
              className="nexus-input"
              {...register("full_name")}
            />
            {errors.full_name && (
              <p className="mt-1 text-xs text-rose-400">{errors.full_name.message}</p>
            )}
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-medium text-zinc-300" htmlFor="email">
              E-mail corporativo
            </label>
            <input
              id="email"
              type="email"
              placeholder="mariana@empresa.com.br"
              className="nexus-input"
              {...register("email")}
            />
            {errors.email && (
              <p className="mt-1 text-xs text-rose-400">{errors.email.message}</p>
            )}
          </div>

          <div>
            <label
              className="mb-1.5 block text-xs font-medium text-zinc-300"
              htmlFor="organization_name"
            >
              Nome da Organização
            </label>
            <input
              id="organization_name"
              type="text"
              placeholder="Ex.: Horizonte Logística S.A."
              className="nexus-input"
              {...register("organization_name")}
            />
            {errors.organization_name && (
              <p className="mt-1 text-xs text-rose-400">{errors.organization_name.message}</p>
            )}
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-medium text-zinc-300" htmlFor="password">
              Senha (mínimo 10 caracteres)
            </label>
            <input
              id="password"
              type="password"
              placeholder="Crie uma senha forte"
              className="nexus-input"
              {...register("password")}
            />
            {errors.password && (
              <p className="mt-1 text-xs text-rose-400">{errors.password.message}</p>
            )}
          </div>

          <button type="submit" disabled={isSubmitting} className="nexus-btn-primary w-full">
            {isSubmitting ? "Provisionando ambiente..." : "Criar Ambiente NEXUS"}
          </button>
        </form>

        <p className="mt-6 text-center text-sm text-zinc-400">
          Já possui conta?{" "}
          <Link to="/login" className="font-medium text-nexus-emerald hover:underline">
            Fazer login
          </Link>
        </p>
      </div>
    </div>
  );
}
