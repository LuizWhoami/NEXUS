import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Shield, UserPlus, Users } from "lucide-react";
import { ApiError, apiRequest } from "@/shared/lib/api";
import { useAuthStore } from "@/shared/stores/authStore";
import type {
  AuditLogEntry,
  Invitation,
  Membership,
  PaginatedResponse,
} from "@/shared/types/identity";

export function SettingsPage() {
  const queryClient = useQueryClient();
  const activeMembership = useAuthStore((s) => s.getActiveMembership());
  const canManage =
    activeMembership?.role.permissions.includes("*") ||
    activeMembership?.role.permissions.includes("members.manage");

  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState<"ADMIN" | "ANALYST" | "VIEWER">("ANALYST");
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const membersQuery = useQuery({
    queryKey: ["org-members", activeMembership?.organization.id],
    queryFn: () => apiRequest<PaginatedResponse<Membership>>("/organizations/members/"),
    enabled: Boolean(activeMembership),
  });

  const auditQuery = useQuery({
    queryKey: ["org-audit", activeMembership?.organization.id],
    queryFn: () => apiRequest<PaginatedResponse<AuditLogEntry>>("/organizations/audit-logs/"),
    enabled: Boolean(activeMembership && canManage),
  });

  const inviteMutation = useMutation({
    mutationFn: () =>
      apiRequest<{ invitation: Invitation; invite_token: string }>(
        "/organizations/invitations/",
        {
          method: "POST",
          body: JSON.stringify({ email: inviteEmail, role_code: inviteRole }),
        }
      ),
    onSuccess: (data) => {
      setErrorMsg(null);
      setInviteEmail("");
      setFeedback(
        `Convite emitido para ${data.invitation.email}. Token de aceite: ${data.invite_token}`
      );
      queryClient.invalidateQueries({ queryKey: ["org-audit"] });
    },
    onError: (err) => {
      setFeedback(null);
      setErrorMsg(err instanceof ApiError ? err.message : "Erro ao enviar convite.");
    },
  });

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-white">
          Organização & Controle de Acesso
        </h1>
        <p className="mt-1 text-sm text-zinc-400">
          Gerencie membros, papéis (RBAC) e trilha de auditoria do ambiente isolado.
        </p>
      </div>

      {/* Membros Ativos */}
      <div className="nexus-card p-6">
        <div className="mb-4 flex items-center gap-2">
          <Users className="h-5 w-5 text-nexus-emerald" />
          <h2 className="text-base font-semibold text-white">Membros da Organização</h2>
        </div>

        {membersQuery.isLoading ? (
          <p className="text-sm text-zinc-400">Carregando membros...</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-nexus-border text-xs uppercase text-zinc-500">
                  <th className="pb-3">Nome</th>
                  <th className="pb-3">E-mail</th>
                  <th className="pb-3">Papel</th>
                  <th className="pb-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-nexus-border">
                {membersQuery.data?.results.map((m) => (
                  <tr key={m.id}>
                    <td className="py-3 font-medium text-zinc-200">{m.user.full_name}</td>
                    <td className="py-3 text-zinc-400">{m.user.email}</td>
                    <td className="py-3">
                      <span className="rounded-md border border-nexus-emerald/30 bg-nexus-emerald/10 px-2 py-0.5 font-mono text-xs text-nexus-emeraldBright">
                        {m.role.name} ({m.role.code})
                      </span>
                    </td>
                    <td className="py-3 font-mono text-xs text-zinc-300">{m.status}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Convite de Membros (apenas para quem tem members.manage) */}
      {canManage && (
        <div className="nexus-card p-6">
          <div className="mb-4 flex items-center gap-2">
            <UserPlus className="h-5 w-5 text-nexus-emerald" />
            <h2 className="text-base font-semibold text-white">Convidar Membro</h2>
          </div>

          {feedback && (
            <div className="mb-4 break-all rounded-lg border border-nexus-emerald/40 bg-nexus-emerald/10 px-4 py-3 font-mono text-xs text-nexus-emeraldBright">
              {feedback}
            </div>
          )}
          {errorMsg && (
            <div className="mb-4 rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-300">
              {errorMsg}
            </div>
          )}

          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (inviteEmail.trim()) inviteMutation.mutate();
            }}
            className="grid gap-3 sm:grid-cols-[1fr_180px_auto]"
          >
            <input
              type="email"
              required
              placeholder="colega@empresa.com.br"
              value={inviteEmail}
              onChange={(e) => setInviteEmail(e.target.value)}
              className="nexus-input"
            />
            <select
              value={inviteRole}
              onChange={(e) => setInviteRole(e.target.value as "ADMIN" | "ANALYST" | "VIEWER")}
              className="nexus-input"
            >
              <option value="ADMIN">Administrador</option>
              <option value="ANALYST">Analista</option>
              <option value="VIEWER">Visualizador</option>
            </select>
            <button
              type="submit"
              disabled={inviteMutation.isPending}
              className="nexus-btn-primary"
            >
              {inviteMutation.isPending ? "Enviando..." : "Gerar Convite"}
            </button>
          </form>
        </div>
      )}

      {/* Trilha de Auditoria */}
      {canManage && (
        <div className="nexus-card p-6">
          <div className="mb-4 flex items-center gap-2">
            <Shield className="h-5 w-5 text-nexus-emerald" />
            <h2 className="text-base font-semibold text-white">Trilha de Auditoria</h2>
          </div>
          <div className="space-y-2">
            {auditQuery.data?.results.map((log) => (
              <div
                key={log.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-nexus-border bg-nexus-graphite/60 px-4 py-2.5 text-xs"
              >
                <div>
                  <span className="font-mono font-semibold text-nexus-emerald">{log.action}</span>
                  <span className="mx-2 text-zinc-600">·</span>
                  <span className="text-zinc-300">{log.actor_email ?? "Sistema"}</span>
                </div>
                <span className="font-mono text-zinc-500">
                  {new Date(log.created_at).toLocaleString("pt-BR")}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
