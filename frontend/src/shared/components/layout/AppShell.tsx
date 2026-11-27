import { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  Bot,
  Building2,
  ChevronDown,
  Database,
  DollarSign,
  LayoutDashboard,
  Lightbulb,
  LogOut,
  Menu,
  Plus,
  Settings,
  TrendingUp,
  Users,
  X,
} from "lucide-react";
import { useQueryClient } from "@tanstack/react-query";
import { apiRequest } from "@/shared/lib/api";
import { useAuthStore } from "@/shared/stores/authStore";

const NAV_ITEMS = [
  { to: "/app/overview", label: "NEXUS Overview", icon: LayoutDashboard },
  { to: "/app/data-hub", label: "Data Hub", icon: Database },
  { to: "/app/financial", label: "Financial Intelligence", icon: DollarSign },
  { to: "/app/customers", label: "Customer Intelligence", icon: Users },
  { to: "/app/performance", label: "Performance", icon: Activity },
  { to: "/app/predictive", label: "Predictive Engine", icon: TrendingUp },
  { to: "/app/anomalies", label: "Anomalias", icon: AlertTriangle },
  { to: "/app/insights", label: "Insights", icon: Lightbulb },
  { to: "/app/nexus-ai", label: "NEXUS AI", icon: Bot },
  { to: "/app/settings", label: "Organização & Acesso", icon: Settings },
];

