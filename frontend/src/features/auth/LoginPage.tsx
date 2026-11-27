import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { ApiError, apiRequest } from "@/shared/lib/api";
import { useAuthStore } from "@/shared/stores/authStore";
import type { MeResponse } from "@/shared/types/identity";

const loginSchema = z.object({
  email: z.string().email("Informe um e-mail válido."),
  password: z.string().min(1, "Informe sua senha."),
});

type LoginFormValues = z.infer<typeof loginSchema>;

export function LoginPage() {
  const navigate = useNavigate();
  const [serverError, setServerError] = useState<string | null>(null);
  const { setTokens, setSessionContext } = useAuthStore();

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
  });

  const onSubmit = async (values: LoginFormValues) => {
    setServerError(null);
    try {
      const tokens = await apiRequest<{ access: string; refresh: string }>("/auth/login/", {
        method: "POST",
        skipAuth: true,
        skipOrgHeader: true,
        body: JSON.stringify(values),
      });
      setTokens(tokens.access, tokens.refresh);

      const me = await apiRequest<MeResponse>("/auth/me/", { skipOrgHeader: true });
      setSessionContext(me.user, me.memberships);

      if (me.memberships.length === 0) {
        navigate("/onboarding");
      } else {
        navigate("/app/overview");
      }
    } catch (err) {
      if (err instanceof ApiError) {
        setServerError(
          err.status === 401 ? "E-mail ou senha inválidos." : err.message
        );
      } else {
        setServerError("Não foi possível conectar ao servidor.");
      }
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-nexus-void px-4">
      <div className="nexus-card w-full max-w-md p-8">
        <div className="mb-6">
          <span className="font-mono text-xs font-semibold uppercase tracking-widest text-nexus-emerald">
            NEXUS Intelligence
          </span>
          <h1 className="mt-2 text-2xl font-bold text-white">Acessar Plataforma</h1>
          <p className="mt-1 text-sm text-zinc-400">
            Entre com suas credenciais corporativas para acessar seu ambiente.
          </p>
        </div>

        {serverError && (
          <div className="mb-4 rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-300">
            {serverError}
          </div>
        )}

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div>
            <label className="mb-1.5 block text-xs font-medium text-zinc-300" htmlFor="email">
              E-mail corporativo
            </label>
            <input
              id="email"
              type="email"
              autoComplete="email"
              placeholder="nome@empresa.com.br"
              className="nexus-input"
              {...register("email")}
            />
            {errors.email && (
              <p className="mt-1 text-xs text-rose-400">{errors.email.message}</p>
            )}
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-medium text-zinc-300" htmlFor="password">
              Senha
            </label>
            <input
              id="password"
              type="password"
              autoComplete="current-password"
              placeholder="••••••••••"
              className="nexus-input"
              {...register("password")}
            />
            {errors.password && (
              <p className="mt-1 text-xs text-rose-400">{errors.password.message}</p>
            )}
          </div>

          <button type="submit" disabled={isSubmitting} className="nexus-btn-primary w-full">
            {isSubmitting ? "Autenticando..." : "Entrar"}
          </button>
        </form>

        <p className="mt-6 text-center text-sm text-zinc-400">
          Ainda não possui conta?{" "}
          <Link to="/register" className="font-medium text-nexus-emerald hover:underline">
            Criar ambiente
          </Link>
        </p>
      </div>
    </div>
  );
}
