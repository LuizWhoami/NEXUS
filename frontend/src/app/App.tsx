import { useEffect } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { apiRequest } from "@/shared/lib/api";
import { useAuthStore } from "@/shared/stores/authStore";
import type { MeResponse } from "@/shared/types/identity";
import { AppShell } from "@/shared/components/layout/AppShell";
import { LandingPage } from "@/features/landing/LandingPage";
import { LoginPage } from "@/features/auth/LoginPage";
import { RegisterPage } from "@/features/auth/RegisterPage";
import { OnboardingPage } from "@/features/auth/OnboardingPage";
import { OverviewPage } from "@/features/overview/OverviewPage";
import { DataHubPage } from "@/features/data-hub/DataHubPage";
import { FinancialPage } from "@/features/financial/FinancialPage";
import { CustomersPage } from "@/features/customers/CustomersPage";
import { PerformancePage } from "@/features/performance/PerformancePage";
import { SettingsPage } from "@/features/settings/SettingsPage";
import { ModuleStatusPage } from "@/app/ModuleStatusPage";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { accessToken, user, setSessionContext } = useAuthStore();

  useEffect(() => {
    if (accessToken && !user) {
      apiRequest<MeResponse>("/auth/me/", { skipOrgHeader: true })
        .then((me) => setSessionContext(me.user, me.memberships))
        .catch(() => {});
    }
  }, [accessToken, user, setSessionContext]);

  if (!accessToken) {
    return <Navigate to="/login" replace />;
  }

  return <>{children}</>;
}

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route
            path="/onboarding"
            element={
              <ProtectedRoute>
                <OnboardingPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/app"
            element={
              <ProtectedRoute>
                <AppShell />
              </ProtectedRoute>
            }
          >
            <Route index element={<Navigate to="overview" replace />} />
            <Route path="overview" element={<OverviewPage />} />
            <Route path="data-hub" element={<DataHubPage />} />
            <Route path="financial" element={<FinancialPage />} />
            <Route path="customers" element={<CustomersPage />} />
            <Route path="performance" element={<PerformancePage />} />
            <Route
              path="predictive"
              element={
                <ModuleStatusPage
                  title="Predictive Engine"
                  phase="Fase 05"
                  description="Projeções de séries temporais (Média Móvel, Suavização Exponencial, Holt-Winters e Regressão) com validação walk-forward (MAE, RMSE, sMAPE) e intervalos de confiança."
                />
              }
            />
            <Route
              path="anomalies"
              element={
                <ModuleStatusPage
                  title="Detecção de Anomalias"
                  phase="Fase 05"
                  description="Monitoramento estatístico de desvios atípicos em despesas, receitas, ticket médio e comportamento de clientes com controle de falsos positivos."
                />
              }
            />
            <Route
              path="insights"
              element={
                <ModuleStatusPage
                  title="Insights Engine"
                  phase="Fase 05"
                  description="Motor automático de descobertas estratégicas deduplicadas com evidências numéricas e fluxo de triagem."
                />
              }
            />
            <Route
              path="nexus-ai"
              element={
                <ModuleStatusPage
                  title="NEXUS AI — Assistente Analítico"
                  phase="Fase 06"
                  description="Consultas em linguagem natural fundamentadas exclusivamente em ferramentas analíticas autorizadas da organização ativa."
                />
              }
            />
            <Route path="settings" element={<SettingsPage />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  );
}