export function AppShell() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [orgMenuOpen, setOrgMenuOpen] = useState(false);
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const { user, memberships, activeOrgId, refreshToken, setActiveOrgId, clearSession } =
    useAuthStore();

  const activeMembership = memberships.find((m) => m.organization.id === activeOrgId);

  const handleSwitchOrg = (orgId: string) => {
    setActiveOrgId(orgId);
    setOrgMenuOpen(false);
    queryClient.invalidateQueries();
  };

  const handleLogout = async () => {
    try {
      await apiRequest("/auth/logout/", {
        method: "POST",
        body: JSON.stringify({ refresh: refreshToken }),
      });
    } catch {
      // Limpa sessão local mesmo se token já expirou
    } finally {
      clearSession();
      queryClient.clear();
      navigate("/login");
    }
  };

  return (
    <div className="flex min-h-screen bg-nexus-void text-zinc-100">
      {/* Backdrop mobile */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/70 backdrop-blur-xs lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-68 flex-col border-r border-nexus-border bg-nexus-obsidian transition-transform duration-200 lg:static lg:translate-x-0 ${
          sidebarOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex h-16 items-center justify-between border-b border-nexus-border px-5">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg border border-nexus-emerald/40 bg-nexus-emerald/15 text-nexus-emerald">
              <span className="font-mono text-sm font-bold">NX</span>
            </div>
            <div>
              <span className="text-sm font-semibold tracking-wider text-zinc-100">NEXUS</span>
              <span className="ml-1.5 text-xs font-medium text-nexus-emerald">INTELLIGENCE</span>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setSidebarOpen(false)}
            className="rounded-lg p-1.5 text-zinc-400 hover:bg-nexus-slate hover:text-zinc-100 lg:hidden"
            aria-label="Fechar menu"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Seletor de Organização */}
        <div className="relative border-b border-nexus-border p-3.5">
          <button
            type="button"
            onClick={() => setOrgMenuOpen((prev) => !prev)}
            className="flex w-full items-center justify-between rounded-lg border border-nexus-border bg-nexus-graphite px-3 py-2.5 text-left transition hover:border-zinc-600"
          >
            <div className="flex min-w-0 items-center gap-2.5">
              <Building2 className="h-4 w-4 shrink-0 text-nexus-emerald" />
              <div className="min-w-0">
                <p className="truncate text-xs font-semibold text-zinc-100">
                  {activeMembership?.organization.name ?? "Selecionar Organização"}
                </p>
                <p className="truncate font-mono text-[11px] text-zinc-400">
                  {activeMembership?.role.name ?? "Sem vínculo"} ·{" "}
                  {activeMembership?.organization.currency ?? "BRL"}
                </p>
              </div>
            </div>
            <ChevronDown className="h-4 w-4 shrink-0 text-zinc-400" />
          </button>

          {orgMenuOpen && (
            <div className="absolute left-3.5 right-3.5 top-full z-50 mt-1.5 rounded-xl border border-nexus-border bg-nexus-graphite p-1.5 shadow-2xl">
              <p className="px-2.5 py-1.5 text-[11px] font-medium uppercase tracking-wider text-zinc-500">
                Ambientes Isolados
              </p>
              <div className="max-h-48 space-y-1 overflow-y-auto">
                {memberships.map((m) => {
                  const isSelected = m.organization.id === activeOrgId;
                  return (
                    <button
                      key={m.id}
                      type="button"
                      onClick={() => handleSwitchOrg(m.organization.id)}
                      className={`flex w-full items-center justify-between rounded-lg px-2.5 py-2 text-left text-xs transition ${
                        isSelected
                          ? "bg-nexus-emerald/15 font-medium text-nexus-emeraldBright"
                          : "text-zinc-300 hover:bg-nexus-slate"
                      }`}
                    >
                      <span className="truncate">{m.organization.name}</span>
                      <span className="ml-2 rounded bg-nexus-obsidian px-1.5 py-0.5 font-mono text-[10px] text-zinc-400">
                        {m.role.code}
                      </span>
                    </button>
                  );
                })}
              </div>
              <div className="mt-1.5 border-t border-nexus-border pt-1.5">
                <button
                  type="button"
                  onClick={() => {
                    setOrgMenuOpen(false);
                    navigate("/onboarding");
                  }}
                  className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-xs font-medium text-nexus-emerald hover:bg-nexus-slate"
                >
                  <Plus className="h-3.5 w-3.5" />
                  Nova Organização
                </button>
              </div>
            </div>
          )}
        </div>

        {/* Navegação */}
        <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4" aria-label="Navegação principal">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                onClick={() => setSidebarOpen(false)}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition ${
                    isActive
                      ? "border border-nexus-emerald/30 bg-nexus-emerald/10 text-nexus-emeraldBright"
                      : "text-zinc-400 hover:bg-nexus-graphite hover:text-zinc-100"
                  }`
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span className="truncate">{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        {/* Perfil & Logout */}
        <div className="border-t border-nexus-border p-3.5">
          <div className="flex items-center justify-between gap-2 rounded-lg bg-nexus-graphite/70 px-3 py-2">
            <div className="min-w-0">
              <p className="truncate text-xs font-medium text-zinc-200">{user?.full_name}</p>
              <p className="truncate text-[11px] text-zinc-500">{user?.email}</p>
            </div>
            <button
              type="button"
              onClick={handleLogout}
              title="Encerrar sessão"
              className="rounded-lg p-1.5 text-zinc-400 transition hover:bg-nexus-slate hover:text-rose-400"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        </div>
      </aside>

      {/* Conteúdo Principal */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-nexus-border bg-nexus-obsidian/80 px-4 backdrop-blur-md lg:px-8">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              className="rounded-lg border border-nexus-border bg-nexus-graphite p-2 text-zinc-300 lg:hidden"
              aria-label="Abrir menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="flex items-center gap-2 text-xs text-zinc-400">
              <span className="inline-block h-2 w-2 rounded-full bg-nexus-emerald" />
              <span>Ambiente Isolado:</span>
              <strong className="font-medium text-zinc-200">
                {activeMembership?.organization.slug ?? "—"}
              </strong>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <span className="hidden rounded-md border border-nexus-border bg-nexus-graphite px-2.5 py-1 font-mono text-[11px] text-zinc-400 sm:inline-block">
              RLS / Tenant Guard Ativo
            </span>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
